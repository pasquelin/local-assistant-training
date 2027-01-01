import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from workshop import WorkshopError, checks, compare, sets
from workshop.places import Here
from workshop.play import Session
from workshop.profile import Profile, load

# A small library: its state is one file. The false assistant obeys the words of the request.
APP = """
import json, pathlib, sys
file = pathlib.Path("state.json"); data = json.load(sys.stdin); order = sys.argv[1]
if order == "version": print('"1.0"')
if order == "reset": file.write_text(json.dumps(data["start"]))
if order == "state": print(file.read_text())
if order == "ask":
    state = json.loads(file.read_text())
    if "lies" not in data["request"]: state["days"] += 7
    if "breaks" in data["request"]: sys.exit("the application is broken")
    if "waits" in data["request"]: import time; time.sleep(60)
    file.write_text(json.dumps(state)); print(json.dumps({"answer": "done"}))
"""


def scenario(name: str, **own: object) -> dict[str, object]:
    return {"id": name, "family": name, "language": "en", "request": f"Extend {name}", "start": {"days": 3},
            "checks": [{"path": "days", "equal": 10}]} | own


class Folder(unittest.TestCase):
    def setUp(self) -> None:
        own = tempfile.TemporaryDirectory()
        self.addCleanup(own.cleanup)
        self.folder = Path(own.name)
        (self.folder / "scenarios").mkdir()
        (self.folder / "app.py").write_text(APP)
        (self.folder / "actions.json").write_text('[{"id": "extend_loan"}]')
        self.write([scenario("dune")])

    def write(self, scenarios: list[dict[str, object]], **own: object) -> None:
        commands = {name: [sys.executable, "app.py", name] for name in ("version", "reset", "ask", "state")}
        profile = {"format": 1, "name": "Little Library", "actions": "actions.json", "commands": commands} | own
        (self.folder / "profile.json").write_text(json.dumps(profile))
        (self.folder / "scenarios" / "all.json").write_text(json.dumps(scenarios))

    def play(self, **own: object) -> dict[str, object]:
        self.write([scenario("dune", **own)])
        profile = load(self.folder)
        self.place = Here(self.folder, self.folder / "engine")
        with Session(profile, self.place, {}) as session:
            return session.play(profile.scenarios[0])


class Trials(Folder):
    def test_a_late_answer_is_a_failure_with_its_reason(self) -> None:
        profile = load(self.folder)
        with Session(profile, Here(self.folder, self.folder / "engine"), {}, 0.001) as session:
            report = session.play(profile.scenarios[0])
        self.assertFalse(report["isRight"])
        self.assertRegex(report["failures"][0], r"^ask: .+ did not answer in 0\.001 s$")
        self.assertEqual(report["lateStep"], "ask")

    def test_the_state_proves_the_result(self) -> None:
        report = self.play()
        self.assertTrue(report["isRight"], report)
        self.assertEqual(report["proof"]["version"], "1.0")

    def test_the_words_of_the_model_prove_nothing(self) -> None:
        report = self.play(request="It lies")
        self.assertFalse(report["isRight"])
        self.assertEqual(report["answer"], "done")
        self.assertIn("days is 3", report["failures"][0])

    def test_a_check_already_true_proves_nothing(self) -> None:
        self.assertIn("already", self.play(start={"days": 10})["failures"][0])
        self.assertFalse(self.play(start={"days": 10}, isGuard=True)["isRight"])

    def test_a_broken_application_is_a_failure_with_its_reason(self) -> None:
        self.assertIn("the application is broken", self.play(request="It breaks")["failures"][0])
        self.assertTrue(self.place.failed)
        # A wrong answer is a result, not a failure of the place.
        self.play(request="It lies")
        self.assertFalse(self.place.failed)

    def test_a_command_that_never_ends_is_stopped(self) -> None:
        here = Here(self.folder, self.folder / "engine")
        here.run([sys.executable, "app.py", "reset"], {"start": {"days": 1}}, 10)
        with self.assertRaisesRegex(WorkshopError, "did not answer"):
            here.run([sys.executable, "app.py", "ask"], {"request": "It waits"}, 0.5)

    def test_a_program_left_behind_is_stopped_too(self) -> None:
        here = Here(self.folder, self.folder / "engine")
        command = [sys.executable, "-c", "import subprocess; print(subprocess.Popen(['sleep', '60']).pid, file=open('child', 'w'))"]
        with self.assertRaisesRegex(WorkshopError, "did not answer"):
            here.run(command, None, 2)
        child = int((self.folder / "child").read_text())
        with self.assertRaises(ProcessLookupError):
            for _ in range(100):
                os.kill(child, 0)
                time.sleep(0.05)

    def test_a_letter_of_another_alphabet_is_a_failure_not_a_crash(self) -> None:
        here = Here(self.folder, self.folder / "engine")
        with self.assertRaisesRegex(WorkshopError, "did not write JSON"):
            here.run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(bytes([201]))"], None, 30)

    def test_a_reset_that_erases_the_engine_loses_no_exchange(self) -> None:
        self.write([scenario("dune")])
        profile, here = load(self.folder), Here(self.folder, self.folder / "engine")
        file = self.folder / "engine" / "data" / "training.jsonl"
        file.parent.mkdir(parents=True)
        run = here.run

        def erase_then_write(command: list[str], data: object, seconds: float) -> object:
            if command[-1] == "reset":
                file.unlink(missing_ok=True)
            if command[-1] == "ask":
                file.write_text("one\ntwo\n")
            return run(command, data, seconds)

        here.run = erase_then_write
        with Session(profile, here, {}) as session:
            self.assertEqual([session.play(profile.scenarios[0])["exchanges"] for _ in range(2)], [["one", "two"]] * 2)

    def test_any_change_gives_another_proof(self) -> None:
        first = self.play()["proof"]
        self.assertNotEqual(first["scenario"], self.play(request="Another")["proof"]["scenario"])
        (self.folder / "actions.json").write_text("[]")
        self.assertNotEqual(first["actions"], self.play()["proof"]["actions"])


