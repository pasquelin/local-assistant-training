"""Examples: proved exchanges that a person reviews. The numbers of the tokens are the truth, never their text."""
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from . import WorkshopError, play
from .files import fingerprint, inside, read_json, write_json
from .profile import Profile, Scenario

Example = dict[str, Any]
SHAPE = {
    "scenario": str, "family": str, "language": str, "request": str, "isGuard": bool,
    "proof": dict, "report": dict, "steps": list,
}
STALE = {
    "version": "the proof is out of date: the version of the application changed",
    "actions": "the proof is out of date: the actions changed",
    "scenario": "the proof is out of date: the scenario changed",
}
END_OF_REASONING = "</think>"
CALL = re.compile(r"(<tool_call>.*?(?:</tool_call>|\Z))", re.DOTALL)


class Tokens(Protocol):
    """The tokenizer of the model. `decode` also writes the special tokens; `encode` adds none."""

    def decode(self, numbers: list[int]) -> str: ...

    def encode(self, text: str) -> list[int]: ...


def keep(profile: Profile, report: dict[str, Any], model_sha256: str) -> Example:
    """Makes the example of the last trial. It replaces the one before, even if this trial failed."""
    scenario = profile.scenario(report["scenario"])
    file = _file(profile, scenario.id)
    with _alone(profile):
        old = load(profile, scenario.id) if file.exists() else None
        try:
            steps = [_step(line) for line in report["exchanges"]]
        except WorkshopError:
            # The old example must not stay as if it were the last trial.
            file.unlink(missing_ok=True)
            raise
        example = _identity(scenario) | {
            "proof": report["proof"] | {"model": model_sha256},
            "report": {key: report.get(key) for key in ("isRight", "time", "seconds", "answer")},
            "steps": steps,
            "review": None,
        }
        if old and old["review"] and old["review"]["content"] == content(example):
            example["review"] = old["review"]
        write_json(file, example)
    return example


def names(profile: Profile) -> list[str]:
    return sorted(file.stem for file in profile.examples.glob("*.json"))


def load(profile: Profile, name: str) -> Example:
    file = _file(profile, name)
    example = read_json(file)
    if (
        not isinstance(example, dict)
        or not all(isinstance(example.get(key), kind) for key, kind in SHAPE.items())
        or not all(_is_step(step) for step in example["steps"])
        or not _is_review(example.get("review"))
        or example["scenario"] != name
    ):
        raise WorkshopError(f"{file.name} is not an example of the scenario {name}")
    return example


def content(example: Example) -> str:
    """The fingerprint of what the person reviews."""
    return fingerprint({key: value for key, value in example.items() if key != "review"})


def problem(profile: Profile, example: Example, version: str) -> str | None:
    """Why this example cannot be used, or nothing."""
    return status(profile, example, version)[1]


def status(profile: Profile, example: Example, version: str) -> tuple[str, str | None]:
    """`blocked`, `waiting`, `refused` or `accepted`, then the reason."""
    if why := _unproved(profile, example, version):
        return "blocked", why
    review = example["review"]
    if review is None:
        return "waiting", "nobody reviewed it"
    if review["content"] != content(example):
        return "waiting", "it changed after its review"
    if review["state"] != "accepted":
        return "refused", "the reviewer refused it"
    return "accepted", None


def summaries(profile: Profile, version: str) -> list[dict[str, Any]]:
    """Every example without its exchanges. A file that cannot be read is blocked, never hidden."""
    found = []
    for name in names(profile):
        try:
            example = load(profile, name)
            found.append(summary(profile, example, version))
        except WorkshopError as error:
            found.append({"scenario": name, "language": "", "request": "", "state": "blocked", "why": str(error)})
    return found


def summary(profile: Profile, example: Example, version: str) -> dict[str, Any]:
    state, why = status(profile, example, version)
    return {key: example[key] for key in ("scenario", "language", "request")} | {"state": state, "why": why}


def view(profile: Profile, example: Example, version: str, tokens: Tokens) -> dict[str, Any]:
    """What a person needs to judge: each step shows only what is new in the memory of the model."""
    steps, memory = [], []
    for step in example["steps"]:
        new = step["read"][len(memory):] if _starts(step["read"], memory) else step["read"]
        text = tokens.decode(step["wrote"][:-1])
        steps.append({"read": tokens.decode(new), "text": text, "parts": parts(text), "isHelped": step["isHelped"]})
        memory = _memory(step)
    return summary(profile, example, version) | {
        "review": example["review"],
        "content": content(example),
        "steps": steps,
    }


def parts(text: str) -> list[dict[str, str]]:
    """The reasoning, the calls and the answer, in their order."""
    reasoning, mark, rest = text.partition(END_OF_REASONING)
    if not mark:
        reasoning, rest = "", text
    pieces = [("reasoning", reasoning)]
    pieces += [("call" if piece.startswith("<tool_call>") else "answer", piece) for piece in CALL.split(rest)]
    return [{"kind": kind, "text": piece.strip()} for kind, piece in pieces if piece.strip()]


