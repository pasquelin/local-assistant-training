"""The profile of an application: how to open it, what to ask, and how to check the result."""
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import WorkshopError, checks
from .files import fingerprint, inside, read_json

FORMAT = 1
NEEDED = ("version", "reset", "ask", "state")
OPTIONAL = ("install", "start", "stop")
SYSTEMS = ("macos", "linux", "windows")


@dataclass(frozen=True)
class Scenario:
    id: str
    """Every variant and translation of one need has the same family: they stay in the same set."""
    family: str
    language: str
    request: str
    checks: list[dict[str, Any]]
    start: Any
    answers: list[str]
    approve: bool
    """The LoRA must not change this ability: it only serves to control."""
    is_guard: bool

    @property
    def fingerprint(self) -> str:
        return fingerprint(vars(self))


@dataclass(frozen=True)
class Machine:
    system: str
    """Files of the profile to copy in the machine."""
    files: list[str]


@dataclass(frozen=True)
class Profile:
    folder: Path
    name: str
    commands: dict[str, list[str]]
    actions: Any
    scenarios: list[Scenario]
    machine: Machine | None

    @property
    def examples(self) -> Path:
        return self.folder / "examples"

    def scenario(self, name: str) -> Scenario:
        for scenario in self.scenarios:
            if scenario.id == name:
                return scenario
        raise WorkshopError(f"unknown scenario: {name}")


def load(folder: Path) -> Profile:
    own = read_json(folder / "profile.json")
    fields = _fields(own, "profile.json", {"format", "name", "commands", "actions"}, {"scenarios", "machine"})
    if fields["format"] != FORMAT:
        raise WorkshopError(f"profile.json: format {fields['format']!r} is unknown, expected {FORMAT}")
    commands = _fields(fields["commands"], "commands", set(NEEDED), set(OPTIONAL))
    for name, command in commands.items():
        if not _texts(command) or not command:
            raise WorkshopError(f"commands.{name} must be a list of texts: the program, then its arguments")
    files = sorted(inside(folder, _text(fields.get("scenarios", "scenarios"), "scenarios")).glob("*.json"))
    scenarios: dict[str, Scenario] = {}
    for file in files:
        listed = read_json(file)
        for one in listed if isinstance(listed, list) else [listed]:
            scenario = _scenario(one, file.name)
            if scenario.id in scenarios:
                raise WorkshopError(f"{file.name}: the scenario {scenario.id} exists twice")
            scenarios[scenario.id] = scenario
    if not scenarios:
        raise WorkshopError("the profile has no scenario")
    return Profile(
        folder=folder.resolve(),
        name=_text(fields["name"], "name"),
        commands=commands,
        actions=read_json(inside(folder, _text(fields["actions"], "actions"))),
        scenarios=list(scenarios.values()),
        machine=_machine(fields["machine"], folder) if "machine" in fields else None,
    )


def _machine(own: Any, folder: Path) -> Machine:
    fields = _fields(own, "machine", {"system", "files"}, set())
    if fields["system"] not in SYSTEMS:
        raise WorkshopError(f"machine.system must be one of {', '.join(SYSTEMS)}")
    if not _texts(fields["files"]):
        raise WorkshopError("machine.files must be a list of texts")
    for name in fields["files"]:
        if not inside(folder, name).exists():
            raise WorkshopError(f"machine.files: {name} does not exist")
    return Machine(fields["system"], fields["files"])


def _scenario(own: Any, file: str) -> Scenario:
    name = own.get("id") if isinstance(own, dict) else None
    where = f"{file}, scenario {name!r}"
    fields = _fields(own, where, {"id", "family", "language", "request", "checks"}, {"start", "answers", "approve", "isGuard"})
    for key in ("id", "family", "language", "request"):
        _text(fields[key], f"{where}, {key}")
    if not isinstance(fields["checks"], list) or not fields["checks"]:
        raise WorkshopError(f"{where}: without a check, nothing proves the result")
    for check in fields["checks"]:
        try:
            checks.validate(check)
        except WorkshopError as error:
            raise WorkshopError(f"{where}: {error}") from None
    answers = fields.get("answers", [])
    if not _texts(answers):
        raise WorkshopError(f"{where}: answers must be a list of texts")
    for key in ("approve", "isGuard"):
        if not isinstance(fields.get(key, False), bool):
            raise WorkshopError(f"{where}: {key} must be true or false")
    return Scenario(
        id=fields["id"],
        family=fields["family"],
        language=fields["language"],
        request=fields["request"],
        checks=fields["checks"],
        start=fields.get("start"),
        answers=answers,
        approve=fields.get("approve", True),
        is_guard=fields.get("isGuard", False),
    )


def _fields(own: Any, where: str, needed: set[str], optional: set[str]) -> dict[str, Any]:
    if not isinstance(own, dict):
        raise WorkshopError(f"{where} must be an object")
    if missing := needed - own.keys():
        raise WorkshopError(f"{where}: {', '.join(sorted(missing))} is missing")
    if unknown := own.keys() - needed - optional:
        raise WorkshopError(f"{where}: {', '.join(sorted(unknown))} is unknown")
    return own


def _text(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise WorkshopError(f"{where} must be a text")
    return value


def _texts(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)
