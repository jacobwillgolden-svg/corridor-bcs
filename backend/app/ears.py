"""Speech to text while the caller is still speaking, so his words are there about 0.3 s after he stops, not 1.1 s."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import time

from websockets.asyncio.client import ClientConnection, connect
from websockets.protocol import State

from app import tls
from app.config import EARS_SECONDS, EARS_URL, GEMINI_API_KEY, LISTEN_MODEL, STT_VOCABULARY

log = logging.getLogger("corridor.ears")

# Google doesn't promise that the last words come before its "complete", and "Yes. No, wait." must not be read as "Yes."
LATE_SECONDS = 0.15
LATE_YES_SECONDS = 0.4
REOPEN_SECONDS = 4
FREE_SECONDS = 0.5  # So long the next words wait for the line. Mostly the last ones are there in a moment, and it's free.
WORD_SECONDS = 0.5  # So long after Google has had all of a sound, a word in it would have come.


class Mixed(Exception):
    """Words of two sentences on one line."""


class Sound(asyncio.Queue):
    """What he says in one go, as it comes in, and how far Google is with it."""

    def __init__(self) -> None:
        super().__init__()
        self.late = LATE_SECONDS
        self.steps: list[tuple[str, float]] = []  # What the line was doing, and since when. For the log.
        self.all_since: float | None = None  # Google has had all of it since then.
        self.some = False  # Some of the words have come,
        self.hint = False  # or something that may become one.
        self.noise = False  # There were none in it.
        self.missed = False  # Google said nothing in time, and that counts against the line.

    def came(self) -> bool | None:
        """Whether a word has come. None: nobody can tell, because Google hasn't had all of it for long enough."""
        if self.some or self.hint:
            return True
        return False if self.all_since is not None and time.monotonic() - self.all_since >= WORD_SECONDS else None

    def slow(self) -> str:
        """"connecting 0.3 s, setting up 1.2 s, no words had come": how long each step took, and never what was said."""
        ends = [since for _, since in self.steps[1:]] + [time.monotonic()]
        took = [f"{step} {end - since:.1f} s" for (step, since), end in zip(self.steps, ends)]
        return ", ".join([*took, "some words had come" if self.some else "no words had come"])


def _at(steps: list[tuple[str, float]], step: str) -> None:
    steps.append((step, time.monotonic()))