class Profiles(Folder):
    def refuse(self, why: str, scenarios: list[dict[str, object]], **own: object) -> None:
        self.write(scenarios, **own)
        with self.assertRaisesRegex(WorkshopError, why):
            load(self.folder)

    def test_refuses_a_profile_that_proves_nothing_or_leaves_its_folder(self) -> None:
        self.refuse("nothing proves", [scenario("dune", checks=[])])
        self.refuse("exactly one", [scenario("dune", checks=[{"path": "days"}])])
        self.refuse("twice", [scenario("dune"), scenario("dune")])
        self.refuse("unknown", [scenario("dune", hint="use extend_loan")])
        self.refuse("leaves the folder", [scenario("dune")], actions="../secret.json")
        self.refuse("no scenario", [])


class Checks(unittest.TestCase):
    def test_reads_names_places_and_the_only_item(self) -> None:
        state = {"loans": [{"id": "l-1", "isLate": True}, {"id": "l-2", "isLate": True}]}
        self.assertEqual(checks.read(state, "loans[id=l-2].id"), "l-2")
        self.assertEqual(checks.read(state, "loans[0].isLate"), True)
        self.assertIs(checks.read(state, "loans[9].id"), checks.ABSENT)
        with self.assertRaisesRegex(WorkshopError, "several"):
            checks.read(state, "loans[isLate=true]")
        self.assertIsNone(checks.failure({"path": "loans[isLate=true].id", "exists": True}, state))

    def test_true_is_not_one_and_absent_is_not_a_value(self) -> None:
        self.assertIsNotNone(checks.failure({"path": "a", "equal": 1}, {"a": True}))
        self.assertIsNotNone(checks.failure({"path": "a", "equal": None}, {}))
        self.assertIsNone(checks.failure({"path": "a", "exists": False}, {}))
        several = {"l": [{"b": 1}, {"b": 1, "r": 2}]}
        self.assertIsNone(checks.failure({"path": "l[b=1].r", "exists": True}, several))
        self.assertIsNotNone(checks.failure({"path": "l[b=1].r", "exists": False}, several))
        self.assertIsNone(checks.failure({"path": "a", "includes": "b"}, {"a": ["b"]}))


class Sets(Folder):
    def split(self, scenarios: list[dict[str, object]]) -> dict[str, str]:
        self.write(scenarios)
        return sets.split(load(self.folder))

    def test_a_family_keeps_its_set_when_others_come(self) -> None:
        first = self.split([scenario(f"f{n}") for n in range(20)])
        self.assertEqual({name: list(first.values()).count(name) for name in sets.SHARES}, {"train": 14, "tune": 3, "control": 3})
        then = self.split([scenario(f"f{n}") for n in range(40)])
        self.assertEqual(first, {name: then[name] for name in first})

    def test_guards_are_never_learned_and_copies_are_refused(self) -> None:
        own = self.split([scenario("a"), scenario("g", isGuard=True)])
        self.assertEqual(own["g"], "control")
        with self.assertRaisesRegex(WorkshopError, "already learned"):
            self.split([scenario("a", isGuard=True), scenario("b")])
        with self.assertRaisesRegex(WorkshopError, "same request"):
            self.split([scenario("c", request="Lend  it"), scenario("d", request="lend it")])


