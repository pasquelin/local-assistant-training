"""Three separate sets: to learn, to tune, and to control. A family of requests is in one set only."""
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from . import WorkshopError
from .files import fingerprint, read_json, write_json, write_text
from .profile import Profile, Scenario

SHARES = {"train": 0.7, "tune": 0.15, "control": 0.15}


def split(profile: Profile) -> dict[str, str]:
    """The set of each family. A family never changes its set: a control that was learned proves nothing."""
    file = profile.folder / "sets.json"
    known = read_json(file) if file.exists() else {}
    if not isinstance(known, dict) or not set(known.values()) <= SHARES.keys():
        raise WorkshopError(f"{file} must give train, tune or control to each family")
    guards = {own.family for own in profile.scenarios if own.is_guard}
    if mixed := guards & {own.family for own in profile.scenarios if not own.is_guard}:
        raise WorkshopError(f"a family is either a guard or not: {', '.join(sorted(mixed))}")
    if learned := {own for own in guards if known.get(own, "control") != "control"}:
        raise WorkshopError(f"these guards were already learned: {', '.join(sorted(learned))}")
    _refuse_copies(profile.scenarios)
    sets = known | {family: "control" for family in guards}
    # By fingerprint: the order of the files does not choose the set.
    for family in sorted({own.family for own in profile.scenarios} - sets.keys(), key=fingerprint):
        own = [name for other, name in sets.items() if other not in guards]
        sets[family] = max(SHARES, key=lambda name: SHARES[name] * (len(own) + 1) - own.count(name))
    if sets != known:
        write_json(file, sets)
    return sets


def _refuse_copies(scenarios: Iterable[Scenario]) -> None:
    seen: dict[str, Scenario] = {}
    for own in scenarios:
        other = seen.setdefault(request(own.request), own)
        if other.family != own.family:
            raise WorkshopError(f"{other.id} and {own.id} have the same request in two families")


def request(text: str) -> str:
    """The same request, whatever its spaces and its capitals, without its words."""
    return fingerprint(" ".join(text.casefold().split()))


def _refuse_mixed(profiles: list[Profile]) -> None:
    """A request to learn in one application must not control another one."""
    seen: dict[str, str] = {}
    for profile in profiles:
        sets = split(profile)
        for own in profile.scenarios:
            if seen.setdefault(request(own.request), sets[own.family]) != sets[own.family]:
                raise WorkshopError(f"{profile.name}, {own.id}: another profile has the same request in another set")


def export(given: list[tuple[Profile, list[dict[str, Any]]]], folder: Path, end: int) -> dict[str, Any]:
    """Writes the sets to learn and to tune, for one or several applications. All or nothing.

    A stronger model can write the examples, if it has the same words: `end` is the number that ends an
    answer in the model to train.
    """
    lines: dict[str, list[str]] = {"train": [], "tune": []}
    used: list[dict[str, str]] = []
    models: set[str] = set()
    _refuse_mixed([profile for profile, _ in given])
    for profile, own in given:
        control(profile)
        sets = split(profile)
        for example in own:
            name = sets[example["family"]]
            if name not in lines:
                continue
            if any(step["wrote"][-1:] != [end] for step in example["steps"]):
                raise WorkshopError(f"{example['scenario']}: the model that wrote it has other words than the model to train")
            models |= {step["modelSha256"] for step in example["steps"]}
            used.append({"profile": profile.name, "scenario": example["scenario"], "request": request(example["request"]), "content": example["review"]["content"]})
            for step in example["steps"]:
                # When the engine cut the reasoning, a part of the answer is not of the model.
                if not step["isHelped"]:
                    lines[name].append(json.dumps({"read": step["read"], "wrote": step["wrote"]}))
    for name, own in lines.items():
        if not own:
            raise WorkshopError(f"the set {name} is empty: add families of scenarios, then play and review them")
    for name, own in lines.items():
        write_text(folder / f"{name}.jsonl", "\n".join(own) + "\n")
    report = {"writtenBy": sorted(models), "examples": used, "learned": len(lines["train"]), "tuned": len(lines["tune"]), "fingerprint": fingerprint(used)}
    write_json(folder / "data.json", report)
    return report


def control(profile: Profile) -> list[Scenario]:
    """What the comparison asks: requests never learned, and the abilities that must stay."""
    sets = split(profile)
    found = [own for own in profile.scenarios if sets[own.family] == "control"]
    if all(own.is_guard for own in found):
        raise WorkshopError(f"{profile.name}: the control set has no request: add families of scenarios")
    return found
