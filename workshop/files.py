"""Files of the workshop: fingerprints, safe paths, and writes that are never cut in the middle."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from . import WorkshopError


def fingerprint(value: Any) -> str:
    """The same content gives the same fingerprint, whatever the order of its names."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def file_fingerprint(file: Path) -> str:
    with file.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def inside(folder: Path, name: str) -> Path:
    """A path written in a profile never leaves the folder of this profile."""
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise WorkshopError(f"{name} leaves the folder {folder}")
    return path


def read_json(file: Path) -> Any:
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise WorkshopError(f"{file} does not exist") from None
    except (ValueError, OSError) as error:
        raise WorkshopError(f"{file} cannot be read: {error}") from None


def write_text(file: Path, text: str) -> None:
    """Writes the whole file or nothing. Only the user of the session can read it."""
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=file.parent, prefix=f".{file.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as content:
            content.write(text)
        os.replace(name, file)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def write_json(file: Path, value: Any) -> None:
    write_text(file, json.dumps(value, ensure_ascii=False, indent=2) + "\n")
