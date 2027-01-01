"""Checks of a state read in the application. The words of the model are never checked."""
import json
from typing import Any

from . import WorkshopError

ABSENT = object()
OPERATORS = ("equal", "notEqual", "exists", "length", "includes")


def read(state: Any, path: str, is_any: bool = False) -> Any:
    """`loans[id=l-1].daysLeft`: names, places (`[0]`), or the only item that has a value (`[id=l-1]`).

    With `is_any`, several items can have it: the first one answers.
    """
    for part in _parts(path):
        if isinstance(part, str):
            state = state.get(part, ABSENT) if isinstance(state, dict) else ABSENT
        elif not isinstance(state, list):
            return ABSENT
        elif isinstance(part, int):
            state = state[part] if 0 <= part < len(state) else ABSENT
        else:
            name, value = part
            found = [item for item in state if isinstance(item, dict) and _text(item.get(name)) == value]
            if len(found) > 1 and not is_any:
                raise WorkshopError(f"{path}: several items have {name}={value}")
            state = found[0] if found else ABSENT
        if state is ABSENT:
            return ABSENT
    return state


def _text(value: Any) -> str:
    """A value as JSON writes it."""
    return value if isinstance(value, str) else json.dumps(value)


def _parts(path: str) -> list[Any]:
    parts: list[Any] = []
    rest = path
    while rest:
        if rest[0] == "[":
            inner, end, rest = rest[1:].partition("]")
            if not end:
                raise WorkshopError(f"{path}: a bracket is not closed")
            name, equals, value = inner.partition("=")
            if equals:
                parts.append((name, value))
            elif inner.isdecimal():
                parts.append(int(inner))
            else:
                raise WorkshopError(f"{path}: {inner} is not a place")
        else:
            rest = rest.removeprefix(".") if parts else rest
            end_at = min((i for i in (rest.find("."), rest.find("[")) if i >= 0), default=len(rest))
            if end_at == 0:
                raise WorkshopError(f"{path}: a name is empty")
            parts.append(rest[:end_at])
            rest = rest[end_at:]
    return parts


def validate(check: Any) -> None:
    if not isinstance(check, dict) or not isinstance(check.get("path"), str):
        raise WorkshopError("a check needs a path")
    _parts(check["path"])
    used = [name for name in OPERATORS if name in check]
    if len(used) != 1 or len(check) != 2:
        raise WorkshopError(f"{check['path']}: a check needs exactly one of {', '.join(OPERATORS)}")


def failure(check: dict[str, Any], state: Any) -> str | None:
    """Why this check fails, or nothing."""
    path, own = check["path"], read(state, check["path"], "exists" in check)
    shown = "absent" if own is ABSENT else repr(own)
    if "exists" in check:
        passed = (own is not ABSENT) == check["exists"]
    elif "notEqual" in check:
        passed = own is ABSENT or not _same(own, check["notEqual"])
    elif "equal" in check:
        passed = own is not ABSENT and _same(own, check["equal"])
    elif "length" in check:
        passed = isinstance(own, (list, str, dict)) and len(own) == check["length"]
    else:
        wanted = check["includes"]
        if isinstance(own, str):
            passed = isinstance(wanted, str) and wanted in own
        else:
            passed = isinstance(own, list) and any(_same(item, wanted) for item in own)
    rule = next(f"{name} {check[name]!r}" for name in OPERATORS if name in check)
    return None if passed else f"{path} is {shown}, expected: {rule}"


def _same(one: Any, other: Any) -> bool:
    """In JSON, `true` is not 1."""
    return isinstance(one, bool) == isinstance(other, bool) and one == other
