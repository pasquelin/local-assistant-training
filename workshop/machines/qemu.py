"""QEMU: machines for Windows, on a Mac with an Apple chip or on Linux x64.

The person gives the image (qcow2) and its licence. It needs:
- an administrator named `admin`, and the OpenSSH server, started with Windows;
- on a Mac, the network driver of virtio-win (NetKVM);
- a task at the start of Windows, run by SYSTEM, that accepts the key of the session:

    $file = "$env:ProgramData\\ssh\\administrators_authorized_keys"
    (Get-CimInstance Win32_ComputerSystem).OEMStringArray -like 'ssh-ed25519 *' | Set-Content $file
    icacls $file /inheritance:r /grant '*S-1-5-18:F' '*S-1-5-32-544:F'
"""
import os
import platform
import shutil
import signal
import socket
import subprocess
import time
from pathlib import Path

from .. import WorkshopError
from ..profile import Machine
from . import Driver, call

MAC = (
    "qemu-system-aarch64",
    ["-machine", "virt", "-accel", "hvf", "-bios", "edk2-aarch64-code.fd", "-device", "ramfb"],
    "virtio-net-pci",
)
LINUX = ("qemu-system-x86_64", ["-machine", "q35", "-accel", "kvm", "-device", "VGA"], "e1000e")
FIRMWARES = ("/usr/share/ovmf/OVMF.fd", "/usr/share/edk2/x64/OVMF.4m.fd")


class Qemu(Driver):
    def check(self, image: str) -> None:
        self.program, self.options, self.network = _computer()
        for program in (self.program, "qemu-img"):
            if not shutil.which(program):
                raise WorkshopError(f"{program} is not installed: install QEMU")
        try:
            with Path(image).open("rb") as content:
                is_qcow2 = content.read(4) == b"QFI\xfb"
        except OSError as error:
            raise WorkshopError(f"the image {image} cannot be read: {error.strerror}. Give your own Windows image") from None
        if not is_qcow2:
            raise WorkshopError(f"the image {image} is not in the qcow2 format")

    def create(self, image: str, machine: Machine) -> None:
        """The machine writes in its own disk. The image of the person never changes."""
        self.memory = machine.memory
        call(["qemu-img", "create", "-f", "qcow2", "-F", "qcow2", "-b", str(Path(image).resolve()), str(self._disk)], 60)

    def start(self, key: str) -> None:
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self.port = free.getsockname()[1]
        self.launch([
            self.program, "-name", self.name, *self.options,
            "-cpu", "host", "-smp", "4", "-m", f"{self.memory}G", "-nodefaults", "-display", "none", "-rtc", "base=localtime",
            # In this option, a comma is written twice.
            "-drive", f"if=none,id=disk,format=qcow2,file={str(self._disk).replace(',', ',,')}",
            "-device", "nvme,drive=disk,serial=trial",
            "-netdev", f"user,id=net,hostfwd=tcp:127.0.0.1:{self.port}-:22", "-device", f"{self.network},netdev=net",
            # Windows reads the public key here: no password, no shared folder.
            "-smbios", f"type=11,value={key}",
        ])

    def address(self, key: str) -> tuple[str, int]:
        return "127.0.0.1", self.port

    def exists(self) -> bool:
        return self._disk.exists() or bool(self._processes())

    def stop(self) -> None:
        self.end_process()
        for action in (signal.SIGTERM, signal.SIGKILL):
            for number in self._processes():
                try:
                    os.kill(number, action)
                except ProcessLookupError:
                    pass
            end = time.monotonic() + 30
            while self._processes():
                if time.monotonic() > end:
                    break
                time.sleep(0.5)
            else:
                return
        raise WorkshopError("QEMU does not stop")

    def delete(self) -> None:
        self._disk.unlink(missing_ok=True)

    @property
    def delete_command(self) -> str:
        return f"rm -r '{self.folder}'"

    @property
    def _disk(self) -> Path:
        return self.folder / "disk.qcow2"

    def _processes(self) -> list[int]:
        """Found by the unique name: a number kept in a file could belong to another program today."""
        done = subprocess.run(["pgrep", "-f", f"qemu-system-[a-z0-9_]+ -name {self.name} "], capture_output=True, text=True)
        if done.returncode > 1:
            raise WorkshopError(f"pgrep failed: {done.stderr.strip()}")
        return [int(number) for number in done.stdout.split()]


def _computer() -> tuple[str, list[str], str]:
    computer = platform.system(), platform.machine()
    if computer == ("Darwin", "arm64"):
        return MAC
    if computer == ("Linux", "x86_64"):
        for firmware in FIRMWARES:
            if Path(firmware).exists():
                program, options, network = LINUX
                return program, [*options, "-bios", firmware], network
        raise WorkshopError("the UEFI firmware is missing: install the package ovmf")
    raise WorkshopError("a Windows machine needs a Mac with an Apple chip, or Linux x64")
