"""Compares the model with and without the LoRA, on requests that it never learned."""
from statistics import median
from typing import Any

from . import WorkshopError
from .profile import Scenario


def compare(scenarios: list[Scenario], before: list[dict[str, Any]], after: list[dict[str, Any]]) -> dict[str, Any]:
    """Says if the LoRA is better. It must win somewhere, and lose no ability that must stay."""
    if not scenarios or all(own.is_guard for own in scenarios):
        raise WorkshopError("the control set has no request: add families of scenarios")
    for reports in (before, after):
        if [own["scenario"] for own in reports] != [own.id for own in scenarios]:
            raise WorkshopError("both measures must play the same scenarios")
    lines = [
        {"scenario": own.id, "isGuard": own.is_guard, "before": old["isRight"], "after": new["isRight"]}
        for own, old, new in zip(scenarios, before, after, strict=True)
    ]
    won = [own["scenario"] for own in lines if own["after"] and not own["before"]]
    lost = [own["scenario"] for own in lines if own["before"] and not own["after"]]
    guards = [own["scenario"] for own in lines if own["isGuard"] and own["scenario"] in lost]
    asked = [own for own in lines if not own["isGuard"]]
    right = {name: sum(own[name] for own in asked) for name in ("before", "after")}
    if guards:
        reason = f"it lost an ability that must stay: {', '.join(guards)}"
    elif right["after"] <= right["before"]:
        reason = "it does not answer better"
    else:
        reason = None
    return {
        "isBetter": reason is None,
        "reason": reason,
        "asked": len(asked),
        "right": right,
        "seconds": {"before": _seconds(before), "after": _seconds(after)},
        "won": won,
        "lost": lost,
        "scenarios": lines,
    }


def _seconds(reports: list[dict[str, Any]]) -> float:
    return median(own["seconds"] for own in reports)
