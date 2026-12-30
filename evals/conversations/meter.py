"""A small gate on this computer that every request of a run goes through: the clerk's, the caller's and the judge's.

It adds up the tokens the service reports and lets nothing more through before the limit. The key is only here. The clerk and the
caller get a made-up one, so it can't end up in what they write down. Without a real model the stand-in answers behind the same gate,
and what the requests would have cost is an estimate.
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

GOOGLE = "https://generativelanguage.googleapis.com"
CHAT = "/v1beta/openai/chat/completions"  # The only thing it lets through. A voice line or a recording is refused.
# Dollars for a million tokens in and out. Google charges half of that until the end of 2026, by what others write about its price list.
# The higher price is taken from the start, so that the limit holds in January too. `--price-in` and `--price-out` change it.
PRICE_IN, PRICE_OUT = 1.50, 7.50
LONGEST_ANSWER = 2000  # Tokens, with the thinking. No request may ask for more, and so much is put by for an answer that isn't here yet.
_SPEECH = re.compile(r"[gG]enerateContent|/interactions")
STOPPED = "the limit of this run is reached"


class Meter:
    """`service` is an address, or a function that answers in its place: the stand-in."""

    def __init__(
        self, key: str, most_dollars: float, most_requests: int, service: str | Callable[[dict], tuple[bytes, str]] = GOOGLE, price: tuple[float, float] = (PRICE_IN, PRICE_OUT)
    ) -> None:
        self._key, self._service = key, service.rstrip("/") if isinstance(service, str) else service
        self.most_dollars, self.most_requests = most_dollars, most_requests
        self.dollars_in, self.dollars_out = price[0] / 1e6, price[1] / 1e6
        self.requests = self.tokens_in = self.tokens_out = self.guessed = self.speech_refused = self.bytes_in = 0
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
        return self.tokens_in * self.dollars_in + self.tokens_out * self.dollars_out

    def ask(self, body: bytes) -> tuple[int, bytes, str]:
        body, longest = _no_longer(body)
        guess = len(body) // 2 + 1  # More tokens than it will be: there are about four letters in one.
        put_by = guess * self.dollars_in + longest * self.dollars_out
        with self._lock:
            if not self.stopped and self.requests >= self.most_requests:
                self.stopped = f"{self.most_requests} requests"
            if not self.stopped and self.dollars + self._under_way + put_by > self.most_dollars:
                self.stopped = f"{self.most_dollars:g} dollars"
            if self.stopped:
                return 402, _error(402, STOPPED), "application/json"
            self.requests += 1
            self.bytes_in += len(body)
            self._under_way += put_by
        used = None
        if not isinstance(self._service, str):
            try:
                status, (data, kind) = 200, self._service(json.loads(body))
            except Exception as exc:  # The script broke on this line. The clerk has to live with that, as on the server.
                status, data, kind = 500, _error(500, f"the stand-in broke: {type(exc).__name__}: {exc}"), "application/json"
            with self._lock:
                self._under_way -= put_by
            return status, data, kind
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
                used, self.guessed = (guess, longest), self.guessed + 1
            self.tokens_in += used[0]
            self.tokens_out += used[1]
        return status, data.replace(self._key.encode(), b"[key]") if self._key else data, kind

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._client.close()


def _error(code: int, message: str) -> bytes:
    return json.dumps({"error": {"code": code, "message": message}}).encode()


def _no_longer(body: bytes) -> tuple[bytes, int]:
    """The request, with an end to its answer. Without one the limit could be passed by a single long answer."""
    try:
        asked = json.loads(body)
        given = {name: int(asked[name]) for name in ("max_tokens", "max_completion_tokens") if asked.get(name)}
    except (ValueError, TypeError, AttributeError):
        return body, LONGEST_ANSWER  # The service will refuse it.
    if given and max(given.values()) <= LONGEST_ANSWER:
        return body, max(given.values())
    asked.update(dict.fromkeys(given or ("max_tokens",), LONGEST_ANSWER))
    return json.dumps(asked).encode(), LONGEST_ANSWER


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
