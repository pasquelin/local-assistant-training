"""Commands of the workshop. Nothing starts alone: each step is a command."""
import argparse
import getpass
import json
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import fields
from pathlib import Path
from typing import Any

from . import WorkshopError, compare, examples, sets
from .files import file_fingerprint, fingerprint, read_json, write_json
from .places import Here, Place
from .play import SECONDS, Session, version
from .profile import Profile, Scenario, load
from .system import leave, signals


@contextmanager
def place_of(profile: Profile, options: argparse.Namespace) -> Iterator[Place]:
    if not options.machine and (options.put or options.keep_machine):
        raise WorkshopError("--put and --keep-machine need --machine")
    if options.machine:
        from .machines import open_machine

        with open_machine(profile, options.machine, options.keep_machine) as place:
            for file in options.put:
                place.put(file)
            yield place
    else:
        with signals(leave), tempfile.TemporaryDirectory(prefix="workshop-") as folder:
            yield Here(profile.folder, Path(folder))


def settings_of(options: argparse.Namespace) -> dict[str, Any]:
    own = read_json(options.settings) if options.settings else {}
    if not isinstance(own, dict):
        raise WorkshopError(f"{options.settings} must be an object")
    return own


def versions_of(profiles: list[Profile], options: argparse.Namespace) -> list[str]:
    """An application that only runs in a machine cannot tell its version here: the person gives it."""
    if options.version and len(options.version) != len(profiles):
        raise WorkshopError("give one version for each profile, in the same order")
    return options.version or [_version(profile) for profile in profiles]


def _version(profile: Profile) -> str:
    with tempfile.TemporaryDirectory(prefix="workshop-") as folder:
        return version(profile, Here(profile.folder, Path(folder)))


def check(options: argparse.Namespace) -> None:
    profile = load(options.profile)
    names = sets.split(profile)
    count = {name: sum(names[own.family] == name for own in profile.scenarios) for name in sets.SHARES}
    print(f"{profile.name}: {len(profile.scenarios)} scenarios, {len(names)} families")
    print(", ".join(f"{name} {number}" for name, number in count.items()))


def play(options: argparse.Namespace) -> None:
    profile = load(options.profile)
    names = sets.split(profile)
    chosen = [profile.scenario(name) for name in options.only] if options.only else profile.scenarios
    chosen = [own for own in chosen if options.set in (None, names[own.family])]
    if not chosen:
        raise WorkshopError("no scenario to play")
    settings = settings_of(options)
    settings = settings | {"log": settings.get("log", {}) | {"training": True}}
    right = 0
    with place_of(profile, options) as place, Session(profile, place, settings, options.seconds) as session:
        for scenario in chosen:
            report = session.play(scenario)
            # A request of the control set is never an example: nobody can learn it by mistake.
            if names[scenario.family] != "control":
                examples.keep(profile, report)
            right += report["isRight"]
            _tell(scenario, report)
        place.failed = right < len(chosen)
    print(f"{right} of {len(chosen)} right")


def _tell(scenario: Scenario, report: dict[str, Any]) -> None:
    mark = "✓" if report["isRight"] else "✗"
    print(f"{mark} {scenario.id} ({report['seconds']} s) {scenario.request}", flush=True)
    for why in report["failures"]:
        print(f"    {why}", flush=True)


def review(options: argparse.Namespace) -> None:
    from .words import Words

    profile = load(options.profile)
    [own], words = versions_of([profile], options), Words(options.base)
    if options.page:
        from .review_page import serve

        serve(profile, own, words, options.reviewer)
    else:
        from .review_terminal import review as ask

        ask(profile, own, words, options.reviewer)


def prepare(options: argparse.Namespace) -> None:
    from .words import Words

    given, waiting = [], []
    profiles = [load(folder) for folder in options.profile]
    for profile, now in zip(profiles, versions_of(profiles, options), strict=True):
        accepted, known = [], {own.id for own in profile.scenarios}
        for name in examples.names(profile):
            example = examples.load(profile, name)
            state, why = examples.status(profile, example, now)
            if state == "accepted":
                accepted.append(example)
            elif name not in known or not examples.teaches(example) or (example["review"] or {}).get("state") == "refused":
                print(f"left out: {name}")
            else:
                waiting.append(f"{name}: {why}")
        given.append((profile, accepted))
    if waiting:
        raise WorkshopError("these examples have no valid review:\n  " + "\n  ".join(waiting))
    report = sets.export(given, options.to, Words(options.base).end)
    print(f"{report['learned']} answers to learn, {report['tuned']} to tune, in {options.to}")


def train(options: argparse.Namespace) -> None:
    from .convert import check_converter, convert
    from .train import Options
    from .train import train as run

    # Everything that can be wrong is checked before the hours of training.
    check_converter(options.converter)
    if not options.model.is_file():
        raise WorkshopError(f"{options.model} does not exist")
    model, data = file_fingerprint(options.model), read_json(options.data / "data.json")
    own = Options(**{field.name: getattr(options, field.name) for field in fields(Options)})
    result = run(options.data, options.base, options.to, own)
    file = options.to / "lora.gguf"
    print("conversion…", flush=True)
    convert(options.to, options.base, options.converter, file)
    card = {
        "file": file.name,
        "sha256": file_fingerprint(file),
        "model": {"name": options.base.name, "modelSha256": model},
        "license": options.license,
        "data": data,
        "training": result,
        "measure": None,
    }
    write_json(options.to / "lora.json", card)
    print(f"{file}: compare it before any use")


