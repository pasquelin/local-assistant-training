import io
import json
import signal
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import fields
from pathlib import Path
from unittest import mock

from workshop import WorkshopError, cli, examples, sets, train
from workshop.system import alone, leave, signals

from .test_examples import END, TOKENS, VERSION, library, trial


class Prepare(unittest.TestCase):
    """Only the examples with a valid review leave the workshop."""

    def setUp(self) -> None:
        own = tempfile.TemporaryDirectory()
        self.addCleanup(own.cleanup)
        self.folder = Path(own.name)
        self.profile = library(self.folder, 2)
        for scenario in self.profile.scenarios:
            examples.keep(self.profile, trial(self.profile, scenario.id))

    def decide(self, name: str, is_accepted: bool) -> None:
        seen = examples.content(examples.load(self.profile, name))
        examples.decide(self.profile, name, seen, "Ada", is_accepted, VERSION)

    def prepare(self) -> tuple[list[str], str]:
        TOKENS.end = END
        options = cli.parser().parse_args(["prepare", str(self.folder), "--base", "b", "--to", "t", "--version", VERSION])
        text = io.StringIO()
        export = mock.Mock(return_value={"learned": 1, "tuned": 1})
        with mock.patch.object(cli, "load", return_value=self.profile), mock.patch.object(cli.sets, "export", export), \
                mock.patch("workshop.words.Words", return_value=TOKENS), redirect_stdout(text):
            options.run(options)
        return [own["scenario"] for own in export.call_args.args[0][0][1]], text.getvalue()

    def test_one_example_without_a_review_refuses_everything(self) -> None:
        self.decide("extend-0", True)
        with self.assertRaisesRegex(WorkshopError, "extend-1: nobody reviewed it"):
            self.prepare()

    def test_a_refused_example_is_left_out_and_told(self) -> None:
        self.decide("extend-0", True)
        self.decide("extend-1", False)
        names, text = self.prepare()
        self.assertEqual(names, ["extend-0"])
        self.assertIn("left out: extend-1", text)

    def test_a_trial_that_teaches_nothing_is_left_out(self) -> None:
        self.decide("extend-0", True)
        own = trial(self.profile, "extend-1")
        for report in (own | {"isRight": False}, trial(self.profile, "extend-1", isHelped=True)):
            examples.keep(self.profile, report)
            self.assertEqual(self.prepare()[0], ["extend-0"])


class Train(unittest.TestCase):
    def setUp(self) -> None:
        own = tempfile.TemporaryDirectory()
        self.addCleanup(own.cleanup)
        self.folder = Path(own.name)

    def test_wrong_paths_are_refused_before_the_training(self) -> None:
        llama = self.folder / "llama"
        command = ["train", "d", "--base", "b", "--model", "no.gguf", "--converter", str(llama), "--to", "t", "--license", "MIT"]
        options = cli.parser().parse_args(command)
        with mock.patch.object(train, "train") as run:
            with self.assertRaisesRegex(WorkshopError, "not the folder of llama.cpp"):
                options.run(options)
            llama.mkdir()
            (llama / "convert_lora_to_gguf.py").touch()
            with self.assertRaisesRegex(WorkshopError, "another version of llama.cpp"):
                options.run(options)
            (llama / "conversion").mkdir()
            (llama / "conversion" / "qwen.py").touch()
            tools = mock.patch("importlib.util.find_spec", return_value=None)
            with tools, self.assertRaisesRegex(WorkshopError, "install the training tools"):
                options.run(options)
            tools = mock.patch("importlib.util.find_spec", return_value=True)
            with tools, self.assertRaisesRegex(WorkshopError, "no.gguf does not exist"):
                options.run(options)
            run.assert_not_called()

    def test_the_licence_is_always_chosen_by_a_person(self) -> None:
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            cli.parser().parse_args(["train", "d", "--base", "b", "--model", "m", "--converter", "c", "--to", "t"])

    def test_refuses_a_computer_too_small_and_a_folder_without_model(self) -> None:
        with self.assertRaisesRegex(WorkshopError, "has no model"):
            train.check_room(self.folder, self.folder)
        (self.folder / "a.safetensors").write_bytes(b"1")
        with mock.patch("os.sysconf", return_value=1000), self.assertRaisesRegex(WorkshopError, "to train"):
            train.check_room(self.folder, self.folder)

    def test_one_training_at_a_time(self) -> None:
        with alone(self.folder / "lock", "busy"), self.assertRaisesRegex(WorkshopError, "busy"):
            with alone(self.folder / "lock", "busy"):
                pass

    @unittest.skipUnless(hasattr(signal, "SIGHUP"), "only where a terminal can end")
    def test_nohup_stays_deaf_to_the_end_of_the_terminal(self) -> None:
        before = signal.signal(signal.SIGHUP, signal.SIG_IGN)
        self.addCleanup(signal.signal, signal.SIGHUP, before)
        with signals(leave):
            self.assertIs(signal.getsignal(signal.SIGHUP), signal.SIG_IGN)

    def test_stops_alone_without_progress(self) -> None:
        measures = [{"loss": own} for own in (3, 1, 2, 2)]
        self.assertTrue(train._is_over(measures, 2))
        self.assertFalse(train._is_over(measures, 3))

    def test_the_documents_give_the_real_default_values(self) -> None:
        for language in ("en", "fr"):
            page = (Path(__file__).parents[1] / "docs" / language / "settings.md").read_text(encoding="utf-8")
            for field in fields(train.Options):
                self.assertIn(f"| `--{field.name}` | {field.default} |", page)

    def test_an_option_without_sense_is_refused(self) -> None:
        with self.assertRaisesRegex(WorkshopError, "rate"):
            train.Options(rate=0)