class Export(Folder):
    END = 9

    def profile(self, name: str, scenarios: list[dict[str, object]], own: dict[str, str]) -> Profile:
        folder = self.folder / name
        (folder / "scenarios").mkdir(parents=True)
        (folder / "actions.json").write_text("[]")
        commands = {name: ["false"] for name in ("version", "reset", "ask", "state")}
        (folder / "profile.json").write_text(json.dumps({"format": 1, "name": name, "actions": "actions.json", "commands": commands}))
        (folder / "scenarios" / "all.json").write_text(json.dumps(scenarios))
        (folder / "sets.json").write_text(json.dumps(own))
        return load(folder)

    def example(self, name: str, *steps: tuple[int, bool]) -> dict[str, object]:
        lines = [{"modelSha256": "m", "read": [1], "wrote": [2, end], "isHelped": helped} for end, helped in steps]
        return {"scenario": name, "family": name, "request": f"Extend {name}", "steps": lines, "review": {"content": name}}

    def whole(self) -> Profile:
        return self.profile("one", [scenario("a"), scenario("b"), scenario("c")], {"a": "train", "b": "tune", "c": "control"})

    def test_writes_what_the_model_wrote_alone_and_never_the_control_set(self) -> None:
        given = [self.example("a", (9, False), (9, True)), self.example("b", (9, False)), self.example("c", (9, False))]
        report = sets.export([(self.whole(), given)], self.folder / "data", self.END)
        self.assertEqual((report["learned"], report["tuned"]), (1, 1))
        self.assertEqual([own["scenario"] for own in report["examples"]], ["a", "b"])

    def test_refuses_a_control_that_another_application_learns(self) -> None:
        other = self.profile("two", [scenario("x", request="extend  A"), scenario("y")], {"x": "control", "y": "train"})
        with self.assertRaisesRegex(WorkshopError, "another set"):
            sets.export([(self.whole(), []), (other, [])], self.folder / "data", self.END)

    def test_refuses_an_empty_set_and_a_model_with_other_words(self) -> None:
        profile = self.whole()
        with self.assertRaisesRegex(WorkshopError, "tune is empty"):
            sets.export([(profile, [self.example("a", (9, False))])], self.folder / "data", self.END)
        with self.assertRaisesRegex(WorkshopError, "other words"):
            sets.export([(profile, [self.example("a", (8, False))])], self.folder / "data", self.END)
        with self.assertRaisesRegex(WorkshopError, "control set has no request"):
            sets.export([(self.profile("three", [scenario("z")], {"z": "train"}), [])], self.folder / "data", self.END)
        self.assertFalse((self.folder / "data").exists())


class Comparison(Folder):
    def verdict(self, before: list[bool], after: list[bool]) -> dict[str, object]:
        self.write([scenario("a"), scenario("b"), scenario("g", isGuard=True)])
        asked = load(self.folder).scenarios
        reports = [[{"scenario": own.id, "isRight": right, "seconds": 1} for own, right in zip(asked, rights)] for rights in (before, after)]
        return compare.compare([("library", own) for own in asked], *reports)

    def test_keeps_only_a_lora_that_wins_and_loses_no_guard(self) -> None:
        self.assertTrue(self.verdict([False, True, True], [True, True, True])["isBetter"])
        self.assertIn("not answer better", self.verdict([True, True, True], [True, True, True])["reason"])
        self.assertIn("must stay: library, g", self.verdict([False, False, True], [True, True, False])["reason"])

    def test_the_same_name_in_two_applications_is_not_the_same_scenario(self) -> None:
        self.write([scenario("same")])
        request = load(self.folder).scenarios[0]
        self.write([scenario("same", isGuard=True)])
        asked = [("one", request), ("two", load(self.folder).scenarios[0]), ("three", request)]
        reports = [[{"scenario": "same", "isRight": own, "seconds": 1} for own in rights] for rights in ([True, True, False], [False, True, True])]
        self.assertEqual(compare.compare(asked, *reports)["reason"], "it does not answer better")


if __name__ == "__main__":
    unittest.main()
