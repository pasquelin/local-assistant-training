"""A machine made for one trial, then deleted. The workshop only touches the machines that it made."""
import json
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import threading
import time
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any

from .. import LateError, WorkshopError
from ..files import inside, read_json, write_json
from ..places import Place, answer
from ..profile import Machine, Profile
from ..system import alone, leave, signals
from .shells import Posix, Windows

HOME = Path.home() / ".cache" / "local-assistant-training"
PREFIX = "lat-"
USER = "admin"
FREE = 20 * 10**9
OPENING = 600
"""Seconds given to a machine to answer."""
COPY = 1800
"""Seconds given to a copy."""


class Driver(ABC):
    """One machine of one tool. `folder` holds its key, its journal, and its entry in the register."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.name = folder, folder.name
        self.process: subprocess.Popen[bytes] | None = None

    @abstractmethod
    def check(self, image: str) -> None:
        """Refuses an image that is not on this computer. Nothing downloads."""

    @abstractmethod
    def create(self, image: str, machine: Machine) -> None: ...

    @abstractmethod
    def start(self, key: str) -> None:
        """Starts the machine. `key` is the public key of the session."""

    @abstractmethod
    def address(self, key: str) -> tuple[str, int]:
        """Where SSH listens. Fails while the machine is not ready."""

    @abstractmethod
    def exists(self) -> bool: ...

    @abstractmethod
    def stop(self) -> None:
        """Does nothing if the machine does not run."""

    @abstractmethod
    def delete(self) -> None: ...

    @property
    @abstractmethod
    def delete_command(self) -> str:
        """What the person types to delete a machine that was kept."""

    def launch(self, command: list[str], environment: dict[str, str] | None = None) -> None:
        """Keeps the machine out of the reach of Ctrl+C: the workshop stops it in order."""
        with (self.folder / "journal").open("wb") as journal:
            self.process = subprocess.Popen(
                command, env=environment, stdin=subprocess.DEVNULL, stdout=journal, stderr=journal,
                start_new_session=True,
            )

    def end_process(self) -> None:
        if self.process is None:
            return
        self.process.terminate()
        try:
            self.process.wait(30)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def check_running(self) -> None:
        if self.process and self.process.poll() is not None:
            journal = (self.folder / "journal").read_text(encoding="utf-8", errors="replace")
            answer("the machine", self.process.returncode or 1, "", journal)


class Inside(Place):
    """In a machine."""

    def __init__(self, driver: Driver, system: str) -> None:
        self.driver, self.name = driver, f"a {system} machine"
        self.shell = Windows if system == "windows" else Posix

    def open(self, key: str) -> None:
        """Waits for the machine, then creates the folders."""
        end = time.monotonic() + OPENING
        while True:
            self.driver.check_running()
            try:
                self.host, self.port = self.driver.address(key)
                self.root = self._ssh("the machine", self.shell.prepare(), 30).decode().strip()
                break
            except WorkshopError as error:
                if time.monotonic() > end:
                    raise WorkshopError(f"the machine did not open in {OPENING} s: {error}") from None
            time.sleep(2)
        self.engine = self.root + self.shell.separator + "engine"

    def copy(self, profile: Profile, files: list[str]) -> None:
        names = dict.fromkeys(["profile.json", *files])
        self._send({name: inside(profile.folder, name) for name in names})

    def put(self, file: Path) -> str:
        """Copies a file of this computer. Gives its path in the machine."""
        self._send({file.name: file})
        return self.shell.separator.join([self.root, "profile", file.name])

    def _send(self, files: dict[str, Path]) -> None:
        """A model has several GB: nothing is kept in memory."""
        script = self.shell.run(self.root, ["tar", "-xf", "-"])
        # A pipe for the messages can fill up, and stop the copy.
        with (
            tempfile.TemporaryFile() as messages,
            subprocess.Popen(self._command(script), stdin=subprocess.PIPE, stderr=messages) as process,
        ):
            limit = threading.Timer(COPY, process.kill)
            limit.start()
            try:
                # A machine that stops reading says why in its own message.
                with suppress(BrokenPipeError), process.stdin, tarfile.open(fileobj=process.stdin, mode="w|") as content:
                    for name, file in files.items():
                        content.add(file, name)
                process.wait()
                messages.seek(0)
                text = _text(messages.read())
            except BaseException:
                process.kill()
                raise
            finally:
                limit.cancel()
        answer("the copy of the files", process.returncode, "", text)

    def run(self, command: list[str], data: Any, seconds: float) -> Any:
        try:
            done = self._call(self.shell.run(self.root, command), seconds, json.dumps(data).encode())
        except subprocess.TimeoutExpired:
            why = f"{command[0]} did not answer in {seconds:g} s"
            try:
                self._ssh("its end", self.shell.kill(self.root), 60)
            except WorkshopError as error:
                why += f", and it may still run: {error}"
            raise LateError(why) from None
        return answer(command[0], done.returncode, _text(done.stdout), _text(done.stderr))

    def exchanges(self) -> str:
        file = self.shell.separator.join([self.engine, "data", "training.jsonl"])
        return _text(self._ssh("the reading of training.jsonl", self.shell.read(file), 120))

    def _ssh(self, name: str, script: str, seconds: float, data: bytes = b"") -> bytes:
        try:
            done = self._call(script, seconds, data)
        except subprocess.TimeoutExpired:
            raise WorkshopError(f"{name} did not finish in {seconds:g} s") from None
        answer(name, done.returncode, "", _text(done.stderr))
        return done.stdout

    def _call(self, script: str, seconds: float, data: bytes) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(self._command(script), input=data, capture_output=True, timeout=seconds)

    def _command(self, script: str) -> list[str]:
        folder = self.driver.folder
        options = {
            "BatchMode": "yes", "IdentitiesOnly": "yes", "IdentityAgent": "none", "ConnectTimeout": "10",
            "StrictHostKeyChecking": "accept-new", "UserKnownHostsFile": f'"{folder / "known_hosts"}"',
            "ServerAliveInterval": "15", "ServerAliveCountMax": "8", "LogLevel": "ERROR",
        }
        command = ["ssh", "-F", "none", "-T", "-i", str(folder / "key"), "-p", str(self.port)]
        command += [part for name, value in options.items() for part in ("-o", f"{name}={value}")]
        return [*command, f"{USER}@{self.host}", script]


@contextmanager
def open_machine(profile: Profile, image: str, keep_on_failure: bool = False) -> Iterator[Inside]:
    """A new machine with the files of the profile. It is stopped, then deleted, whatever happens."""
    if profile.machine is None:
        raise WorkshopError("the profile has no machine: add machine.system and machine.files")
    system = profile.machine.system
    if os.name != "posix":
        raise WorkshopError("a machine opens from macOS or Linux only")
    busy = "the workshop already uses a machine: wait for its end"
    with alone(HOME / "machines.lock", busy), signals(leave):
        _delete_abandoned()
        if (free := shutil.disk_usage(HOME).free) < FREE:
            raise WorkshopError(f"a machine needs 20 GB free, this disk has {free // 10**9} GB")
        tool = "qemu" if system == "windows" else "tart"
        driver = _driver(tool, HOME / "machines" / f"{PREFIX}{uuid.uuid4()}")
        driver.check(image)
        place = Inside(driver, system)
        problem: BaseException | None = None
        try:
            # The register comes first: a machine without an entry would be lost.
            write_json(driver.folder / "machine.json", {"tool": tool})
            key = _key(driver.folder)
            driver.create(image, profile.machine)
            driver.start(key)
            place.open(key)
            place.copy(profile, profile.machine.files)
            yield place
        except BaseException as error:
            problem = error
            raise
        finally:
            with signals(signal.SIG_IGN):
                try:
                    if keep_on_failure and (place.failed or isinstance(problem, Exception)) and driver.exists():
                        _keep(driver)
                        kept = f"the machine is kept. To delete it: {driver.delete_command}"
                        if problem:
                            raise WorkshopError(kept)
                        print(kept, flush=True)
                    else:
                        _delete(driver)
                except WorkshopError as error:
                    before = f". Before that: {problem or type(problem).__name__}" if problem else ""
                    raise WorkshopError(f"{error}{before}") from problem


def _driver(tool: str, folder: Path) -> Driver:
    from .qemu import Qemu
    from .tart import Tart

    return {"tart": Tart, "qemu": Qemu}[tool](folder)


def _delete(driver: Driver) -> None:
    """The entry leaves the register last: a failed deletion is told, and tried again at the next opening."""
    if not (driver.folder / "machine.json").is_file():
        raise WorkshopError(f"the workshop did not make the machine {driver.name}: it stays")
    try:
        driver.stop()
        if driver.exists():
            driver.delete()
        if driver.exists():
            raise WorkshopError("it still exists")
        shutil.rmtree(driver.folder)
    except (WorkshopError, OSError) as error:
        raise WorkshopError(f"the machine {driver.name} is NOT deleted: {error}") from None


def _keep(driver: Driver) -> None:
    """Stops the machine and gives it to the person: the workshop will not touch it again."""
    driver.stop()
    for name in ("key", "key.pub", "machine.json"):
        (driver.folder / name).unlink(missing_ok=True)


def _delete_abandoned() -> None:
    """The lock is ours: a machine still in the register comes from a program that died."""
    for entry in sorted((HOME / "machines").glob(f"{PREFIX}*/machine.json")):
        _delete(_driver(read_json(entry)["tool"], entry.parent))


def _key(folder: Path) -> str:
    call(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "workshop", "-f", str(folder / "key")], 60)
    return (folder / "key.pub").read_text(encoding="utf-8").strip()


def call(command: list[str], seconds: float, environment: dict[str, str] | None = None) -> str:
    """What a tool of this computer writes, or why it failed."""
    name = " ".join(command[:2])
    try:
        done = subprocess.run(command, env=environment, stdin=subprocess.DEVNULL, capture_output=True, timeout=seconds)
    except subprocess.TimeoutExpired:
        raise WorkshopError(f"{name} did not finish in {seconds:g} s") from None
    except OSError as error:
        raise WorkshopError(f"{command[0]} does not start: {error.strerror}") from None
    answer(name, done.returncode, "", _text(done.stderr))
    return _text(done.stdout)


def _text(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")