def decide(profile: Profile, name: str, seen: str, reviewer: str, is_accepted: bool, version: str) -> Example:
    """Accepts or refuses. `seen` is the fingerprint of the content that the reviewer read."""
    if not reviewer.strip():
        raise WorkshopError("the name of the reviewer is missing")
    with _alone(profile):
        example = _seen(profile, name, seen)
        if is_accepted and (why := _unproved(profile, example, version)):
            raise WorkshopError(why)
        example["review"] = {
            "state": "accepted" if is_accepted else "refused",
            "reviewer": reviewer.strip(),
            "time": datetime.now(UTC).isoformat(timespec="seconds"),
            "content": seen,
        }
        write_json(_file(profile, name), example)
    return example


def correct(profile: Profile, name: str, seen: str, step: int, text: str, tokens: Tokens) -> Example:
    """Changes what the model wrote in one step, counted from 0. The example must be reviewed again."""
    with _alone(profile):
        example = _seen(profile, name, seen)
        if not 0 <= step < len(example["steps"]):
            raise WorkshopError("this step does not exist")
        changed = example["steps"][step]
        end = changed["wrote"][-1]
        old = tokens.decode(changed["wrote"][:-1])
        if text == old:
            return example
        if _calls(text) != _calls(old):
            raise WorkshopError("the calls of actions must stay the same, or the proof is lost")
        if text.count(END_OF_REASONING) != old.count(END_OF_REASONING):
            raise WorkshopError("the end of the reasoning must stay")
        numbers = tokens.encode(text)
        if not text.strip() or end in numbers or tokens.decode(numbers) != text:
            raise WorkshopError("the model cannot write this text")
        before = _memory(changed)
        changed["wrote"] = [*numbers, end]
        # The next steps read this answer again: they must not keep the old one.
        for later in example["steps"][step + 1:]:
            if _starts(later["read"], before):
                later["read"] = _memory(changed) + later["read"][len(before):]
        example["review"] = None
        write_json(_file(profile, name), example)
    return example


def _unproved(profile: Profile, example: Example, version: str) -> str | None:
    try:
        scenario = profile.scenario(example["scenario"])
    except WorkshopError as error:
        return str(error)
    proof = example["proof"]
    if example["report"].get("isRight") is not True:
        return "the trial failed"
    for key, value in play.proof(profile, scenario, version, proof.get("model", "")).items():
        if key in STALE and proof.get(key) != value:
            return STALE[key]
    if any(example[key] != value for key, value in _identity(scenario).items()):
        return "it does not match its scenario"
    if not example["steps"]:
        return "the local model wrote nothing"
    if any(step["modelSha256"] != proof.get("model") for step in example["steps"]):
        return "another model wrote it"
    if all(step["isHelped"] for step in example["steps"]):
        return "the engine helped the model"
    return None


def _identity(scenario: Scenario) -> Example:
    return {
        "scenario": scenario.id,
        "family": scenario.family,
        "language": scenario.language,
        "request": scenario.request,
        "isGuard": scenario.is_guard,
    }


def _step(line: str) -> dict[str, Any]:
    try:
        exchange = json.loads(line)
    except ValueError:
        exchange = None
    if not _is_step(exchange):
        raise WorkshopError("the engine wrote an exchange that cannot be read")
    return {key: exchange[key] for key in ("modelSha256", "read", "wrote", "isHelped")}


def _is_step(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and isinstance(value.get("modelSha256"), str)
        and isinstance(value.get("isHelped"), bool)
        and all(isinstance(value.get(key), list) and all(type(n) is int for n in value[key]) for key in ("read", "wrote"))
        and bool(value["wrote"])
    )


def _is_review(value: Any) -> bool:
    fields = ("state", "reviewer", "time", "content")
    return value is None or isinstance(value, dict) and all(isinstance(value.get(key), str) for key in fields)


def _memory(step: dict[str, Any]) -> list[int]:
    """What the model keeps after a step. The engine adds the end of the answer with the next message."""
    return step["read"] + step["wrote"][:-1]


def _starts(numbers: list[int], start: list[int]) -> bool:
    return numbers[:len(start)] == start


def _calls(text: str) -> list[str]:
    return [part["text"] for part in parts(text) if part["kind"] == "call"]


def _seen(profile: Profile, name: str, seen: str) -> Example:
    example = load(profile, name)
    if content(example) != seen:
        raise WorkshopError("this example changed since you opened it: read it again")
    return example


def _file(profile: Profile, name: str) -> Path:
    file = inside(profile.examples, f"{name}.json")
    if file.parent != profile.examples.resolve():
        raise WorkshopError(f"the scenario {name} cannot name a file")
    return file


@contextmanager
def _alone(profile: Profile) -> Iterator[None]:
    """Two programs never read then write at the same time."""
    profile.examples.mkdir(parents=True, exist_ok=True)
    with (profile.examples / ".lock").open("a+b") as lock:
        # The system frees the lock when the file closes, even after a crash.
        if os.name == "posix":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        else:
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        yield
