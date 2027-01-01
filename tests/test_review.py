import http.client
import json
import os
import shlex
import sys
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from tests.test_examples import FIRST, TOKENS, VERSION, Folder
from workshop import examples
from workshop.review_page import LIMIT, Page
from workshop.review_terminal import review, safe


class Terminal(Folder):
    count = 2

    def review(self, *choices: str) -> str:
        answers, shown = iter(choices), []

        def ask(_: str) -> str:
            try:
                return next(answers)
            except StopIteration:
                raise EOFError from None

        review(self.profile, VERSION, TOKENS, "Ada", ask, shown.append)
        return "\n".join(shown)

    def state(self, name: str = "extend-0") -> str:
        return examples.status(self.profile, self.load(name), VERSION)[0]

    def test_accept_then_refuse(self) -> None:
        text = self.review("a", "r")
        self.assertEqual((self.state(), self.state("extend-1")), ("accepted", "refused"))
        for part in ("2 to review", "Reasoning\n  | The loan is l-1.", "Call of an action\n  | <tool_call>", "Answer\n  | The loan"):
            self.assertIn(part, text)
        self.assertIn("0 to review", self.review())

    def test_skip_and_quit_change_nothing(self) -> None:
        self.review("s", "q")
        self.assertEqual((self.state(), self.state("extend-1")), ("waiting", "waiting"))

    def edit(self, old: str, new: str, *choices: str) -> str:
        code = f"import sys, pathlib; f = pathlib.Path(sys.argv[1]); f.write_text(f.read_text().replace({old!r}, {new!r}) + '\\n')"
        with mock.patch.dict(os.environ, EDITOR=shlex.join([sys.executable, "-c", code])):
            return self.review(*choices)

    def test_correct_with_the_editor_then_accept(self) -> None:
        self.edit("is extended", "ends in May", "c", "2", "a", "q")
        self.assertEqual(self.state(), "accepted")
        self.assertTrue(TOKENS.decode(self.load()["steps"][1]["wrote"]).endswith("The loan ends in May.<end>"))

    def test_a_refused_correction_is_explained(self) -> None:
        self.assertIn("Problem: the calls", self.edit("\nl-1\n", "\nl-2\n", "c", "1", "q"))
        self.assertIn("Problem: this step", self.review("c", "9", "q"))

    def test_data_cannot_command_the_terminal(self) -> None:
        self.assertEqual(safe("a\x1b[2J\r\u202eb\n\té"), "a\\u{1b}[2J\\u{d}\\u{202e}b\n\té")


class Browser(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.page = Page(self.profile, VERSION, TOKENS, "Ada")
        thread = threading.Thread(target=self.page.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.page.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.page.shutdown)

    def call(self, path: str = "/api/examples", body=None, **headers: str) -> tuple[int, dict]:
        address, token = self.page.address.split("/#")
        sent = {"X-Token": token, "Content-Type": "application/json"} | {key.replace("_", "-"): value for key, value in headers.items()}
        data = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(address + path, data, sent), timeout=5) as answer:
                return answer.status, json.load(answer)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def act(self, action: str, content: str, **fields) -> tuple[int, dict]:
        return self.call("/api/examples/extend-0", {"action": action, "content": content} | fields)

    def test_the_page_runs_only_its_own_code(self) -> None:
        with urllib.request.urlopen(self.page.address.split("#")[0], timeout=5) as answer:
            html, policy = answer.read().decode(), answer.headers["Content-Security-Policy"]
        self.assertNotIn(self.page.token, html)
        self.assertNotIn("innerHTML", html)
        self.assertIn("default-src 'none'; script-src 'sha256-", policy)
        self.assertNotIn("unsafe", policy)

    def test_list_read_correct_accept_and_refuse(self) -> None:
        code, found = self.call()
        self.assertEqual((code, found["reviewer"], found["examples"][0]["state"]), (200, "Ada", "waiting"))
        self.assertNotIn("steps", found["examples"][0])
        opened = self.call("/api/examples/extend-0")[1]
        self.assertEqual(opened["steps"][0]["text"], FIRST)
        corrected = self.act("correct", opened["content"], step=1, text="Good.\n</think>\n\nDone.")[1]
        self.assertEqual(corrected["steps"][1]["parts"][1]["text"], "Done.")
        self.assertEqual(self.act("accept", corrected["content"])[1]["review"]["reviewer"], "Ada")
        self.assertIsNone(self.problem())
        self.assertEqual(self.act("refuse", corrected["content"])[1]["state"], "refused")

    def test_an_example_changed_in_the_meantime_is_refused(self) -> None:
        seen = self.seen()
        self.correct(1, "Good.\n</think>\n\nDone.")
        code, found = self.act("accept", seen)
        self.assertEqual(code, 409)
        self.assertIn("changed since", found["error"])
        self.assertEqual(self.problem(), "nobody reviewed it")

    def test_foreign_callers_are_refused(self) -> None:
        body = {"action": "accept", "content": self.seen()}
        for headers in (
            {"X_Token": "wrong"}, {"X_Token": ""}, {"X_Token": "\xe9"},
            {"Origin": "https://library.example"}, {"Origin": "null"},
            {"Host": "library.example"}, {"Host": "127.0.0.1"},
            {"Sec_Fetch_Site": "cross-site"}, {"Sec_Fetch_Site": "same-site"},
        ):
            for path, sent in (("/api/examples", None), ("/api/examples/extend-0", None), ("/api/examples/extend-0", body)):
                with self.subTest(headers, path=path, sent=sent):
                    self.assertEqual(self.call(path, sent, **headers)[0], 403)
        self.assertEqual(self.problem(), "nobody reviewed it")

    def test_bad_requests_are_refused(self) -> None:
        name = "/api/examples/extend-0"
        for code, path, body, headers in (
            (400, name, {"action": "other"}, {}),
            (400, name, [], {}),
            (400, name, {"action": "correct", "content": self.seen(), "step": 1, "text": "\ud800\n</think>"}, {}),
            (415, name, {}, {"Content_Type": "text/plain"}),
            (404, "/other", None, {}),
            (404, "/api/examples", {}, {}),
            (409, "/api/examples/..%2Fprofile", None, {}),
            (409, "/api/examples/unknown", None, {}),
        ):
            with self.subTest(path, body=body):
                self.assertEqual(self.call(path, body, **headers)[0], code)

    def test_a_text_too_long_is_refused_before_it_is_read(self) -> None:
        link = http.client.HTTPConnection("127.0.0.1", self.page.server_port, timeout=5)
        self.addCleanup(link.close)
        link.request("POST", "/api/examples/extend-0", headers={"X-Token": self.page.token, "Content-Length": str(LIMIT + 1)})
        self.assertEqual(link.getresponse().status, 413)


if __name__ == "__main__":
    unittest.main()
