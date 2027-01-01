"""Where the application runs: on this computer, or in a machine made for the trial."""
import json
import os
import signal
import subprocess
from abc import ABC, abstractmethod
from contextlib import suppress
from pathlib import Path
from typing import Any

from . import LateError, WorkshopError


class Place(ABC):
    """Runs the commands of a profile. `engine` is the folder given to the engine, seen from this place."""

    failed = False
    """A scenario failed: a machine is then kept, if the person asked for it."""

    name = "this computer"
    engine: str

    @abstractmethod
    def run(self, command: list[str], data: Any, seconds: float) -> Any:
        """Gives `data` in JSON to the command, and reads the JSON that it writes."""

    @abstractmethod
    def put(self, file: Path) -> str:
        """Makes a file of this computer available. Gives its path, seen from this place."""

    @abstractmethod
    def exchanges(self) -> str:
        """The text of `training.jsonl`, that the engine writes. Empty if it does not exist."""


def answer(name: str, code: int, out: str, err: str) -> Any:
    """The JSON of a command, or why there is none."""
    if code != 0:
        lines = err.strip().splitlines() or ["no message"]
        raise WorkshopError(f"{name} failed with the code {code}: {lines[-1][:500]}")
    if not out.strip():
        return None
    try:
        return json.loads(out)
    except ValueError:
        raise WorkshopError(f"{name} did not write JSON: {out.strip()[:200]}") from None


class Here(Place):
    """This computer. The application must not touch real data."""

    def __init__(self, folder: Path, engine: Path) -> None:
        self.folder = folder
        self.engine = str(engine)

    def run(self, command: list[str], data: Any, seconds: float) -> Any:
        environment = os.environ | {"LOCAL_ASSISTANT_FOLDER": self.engine}
        try:
            process = subprocess.Popen(
                command, cwd=self.folder, env=environment, text=True, encoding="utf-8", errors="replace",
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                start_new_session=True,
            )
        except OSError as error:
            raise WorkshopError(f"{command[0]} does not start: {error.strerror}") from None
        try:
            out, err = process.communicate(json.dumps(data), timeout=seconds)
        except subprocess.TimeoutExpired:
            _end(process)
            raise LateError(f"{command[0]} did not answer in {seconds:g} s") from None
        except BaseException:
            _end(process)
            raise
        return answer(command[0], process.returncode, out, err)

    def put(self, file: Path) -> str:
        return str(file.resolve())

    def exchanges(self) -> str:
        file = Path(self.engine) / "data" / "training.jsonl"
        return file.read_text(encoding="utf-8", errors="replace") if file.exists() else ""


def _end(process: subprocess.Popen[str]) -> None:
    """Also ends what the command started, even if the command itself ended before."""
    if os.name == "posix":
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
    else:
        process.kill()
    with suppress(subprocess.TimeoutExpired):
        process.communicate(timeout=10)
