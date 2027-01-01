"""Plays a scenario in the application, then reads what really changed."""
import time
from datetime import UTC, datetime
from typing import Any

from . import LateError, WorkshopError, checks
from .files import fingerprint
from .places import Place
from .profile import Profile, Scenario

SECONDS = {"install": 1800, "start": 300, "reset": 120, "ask": 900, "state": 60, "stop": 60, "version": 60}


class Session:
    """The application, open in one place. Use it with `with`: it always stops."""

    def __init__(self, profile: Profile, place: Place, settings: dict[str, Any], ask: float = SECONDS["ask"]) -> None:
        self.profile, self.place, self.settings, self.seconds = profile, place, settings, SECONDS | {"ask": ask}

    def call(self, name: str, data: Any = None) -> Any:
        command = self.profile.commands.get(name)
        try:
            return self.place.run(command, data, self.seconds[name]) if command else None
        except LateError as error:
            raise LateError(f"{name}: {error}", name) from None

    def __enter__(self) -> "Session":
        self.call("install")
        self.version = version(self.profile, self.place)
        try:
            self.call("start", {"settings": self.settings})
        except BaseException:
            self.close()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self.call("stop")

    def play(self, scenario: Scenario) -> dict[str, Any]:
        """The report of one trial. A problem is a failure with its reason, never an absence."""
        report: dict[str, Any] = {
            "scenario": scenario.id,
            "place": self.place.name,
            "time": datetime.now(UTC).isoformat(timespec="seconds"),
            "proof": proof(self.profile, scenario, self.version),
        }
        known, start = None, time.monotonic()
        try:
            self.call("reset", {"start": scenario.start, "settings": self.settings})
            # A check that is already true proves nothing.
            state = self.call("state")
            if not scenario.is_guard and all(checks.failure(check, state) is None for check in scenario.checks):
                raise WorkshopError("the checks already pass before the request")
            # After the reset: an application can erase its files there.
            known = len(self.place.exchanges().splitlines())
            start = time.monotonic()
            said = self.call("ask", {
                "request": scenario.request,
                "language": scenario.language,
                "answers": scenario.answers,
                "approve": scenario.approve,
                "settings": self.settings,
            })
            report["seconds"] = round(time.monotonic() - start, 1)
            if not isinstance(said, dict) or not isinstance(said.get("answer"), str):
                raise WorkshopError('the command ask must write {"answer": "…"}')
            report["answer"] = said["answer"]
            state = self.call("state")
            failures = [why for check in scenario.checks if (why := checks.failure(check, state))]
        except WorkshopError as error:
            failures, self.place.failed = [str(error)], True
            if isinstance(error, LateError):
                report["lateStep"] = error.step
        report.setdefault("seconds", round(time.monotonic() - start, 1))
        report["isRight"], report["failures"] = not failures, failures
        report["exchanges"] = [] if known is None else self.place.exchanges().splitlines()[known:]
        return report


def version(profile: Profile, place: Place) -> str:
    own = place.run(profile.commands["version"], None, SECONDS["version"])
    if not isinstance(own, str) or not own:
        raise WorkshopError("the command version must write a text in JSON")
    return own


def proof(profile: Profile, scenario: Scenario, version: str) -> dict[str, str]:
    """What the result depends on. If one of these changes, the trial must be played again."""
    return {
        "version": version,
        "actions": fingerprint(profile.actions),
        "scenario": scenario.fingerprint,
    }
