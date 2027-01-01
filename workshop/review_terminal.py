"""Review of the examples in the terminal."""
import os
import shlex
import subprocess
import tempfile
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import WorkshopError, examples
from .examples import Tokens
from .profile import Profile

SHOWN = 2000
TITLES = {"reasoning": "Reasoning", "call": "Call of an action", "answer": "Answer"}
HELPED = "The engine cut the reasoning: this step is not learned."
MENU = "[a]ccept  [c]orrect  [r]efuse  [s]kip  [v]iew all that it read  [q]uit > "


def review(
    profile: Profile, version: str, tokens: Tokens, reviewer: str,
    ask: Callable[[str], str] = input, show: Callable[[str], None] = print,
) -> None:
    """Shows each example that waits, until the last one or until the person quits."""
    found = examples.summaries(profile, version)
    waiting = [one for one in found if one["state"] == "waiting"]
    for one in found:
        if one["state"] == "blocked":
            show(f"Blocked: {safe(one['scenario'])}: {safe(one['why'])}")
    show(f"{len(waiting)} to review")
    for one in waiting:
        show(f"- {safe(one['scenario'])} ({safe(one['language'])}): {safe(one['request'])}")
    try:
        for place, one in enumerate(waiting, 1):
            show(f"\n===== {place} of {len(waiting)} =====")
            if not _one(profile, one["scenario"], version, tokens, reviewer, ask, show):
                return
    except (EOFError, KeyboardInterrupt):
        show("")


def _one(
    profile: Profile, name: str, version: str, tokens: Tokens, reviewer: str,
    ask: Callable[[str], str], show: Callable[[str], None],
) -> bool:
    """False when the person quits."""
    opened = None
    while True:
        try:
            if opened is None:
                opened = examples.view(profile, examples.load(profile, name), version, tokens)
                show(_page(opened, SHOWN))
        except WorkshopError as error:
            show(f"Problem: {safe(str(error))}")
            return True
        choice = ask(MENU).strip().lower()
        try:
            if choice in ("a", "r"):
                examples.decide(profile, name, opened["content"], reviewer, choice == "a", version)
                return True
            if choice == "c":
                step = _choose(opened["steps"], ask)
                text = _edit(opened["steps"][step]["text"])
                examples.correct(profile, name, opened["content"], step, text, tokens)
                opened = None
            elif choice == "v":
                show(_page(opened, None))
            elif choice in ("s", "q"):
                return choice == "s"
        except WorkshopError as error:
            show(f"Problem: {safe(str(error))}")
            # Another person may have changed it: the next choice must be about what is on the disk.
            opened = None


def safe(text: str) -> str:
    """Data must not move the cursor, change the order of the letters or hide something."""
    return "".join(
        letter if letter in "\n\t" or unicodedata.category(letter)[0] != "C" and letter not in "\u2028\u2029"
        else f"\\u{{{ord(letter):x}}}"
        for letter in text
    )


def _page(opened: dict[str, Any], limit: int | None) -> str:
    lines = [f"Scenario: {safe(opened['scenario'])} ({safe(opened['language'])})", "Request", _block(opened["request"])]
    if opened["why"]:
        lines.append(f"State: {safe(opened['why'])}")
    for number, step in enumerate(opened["steps"], 1):
        hidden = max(0, len(step["read"]) - limit) if limit else 0
        lines.append(f"\n--- Step {number} of {len(opened['steps'])} ---")
        lines.append("The model read" + (f" ({hidden} letters before are not shown)" if hidden else ""))
        lines.append(_block(step["read"][hidden:]))
        if step["isHelped"]:
            lines.append(HELPED)
        for part in step["parts"]:
            lines += [TITLES[part["kind"]], _block(part["text"])]
    return "\n".join(lines)


def _block(text: str) -> str:
    """The margin shows what is data: a text cannot imitate a title."""
    return "\n".join(f"  | {line}" for line in safe(text).split("\n"))


def _choose(steps: list[dict[str, Any]], ask: Callable[[str], str]) -> int:
    if len(steps) == 1:
        return 0
    answer = ask(f"Step to correct (1 to {len(steps)}) > ").strip()
    if not answer.isdecimal() or not 1 <= int(answer) <= len(steps):
        raise WorkshopError("this step does not exist")
    return int(answer) - 1


def _edit(text: str) -> str:
    command = shlex.split(os.environ.get("EDITOR") or ("vi" if os.name == "posix" else "notepad"))
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "answer.txt"
        file.write_bytes(text.encode())
        try:
            subprocess.run([*command, str(file)], check=True)
            changed = file.read_bytes().decode()
        except (OSError, subprocess.CalledProcessError, UnicodeDecodeError) as error:
            raise WorkshopError(f"the editor did not work: {error}") from None
    # Editors add an end of line that the model did not write.
    return changed if text.endswith("\n") else changed.removesuffix("\n")
