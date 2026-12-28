"""A small gate on this computer that every request of a run goes through: the clerk's, the caller's and the judge's.

It adds up the tokens the service reports and lets nothing more through before the limit. The key is only here. The clerk and the
caller get a made-up one, so it can't end up in what they write down.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

GOOGLE = "https://generativelanguage.googleapis.com"
CHAT = "/v1beta/openai/chat/completions"  # The only thing it lets through. A voice line or a recording is refused.
DOLLARS_IN, DOLLARS_OUT = 0.75 / 1e6, 3.75 / 1e6
LONGEST_ANSWER = 4000  # Tokens put by for an answer that isn't here yet. They are a few hundred, with the thinking.
_SPEECH = re.compile(r"[gG]enerateContent|/interactions")
STOPPED = "the limit of this run is reached"


class Meter:
    def __init__(self, key: str, most_dollars: float, most_requests: int, service: str = GOOGLE) -> None:
        self._key, self._service = key, service.rstrip("/")
        self.most_dollars, self.most_requests = most_dollars, most_requests
        self.requests = self.tokens_in = self.tokens_out = self.guessed = self.speech_refused = 0
        self.stopped = ""  # Why nothing more goes through.
        self._under_way = 0.0  # Dollars put by for the answers that aren't here yet.
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=60.0)
        meter = self

        class Gate(BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                self._say(404, _error(404, "not here"))

            def do_POST(self) -> None:  # noqa: N802
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.path != CHAT:
                    with meter._lock:  # Hermes also asks whether this is a model server of our own. That costs nothing and doesn't count.
                        meter.speech_refused += bool(_SPEECH.search(self.path))
                    self._say(404, _error(404, "only written answers in this run"))
                    return
                self._say(*meter.ask(body))

            def _say(self, status: int, data: bytes, kind: str = "application/json") -> None:
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", kind)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # The clerk gave up waiting. What it cost is counted all the same.

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Gate)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, name="meter", daemon=True).start()
        self.address = f"http://127.0.0.1:{self._server.server_address[1]}"

    @property
    def dollars(self) -> float:
        return self.tokens_in * DOLLARS_IN + self.tokens_out * DOLLARS_OUT

    def ask(self, body: bytes) -> tuple[int, bytes, str]:
        guess = len(body) // 3 + 1  # More tokens than it will be: there are about four letters in one.
        put_by = guess * DOLLARS_IN + LONGEST_ANSWER * DOLLARS_OUT
        with self._lock:
            if not self.stopped and self.requests >= self.most_requests:
                self.stopped = f"{self.most_requests} requests"
            if not self.stopped and self.dollars + self._under_way + put_by > self.most_dollars:
                self.stopped = f"{self.most_dollars:g} dollars"
            if self.stopped:
                return 402, _error(402, STOPPED), "application/json"
            self.requests += 1
            self._under_way += put_by
        used = None
        try:
            found = self._client.post(self._service + CHAT, content=body, headers={"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"})
            status, data, kind = found.status_code, found.content, found.headers.get("Content-Type", "application/json")
            used = (0, 0) if status >= 400 else _tokens(data)
        except httpx.HTTPError as exc:
            used = (0, 0) if isinstance(exc, httpx.ConnectError) else None  # It never got there. Anything else may have cost something.
            status, data, kind = 503, _error(503, f"no answer from the service ({type(exc).__name__})"), "application/json"
        with self._lock:
            self._under_way -= put_by
            if used is None:  # Nobody said what it cost, so it counts as much as was put by.
                used, self.guessed = (guess, LONGEST_ANSWER), self.guessed + 1
            self.tokens_in += used[0]
            self.tokens_out += used[1]
        return status, data.replace(self._key.encode(), b"[key]") if self._key else data, kind

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._client.close()


def _error(code: int, message: str) -> bytes:
    return json.dumps({"error": {"code": code, "message": message}}).encode()


def _tokens(data: bytes) -> tuple[int, int] | None:
    """What the service says it took, from an answer in one piece or in many."""
    pieces = [line[5:] for line in data.splitlines() if line.startswith(b"data:")] or [data]
    for piece in reversed(pieces):
        try:
            used = json.loads(piece).get("usage")
        except (ValueError, AttributeError):
            continue
        if isinstance(used, dict) and used.get("prompt_tokens") is not None:
            asked, said = int(used["prompt_tokens"]), int(used.get("completion_tokens") or 0)
            return asked, max(said, int(used.get("total_tokens") or 0) - asked)  # The thinking may be in the total alone.
    return None
