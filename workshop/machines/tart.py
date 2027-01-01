"""Tart: machines for macOS and Linux, on a Mac with an Apple chip."""
import json
import os
from pathlib import Path
from typing import Any

from .. import WorkshopError
from ..profile import Machine
from . import USER, Driver, call

ADD_KEY = f'cd ~{USER} && mkdir -p .ssh && chmod 700 .ssh && echo "$1" > .ssh/authorized_keys'


class Tart(Driver):
    def check(self, image: str) -> None:
        if all(machine["Name"] != image for machine in self._list()):
            raise WorkshopError(
                f"the image {image} is not on this computer. To download it: TART_HOME='{self._home}' tart pull {image}"
            )

    def create(self, image: str, machine: Machine) -> None:
        self._tart(600, "clone", image, self.name)
        self._tart(60, "set", self.name, "--cpu", "4", "--memory", str(machine.memory * 1024))

    def start(self, key: str) -> None:
        self.launch(["tart", "run", "--no-graphics", "--no-audio", "--no-clipboard", self.name], self._environment())

    def address(self, key: str) -> tuple[str, int]:
        # The agent in the image opens the door for the key: the public password is never used.
        self._tart(30, "exec", self.name, "sh", "-c", ADD_KEY, "sh", key)
        return self._tart(30, "ip", self.name).strip(), 22

    def exists(self) -> bool:
        return self._find() is not None

    def stop(self) -> None:
        if (machine := self._find()) and machine["Running"]:
            self._tart(120, "stop", self.name, "--timeout", "30")
        self.end_process()

    def delete(self) -> None:
        self._tart(120, "delete", self.name)

    @property
    def delete_command(self) -> str:
        return f"TART_HOME='{self._home}' tart delete {self.name}"

    def _find(self) -> dict[str, Any] | None:
        return next((machine for machine in self._list() if machine["Name"] == self.name), None)

    def _list(self) -> list[dict[str, Any]]:
        return json.loads(self._tart(60, "list", "--format", "json"))

    def _tart(self, seconds: float, *arguments: str) -> str:
        return call(["tart", *arguments], seconds, self._environment())

    @property
    def _home(self) -> Path:
        """A home of its own: the other machines of the person are out of reach."""
        return self.folder.parents[1] / "vm"

    def _environment(self) -> dict[str, str]:
        # Without this, Tart deletes images to make room.
        return os.environ | {"TART_HOME": str(self._home), "TART_NO_AUTO_PRUNE": "1"}
