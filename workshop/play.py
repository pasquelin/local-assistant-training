"""Plays a scenario in the application, then reads what really changed."""
import time
from datetime import UTC, datetime
from typing import Any

from . import WorkshopError, checks
from .files import fingerprint
from .places import Place
from .profile import Profile, Scenario

SECONDS = {"install": 1800, "start": 300, "reset": 120, "ask": 900, "state": 60, "stop": 60, "version": 60}


class Session:
    """The application, open in one place. Use it with `with`: it always stops."""

    def __init__(self, profile: Profile, place: Place, settings: dict[str, Any], model: str) -> None:
        self.profile, self.place, self.settings, self.model = profile, place, settings, model

    def call(self, name: str, data: Any = None) -> Any:
        command = self.profile.commands.get(name)
        return self.place.run(command, data, SECONDS[name]) if command else None

    def __enter__(self) -> "Session":
        self.call("install")
        version = self.call("version")
        if not isinstance(version, str) or not version:
            raise WorkshopError("the command version must write a text in JSON")
        self.version = version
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
        before = self.place.exchanges().count("\n")
        report: dict[str, Any] = {
            "scenario": scenario.id,
            "time": datetime.now(UTC).isoformat(timespec="seconds"),
            "proof": proof(self.profile, scenario, self.version, self.model),
        }
        start = time.monotonic()
        try:
            self.call("reset", {"start": scenario.start, "settings": self.settings})
            # A check that is already true proves nothing.
            state = self.call("state")
            if not scenario.is_guard and all(checks.failure(check, state) is None for check in scenario.checks):
                raise WorkshopError("the checks already pass before the request")
            start = time.monotonic()
            said = self.call("ask", {
                "request": scenario.request,
                "language": scenario.language,
                "answers": scenario.answers,
                "approve": scenario.approve,
                "settings": self.settings,
            })
            report["seconds"] = round(time.monotonic() - start, 1)
            report["answer"] = said.get("answer") if isinstance(said, dict) else None
            state = self.call("state")
            failures = [why for check in scenario.checks if (why := checks.failure(check, state))]
        except WorkshopError as error:
            failures = [str(error)]
        report.setdefault("seconds", round(time.monotonic() - start, 1))
        report["isRight"], report["failures"] = not failures, failures
        report["exchanges"] = self.place.exchanges().splitlines()[before:]
        return report


def proof(profile: Profile, scenario: Scenario, version: str, model: str) -> dict[str, str]:
    """What the result depends on. If one of these changes, the trial must be played again."""
    return {
        "version": version,
        "actions": fingerprint(profile.actions),
        "scenario": scenario.fingerprint,
        "model": model,
    }
