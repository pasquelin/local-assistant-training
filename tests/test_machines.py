"""The machines, with false tools: nothing starts for real."""
import base64
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from workshop import WorkshopError, machines, profile
from workshop.machines import open_machine, qemu, shells

IMAGE = "example/image:latest"
FALSE_TOOL = '''#!{python}
import json, os, signal, subprocess, sys, time
from pathlib import Path
box, tool, given = Path({box!r}), Path(sys.argv[0]).name, sys.argv[1:]
with (box / "calls").open("a") as calls:
    calls.write(json.dumps([tool, *given]) + "\\n")
def wait():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    (box / "running").write_text(str(os.getpid()))
    while True:
        time.sleep(0.05)
if tool == "tart":
    order, made = given[0], box / "made"
    if (box / ("fail-" + order)).exists():
        sys.exit("the false tool refuses")
    if order == "list":
        names = [{image!r}, "other"] + (made.read_text().split() if made.exists() else [])
        running = (box / "running").exists()
        print(json.dumps([dict(Name=name, Running=running and name not in names[:2]) for name in names]))
    elif order == "clone":
        made.write_text(given[2])
    elif order == "run":
        wait()
    elif order == "exec":
        end = time.monotonic() + 2
        while not (box / "running").exists():
            if time.monotonic() > end:
                sys.exit("not running")
            time.sleep(0.02)
    elif order == "ip":
        print("192.0.2.1")
    elif order == "stop":
        os.kill(int((box / "running").read_text()), signal.SIGTERM)
        (box / "running").unlink()
    elif order == "delete":
        made.unlink()
elif tool == "qemu-img":
    Path(given[-1]).touch()
elif tool.startswith("qemu-system"):
    wait()
elif tool == "ssh":
    script = given[-1]
    if (box / "talks").exists() and "tar" in script:
        sys.stderr.write("the clock is late\\n" * 20000)
    if (box / "windows").exists():
        sys.stdin.read()
        print("C:\\\\Users\\\\admin\\\\local-assistant")
    else:
        sys.exit(subprocess.run(["sh", "-c", script], cwd=box / "guest", start_new_session=True).returncode)
'''


def is_alive(number: int) -> bool:
    try:
        os.kill(number, 0)
    except ProcessLookupError:
        return False
    return True


class MachineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.box = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for folder in ("bin", "guest", "profile/scenarios", "profile/app"):
            (self.box / folder).mkdir(parents=True)
        text = FALSE_TOOL.format(python=sys.executable, box=str(self.box), image=IMAGE)
        for tool in ("tart", "ssh", "qemu-img", "qemu-system-aarch64"):
            file = self.box / "bin" / tool
            file.write_text(text)
            file.chmod(0o755)
        self.home = self.box / "home"
        self.enterContext(mock.patch.object(machines, "HOME", self.home))
        self.enterContext(mock.patch.object(machines, "FREE", 0))
        self.enterContext(mock.patch.dict(os.environ, {"PATH": f"{self.box / 'bin'}:{os.environ['PATH']}"}))
        (self.box / "profile/app/book.txt").write_text("a book")
        self.profile = self.load("linux")

    def load(self, system: str) -> profile.Profile:
        folder = self.box / "profile"
        (folder / "actions.json").write_text("[]")
        command = ["true"]
        (folder / "profile.json").write_text(json.dumps({
            "format": 1, "name": "Library", "actions": "actions.json",
            "commands": {"version": command, "reset": command, "ask": command, "state": command},
            "machine": {"system": system, "files": ["app"]},
        }))
        (folder / "scenarios/one.json").write_text(json.dumps({
            "id": "one", "family": "one", "language": "en", "request": "Lend", "checks": [{"path": "a", "exists": True}],
        }))
        return profile.load(folder)

    def calls(self, tool: str) -> list[list[str]]:
        lines = (self.box / "calls").read_text().splitlines()
        return [call[1:] for call in map(json.loads, lines) if call[0] == tool]

    def orders(self) -> list[str]:
        return [call[0] for call in self.calls("tart")]

    def entries(self) -> list[Path]:
        return list((self.home / "machines").glob("*"))

    def test_runs_in_the_machine_then_deletes_it(self) -> None:
        with open_machine(self.profile, IMAGE) as place:
            code = (
                "import json, os, sys; print(json.dumps([json.load(sys.stdin), sys.argv[1], "
                "os.environ['LOCAL_ASSISTANT_FOLDER'], open('app/book.txt').read()]))"
            )
            self.assertEqual(
                place.run([sys.executable, "-c", code, "l'été \"$HOME\""], {"a": "é"}, 20),
                [{"a": "é"}, "l'été \"$HOME\"", place.engine, "a book"],
            )
            self.assertEqual(place.exchanges(), "")
            data = Path(place.engine) / "data"
            data.mkdir()
            (data / "training.jsonl").write_text("{}\n")
            self.assertEqual(place.exchanges(), "{}\n")
            self.assertEqual((place.driver.folder / "key").stat().st_mode & 0o777, 0o600)
        self.assertLess(self.orders().index("stop"), self.orders().index("delete"))
        self.assertEqual(self.entries(), [])
        self.assertFalse((self.box / "made").exists())

    def test_a_copied_file_is_where_it_says(self) -> None:
        file = self.box / "lora.gguf"
        file.write_bytes(b"weights")
        with open_machine(self.profile, IMAGE) as place:
            self.assertEqual(Path(place.put(file)).read_bytes(), b"weights")
            # Many messages do not stop a copy.
            (self.box / "talks").touch()
            file.write_bytes(bytes(1_000_000))
            with mock.patch.object(machines, "COPY", 20):
                self.assertEqual(Path(place.put(file)).stat().st_size, 1_000_000)

    def test_names_one_machine_and_shares_no_folder(self) -> None:
        with open_machine(self.profile, IMAGE) as place:
            name = place.driver.name
        self.assertRegex(name, r"^lat-[0-9a-f-]{36}$")
        for call in self.calls("tart"):
            self.assertNotIn("--dir", call)
            self.assertNotEqual(call[0], "pull")
            if call[0] in ("stop", "delete"):
                self.assertEqual(call[1], name)

    def test_ends_a_command_that_is_too_long(self) -> None:
        with open_machine(self.profile, IMAGE) as place:
            with self.assertRaisesRegex(WorkshopError, r"did not answer in 1 s$"):
                place.run(["sh", "-c", "echo $$ > ../number; sleep 60"], None, 1)
            number = int((Path(place.engine).parent / "number").read_text())
            self.wait_for(lambda: not is_alive(number))

    def test_refuses_an_absent_image_with_the_command_to_type(self) -> None:
        with self.assertRaisesRegex(WorkshopError, "tart pull example/absent"):
            with open_machine(self.profile, "example/absent"):
                self.fail()
        self.assertNotIn("clone", self.orders())

    def test_refuses_without_space(self) -> None:
        with mock.patch.object(machines, "FREE", 10**18), self.assertRaisesRegex(WorkshopError, "20 GB"):
            with open_machine(self.profile, IMAGE):
                self.fail()

    def test_opens_one_machine_at_a_time(self) -> None:
        with open_machine(self.profile, IMAGE), self.assertRaisesRegex(WorkshopError, "already uses a machine"):
            with open_machine(self.profile, IMAGE):
                self.fail()

    def test_tells_a_failed_deletion_then_tries_again(self) -> None:
        (self.box / "fail-delete").touch()
        with self.assertRaisesRegex(WorkshopError, "NOT deleted.*refuses.*Before that: the trial broke"):
            with open_machine(self.profile, IMAGE):
                raise WorkshopError("the trial broke")
        self.assertEqual(len(self.entries()), 1)
        (self.box / "fail-delete").unlink()
        with open_machine(self.profile, IMAGE):
            self.assertEqual(len(self.entries()), 1)
        self.assertEqual(self.entries(), [])

    def test_never_deletes_a_machine_out_of_the_register(self) -> None:
        driver = machines._driver("tart", self.home / "machines" / "other")
        with self.assertRaisesRegex(WorkshopError, "did not make"):
            machines._delete(driver)
        self.assertFalse((self.box / "calls").exists())

    def test_keeps_a_failed_machine_only_when_asked(self) -> None:
        said = io.StringIO()
        with redirect_stdout(said), open_machine(self.profile, IMAGE, keep_on_failure=True) as place:
            place.failed = True
        self.assertIn("stop", self.orders())
        self.assertNotIn("delete", self.orders())
        self.assertEqual([file.name for file in place.driver.folder.glob("key*")], [])
        self.assertIn(f"tart delete {place.driver.name}", said.getvalue())
        with self.assertRaisesRegex(WorkshopError, "tart delete lat-.*Before that: broken"):
            with open_machine(self.profile, IMAGE, keep_on_failure=True):
                raise WorkshopError("broken")
        with self.assertRaises(KeyboardInterrupt), open_machine(self.profile, IMAGE, keep_on_failure=True):
            raise KeyboardInterrupt
        self.assertEqual(self.orders().count("delete"), 1)

    def test_deletes_when_a_start_fails(self) -> None:
        (self.box / "fail-run").touch()
        with self.assertRaisesRegex(WorkshopError, "the false tool refuses"):
            with open_machine(self.profile, IMAGE):
                self.fail()
        self.assertFalse((self.box / "made").exists())

    def test_cleans_after_sigterm_and_sigint(self) -> None:
        before = signal.getsignal(signal.SIGINT)
        for number, expected in ((signal.SIGTERM, SystemExit), (signal.SIGINT, KeyboardInterrupt)):
            with self.subTest(number), self.assertRaises(expected), open_machine(self.profile, IMAGE):
                os.kill(os.getpid(), number)
                time.sleep(5)
            self.assertFalse((self.box / "made").exists())
        self.assertIs(signal.getsignal(signal.SIGINT), before)

    def test_windows_has_its_own_disk_and_a_local_port(self) -> None:
        (self.box / "windows").touch()
        image = self.box / "windows.qcow2"
        image.write_bytes(b"QFI\xfb")
        computer = mock.patch.object(qemu, "_computer", return_value=qemu.MAC)
        with computer, open_machine(self.load("windows"), str(image)) as place:
            self.assertEqual(place.engine, "C:\\Users\\admin\\local-assistant\\engine")
            self.wait_for(lambda: place.driver._processes())
        call = self.calls("qemu-system-aarch64")[0]
        self.assertRegex(" ".join(call), r"hostfwd=tcp:127\.0\.0\.1:\d+-:22")
        self.assertRegex(" ".join(call), r"type=11,value=ssh-ed25519 ")
        self.assertIn(str(image), self.calls("qemu-img")[0])
        self.assertEqual(place.driver._processes(), [])
        self.assertEqual(self.entries(), [])
        self.assertEqual(image.read_bytes(), b"QFI\xfb")

    def test_windows_stops_an_abandoned_machine(self) -> None:
        folder = self.home / "machines" / "lat-abandoned"
        machines.write_json(folder / "machine.json", {"tool": "qemu"})
        (folder / "disk.qcow2").touch()
        process = subprocess.Popen(["qemu-system-aarch64", "-name", folder.name, "-m", "1"])
        self.addCleanup(process.kill)
        self.wait_for(lambda: (self.box / "running").exists())
        # Reads its end as soon as it comes, as the system does for an orphan.
        reader = threading.Thread(target=process.wait)
        reader.start()
        machines._delete_abandoned()
        reader.join()
        self.assertEqual(process.returncode, 0)
        self.assertEqual(self.entries(), [])

    def wait_for(self, condition) -> None:
        end = time.monotonic() + 20
        while not condition():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.05)


class WindowsShellTest(unittest.TestCase):
    def test_keeps_the_arguments(self) -> None:
        line = shells.Windows.run("C:\\x", ["app.exe", "l'été", 'say "hi"'])
        script = base64.b64decode(line.split()[-1]).decode("utf-16-le")
        self.assertIn("$start.Arguments = 'l''été \"say \\\"hi\\\"\"'", script)
        self.assertIn("$env:LOCAL_ASSISTANT_FOLDER = 'C:\\x\\engine'", script)


if __name__ == "__main__":
    unittest.main()
