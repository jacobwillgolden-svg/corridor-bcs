"""A voice that breaks off. Now and then a stream of speech stalls, fails, or ends in the middle of a line and says that it's finished.
He takes the line up again from the sentence he was in, and a line cut short is never kept, or every later caller would hear it like that."""

from __future__ import annotations

import array
import asyncio
import contextlib
import logging
import re
import time
from collections.abc import Callable, Iterator

log = logging.getLogger("corridor.voice")

BYTES_A_SECOND = 24_000 * 2
LETTERS_A_SECOND = 13.5  # A little slower than he speaks, so he rather says a sentence twice than leaves one out.
TOO_FAST = 25.0  # Letters a second. Nobody reads like that: some of the line is missing.
IN_A_HURRY = 32.0  # But a short line has hardly a pause in it. On real calls "Still with you, one moment." took 0.9 s, on both tries.
SHORT = 80  # Letters.
QUICK = 28.0  # Letters a second. An answer read as fast as this may be all there, and saying its last sentence twice is worse than letting it go.
_READ_BACK = re.compile(r"\bplease confirm\b|\bshall i\b", re.IGNORECASE)
_EXACT = re.compile(  # Also what is left of a read-back that he takes up again: a yes may hang on its last word.
    r"\bplease confirm\b|\bshall i (?:send|swap) it\b|\bcan't be called back\b|\bfrom your (?:bank|balance)\b|\b(?:dollars?|cents?|percent|hundred|thousand|million|point|minutes?|hours?|days?)\b", re.IGNORECASE
)
QUIET = 0.1  # Of how loud he is at most, 20 decibels less.
FRAME = 480  # Samples.
LOOKS = 24_000 / FRAME  # A second.
PAUSE = 6  # Looks. The "t" in the middle of a word is shorter.
BARELY = 0.4  # Seconds. As good as nothing.
STOP = 0.24  # Seconds. In 22 recordings of his he paused for 0.5 or more at a full stop. A comma can be as long, so what comes after it is measured too.
LAST_PACE = (7.0, 50.0)  # Letters a second in a last sentence, at least and at most. "Who's calling?" took 0.3 s.
PIECE = BYTES_A_SECOND // 5  # A line that was made before is here in one piece of 300 KB. Nobody waits for the whole of it, and no pong waits behind it.
FIRST_SOUND_SECONDS = 4.0  # For a new line, at most. By then two requests for it have been late, and what he says is on the screen.


def seconds(sound: bytes | int) -> float:
    return (sound if isinstance(sound, int) else len(sound)) / BYTES_A_SECOND


def whole(read: str, sound: bytes | int) -> bool:
    """Whether there's enough sound for a line, as the voice reads it out. A short one may be quicker if it can be heard that it's all there: it
    ends in silence, and has a pause for each full stop. Not with a transfer or a figure in it. There a yes may hang on the last word."""
    enough = seconds(sound) >= len(read) / TOO_FAST
    if enough or isinstance(sound, int) or len(read) > SHORT or _EXACT.search(read):
        return enough
    ends, pauses = _to_its_end(sound)
    return seconds(sound) >= len(read) / IN_A_HURRY and ends and pauses >= len(re.findall(r"[.?!] ", read))


