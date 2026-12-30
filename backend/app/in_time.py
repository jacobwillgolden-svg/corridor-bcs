"""How long a caller waits. All limits of one turn, from the moment the page says that they have stopped, which is 0.6 s after their last sound.

    0.0   they have stopped
    3.0   nothing of his answer is heard yet: he asks them for a moment, with a line that is kept, so it can't be late itself
    3.7   their words aren't written down: "I didn't catch that."
    6.6   the model hasn't answered: "I lost my thread."
    7.6   the voice hasn't begun: he says that it's on the screen, with a line that is kept

So nobody waits longer than 4 seconds for a word, or 9 for an answer or an honest line. docs/pauses.md draws all of it.
"""

from __future__ import annotations

import asyncio
import logging
import math
from typing import TYPE_CHECKING

from app import backup, gemini, lead, teller

if TYPE_CHECKING:
    from app.session import CallSession

log = logging.getLogger("corridor.in_time")

MOMENT_SECONDS = 3.0
ANSWER_SECONDS = 6.6
VOICE_SECONDS = 7.6
SHORT = 18  # Letters. When his answer is ready and only his voice isn't, it mustn't wait behind a long "one moment".
SHORTEST_SECONDS = 1.2  # For the voice to begin, however late it is. Mostly it needs 0.7.
# His voice doesn't come, and his words are on the screen. Never the same twice in a row.
READ_IT = ("My voice is stuck just now. It's on your screen.", "Still no voice for that one. Please read it on your screen.")


async def answer(session: CallSession, turn: lead.Turn) -> str:
    """What he says to all of it, or that he couldn't get it. Whatever still comes of the model after that finds the door shut: it has lost the call's
    tools. What code had sent by then is told."""
    thinking = asyncio.create_task(lead.answer(session, turn))
    try:
        while not thinking.done() and (left := _left(session, ANSWER_SECONDS)) > 0:
            await asyncio.wait({thinking}, timeout=left)
        if thinking.done():
            return thinking.result()
    finally:
        thinking.cancel()
    await asyncio.wait({thinking})
    if not thinking.cancelled() and not thinking.exception():
        return thinking.result()  # It came in that very moment.
    session._replace_agent()  # Waits for a tool that is at work just now, and shuts out all that come later.
    session.trace.note("failed", what="the model", error="no answer in time")
    log.warning("turn %s: no answer in %.1f s", session.turn_index, ANSWER_SECONDS)
    if backup.failed("no answer in time") or backup.gemini_out():
        await session._go_to_backup()
    if not session._just_sent() and (line := await _without_the_model(session, turn)):
        session.history, session.misses = list(turn.before), session.misses + 1
        return session._note_turn(turn.text, lead._with_the_warning(session, line))
    return await lead._without_him(session, turn.text, turn.before)


async def _without_the_model(session: CallSession, turn: lead.Turn) -> str:
    """What code can say by itself: a yes that didn't count is asked for again, and a transfer that is ready is read out. Only the rest of what they
    said has no answer."""
    if turn.two_versions:
        return lead.TWO_VERSIONS
    if line := lead._and_once_more(session, turn, ""):
        return line
    return await asyncio.to_thread(lead._ready_again, session) if session.policy.prepared and lead._this_turn(session, "prepare_transfer") else ""


def _left(session: CallSession, seconds: float) -> float:
    """Until so long after they stopped. While they are speaking it isn't his turn, so no time runs."""
    left = (session.speech_ended_at or 0.0) + seconds - session.clock()
    return max(0.5, left) if session.they_speak() else left


def late_voice(session: CallSession) -> float:
    """When a new line is asked for once more. After a "one moment" there's less time left, and so a little sooner."""
    return SHORTEST_SECONDS if session.leads and session.bridged_turn == session.turn_index else gemini.LATE_VOICE_SECONDS


def for_the_voice(session: CallSession, most: float) -> float:
    """How long a new line may take until it's heard."""
    if session.leads and session.thinking:
        return SHORTEST_SECONDS  # A "one moment" that isn't kept. His answer mustn't wait for it.
    if session.leads and session.first_sound_at == math.inf:  # They haven't heard a word of his answer.
        return max(SHORTEST_SECONDS, min(most, _left(session, VOICE_SECONDS)))
    return most


def until_a_moment(session: CallSession) -> float:
    return max(0.0, _left(session, MOMENT_SECONDS))


async def kept_moment(session: CallSession, most: int = 99) -> tuple[str, bytes]:
    """One of his "one moment", if any is kept, and each in its turn. `most` letters: the longer ones are left out."""
    for _ in lead.BRIDGES:
        line = lead.bridge(session)
        if len(teller.heard(line)) <= most and (sound := await _kept(session, line)):
            return line, sound
    return "", b""


async def kept_like(session: CallSession, moment: str) -> tuple[str, bool]:
    """This one, or if it isn't kept another one that is, and whether it is kept. If none is, this one is made, as before."""
    if await _kept(session, moment):
        return moment, True
    other, _ = await kept_moment(session)
    return other or moment, bool(other)


async def read_it(session: CallSession) -> bytes:
    """His voice hangs, and his words are on the screen. He says so, not twice in the same words."""
    if not (session.leads and session.stuck):
        return b""
    session.stuck, session.unvoiced = False, session.unvoiced + 1
    return await _kept(session, READ_IT[(session.unvoiced - 1) % len(READ_IT)])


async def _kept(session: CallSession, line: str) -> bytes:
    if not (session.google_voice and session.live and session.sound):
        return b""
    return await asyncio.to_thread(gemini.kept, teller.heard(line), session.voice_model) or b""
