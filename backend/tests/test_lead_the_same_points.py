"""What three tests of the script's calls are there for, asked of the calls that the model leads. He takes in what they say while he thinks, so the
steps in between differ there: these ask for what the caller gets, and for the money."""

import asyncio
import time

import pytest

from app import lead
from app.fake_gemini import demo_handler, last_user_text, start_fake
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_loud_room import _waiting_for_a_yes, ear  # noqa: F401
from tests.test_whole_lines import SCRAP, SEND, _asked_what, _at_the_read_back, _speaks_on, _until

pytestmark = pytest.mark.skipif(not lead.ON, reason="only when the model leads")


async def test_a_songs_yeah_after_a_question_sends_nothing_and_the_question_is_answered(google, ear):  # noqa: F811
    question = "How long does it take?"
    start_fake().reset(lambda body: {"content": "It takes about two minutes. Shall I send it?"} if question in last_user_text(body) else demo_handler(body))
    caller = await _waiting_for_a_yes()
    think = caller.session._run_hermes
    caller.session._run_hermes = lambda text, live: time.sleep(1) or think(text, live)
    ear[:] = ["Yeah.", "Yeah."]
    for message in ({"type": "text", "text": question}, {"type": "audio", "pcm": b"\x00\x10" * 12_000}):
        await caller.transport.inbox.put(message)
    await asyncio.sleep(0.2)
    await caller.transport.inbox.put({"type": "speech_end"})
    caller.turns += 1
    await _until(lambda: len(caller.seen("turn")) >= caller.turns)
    assert "about two minutes" in " ".join(event["text"] for event in caller.seen("agent")[-3:])
    await caller.transport.inbox.put({"type": "played"})
    await asyncio.sleep(0.5)
    assert not caller.session.state.transfers()
    caller.turns = len(caller.seen("turn"))
    await caller.says("Yes, send it.")
    assert len(caller.session.state.transfers()) == 1
    await caller.hang_up()


async def test_a_yes_over_the_line_before_sends_nothing_that_is_read_out_after_it(google, monkeypatch):  # noqa: F811
    caller = await _asked_what()
    monkeypatch.setattr("app.session.transcribe", lambda pcm, live=False: time.sleep(1.5) or "Yes.")
    _speaks_on(caller)
    for message in (SCRAP, {"type": "speech_end", "left": 1.0}):
        await caller.transport.inbox.put(message)
    await asyncio.sleep(0.2)
    turns = len(caller.seen("turn"))
    for message in ({"type": "played"}, {"type": "text", "text": SEND}):
        await caller.transport.inbox.put(message)
    await _until(lambda: len(caller.seen("turn")) > turns and caller.seen("agent")[-1]["text"].endswith("Shall I send it?"))
    await caller.transport.inbox.put({"type": "played"})
    await asyncio.sleep(2.5)
    assert not caller.session.state.transfers() and not any(event["yes"] for event in caller.seen("carry_on"))
    caller.turns = len(caller.seen("turn"))
    await caller.says("Yes, send it.")
    assert len(caller.session.state.transfers()) == 1
    await caller.hang_up()


async def test_a_no_right_behind_two_yeses_sends_nothing(google):  # noqa: F811
    caller = await _at_the_read_back()
    for message in ({"type": "played"}, *({"type": "text", "text": words} for words in ("Yes, send it.", "Yes.", "No, wait."))):
        await caller.transport.inbox.put(message)
    await _until(lambda: "wait" in str(caller.seen("you")), 12)
    await asyncio.sleep(2)
    assert not caller.session.state.transfers()
    await caller.hang_up()
