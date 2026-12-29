"""A stand-in for Google on a bad day: speech to text (the line that listens while somebody speaks, and the whole recording), the model and the voice.

It answers as fast as the real one mostly does, or as badly as it is told to: it hangs, comes late, breaks off in the middle or refuses. It asks
nobody and costs nothing. Every number a caller waits for is drawn from `seed`, so two versions of the desk have the same day.
"""

from __future__ import annotations

import array
import asyncio
import base64
import functools
import json
import math
import random
import re
import time
import zlib
from collections import Counter

FAULTS = ("hang", "late", "break", "refuse")
SERVICES = ("hearing", "model", "voice")
RATE = 24_000
LETTERS_A_SECOND = 15.0
MARK = array.array("h", [21931, -21931, 17321, -17321]).tobytes()  # In a recording: here stands which line it is.

# Seconds: the middle one, and how far they spread (the sigma of a lognormal). Hearing and the voice are what the notes in backend/app say of
# real calls, and with the model as it is here half the answers are there after 2.2 s, as on real calls.
WORDS = (0.28, 0.25)  # After the end of a sentence, on the line that listens.
RECORDING = (0.9, 0.3)  # A whole recording written down.
ANSWER = (1.05, 0.4)  # One request to the model.
FIRST_SOUND = (0.7, 0.35)  # Of a new line.
FASTER = 4.0  # The voice makes sound so many times faster than it's played.
LATE = (5.0, 8.0)  # What comes late comes so much later.