class Ears:
    """One line for the whole call. While he speaks it belongs to what he says then and to nothing else, and if he speaks again before those
    words are there, that gets another one. If anything goes wrong the recording is still there, and is sent in one piece."""

    def __init__(self) -> None:
        self._line: ClientConnection | None = None  # Open, and free.
        self._lines: set[ClientConnection] = set()  # All that are open.
        self._owes: set[ClientConnection] = set()  # Those on which the "turnComplete" of the last sentence is still to come.
        self.sound = Sound()  # What he is saying, or said last.
        self._words: asyncio.Task[str] | None = None
        self._ended: tuple[asyncio.Task[str] | None, Sound] | None = None  # He has stopped, and nobody has asked for the words yet.
        self._before: asyncio.Task[str] | None = None
        self._timeouts = 0
        self._reopening: asyncio.Task[None] | None = None
        self._reopens: list[tuple[str, float]] = []  # How far that is.
        self._closed = False

    def hear(self, pcm: bytes) -> None:
        if not EARS_URL:
            return
        if self._words is None:
            self.sound = Sound()
            if self._timeouts >= 2:
                return
            self._closed = False
            self._words = asyncio.create_task(self._listen(self.sound, self._before))
        self.sound.put_nowait(pcm)

    def stop(self) -> Sound:
        """He has stopped. Said at once, or what he says next would be taken for more of it."""
        if self._words:
            self.sound.put_nowait(None)
            self._before = self._words
        self._ended, self._words = (self._words, self.sound), None
        return self.sound

    async def words(self, may_send_money: bool = False) -> str | None:
        """What he said, now that he has stopped. None when it isn't known, and the recording has to be sent."""
        if self._ended is None:
            self.stop()
        assert self._ended
        (words, sound), self._ended = self._ended, None
        sound.late = LATE_YES_SECONDS if may_send_money else LATE_SECONDS
        if words is None:
            # After two timeouts use the full recording immediately for one utterance.
            # Once it's complete, try streaming again on the next one.
            self._timeouts = 0
            return None
        try:
            text = await asyncio.wait_for(words, timeout=EARS_SECONDS)
            self._timeouts = 0
            log.info("streaming speech to text: %s", sound.slow())
            return text
        except Exception as exc:
            sound.missed = isinstance(exc, TimeoutError) and not sound.noise
            self._timeouts = self._timeouts + sound.missed if isinstance(exc, TimeoutError) else 0
            log.warning("streaming speech to text failed: %s, %s", type(exc).__name__, sound.slow())
            if isinstance(exc, (TimeoutError, Mixed)):
                self._open_again()
            return None

    def was_a_noise(self, sound: Sound) -> None:
        """Google may have nothing to say to that. Its silence says nothing about the line."""
        if sound.missed:
            self._timeouts = max(0, self._timeouts - 1)
        sound.noise, sound.missed = True, False

    def forget(self) -> None:
        """It was only a noise, or too long. Its line goes with it, so there has to be a new one."""
        words, self._words = self._words, None
        if words:
            words.add_done_callback(lambda _: self._open_again())
            words.cancel()

    def close(self) -> None:
        self._closed = True
        self.forget()
        if self._reopening:
            self._reopening.cancel()
        for line in list(self._lines):
            self._hang_up(line)

    def _hang_up(self, line: ClientConnection) -> None:
        self._lines.discard(line)
        self._owes.discard(line)
        if self._line is line:
            self._line = None
        line.transport.abort()

    async def _listen(self, sound: Sound, before: asyncio.Task[str] | None) -> str:
        line = heard = None
        try:
            line = await self._take(sound, before)
            with contextlib.suppress(TimeoutError):
                while True:  # Whatever still came for the last time he spoke isn't part of this.
                    if (json.loads(await asyncio.wait_for(line.recv(), 0.01)).get("serverContent") or {}).get("turnComplete"):
                        self._owes.discard(line)
            await line.send(json.dumps({"realtimeInput": {"activityStart": {}}}))
            heard = asyncio.create_task(self._until_final(line, sound))
            _at(sound.steps, "while he spoke")
            while (pcm := await sound.get()) is not None:
                audio = {"data": base64.b64encode(pcm).decode("ascii"), "mimeType": "audio/pcm;rate=16000"}
                await line.send(json.dumps({"realtimeInput": {"audio": audio}}))
            sound.all_since = time.monotonic()
            await line.send(json.dumps({"realtimeInput": {"activityEnd": {}}}))
            _at(sound.steps, "waiting for Google")
            words = await heard
        except BaseException:
            if heard:
                heard.cancel()
            if line:
                self._hang_up(line)  # Or its late words would be taken for the next ones.
            raise
        self._free(line)
        return words

    async def _take(self, sound: Sound, before: asyncio.Task[str] | None) -> ClientConnection:
        """A line for what he says now, and for that alone. When Google had said nothing for 1.5 s, the next words and the mending of the line used
        to open one each, and then both read from the same one."""
        if before:
            await asyncio.wait([before], timeout=FREE_SECONDS)
        if self._reopening and self._opens():
            sound.steps = self._reopens
            await asyncio.wait([self._reopening])
        line, self._line = self._line, None
        if line and line.state is State.OPEN:
            return line
        if line:
            self._lines.discard(line)
        return await self._open(sound.steps)

    def _free(self, line: ClientConnection) -> None:
        if self._closed or self._line:
            self._hang_up(line)
        else:
            self._line = line

    def _opens(self) -> bool:
        return self._reopening is not None and not self._reopening.done()

    def _open_again(self) -> None:
        """At once, so the next thing he says doesn't wait for a new line. Unless he has said it by now, and has one."""
        if not (self._closed or self._opens() or self._lines or self._words):
            self._reopens = []
            self._reopening = asyncio.create_task(self._reopen())

    async def _reopen(self) -> None:
        with contextlib.suppress(Exception):
            async with asyncio.timeout(REOPEN_SECONDS):
                self._free(await self._open(self._reopens))

    async def _open(self, steps: list[tuple[str, float]]) -> ClientConnection:
        _at(steps, "connecting")
        line = await connect(
            EARS_URL, ssl=tls.for_url(EARS_URL), additional_headers={"x-goog-api-key": GEMINI_API_KEY}, open_timeout=3, close_timeout=1, max_size=2**20
        )
        self._lines.add(line)
        setup = {
            "model": f"models/{LISTEN_MODEL}",
            "generationConfig": {"responseModalities": ["TEXT"]},
            "inputAudioTranscription": {"languageCodes": ["en-US"], "customVocabulary": STT_VOCABULARY},
            # The browser says when he starts and stops.
            "realtimeInputConfig": {"automaticActivityDetection": {"disabled": True}},
        }
        try:
            _at(steps, "setting up")
            await line.send(json.dumps({"setup": setup}))
            while "setupComplete" not in json.loads(await line.recv()):
                pass
        except BaseException:
            self._hang_up(line)
            raise
        return line

    async def _until_final(self, line: ClientConnection, sound: Sound) -> str:
        words, until, now, owed = "", None, asyncio.get_running_loop().time, line in self._owes
        while True:
            try:
                message = await asyncio.wait_for(line.recv(), None if until is None else until - now())
            except TimeoutError:
                return words
            said = json.loads(message).get("serverContent") or {}
            words += str((said.get("inputTranscription") or {}).get("text") or "")
            sound.some = bool(words)
            sound.hint = sound.hint or bool((said.get("interimInputTranscription") or {}).get("text"))
            done, last = said.get("generationComplete"), said.get("turnComplete")
            of_before = owed and last and not done  # That one comes first, and alone.
            if last:
                owed = False
                self._owes.discard(line)
            elif done:
                self._owes.add(line)
            if until is None and (done or last):
                # He is still speaking, or it was still to come, so that's the end of what he said before. It used to end this as well, without a
                # word: the money went out on "Yes, send it.", over a "No, wait!" right behind it.
                if sound.all_since is None or of_before:
                    if words:
                        raise Mixed  # From before, or from now? The recording knows.
                    continue
                until = now() + sound.late