class Compare(unittest.TestCase):
    def test_a_request_already_learned_proves_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            profile = library(folder)
            (folder / "sets.json").write_text('{"extend": "control"}')
            learned = {"request": sets.request(" extend the LOAN of The Blue Boat")}
            card = {"file": "l", "sha256": "s", "model": {"modelSha256": "m"}, "data": {"examples": [learned]}}
            (folder / "lora.json").write_text(json.dumps(card))
            options = cli.parser().parse_args(["compare", name, "--lora", name])
            with mock.patch.object(cli, "load", return_value=profile), self.assertRaisesRegex(WorkshopError, "already learned"):
                options.run(options)

    def late(self, *plays: dict[str, object]) -> dict[str, object] | None:
        """The verdict written in the card, for these trials without then with the LoRA."""
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            profile = library(folder)
            (folder / "sets.json").write_text('{"extend": "control"}')
            card = {"file": "l", "sha256": "s", "model": {"modelSha256": "m"}, "data": {"examples": []}}
            (folder / "lora.json").write_text(json.dumps(card))
            options = cli.parser().parse_args(["compare", name, "--lora", name])
            session = mock.MagicMock()
            session.return_value.__enter__.return_value.play.side_effect = [
                {"scenario": "extend-0", "failures": [], "seconds": 1, "exchanges": []} | own for own in plays
            ]
            session.return_value.__exit__.return_value = None
            with mock.patch.object(cli, "load", return_value=profile), mock.patch.object(cli, "Session", session):
                with redirect_stdout(io.StringIO()), self.assertRaises(WorkshopError) as error:
                    options.run(options)
            self.why = str(error.exception)
            return json.loads((folder / "lora.json").read_text()).get("measure")

    LATE = {"isRight": False, "lateStep": "ask", "failures": ["ask: python3 did not answer in 900 s"]}
    LATE_RESET = {"isRight": False, "lateStep": "reset", "failures": ["reset: python3 did not answer in 120 s"]}

    def test_a_late_answer_without_the_lora_gives_no_verdict(self) -> None:
        self.assertIsNone(self.late(self.LATE))
        self.assertIn("ask: python3 did not answer in 900 s. Nothing is proved", self.why)
        self.assertIn("--seconds", self.why)

    def test_another_late_step_gives_no_verdict_even_with_the_lora(self) -> None:
        self.assertIsNone(self.late({"isRight": True}, self.LATE_RESET))
        self.assertIn("with the LoRA: reset: python3 did not answer in 120 s. Nothing is proved", self.why)
        self.assertNotIn("--seconds", self.why)

    def test_the_options_of_a_machine_need_a_machine(self) -> None:
        for option in (["--put", "engine"], ["--keep-machine"]):
            options = cli.parser().parse_args(["play", ".", *option])
            with self.subTest(option), self.assertRaisesRegex(WorkshopError, "need --machine"), cli.place_of(None, options):
                pass

    def test_a_lora_that_makes_the_model_late_is_refused(self) -> None:
        self.assertFalse(self.late({"isRight": True}, self.LATE)["isBetter"])
        self.assertIn("do not use this LoRA", self.why)

    def test_a_time_without_sense_is_refused(self) -> None:
        for wrong in ("0", "-1", "nan", "inf", "1e10", "soon"):
            with self.subTest(wrong), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.parser().parse_args(["play", ".", "--seconds", wrong])


if __name__ == "__main__":
    unittest.main()
