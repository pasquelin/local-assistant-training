"""Review of the examples in a page that only this computer can open."""
import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from . import WorkshopError, examples
from .examples import Tokens
from .profile import Profile

LIMIT = 1_000_000
HTML = Path(__file__).with_name("review.html")
API = "/api/examples"


class Page(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, profile: Profile, version: str, tokens: Tokens, reviewer: str, port: int = 0) -> None:
        self.profile, self.version, self.tokens, self.reviewer = profile, version, tokens, reviewer
        self.token = secrets.token_urlsafe(32)
        # A tokenizer does not always accept two threads.
        self.lock = threading.Lock()
        self.html = HTML.read_bytes()
        self.policy = _policy(self.html.decode())
        super().__init__(("127.0.0.1", port), _Handler)
        self.host = f"127.0.0.1:{self.server_port}"

    @property
    def address(self) -> str:
        """The token is after `#`: a browser never sends this part."""
        return f"http://{self.host}/#{self.token}"

    def answer(self, name: str | None, body: Any) -> Any:
        profile, version, tokens = self.profile, self.version, self.tokens
        if name is None:
            return {"reviewer": self.reviewer, "examples": examples.summaries(profile, version)}
        match body:
            case None:
                example = examples.load(profile, name)
            case {"action": "accept" | "refuse" as action, "content": str(seen)}:
                example = examples.decide(profile, name, seen, self.reviewer, action == "accept", version)
            case {"action": "correct", "content": str(seen), "step": int(step), "text": str(text)}:
                # JSON accepts half letters, that no tokenizer can read.
                text.encode()
                example = examples.correct(profile, name, seen, step, text, tokens)
            case _:
                raise ValueError("unknown action")
        return examples.view(profile, example, version, tokens)


def serve(profile: Profile, version: str, tokens: Tokens, reviewer: str, port: int = 0) -> None:
    """Opens the page until Ctrl+C."""
    with Page(profile, version, tokens, reviewer, port) as page:
        print(f"Review: {page.address}\nCtrl+C stops it.", flush=True)
        try:
            page.serve_forever()
        except KeyboardInterrupt:
            print()


class _Handler(BaseHTTPRequestHandler):
    server: Page
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_ours():
            self._fail(403, "this page belongs to another site")
        elif self.path == "/":
            self._send(200, "text/html; charset=utf-8", self.server.html)
        else:
            self._api(None)

    def do_POST(self) -> None:
        if not self._is_ours():
            return self._fail(403, "this page belongs to another site")
        # Before the body: an unknown caller must not make the program read.
        if not self._has_token():
            return self._fail(403, "the token is wrong")
        size = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,12}", size):
            return self._fail(411, "the size is missing")
        if int(size) > LIMIT:
            return self._fail(413, "the text is too long")
        if self.headers.get_content_type() != "application/json":
            return self._fail(415, "JSON is expected")
        try:
            body = json.loads(self.rfile.read(int(size)))
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return self._fail(400, "the request cannot be read")
        self._api(body)

    def _api(self, body: dict[str, Any] | None) -> None:
        if not self._has_token():
            return self._fail(403, "the token is wrong")
        start, mark, name = self.path.partition(f"{API}/")
        is_list = self.path == API and body is None
        if not is_list and (start or not name):
            return self._fail(404, "this address does not exist")
        try:
            with self.server.lock:
                found = self.server.answer(None if is_list else unquote(name), body)
        except WorkshopError as error:
            return self._fail(409, str(error))
        except ValueError:
            return self._fail(400, "the request cannot be read")
        self._json(200, found)

    def _is_ours(self) -> bool:
        """The host stops a foreign name that leads to this computer; the origin stops a foreign page."""
        host = self.server.host
        return (
            self.headers.get_all("Host") == [host]
            and self.headers.get("Origin", f"http://{host}") == f"http://{host}"
            and self.headers.get("Sec-Fetch-Site", "none") in ("none", "same-origin")
        )

    def _has_token(self) -> bool:
        return hmac.compare_digest(self.headers.get("X-Token", "").encode(), self.server.token.encode())

    def _fail(self, code: int, why: str) -> None:
        self._json(code, {"error": why})

    def _json(self, code: int, value: Any) -> None:
        self._send(code, "application/json", json.dumps(value).encode())

    def _send(self, code: int, kind: str, body: bytes) -> None:
        self.send_response(code)
        for name, value in {
            "Content-Type": kind,
            "Content-Length": str(len(body)),
            "Content-Security-Policy": self.server.policy,
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
        }.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        """The terminal shows the address only."""


def _policy(html: str) -> str:
    """Only the script and the style of this file can run."""
    def allowed(tag: str) -> str:
        inner = re.search(rf"<{tag}>(.*?)</{tag}>", html, re.DOTALL)
        assert inner
        return base64.b64encode(hashlib.sha256(inner[1].encode()).digest()).decode()

    return (
        f"default-src 'none'; script-src 'sha256-{allowed('script')}'; style-src 'sha256-{allowed('style')}'; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