@functools.lru_cache(maxsize=200)
def speech(text: str) -> bytes:
    """Sound as long as somebody takes to read it, with a pause at each full stop and silence at the end. Each line has a tune of its own, so that
    whoever hears it knows which one it is."""
    sound, tune = array.array("h"), 1 + zlib.crc32(text.encode()) % 5000
    for sentence in re.split(r"(?<=[.?!])\s+", text.strip()):
        count = int(RATE * max(0.4, len(sentence) / LETTERS_A_SECOND))
        step = 2 * math.pi * 170 / RATE
        period = [int(7000 * math.sin(step * at)) for at in range(int(RATE / 170))]
        period[1] = tune
        sound.extend((period * (count // len(period) + 1))[:count])
        sound.extend([0] * int(RATE * 0.2))
    return sound.tobytes()


def recording(number: int, seconds: float) -> bytes:
    """What the microphone sends of a caller's line: a hum, with the number of the line in it."""
    body = array.array("h", [int(5000 * math.sin(at / 13)) for at in range(int(16_000 * seconds))]).tobytes()
    return body[:3200] + MARK + array.array("h", [number]).tobytes() + body[3200:]


class Google:
    """An ASGI app. `lines` are the caller's, by number, and `answers` what the model does with each: a list of steps, a text or a tool."""

    def __init__(self, lines: list[str], answers: dict[str, list], seed: int = 1) -> None:
        self.lines, self.answers = lines, answers
        self.seed = seed
        self.bad: dict[str, tuple[str, str]] = {}  # By service: the fault, and "once" (the first request of a turn), "second", "always", or a share such as "0.2".
        self.turn = 0
        self.asked: Counter[str] = Counter()  # All requests, by kind.
        self.now: Counter[tuple[int, str]] = Counter()  # And by turn and service.
        self.log: list[tuple[float, int, str, str]] = []

    # ---- What kind of day it is ----

    def _luck(self, *what) -> random.Random:
        return random.Random("/".join(map(str, (self.seed, *what))))

    def takes(self, service: str, spread: tuple[float, float], *what) -> float:
        return spread[0] * math.exp(spread[1] * self._luck("takes", service, self.turn, *what).gauss(0, 1))

    def fault(self, service: str, kind: str) -> str:
        """What goes wrong with this request, if anything does."""
        nth = self.now[self.turn, service]
        self.now[self.turn, service] += 1
        self.asked[kind] += 1
        fault, when = self.bad.get(service, ("", ""))
        if fault == "any":
            fault = self._luck("which", service, self.turn, nth).choice(FAULTS)
        if when in ("once", "second"):
            fault = fault if nth == (when == "second") else ""
        elif when not in ("always", ""):
            fault = fault if self._luck("whether", service, self.turn, nth).random() < float(when) else ""
        self.log.append((time.monotonic(), self.turn, kind, fault))
        return fault

    def lateness(self, service: str) -> float:
        return self._luck("late", service, self.turn, self.now[self.turn, service]).uniform(*LATE)

    # ---- The server ----

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            while True:
                kind = (await receive())["type"]
                await send({"type": f"{kind}.complete"})
                if kind == "lifespan.shutdown":
                    return
        if scope["type"] == "websocket":
            return await self._listens(receive, send)
        body = b""
        while True:
            part = await receive()
            body += part.get("body", b"")
            if not part.get("more_body"):
                break
        path, gone = scope["path"], asyncio.create_task(self._gone(receive))
        work = asyncio.create_task(self._answer(path, json.loads(body or b"{}"), send))
        await asyncio.wait({work, gone}, return_when=asyncio.FIRST_COMPLETED)
        gone.cancel()
        if not work.done():
            work.cancel()
            return
        work.result()

    @staticmethod
    async def _gone(receive) -> None:
        while (await receive())["type"] != "http.disconnect":
            pass

    async def _answer(self, path: str, body: dict, send) -> None:
        if path.endswith("/interactions"):
            await self._in_one(send, "hearing", "recording", self.takes("hearing", RECORDING, "whole"),
                               {"steps": [{"content": [{"type": "text", "text": self._said(base64.b64decode(body["input"][0]["data"]))}]}]})
        elif path.endswith("/chat/completions"):
            await self._writes(body, send)
        elif "streamGenerateContent" in path:
            await self._speaks(body, send)
        elif "AUDIO" in ((body.get("generationConfig") or {}).get("responseModalities") or []):
            text = body["contents"][0]["parts"][0]["text"]
            took = self.takes("voice", FIRST_SOUND, "whole") + len(text) / LETTERS_A_SECOND / FASTER
            await self._in_one(send, "voice", "voice, whole", took, _sound(speech(text)))
        else:
            heard = self._said(base64.b64decode(body["contents"][0]["parts"][1]["inlineData"]["data"]))
            await self._in_one(send, "hearing", "second ear", self.takes("hearing", RECORDING, "second"), {"candidates": [{"content": {"parts": [{"text": heard}]}}]})

    def _said(self, sound: bytes) -> str:
        at = sound.find(MARK)
        return self.lines[array.array("h", sound[at + len(MARK) :][:2])[0]] if at >= 0 else ""

    async def _in_one(self, send, service: str, kind: str, took: float, answer: dict) -> None:
        """An answer that comes in one piece."""
        fault = self.fault(service, kind)
        if fault == "hang":
            await asyncio.Event().wait()
        if fault == "refuse":
            return await _refuse(send)
        await asyncio.sleep(took + (self.lateness(service) if fault == "late" else 0))
        data = json.dumps(answer).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": data[: len(data) // 2], "more_body": True})
        if fault == "break":
            raise ConnectionAbortedError("it breaks off")
        await send({"type": "http.response.body", "body": data[len(data) // 2 :]})

    async def _writes(self, body: dict, send) -> None:
        """The model, piece by piece."""
        fault = self.fault("model", "model")
        took = self.takes("model", ANSWER, self.now[self.turn, "model"])
        if fault == "refuse":
            return await _refuse(send)
        if fault == "hang":
            await asyncio.Event().wait()
        await asyncio.sleep(took * 0.7 + (self.lateness("model") if fault == "late" else 0))
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/event-stream")]})
        pieces = list(_pieces(self._step(body)))
        for at, piece in enumerate(pieces):
            if fault == "break" and at >= len(pieces) // 2:
                raise ConnectionAbortedError("it breaks off")
            await send({"type": "http.response.body", "body": b"data: " + json.dumps(piece).encode() + b"\n\n", "more_body": True})
            await asyncio.sleep(took * 0.3 / len(pieces))
        await send({"type": "http.response.body", "body": b"data: [DONE]\n\n"})

    def _step(self, body: dict) -> dict:
        """What he does about the last thing they said, one step for each request that comes after a tool."""
        messages = body.get("messages") or []
        last = max((at for at, one in enumerate(messages) if one.get("role") == "user"), default=0)
        said = str(messages[last].get("content") or "") if messages else ""
        done = sum(one.get("role") == "tool" for one in messages[last:])
        steps = next((steps for words, steps in self.answers.items() if words in said), ["Sure."])
        step = steps[min(done, len(steps) - 1)]
        return {"content": step} if isinstance(step, str) else step

    async def _speaks(self, body: dict, send) -> None:
        """The voice, piece by piece."""
        fault = self.fault("voice", "voice")
        if fault == "refuse":
            return await _refuse(send)
        if fault == "hang":
            await asyncio.Event().wait()
        text = body["contents"][0]["parts"][0]["text"]
        await asyncio.sleep(self.takes("voice", FIRST_SOUND, text) + (self.lateness("voice") if fault == "late" else 0))
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/event-stream")]})
        sound, size = speech(text), RATE * 2 * 2 // 5
        for at in range(0, len(sound), size):
            if fault == "break" and at >= len(sound) // 2:
                raise ConnectionAbortedError("it breaks off")
            piece = sound[at : at + size]
            await send({"type": "http.response.body", "body": b"data: " + json.dumps(_sound(piece)).encode() + b"\n\n", "more_body": True})
            await asyncio.sleep(len(piece) / 2 / RATE / FASTER)
        await send({"type": "http.response.body", "body": b""})

    async def _listens(self, receive, send) -> None:
        """The line that writes down what is said while it's being said."""
        await receive()
        fault, first, heard = "", True, b""
        if (self.bad.get("hearing") or ("",))[0] == "refuse" and self.bad["hearing"][1] == "always":
            self.asked["line"] += 1
            return await send({"type": "websocket.close", "code": 1011})
        await send({"type": "websocket.accept"})
        while True:
            message = await receive()
            if message["type"] == "websocket.disconnect":
                return
            said = json.loads(message.get("text") or message.get("bytes") or b"{}")
            if "setup" in said:
                await asyncio.sleep(0.15)
                await send({"type": "websocket.send", "text": '{"setupComplete": {}}'})
                continue
            now = said.get("realtimeInput") or {}
            if "activityStart" in now:
                fault, first, heard = self.fault("hearing", "line"), True, b""
            if "audio" in now:
                heard += base64.b64decode(now["audio"]["data"])
                if first and not fault and len(heard) > 32_000:
                    first = False
                    await send({"type": "websocket.send", "text": json.dumps({"serverContent": {"interimInputTranscription": {"text": self._said(heard).split(" ")[0]}}})})
            if fault in ("break", "refuse") and heard:
                return await send({"type": "websocket.close", "code": 1011})
            if "activityEnd" in now:
                if fault == "hang":
                    continue
                await asyncio.sleep(self.takes("hearing", WORDS, "line") + (self.lateness("hearing") if fault == "late" else 0))
                for content in ({"inputTranscription": {"text": self._said(heard)}}, {"generationComplete": True}, {"turnComplete": True}):
                    await send({"type": "websocket.send", "text": json.dumps({"serverContent": content})})


async def _refuse(send) -> None:
    data = b'{"error": {"code": 503, "status": "UNAVAILABLE", "message": "The model is overloaded. Please try again later."}}'
    await send({"type": "http.response.start", "status": 503, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode())]})
    await send({"type": "http.response.body", "body": data})


def _sound(pcm: bytes) -> dict:
    return {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "audio/L16;rate=24000", "data": base64.b64encode(pcm).decode()}}]}}]}


def _pieces(step: dict):
    base = {"id": "a", "object": "chat.completion.chunk", "created": 1, "model": "stand-in"}
    words = re.findall(r"\S+\s*", step.get("content") or "")
    for at, word in enumerate(words):
        yield {**base, "choices": [{"index": 0, "delta": {**({"role": "assistant"} if not at else {}), "content": word}, "finish_reason": None}]}
    for at, call in enumerate(step.get("tool_calls") or []):
        function = {"name": call["name"], "arguments": json.dumps(call["arguments"])}
        yield {**base, "choices": [{"index": 0, "delta": {"role": "assistant", "tool_calls": [{"index": at, "id": f"call_{random.getrandbits(40):x}", "type": "function", "function": function}]}, "finish_reason": None}]}
    yield {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if step.get("tool_calls") else "stop"}],
           "usage": {"prompt_tokens": 900, "completion_tokens": 40, "total_tokens": 940}}
