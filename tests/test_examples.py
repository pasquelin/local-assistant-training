import json
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path

from workshop import WorkshopError, examples, play
from workshop.profile import Profile, Scenario

MODEL = "a" * 64
VERSION = "1.0"
END = 3_000_000
"""Two letters in one token: reading the text again gives other numbers."""
PAIR = 2_000_000
CALL = '<tool_call>\n<function=loans.extend>\n<parameter=id>\nl-1\n</parameter>\n</function>\n</tool_call>'
FIRST = f"The loan is l-1.\n</think>\n\n{CALL}"


class Letters:
    def decode(self, numbers: list[int]) -> str:
        return "".join({PAIR: "Th", END: "<end>"}.get(number) or chr(number) for number in numbers)

    def encode(self, text: str) -> list[int]:
        return [ord(letter) for letter in text]


TOKENS = Letters()


def library(folder: Path, count: int = 1) -> Profile:
    scenarios = [
        Scenario(f"extend-{n}", "extend", "en", "Extend the loan of The Blue Boat", [{"path": "x", "exists": True}], None, [], True, False)
        for n in range(count)
    ]
    return Profile(folder.resolve(), "library", {}, [{"name": "loans.extend"}], scenarios, None)


def trial(profile: Profile, name: str = "extend-0", **changes) -> dict:
    first = {"read": TOKENS.encode("Rules. <think>\n"), "wrote": [PAIR, *TOKENS.encode(FIRST[2:]), END]}
    second = {
        "read": [*first["read"], *first["wrote"], *TOKENS.encode("Result: done. <think>\n")],
        "wrote": [*TOKENS.encode("Good.\n</think>\n\nThe loan is extended."), END],
    }
    lines = [json.dumps({"time": "t", "modelSha256": MODEL, "isHelped": False} | step | changes) for step in (first, second)]
    return {
        "scenario": name, "time": "2027-01-01T10:00:00+00:00", "seconds": 1.5, "answer": "The loan is extended.",
        "isRight": True, "failures": [], "exchanges": lines,
        "proof": play.proof(profile, profile.scenario(name), VERSION),
    }


class Folder(unittest.TestCase):
    count = 1

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.profile = library(Path(folder.name), self.count)
        for scenario in self.profile.scenarios:
            examples.keep(self.profile, trial(self.profile, scenario.id))

    def load(self, name: str = "extend-0") -> dict:
        return examples.load(self.profile, name)

    def seen(self) -> str:
        return examples.content(self.load())

    def problem(self, version: str = VERSION) -> str | None:
        return examples.status(self.profile, self.load(), version)[1]

    def decide(self, is_accepted: bool = True, version: str = VERSION) -> dict:
        return examples.decide(self.profile, "extend-0", self.seen(), "Ada", is_accepted, version)

    def correct(self, step: int, text: str) -> dict:
        return examples.correct(self.profile, "extend-0", self.seen(), step, text, TOKENS)


class Keep(Folder):
    def test_only_an_accepted_example_serves(self) -> None:
        self.assertEqual(self.problem(), "nobody reviewed it")
        self.decide(False)
        self.assertEqual(self.problem(), "the reviewer refused it")
        review = self.decide()["review"]
        self.assertEqual((review["state"], review["reviewer"], review["content"]), ("accepted", "Ada", self.seen()))
        self.assertIsNone(self.problem())

    def test_the_last_trial_counts(self) -> None:
        self.decide()
        report = trial(self.profile)
        examples.keep(self.profile, report)
        self.assertIsNone(self.problem())
        examples.keep(self.profile, report | {"time": "2027-01-02T10:00:00+00:00"})
        self.assertIsNone(self.problem(), "the same exchanges keep their review")
        examples.keep(self.profile, report | {"exchanges": report["exchanges"][:1]})
        self.assertEqual(self.problem(), "nobody reviewed it")
        examples.keep(self.profile, report | {"isRight": False})
        self.assertEqual(self.problem(), "the trial failed")

    def test_an_exchange_cut_in_the_middle_leaves_no_old_example(self) -> None:
        with self.assertRaisesRegex(WorkshopError, "cannot be read"):
            examples.keep(self.profile, trial(self.profile) | {"exchanges": ['{"read": [1']})
        self.assertEqual(examples.names(self.profile), [])

    def test_a_damaged_example_is_replaced_by_the_next_trial(self) -> None:
        (self.profile.examples / "extend-0.json").write_text("<<<<<<< HEAD")
        examples.keep(self.profile, trial(self.profile))
        self.assertEqual(self.problem(), "nobody reviewed it")

    def test_a_name_never_leaves_the_folder(self) -> None:
        for name in ("../outside", "a/b"):
            with self.subTest(name), self.assertRaises(WorkshopError):
                examples.load(self.profile, name)


