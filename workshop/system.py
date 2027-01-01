"""What the workshop asks of the system: one program at a time, and a clean stop."""
import os
import signal
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import WorkshopError


@contextmanager
def alone(file: Path, busy: str | None = None) -> Iterator[None]:
    """Waits for its turn, or refuses with the text `busy`. The system frees the lock even if the program dies."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK if busy else msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if busy else 0))
        except OSError:
            raise WorkshopError(busy or f"{file} stays locked by another program") from None
        yield


def leave(number: int, _: Any) -> None:
    """Ends the program by its `finally` blocks."""
    raise KeyboardInterrupt if number == signal.SIGINT else SystemExit(128 + number)


@contextmanager
def signals(action: Any) -> Iterator[None]:
    """Python only lets its main thread choose what a signal does."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    numbers = [signal.SIGINT, signal.SIGTERM]
    # `nohup` ignores the end of the terminal: this choice stays.
    if hasattr(signal, "SIGHUP") and signal.getsignal(signal.SIGHUP) is not signal.SIG_IGN:
        numbers.append(signal.SIGHUP)
    before = {number: signal.signal(number, action) for number in numbers}
    try:
        yield
    finally:
        for number, old in before.items():
            signal.signal(number, old)