def measure(options: argparse.Namespace) -> None:
    """Plays the control set twice, in the same place, then writes the verdict in the card of the LoRA."""
    profiles, file = [load(folder) for folder in options.profile], options.lora / "lora.json"
    card, settings = read_json(file), settings_of(options)
    lora = {
        "sha256": card["sha256"],
        "modelSha256": card["model"]["modelSha256"],
        "scale": options.scale,
    }
    learned = {own["request"] for own in card["data"]["examples"]}
    controls = [(profile, sets.control(profile)) for profile in profiles]
    asked = [(profile.name, own) for profile, scenarios in controls for own in scenarios]
    if old := [own.id for _, own in asked if sets.request(own.request) in learned]:
        raise WorkshopError(f"this LoRA already learned {', '.join(old)}: nothing would be proved")
    reports: dict[str, list[dict[str, Any]]] = {"before": [], "after": []}
    for profile, scenarios in controls:
        with place_of(profile, options) as place:
            lora["file"] = place.put(options.lora / card["file"])
            for name, own in (("before", None), ("after", lora)):
                print(f"{profile.name}, {'with' if own else 'without'} the LoRA", flush=True)
                models = settings.get("models", {}) | {"lora": own}
                with Session(profile, place, settings | {"models": models}, options.seconds) as session:
                    for scenario in scenarios:
                        report = session.play(scenario)
                        del report["exchanges"]
                        reports[name].append(report)
                        _tell(scenario, report)
                        # A slow moment must not decide. Only a late answer with the LoRA is a failure: it may be the cause.
                        late = report.get("lateStep")
                        if late and (name == "before" or late != "ask"):
                            more = ", or give more time to the answers with --seconds" if late == "ask" else ""
                            raise WorkshopError(
                                f"{scenario.id}, {'with' if own else 'without'} the LoRA: {report['failures'][0]}. "
                                f"Nothing is proved: free the computer{more}"
                            )
                        # Without the LoRA, a wrong result is expected.
                        place.failed |= name == "after" and not report["isRight"]
    verdict = compare.compare(asked, reports["before"], reports["after"])
    card["measure"] = verdict | {"scale": options.scale, "scenarios": fingerprint([own.fingerprint for _, own in asked])}
    write_json(file, card)
    write_json(options.lora / "measure.json", reports)
    right = verdict["right"]
    print(f"{right['before']} of {verdict['asked']} right without, {right['after']} with")
    if not verdict["isBetter"]:
        raise WorkshopError(f"do not use this LoRA: {verdict['reason']}")
    lora["file"] = str((options.lora / card["file"]).resolve())
    print("This LoRA is better. Settings of the engine:")
    print(json.dumps({"models": {"lora": lora}}, indent=2))


def parser() -> argparse.ArgumentParser:
    from .train import Options

    own = argparse.ArgumentParser(prog="local-assistant-training", description=__doc__)
    commands = own.add_subparsers(required=True, metavar="command")

    def add(name: str, run: Any, about: str, many: bool = False) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=about, description=about)
        command.set_defaults(run=run)
        if name != "train":
            command.add_argument("profile", type=Path, nargs="+" if many else None, help="folder of the profile")
        return command

    def add_place(command: argparse.ArgumentParser) -> None:
        command.add_argument("--settings", type=Path, help="settings of the engine, in a JSON file")
        command.add_argument("--seconds", type=seconds, default=SECONDS["ask"], help=f"longest time for one answer, default: {SECONDS['ask']}")
        command.add_argument("--machine", metavar="IMAGE", help="play in a new virtual machine, made from this local image")
        command.add_argument("--put", type=Path, nargs="+", default=[], metavar="FILE", help="also copy these files in the machine")
        command.add_argument("--keep-machine", action="store_true", help="keep the machine after a failure")

    def add_version(command: argparse.ArgumentParser) -> None:
        command.add_argument("--version", nargs="+", help="version of the application, if it does not run on this computer")

    add("check", check, "Checks a profile, and gives its sets")
    command = add("play", play, "Plays the scenarios, and keeps the last trial of each")
    command.add_argument("--only", nargs="+", metavar="SCENARIO")
    command.add_argument("--set", choices=list(sets.SHARES))
    add_place(command)
    command = add("review", review, "Accepts, corrects or refuses each proved example")
    command.add_argument("--base", type=Path, required=True, help="folder of the original model")
    command.add_argument("--reviewer", default=getpass.getuser())
    add_version(command)
    command.add_argument("--page", action="store_true", help="in a page of this computer")
    command = add("prepare", prepare, "Writes the sets to learn and to tune, from the accepted examples", many=True)
    command.add_argument("--base", type=Path, required=True)
    command.add_argument("--to", type=Path, required=True)
    add_version(command)
    command = add("train", train, "Trains a LoRA, or continues after a stop, then converts it")
    command.add_argument("data", type=Path, help="folder written by prepare")
    command.add_argument("--base", type=Path, required=True)
    command.add_argument("--model", type=Path, required=True, help="GGUF file of this model, that the engine uses")
    command.add_argument("--converter", type=Path, required=True, help="folder of llama.cpp")
    command.add_argument("--to", type=Path, required=True)
    command.add_argument("--license", required=True, help="licence of the LoRA, for its card")
    for field in fields(Options):
        command.add_argument(f"--{field.name}", type=field.type, default=field.default, help=f"default: {field.default}")
    command = add("compare", measure, "Compares the model with and without the LoRA, on requests never learned", many=True)
    command.add_argument("--lora", type=Path, required=True, help="folder written by train")
    command.add_argument("--scale", type=float, default=1.0)
    add_place(command)
    return own


def seconds(text: str) -> float:
    if not 1 <= (own := float(text)) <= 86400:
        raise argparse.ArgumentTypeError("from 1 to 86400 seconds")
    return own


def main() -> None:
    options = parser().parse_args()
    try:
        options.run(options)
    except WorkshopError as error:
        sys.exit(f"error: {error}")
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