class Proof(Folder):
    def test_a_proof_out_of_date_is_refused_even_after_the_agreement(self) -> None:
        self.decide()
        self.assertIn("version", self.problem("2.0"))
        scenario = self.profile.scenarios[0]
        for changed, word in (
            (replace(self.profile, actions=[]), "actions"),
            (replace(self.profile, scenarios=[replace(scenario, request="Other")]), "scenario"),
            (replace(self.profile, scenarios=[]), "unknown"),
        ):
            with self.subTest(word):
                self.assertIn(word, examples.status(changed, self.load(), VERSION)[1])

    def test_an_example_without_proof_cannot_be_accepted(self) -> None:
        mixed = [trial(self.profile)["exchanges"][0], trial(self.profile, modelSha256="b" * 64)["exchanges"][1]]
        for report, reason in (
            (trial(self.profile) | {"isRight": False}, "the trial failed"),
            (trial(self.profile) | {"exchanges": []}, "wrote nothing"),
            (trial(self.profile) | {"exchanges": mixed}, "several models"),
            (trial(self.profile, isHelped=True), "helped"),
        ):
            with self.subTest(reason):
                examples.keep(self.profile, report)
                self.assertIn(reason, self.problem())
                with self.assertRaisesRegex(WorkshopError, reason):
                    self.decide()
                self.decide(False)

    def test_a_change_by_hand_cancels_the_agreement(self) -> None:
        self.decide()
        file = self.profile.examples / "extend-0.json"
        example = self.load()
        example["steps"][1]["wrote"][0] += 1
        file.write_text(json.dumps(example))
        self.assertEqual(self.problem(), "it changed after its review")
        example["family"] = "other"
        file.write_text(json.dumps(example))
        self.assertEqual(self.problem(), "it does not match its scenario")


class Together(Folder):
    def test_the_second_person_is_refused(self) -> None:
        seen = self.seen()
        self.correct(1, "Good.\n</think>\n\nDone.")
        with self.assertRaisesRegex(WorkshopError, "changed since"):
            examples.decide(self.profile, "extend-0", seen, "Ada", True, VERSION)
        with self.assertRaisesRegex(WorkshopError, "changed since"):
            examples.correct(self.profile, "extend-0", seen, 1, "Good.\n</think>\n\nNo.", TOKENS)

    def test_only_one_correction_wins_at_the_same_time(self) -> None:
        seen, results = self.seen(), []

        def one(number: int) -> None:
            try:
                examples.correct(self.profile, "extend-0", seen, 1, f"Good.\n</think>\n\n{number}", TOKENS)
                results.append("done")
            except WorkshopError:
                results.append("refused")

        threads = [threading.Thread(target=one, args=(n,)) for n in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual((results.count("done"), results.count("refused")), (1, 7))


class Correct(Folder):
    def test_a_correction_cancels_the_agreement_and_reaches_the_next_steps(self) -> None:
        self.decide()
        example = self.correct(0, FIRST.replace("The loan is", "It is"))
        self.assertIsNone(example["review"])
        first, second = example["steps"]
        self.assertEqual(first["wrote"][-1], END)
        text = TOKENS.decode(second["read"])
        self.assertIn("It is l-1.", text)
        self.assertNotIn("The loan", text)
        self.assertTrue(text.endswith("</tool_call><end>Result: done. <think>\n"))

    def test_the_same_text_keeps_the_numbers_and_the_agreement(self) -> None:
        before = self.decide()
        self.assertEqual(self.correct(0, FIRST), before)
        self.assertEqual(self.load()["steps"][0]["wrote"][0], PAIR)

    def test_what_breaks_the_proof_is_refused(self) -> None:
        for text in (
            FIRST.replace("\nl-1\n", "\nl-2\n"),
            FIRST.replace(CALL, ""),
            FIRST + CALL,
            FIRST + "<tool_call>",
            CALL + "\n</think>\n\nDone.",
            FIRST.replace("</think>", ""),
        ):
            with self.subTest(text), self.assertRaises(WorkshopError):
                self.correct(0, text)
        for step, text in ((1, " "), (2, "x"), (-1, "x")):
            with self.subTest(step), self.assertRaises(WorkshopError):
                self.correct(step, text)


class View(Folder):
    def test_the_person_sees_what_is_new_and_each_part(self) -> None:
        first, second = examples.view(self.profile, self.load(), VERSION, TOKENS)["steps"]
        self.assertEqual(first["parts"], [
            {"kind": "reasoning", "text": "The loan is l-1."}, {"kind": "call", "text": CALL},
        ])
        self.assertEqual(second["read"], "<end>Result: done. <think>\n")
        self.assertEqual(second["parts"][1], {"kind": "answer", "text": "The loan is extended."})

    def test_a_broken_file_is_shown_as_blocked(self) -> None:
        (self.profile.examples / "broken.json").write_text("{}")
        states = {one["scenario"]: one["state"] for one in examples.summaries(self.profile, VERSION)}
        self.assertEqual(states, {"broken": "blocked", "extend-0": "waiting"})


if __name__ == "__main__":
    unittest.main()