def as_good_as_whole(read: str, sound: bytes) -> bool:
    """An answer that was read a little too fast for `whole`, but sounds finished. It's heard once and not kept. Never a read-back: a yes hangs on it.
    Figures are long once they're spoken, so it may be as quick as a short line. But then there's none in its last part, which is all that could be missing."""
    ends, pauses = _to_its_end(sound)
    pace = QUICK if _EXACT.search(read[len(read) * 5 // 8 :]) else IN_A_HURRY
    return seconds(sound) >= len(read) / pace and ends and pauses >= len(re.findall(r"[.?!] ", read)) and has_its_last(read, sound) and not _READ_BACK.search(read)


def has_its_last(read: str, sound: bytes) -> bool:
    """Whether the last sentence can be heard: a stretch of sound of its own, about as long as it takes to say, behind a pause,
    and one more pause for each full stop before. The length of a line doesn't tell. He mostly reads 15 letters a second, so "Anything else?" can be
    missing from one that is long enough for `whole`."""
    *before, last = re.split(r"(?<=[.?!]) ", read)
    if not before:
        return True
    heard = _shape(sound).strip(".")
    slow, fast = LAST_PACE
    stops = [pause.span() for pause in re.finditer(rf"\.{{{round(STOP * LOOKS)},}}", heard)]
    rests = [(len(heard) - end) / LOOKS for start, end in stops if start / LOOKS >= len(" ".join(before)) / fast]
    return len(stops) >= len(before) and any(len(last) / fast <= rest <= len(last) / slow + 1 for rest in rests)


def _shape(sound: bytes) -> str:
    """An "x" for each look at which he speaks, and a "." for each at which it's quiet."""
    samples = array.array("h", sound[: len(sound) // 2 * 2])
    levels = [sum(map(abs, samples[at : at + FRAME : 8])) for at in range(0, len(samples) - FRAME + 1, FRAME)]
    loud = max(levels, default=0) * QUIET
    return "".join("x" if level > loud else "." for level in levels)


def _to_its_end(sound: bytes) -> tuple[bool, int]:
    """Whether it ends in silence, and how many pauses are in it."""
    heard = _shape(sound)
    return heard.endswith("..."), len(re.findall(rf"(?<=x)\.{{{PAUSE},}}(?=x)", heard))


def how_it_ends(sound: bytes) -> str:
    """For the log. With "in silence" it may have been whole after all, and the rule too strict."""
    ends, pauses = _to_its_end(sound)
    return f"it ends {'in silence' if ends else 'in the middle of a sound'}, with {pauses} pauses in it"


def rest_of(sentences: list[str], heard: float) -> list[str]:
    """What he still has to say if his voice broke off after so many seconds: from the start of the sentence he was in."""
    if heard < BARELY:
        return sentences
    letters = heard * LETTERS_A_SECOND
    for at, sentence in enumerate(sentences):
        letters -= len(sentence) + 1
        if letters < 0:
            return sentences[at:]
    return sentences[-1:]


class _Pieces:
    """What one request gives. A line that is being made is locked for everybody else. Somebody who lets go of it in the middle of a piece can't
    close it, because a thread is in it. So the thread does, as soon as it has that piece."""

    def __init__(self, pieces: Iterator[bytes]) -> None:
        self._pieces = pieces
        self._let_go = False

    def next(self) -> bytes | None:
        piece = next(self._pieces, None)
        if self._let_go:
            self.close()
        return piece

    def close(self) -> None:
        self._let_go = True
        with contextlib.suppress(ValueError, AttributeError):  # Still making a piece, or nothing that can be closed.
            self._pieces.close()


class Voice:
    """One line, piece by piece while it's being made. `ask` gives the pieces for a text. If they break off in the middle, it's asked
    once more for the rest. `patience`: so many seconds he waits for a piece at most, once he speaks, and `first` for his first sound."""

    def __init__(self, sentences: list[str], ask: Callable[[str], Iterator[bytes]], patience: float, first: float = FIRST_SOUND_SECONDS) -> None:
        self._sentences = sentences  # What he still has to say.
        self._ask = ask
        self._patience, self._first = patience, first
        self.broke_off = 0.0  # Seconds he had said by then.
        self._begin()

    def _begin(self) -> None:
        self._pieces = _Pieces(self._ask(self.unsaid))
        self._here = b""  # Not handed on yet.
        self._came, self._since = 0, 0.0

    @property
    def unsaid(self) -> str:
        """The line, or what he still had to say when he began again."""
        return " ".join(self._sentences)

    def _waits(self) -> float:
        """The next piece may take as long as there's something left to play, and a second more."""
        if not self._came:
            return self._first
        return min(self._patience, max(1.5, seconds(self._came) - (time.monotonic() - self._since) + 1.0))

    async def next(self) -> bytes | None:
        """The next piece, or nothing once that was all. Raises what broke it if there's no going on."""
        while not self._here:
            try:
                async with asyncio.timeout(self._waits()):
                    piece = await asyncio.to_thread(self._pieces.next)
            except Exception as exc:
                if self.broke_off or seconds(self._came) < BARELY:
                    raise
                self.close()
                self.broke_off = round(seconds(self._came), 1)
                self._sentences = rest_of(self._sentences, seconds(self._came))
                log.warning("his voice broke off after %.1f s (%s), so he says the last %d letters again", self.broke_off, type(exc).__name__, len(self.unsaid))
                self._begin()
                continue
            if piece is None:
                return None
            self._since = self._since or time.monotonic()
            self._came += len(piece)
            self._here = piece
        await asyncio.sleep(0)  # The other calls get their turn.
        piece, self._here = self._here[:PIECE], self._here[PIECE:]
        return piece

    def close(self) -> None:
        self._pieces.close()
