"""The way to the model. Hermes asks over it as over any other, and gets an answer that is whole, or none.

An answer is checked to its end before a word of it is said, so it can as well be taken in whole here. That makes two things safe: a request that is
clearly late is asked once more beside the first (`twice`), and an answer that breaks off in the middle is asked again. Hermes would have gone on from
where it broke off, and he said half a sentence. Tools run only after this, on the one answer that counts, so none runs twice.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

from app.twice import first_good

log = logging.getLogger(__name__)

LATE_SECONDS = 2.3  # Half the answers are there in 1.1 s. One that takes twice as long is slow or hangs, and nobody can tell which.
MOST = 3  # Requests for one answer. The third is asked only when two are late, or failed.
WITHIN_SECONDS = 7.0  # For all of them together. By then the turn is over anyway (`in_time`).
CONNECT_SECONDS = 2.0
NO_USE = frozenset({400, 401, 402, 403, 404, 413, 422, 429})  # Asked again it would say the same: no money, no key, too many, or a request it can't read.


class BrokeOff(httpx.RemoteProtocolError):
    """It ended before the model had said that it was finished."""


class Refused(Exception):
    """An answer that is an error. Hermes gets it as it came, if nothing better does."""

    def __init__(self, response: httpx.Response) -> None:
        super().__init__(f"HTTP {response.status_code}")
        self.response = response


def _is_whole(response: httpx.Response) -> bool:
    """Whether the model finished. A stream says so in its last pieces."""
    if "event-stream" not in response.headers.get("content-type", ""):
        try:
            json.loads(response.content)
        except ValueError:
            return False
        return True
    for line in reversed(response.content.splitlines()):
        if not line.startswith(b"data:"):
            continue
        said = line[5:].strip()
        if said == b"[DONE]":
            return True
        try:
            piece = json.loads(said)
        except ValueError:
            return False  # Cut in the middle of a piece.
        choices = piece.get("choices") if isinstance(piece, dict) else None
        if choices:
            return bool(choices[0].get("finish_reason"))
        if isinstance(piece, dict) and piece.get("error"):
            return True  # Hermes reads it.
    return False


def _took(whole: httpx.Response) -> str:
    """How much went in and came out, in tokens, and how much of it he only thought. Google counts that in the total alone. Figures only, no words."""
    used: dict[str, Any] = {}
    try:
        lines = [line[5:] for line in whole.content.splitlines() if line.startswith(b"data:")] or [whole.content]
        for line in reversed(lines):
            if b'"usage"' in line and isinstance(found := json.loads(line).get("usage"), dict):
                used = found
                break
        asked, said, both = (int(used.get(name) or 0) for name in ("prompt_tokens", "completion_tokens", "total_tokens"))
    except (ValueError, TypeError, AttributeError):
        return ""
    if not used:
        return ""
    thought = max(both - asked - said, int((used.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0))
    return f"{asked} tokens in, {said} out, {thought} thought"


class Question:
    """What the requests of one agent have in common. Once one has got no answer, Hermes asks again on its own, and that would take as long once more."""

    lost: Exception | None = None


class ModelLine(httpx.BaseTransport):
    """In front of the connections that Hermes would have used."""

    def __init__(self, inner: httpx.BaseTransport, question: Question) -> None:
        self._inner, self._question = inner, question
        self._closed = False

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.method != "POST" or not request.url.path.endswith("/chat/completions"):
            return self._inner.handle_request(request)
        if self._question.lost:
            return _as_it_came(self._question.lost)
        asks, ends = request.read(), time.monotonic() + WITHIN_SECONDS
        try:
            whole = first_good(
                lambda _nth: self._ask(request, asks, ends), what="the model", late=LATE_SECONDS, within=WITHIN_SECONDS, most=MOST,
                may=lambda: not self._closed, again=lambda exc: not (isinstance(exc, Refused) and exc.response.status_code in NO_USE),
            )
            if took := _took(whole):
                log.info("the model: %s", took)
            return whole
        except Refused as exc:
            if exc.response.status_code not in NO_USE:  # The others Hermes may put another way, and that's a new question.
                self._question.lost = exc
            return exc.response
        except TimeoutError:
            self._question.lost = httpx.ReadTimeout("no answer in time", request=request)
        except Exception as exc:
            self._question.lost = exc
        raise self._question.lost

    def _ask(self, request: httpx.Request, asks: bytes, ends: float) -> httpx.Response:
        left = max(0.5, ends - time.monotonic())
        limits = {"connect": min(CONNECT_SECONDS, left), "read": left, "write": left, "pool": left}
        asked = httpx.Request(request.method, request.url, headers=request.headers, content=asks, extensions={**request.extensions, "timeout": limits})
        answer = self._inner.handle_request(asked)
        body = bytearray()
        try:
            for piece in answer.stream:
                body += piece
                if self._closed or time.monotonic() > ends:  # A piece now and then keeps the time limit for one away.
                    raise httpx.ReadTimeout("nobody waits for it any more", request=request)
        finally:
            answer.close()
        headers = [(name, value) for name, value in answer.headers.multi_items() if name.lower() not in ("content-length", "transfer-encoding")]
        whole = httpx.Response(answer.status_code, headers=headers, content=bytes(body))  # Unpacked, if it came packed.
        bare = [(name, value) for name, value in headers if name.lower() != "content-encoding"]
        whole = httpx.Response(answer.status_code, headers=bare, content=whole.content, request=request)
        if whole.status_code >= 400:
            raise Refused(whole)
        if not _is_whole(whole):
            raise BrokeOff("the answer broke off", request=request)
        return whole

    def close(self) -> None:
        """Of these connections nothing: they are everybody's."""
        self._closed = True


def _as_it_came(lost: Exception) -> httpx.Response:
    if isinstance(lost, Refused):
        return lost.response
    raise lost


def in_front(build: Callable[..., httpx.Client | None]) -> Callable[..., httpx.Client | None]:
    """For one agent: the clients that `build` makes for it, with this line in front of each."""
    question = Question()

    def built(*args: Any, **more: Any) -> httpx.Client | None:
        client = build(*args, **more)
        if client is not None:
            client._transport = ModelLine(client._transport, question)
            client._mounts = {pattern: inner and ModelLine(inner, question) for pattern, inner in client._mounts.items()}
        return client

    return built
