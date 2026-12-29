"""One question, asked again when the answer is clearly late. The first good answer counts, and nobody hears of the other.

Only for a single request that changes nothing here: words for a recording, one answer of the model's before any tool of it is run, a line for the
voice. What moves money comes after that, once, and never in here.
"""

from __future__ import annotations

import logging
import math
import queue
import threading
import time
from collections.abc import Callable
from typing import Any, TypeVar

log = logging.getLogger("corridor.twice")

Found = TypeVar("Found")


def first_good(
    ask: Callable[[int], Found],
    *,
    what: str,
    late: float,
    within: float,
    most: int = 2,
    again: Callable[[BaseException], bool] = lambda exc: True,
    may: Callable[[], bool] = lambda: True,
    drop: Callable[[Found], Any] = lambda found: None,
) -> Found:
    """What `ask(0)` finds, or `ask(1)`, whichever is there first. The next one starts after `late` seconds without an answer, or as soon as only
    late ones are left because one has failed. Not if `again` says that asking again is no use, or `may` that there's nothing left to ask with.
    After `within` seconds nobody waits any longer. An answer that comes too late goes to `drop`, so that what it holds is closed.

    A thread that hangs can't be stopped. It ends with the time limit of its own request."""
    answers: queue.SimpleQueue[tuple[int, Found | None, BaseException | None]] = queue.SimpleQueue()
    deciding, decided = threading.Lock(), False
    began = time.monotonic()
    ends, asked, first_error = began + within, 0, None
    open_since: dict[int, float] = {}  # Those that have neither answered nor failed.

    def run(nth: int) -> None:
        found, error = None, None
        try:
            found = ask(nth)
        except BaseException as exc:
            error = exc
        with deciding:
            if not decided:
                return answers.put((nth, found, error))
        if error is None:
            drop(found)

    def begin() -> None:
        nonlocal asked
        open_since[asked] = time.monotonic()
        threading.Thread(target=run, args=(asked,), name=f"{what}-{asked}", daemon=True).start()
        asked += 1

    def over() -> None:
        """From here on, what still comes is dropped. So is what came in the same moment as the one that counts."""
        nonlocal decided
        with deciding:
            decided = True
        while not answers.empty():
            _, found, error = answers.get()
            if error is None:
                drop(found)

    begin()
    try:
        while True:
            next_at = max(open_since.values()) + late if open_since else -math.inf  # Of those that are open the youngest may still come in time.
            if asked < most and time.monotonic() >= next_at:
                if may():
                    begin()
                    continue
                most = asked
            if not open_since:
                raise first_error or TimeoutError(what)
            until = min(ends, next_at) if asked < most else ends
            try:
                nth, found, error = answers.get(timeout=max(0.0, until - time.monotonic()))
            except queue.Empty:
                if time.monotonic() >= ends:
                    raise first_error or TimeoutError(f"{what}: no answer in {within:.1f} s") from None
                continue
            del open_since[nth]
            if error is None:
                if asked > 1:
                    log.info("%s: asked %d times, and no. %d answered after %.1f s", what, asked, nth + 1, time.monotonic() - began)
                return found
            first_error = first_error or error
            if not again(error):
                raise error
    finally:
        over()
