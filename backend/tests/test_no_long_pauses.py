"""Nobody waits longer than 4 seconds for a word, or 9 for an answer or an honest line. With the model in the lead: `AGENT_LEADS=1`.

The limits are the real ones where a test can wait for them, and shorter where many of them are waited for. tools/bad_day measures all of it on the
real server.
"""

import asyncio
import time
import zlib
from collections import OrderedDict

import pytest

from app import backup, gemini, hermes_runtime, in_time, lead, limits, stock
from app.calls import run_payment_tool
from app.config import MISHEARD, SENT_PLAINLY
from app.teller import heard
from tests.test_backup import google  # noqa: F401  (google is a fixture)
from tests.test_lead import ID, READ_BACK, SEND, WISH, _puts, _quiet, _until, call, last, model, sent, slowly, tool  # noqa: F401

pytestmark = pytest.mark.skipif(not lead.ON, reason="AGENT_LEADS is off")

SOUND = {"type": "audio", "pcm": b"\x00\x10" * 12_000}
BYE = {"type": "speech_end"}


def _sound(line):
    """As long as it takes to read, and not the same for two lines. As he says it, which with TELLER_WORDS isn't as it stands here."""
    line = heard(line)
    tune = zlib.crc32(line.encode())
    return bytes([tune % 250 + 1, tune // 250 % 100 + 1]) * (24_000 * len(line) // 15)


@pytest.fixture
def kept(monkeypatch):
    """What he says in place of silence was made on an earlier day."""
    lines = OrderedDict((heard(line), _sound(line)) for line in (lead.HELLO, *stock.IN_TIME, MISHEARD))
    monkeypatch.setattr(gemini, "_spoken", lines)
    monkeypatch.setattr(gemini, "_KEEP", 200)
    return lines


def _heard(caller, *lines):
    """Which of these were heard, in their order."""
    all_of_it, found = b"".join(caller.transport.audio), []
    for line in lines:
        at = all_of_it.find(_sound(line))
        if at >= 0:
            found.append((at, line))
    return [line for _, line in sorted(found)]


def _moments(caller):
    return _heard(caller, *lead.BRIDGES)


@pytest.fixture
def shorter(monkeypatch):
    hermes_runtime.warm_up()  # As the server does before its first call. The first turn of a process takes a second longer.
    for name, seconds in (("MOMENT_SECONDS", 0.5), ("ANSWER_SECONDS", 1.2), ("VOICE_SECONDS", 1.6), ("SHORTEST_SECONDS", 0.3)):
        monkeypatch.setattr(in_time, name, seconds)
    monkeypatch.setattr(lead, "BRIDGE_SECONDS", 0.6)


# ---- The model ----


async def test_an_answer_that_never_comes_is_given_up_in_time(model, kept):  # noqa: F811
    """All of it with the real limits. The page adds 0.6 s for noticing that they have stopped."""
    model.on("Are you", slowly("Too late.", 12))
    caller = await call()
    began = time.monotonic()
    await _puts(caller, "Are you still there?")
    await _until(lambda: _moments(caller))
    assert time.monotonic() - began < 3.3
    await _until(lambda: last(caller) == lead.LOST)
    assert time.monotonic() - began < 7.2
    await _quiet(caller)
    assert len(_moments(caller)) == 1, "once in a turn"
    await caller.hang_up()


async def test_what_the_model_does_after_that_finds_the_door_shut(model, shorter, kept, monkeypatch):  # noqa: F811
    """He has said that he lost his thread. The late answer gets a transfer ready then, and sends another: neither may count."""
    from app import model_line

    monkeypatch.setattr(model_line, "LATE_SECONDS", 9)
    caller = await call(ID, SEND)
    prepared, his = caller.session.policy.prepared.transfer_id, caller.session.state.agent_id
    late = []

    def comes_late(_body):
        time.sleep(1.6)
        late.append(caller.session.state.agent_id)
        return tool("prepare_transfer", **{**WISH, "amount_usd": 2500})

    model.on("hold on a second", comes_late)
    await _puts(caller, "Just hold on a second there.")
    await _until(lambda: last(caller) == lead.LOST)
    agent, tools = caller.session.state.agent_id, len(caller.session.state.tool_events)
    await _until(lambda: late)
    await asyncio.sleep(0.5)
    assert len(caller.session.state.tool_events) == tools and caller.session.state.agent_id == agent
    assert caller.session.policy.prepared is None or caller.session.policy.prepared.transfer_id == prepared
    assert run_payment_tool(his, "confirm_transfer", {"transfer_id": prepared})["reason"] == "this turn was abandoned"
    assert not sent(caller)
    await caller.hang_up()


async def test_money_that_is_gone_is_told_even_if_the_model_is_lost(model, shorter, kept):  # noqa: F811
    model.on("Yes, send it", slowly("Too late.", 4))
    caller = await call(ID, SEND)
    await caller.says("Yes, send it.")
    assert len(sent(caller)) == 1 and last(caller) == SENT_PLAINLY
    await caller.says("Yes, send it.")
    assert len(sent(caller)) == 1, "the same yes once more moves nothing"
    await caller.hang_up()


async def test_a_transfer_that_is_ready_is_read_out_even_if_the_rest_has_no_answer(model, shorter, kept, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lead, "SECOND_SECONDS", 9)
    asked = []

    def ready_then_lost(_body):
        asked.append(1)
        if len(asked) == 1:
            return tool("prepare_transfer", **WISH)
        time.sleep(4)
        return {"content": "Too late."}

    model.on("250 dollars", ready_then_lost)
    caller = await call(ID)
    await caller.says("Send 250 dollars to Maria Gonzalez in Panama. And what's the weather like where you are?")
    assert last(caller).endswith(READ_BACK) and not sent(caller)
    await caller.says("Yes, send it.")
    assert len(sent(caller)) == 1
    await caller.hang_up()


async def test_a_yes_with_something_beside_it_is_asked_for_again_even_if_the_model_is_lost(model, shorter, kept):  # noqa: F811
    model.on("her rent", slowly("Too late.", 4))
    caller = await call(ID, SEND)
    await caller.says("Yes, send it. It's for her rent.")
    assert last(caller).startswith(lead.ONCE_MORE[0]) and last(caller).endswith(READ_BACK) and not sent(caller)
    await caller.says("Yes, send it.")
    assert len(sent(caller)) == 1
    await caller.hang_up()


async def test_who_goes_on_talking_isnt_told_that_he_lost_his_thread(model, shorter, kept, monkeypatch):  # noqa: F811
    """The time runs from when they have stopped, not from their first word."""
    monkeypatch.setattr(in_time, "ANSWER_SECONDS", 2.2)
    model.on("one more thing", slowly("Two questions, two answers.", 0.4))
    caller = await call()
    await _puts(caller, "What's bitcoin?")
    for _ in range(5):
        await asyncio.sleep(0.4)
        await _puts(caller, "And one more thing.")
    await _quiet(caller)
    assert lead.LOST not in [event["text"] for event in caller.seen("agent")]
    await caller.hang_up()


# ---- Hearing ----


@pytest.fixture
def deaf(monkeypatch):
    """Nobody writes down what they said, for so many seconds."""
    takes = {"seconds": 1.0, "text": ""}

    def transcribe(pcm, live=False):
        time.sleep(takes["seconds"])
        if takes["text"] is None:
            raise TimeoutError
        return takes["text"]

    monkeypatch.setattr("app.session.transcribe", transcribe)
    return takes


async def test_he_asks_for_a_moment_while_their_words_are_late(model, shorter, kept, deaf, monkeypatch):  # noqa: F811
    monkeypatch.setattr(in_time, "ANSWER_SECONDS", 4)
    model.on("bitcoin", "It's a coin nobody can hold.")
    caller = await call()
    deaf.update(seconds=1.0, text="What's bitcoin?")
    asked = caller.session.policy.line
    await _puts(caller, SOUND, BYE)
    await _until(lambda: _moments(caller))
    assert not caller.seen("you") and caller.session.policy.line == asked, "to the rules he has said nothing"
    await _until(lambda: last(caller) == "It's a coin nobody can hold.")
    await _quiet(caller)
    assert len(_moments(caller)) == 1
    await caller.hang_up()


async def test_a_yes_that_was_written_down_late_still_answers_the_read_back(model, shorter, kept, deaf, monkeypatch):  # noqa: F811
    """His "one moment" in between isn't a line that the yes could be meant for. They said it before."""
    monkeypatch.setattr(in_time, "ANSWER_SECONDS", 4)
    model.on("Yes, send it", "It's sent.")
    caller = await call(ID, SEND)
    deaf.update(seconds=1.0, text="Yes, send it.")
    await _puts(caller, SOUND, BYE)
    await _until(lambda: _moments(caller))
    assert not sent(caller)
    await _until(lambda: sent(caller))
    await _quiet(caller)
    assert len(sent(caller)) == 1
    await caller.hang_up()


async def test_no_moment_while_they_go_on_speaking_or_he_has_the_floor(model, shorter, kept, deaf):  # noqa: F811
    caller = await call()
    deaf.update(seconds=0.9, text="Hello.")
    await _puts(caller, SOUND, BYE)
    await asyncio.sleep(0.3)
    await _puts(caller, SOUND)
    await asyncio.sleep(0.4)
    assert not _moments(caller)
    await _puts(caller, BYE)
    await _quiet(caller)
    await caller.hang_up()


# ---- The voice ----


@pytest.fixture
def hoarse(monkeypatch):
    """New lines have no sound for so many seconds."""
    waits = {"seconds": 0.0}
    real = gemini.speak_stream

    def speak(line, live=False, **more):
        if gemini._cached(line) is None:
            time.sleep(waits["seconds"])
        return real(line, live, **more)

    monkeypatch.setattr("app.session.speak_stream", lambda *args, **more: (yield from speak(*args, **more)))
    return waits


async def test_a_voice_that_is_late_is_bridged_and_the_answer_stays_on_the_screen(model, shorter, kept, hoarse):  # noqa: F811
    model.on("bitcoin", "It's a coin nobody can hold.")
    caller = await call()
    hoarse["seconds"] = 0.8
    await caller.says("What's bitcoin?")
    assert len(_moments(caller)) == 1 and last(caller) == "It's a coin nobody can hold.", "and on the screen stands the answer"
    assert not caller.seen("voice")
    await caller.hang_up()


async def test_a_voice_that_never_comes_says_where_the_answer_is(model, shorter, kept, hoarse):  # noqa: F811
    model.on("bitcoin", "It's a coin nobody can hold.")
    model.on("ether", "That's another one.")
    caller = await call()
    hoarse["seconds"] = 5
    began = time.monotonic()
    await caller.says("What's bitcoin?")
    assert time.monotonic() - began < 2.2 and caller.seen("voice")[-1]["text"] == "It's a coin nobody can hold."
    assert _heard(caller, *in_time.READ_IT) == [in_time.READ_IT[0]]
    await caller.says("And ether?")
    assert _heard(caller, *in_time.READ_IT) == list(in_time.READ_IT), "not in the same words twice in a row"
    await caller.hang_up()


async def test_a_late_answer_leaves_less_time_for_the_voice(model, shorter, kept, hoarse, monkeypatch):  # noqa: F811
    """After his "one moment" the voice had its four seconds again, and he was silent for six."""
    monkeypatch.setattr(in_time, "ANSWER_SECONDS", 2.2)
    monkeypatch.setattr(in_time, "VOICE_SECONDS", 2.6)
    model.on("bitcoin", slowly("It's a coin nobody can hold.", 0.9))
    caller = await call()
    hoarse["seconds"] = 5
    began = time.monotonic()
    await caller.says("What's bitcoin?")
    assert len(_moments(caller)) == 1 and _heard(caller, *in_time.READ_IT) and time.monotonic() - began < 3.6
    await caller.hang_up()


async def test_a_day_that_is_used_up_isnt_a_voice_that_is_stuck(model, shorter, kept):  # noqa: F811
    """The page says when he is back. He doesn't promise anything else."""
    model.on("bitcoin", "It's a coin nobody can hold.")
    caller = await call()
    limits.tts.exhaust(gemini.TTS_MODEL)
    await caller.says("What's bitcoin?")
    assert not _heard(caller, *in_time.READ_IT) and caller.seen("no_voice")[-1]["back"]
    await caller.hang_up()


async def test_his_one_moment_costs_no_line_once_one_is_kept(model, shorter, kept):  # noqa: F811
    for line in lead.BRIDGES[1:]:
        del kept[heard(line)]
    model.on("bitcoin", slowly("It's a coin nobody can hold.", 0.9))
    caller = await call()
    used = limits.tts._entry(gemini.TTS_MODEL)["total"]
    for _ in range(3):
        await caller.says("What's bitcoin?")
    assert _moments(caller) == [lead.BRIDGES[0]] and b"".join(caller.transport.audio).count(_sound(lead.BRIDGES[0])) == 3, "the one that is kept, and not one that has to be made first"
    assert not [event for event in caller.seen("agent") if event["text"] in lead.BRIDGES], "the page would take it for his answer"
    assert limits.tts._entry(gemini.TTS_MODEL)["total"] == used + 1, "only the answer, once"
    await caller.hang_up()


async def test_after_three_lost_answers_the_call_goes_on_in_writing(model, shorter, kept):  # noqa: F811
    model.on("Are you", slowly("Too late.", 4))
    caller = await call()
    for _ in range(3):
        await caller.says("Are you still there?")
    assert backup.gemini_out() and caller.seen("mode") == [{"type": "mode", "mode": "backup"}]
    await caller.hang_up()
