"""Compares the model with and without the LoRA, on requests that it never learned."""
from statistics import median
from typing import Any

from . import WorkshopError
from .profile import Scenario


def compare(asked: list[tuple[str, Scenario]], before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, Any]:
    """Says if the LoRA is better. It must win somewhere, and lose no ability that must stay.

    The text before each scenario is the name of its application.
    """
    for reports in (before, after):
        if [own["scenario"] for own in reports] != [own.id for _, own in asked]:
            raise WorkshopError("both measures must play the same scenarios")
    lines = [
        {"profile": name, "scenario": own.id, "isGuard": own.is_guard, "before": old["isRight"], "after": new["isRight"]}
        for (name, own), old, new in zip(asked, before, after, strict=True)
    ]
    guards = [f"{own['profile']}, {own['scenario']}" for own in lines if own["isGuard"] and own["before"] and not own["after"]]
    requests = [own for own in lines if not own["isGuard"]]
    right = {name: sum(own[name] for own in requests) for name in ("before", "after")}
    if guards:
        reason = f"it lost an ability that must stay: {', '.join(guards)}"
    elif right["after"] <= right["before"]:
        reason = "it does not answer better"
    else:
        reason = None
    return {
        "isBetter": reason is None,
        "reason": reason,
        "asked": len(requests),
        "right": right,
        "seconds": {"before": _seconds(before), "after": _seconds(after)},
        "scenarios": lines,
    }


def _seconds(reports: list[dict[str, Any]]) -> float:
    return median(own["seconds"] for own in reports)
