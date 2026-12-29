"""Whoever speaks up doesn't wait for him. What holds with the model in the lead, and without."""

import asyncio
import time

import pytest

from app import gemini, limits, loud
from app.config import MISHEARD
from app.db import EventLog
from app.ears import Sound
from app.session import CallSession
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_noise import ID, SEND, hears  # noqa: F401
from tests.test_over_him import _at_the_read_back, _speaking
from tests.test_session import MemoryTransport
from tests.test_whole_lines import SCRAP, _speaks_on, _until


async def _asked_what():
    caller = Caller()
    await caller.turn()
    await _speaking(caller, "How long does it take to Panama?")
    return caller


async def test_who_cuts_him_off_doesnt_wait_for_the_next_piece_of_his_voice(google, monkeypatch):  # noqa: F811
    """It was made until its next piece was there, up to six seconds, and their line stood in the queue behind it."""
    def stuck(line, live=False, **_kwargs):
        yield b"\x10\x10" * 2400
        time.sleep(3)
        yield b"\x10\x10" * 2400

    caller = Caller()
    await caller.turn()
    monkeypatch.setattr("app.session.speak_stream", stuck)
    sounds = len(caller.transport.audio)
    await caller.transport.inbox.put({"type": "text", "text": "How long does it take?"})
    await _until(lambda: len(caller.transport.audio) > sounds)
    began = time.monotonic()
    for message in ({"type": "barge_in"}, {"type": "text", "text": "And what does it cost?"}):
        await caller.transport.inbox.put(message)
    await _until(lambda: caller.seen("you")[-1]["text"] == "And what does it cost?")
    assert time.monotonic() - began < 1 and len(caller.transport.audio) == sounds + 1, "and none of the old line goes out any more"
    monkeypatch.setattr("app.session.speak_stream", lambda *args, **more: iter([b"\x10\x10" * 2400]))
    await caller.hang_up()


@pytest.mark.parametrize("hangs_up", [False, True])
async def test_a_line_he_was_cut_off_in_is_free_for_the_next_caller(monkeypatch, tmp_path, hangs_up):
    """While one is being made everybody else who needs it waits. Nobody closed it, and it stayed "busy" until Python cleared it away."""
    line = "It takes about twelve minutes. Nothing moves before you say so."

    def stream(line, live, model):
        for _ in range(3):
            yield b"\x10\x10" * 4000
            time.sleep(0.5)

    monkeypatch.setattr(gemini, "use_fake_for", lambda live: False)
    monkeypatch.setattr(gemini, "_spoken", gemini.OrderedDict())
    monkeypatch.setattr(gemini, "_resting", {})
    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    session = CallSession(MemoryTransport(), log=EventLog(tmp_path / "c.db"))
    session.live = session.google_voice = session._may_ask = True
    session.turn_index = 1
    limits.tts.admit(gemini.TTS_MODEL, session.call_id)
    saying = asyncio.create_task(session._say_line(line, fixed=False))
    await _until(lambda: session.transport.audio)
    if hangs_up:
        saying.cancel()
    else:
        await session._barge_in()
    await _until(lambda: (lock := gemini._lines.get(line)) is None or not lock.locked(), 1.5)
    assert (lock := gemini._lines.get(line)) is None or not lock.locked()
    assert saying.done()
    session.log.close()


@pytest.fixture
def quickly(monkeypatch):
    monkeypatch.setattr("app.session.NO_WORD_SECONDS", 0.2)
    monkeypatch.setattr("app.session.UNKNOWN_SECONDS", 0.5)


@pytest.mark.parametrize("known, after", [(False, 0.2), (None, 0.5)])
async def test_he_goes_on_after_a_noise_before_it_is_known_to_be_one(google, hears, quickly, monkeypatch, known, after):  # noqa: F811
    """He was silent for up to 3.8 s. `known`: whether a word has come of it, as far as can be told."""
    caller = await _asked_what()
    monkeypatch.setattr(Sound, "came", lambda sound: known)
    hears.update(text="", seconds=1.5)
    began = time.monotonic()
    for message in (SCRAP, {"type": "speech_end", "left": 6.0, "k": 3}):
        await caller.transport.inbox.put(message)
    await _until(lambda: caller.seen("carry_on"))
    assert after <= time.monotonic() - began < after + 0.6
    assert caller.seen("carry_on") == [{"type": "carry_on", "nobody": False, "yes": "", "k": -1}], "the page learns nothing from it yet"
    assert caller.seen("state")[-1]["state"] == "speaking"
    await _until(lambda: len(caller.seen("carry_on")) == 2)
    assert caller.seen("carry_on")[-1] == {"type": "carry_on", "nobody": True, "yes": "", "k": 3}
    await caller.hang_up()


async def test_a_word_that_comes_after_that_still_stops_him(google, hears, quickly):  # noqa: F811
    caller = await _asked_what()
    hears.update(text="What does it cost?", seconds=1.0)
    flushed = len(caller.seen("flush"))
    for message in (SCRAP, {"type": "speech_end", "left": 6.0}):
        await caller.transport.inbox.put(message)
    await _until(lambda: caller.seen("carry_on"))
    await _until(lambda: len(caller.seen("flush")) > flushed)
    await _until(lambda: caller.seen("you")[-1]["text"] == "What does it cost?")
    await caller.hang_up()


@pytest.mark.parametrize("came", [True, None])
async def test_he_waits_for_words_and_for_all_that_is_said_to_a_read_back(google, hears, quickly, monkeypatch, came):  # noqa: F811
    """If a word has come, there'll be more to hear. And with a transfer waiting he'd be at its end before a "yes" from its middle is written down."""
    caller = await _asked_what() if came else await _at_the_read_back()
    _speaks_on(caller)
    monkeypatch.setattr(Sound, "came", lambda sound: came)
    hears.update(text="Yes.", seconds=1.0)
    for message in (SCRAP, {"type": "speech_end", "left": 6.0}):
        await caller.transport.inbox.put(message)
    await asyncio.sleep(0.8)
    assert not caller.seen("carry_on")
    await _until(lambda: caller.seen("carry_on"))
    assert len(caller.seen("carry_on")) == 1 and not caller.session.state.transfers()
    await caller.hang_up()


@pytest.mark.parametrize("live", [True, False])
async def test_the_same_line_twice_before_he_answers_counts_once(google, live):  # noqa: F811
    caller = Caller(live=live)
    await caller.turn()
    think = caller.session._run_hermes

    def slowly(text, live):
        time.sleep(0.5)
        return think(text, live)

    caller.session._run_hermes = slowly
    for _ in range(4):
        await caller.transport.inbox.put({"type": "text", "text": "How long does it take?"})
        await asyncio.sleep(0.05)
    await _until(lambda: len(caller.seen("turn")) == 2)
    await asyncio.sleep(0.3)
    assert len(caller.seen("you")) == 1 and len(caller.seen("turn")) == 2
    await caller.hang_up()


async def test_two_different_lines_are_still_two(google):  # noqa: F811
    caller = Caller()
    await caller.turn()
    for words in ("How long does it take?", "How long does it take to India?"):
        await caller.transport.inbox.put({"type": "text", "text": words})
    await _until(lambda: len(caller.seen("you")) == 2)
    assert len(caller.seen("you")) == 2
    await caller.hang_up()


async def test_a_yes_that_is_typed_twice_is_left_to_the_rules(google):  # noqa: F811
    """The first one is taken back by the "no", and the second is no answer to anything."""
    caller = await _at_the_read_back()
    for message in ({"type": "played"}, *({"type": "text", "text": words} for words in ("Yes, send it.", "No, don't.", "Yes, send it."))):
        await caller.transport.inbox.put(message)
    await _until(lambda: [event["text"] for event in caller.seen("you")][-3:] == ["Yes, send it.", "No, don't.", "Yes, send it."], 12)
    await asyncio.sleep(0.5)
    assert not caller.session.state.transfers()
    await caller.hang_up()


@pytest.mark.parametrize("words, typed, goes", [("Sure.", False, 0), ("Okay, sure.", False, 0), ("Yes, send it.", False, 1), ("Sure.", True, 1)])
async def test_what_a_sure_to_type_it_to_me_is_about(google, hears, words, typed, goes):  # noqa: F811
    """Said, it agrees to typing, and he reads it out again. Typed, it's what he asked for."""
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await caller.says(SEND)
    for _ in range(2):
        await caller.session._ask_again(loud.BE_CERTAIN, "a test")
        caller.turns += 1
    assert caller.seen("agent")[-1]["text"] == loud.TYPE_IT
    hears.update(text=words, seconds=0)
    await caller.turn(*([{"type": "text", "text": words}] if typed else [SCRAP, {"type": "speech_end"}]))
    assert len(caller.session.state.transfers()) == goes
    assert goes or caller.seen("agent")[-1]["text"].endswith("Shall I send it?")
    await caller.hang_up()


async def test_and_over_its_last_words(google, hears):  # noqa: F811
    """What the page keeps until he has finished comes back as if it were typed."""
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await caller.says(SEND)
    await caller.session._ask_again(loud.BE_CERTAIN, "a test")
    _speaks_on(caller)
    caller.session._start(caller.session._ask_again(loud.BE_CERTAIN, "a test"))
    await _until(lambda: caller.seen("agent")[-1]["text"] == loud.TYPE_IT and caller.session.awaiting_played)
    hears.update(text="Sure.", seconds=0)
    for message in (SCRAP, {"type": "speech_end", "left": 0.4}):
        await caller.transport.inbox.put(message)
    await _until(lambda: caller.seen("carry_on"))
    assert caller.seen("carry_on")[-1]["yes"] == ""
    await caller.transport.inbox.put({"type": "played"})
    await caller.hang_up()


@pytest.mark.parametrize("left", [0, 0.4])
async def test_what_he_couldnt_make_out_after_a_read_back_he_asks_for(google, monkeypatch, left):  # noqa: F811
    def fails(pcm, live=False):
        raise RuntimeError("not written down")

    caller = await _at_the_read_back()
    if not left:
        await caller.transport.inbox.put({"type": "played"})
        await _until(lambda: not caller.session.awaiting_played)
    else:
        _speaks_on(caller)
    monkeypatch.setattr("app.session.transcribe", fails)
    for message in (SCRAP, {"type": "speech_end", "left": left, "k": 1}):
        await caller.transport.inbox.put(message)
    await _until(lambda: caller.seen("carry_on"))
    await caller.transport.inbox.put({"type": "played"})
    await _until(lambda: caller.seen("agent")[-1]["text"] == MISHEARD)
    await caller.transport.inbox.put({"type": "played"})
    await _until(lambda: not caller.session.turn_lock.locked())
    caller.turns = len(caller.seen("turn"))
    await caller.says("Yes, send it.")
    assert not caller.session.state.transfers() and caller.seen("agent")[-1]["text"].endswith("Shall I send it?")
    await caller.hang_up()


async def test_he_doesnt_ask_for_what_a_read_back_has_overtaken(google, monkeypatch):  # noqa: F811
    """What they said before it was lost. But they have heard the transfer to its end since then, and it's what they answer now."""
    tries = [("Yes, send it.", 0.1), (None, 1.6)]

    def slowly(pcm, live=False):
        words, seconds = tries.pop(0)
        time.sleep(seconds)
        if words is None:
            raise RuntimeError("not written down")
        return words

    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await caller.says(SEND)
    read_out = len(caller.seen("agent"))
    monkeypatch.setattr("app.session.transcribe", slowly)
    for message in (SCRAP, {"type": "speech_end"}, SCRAP, {"type": "speech_end"}):
        await caller.transport.inbox.put(message)
    until = time.monotonic() + 5
    while time.monotonic() < until:
        await asyncio.sleep(0.1)
        if caller.session.awaiting_played:
            await caller.transport.inbox.put({"type": "played"})
    assert not caller.session.state.transfers() and [event["text"][-16:] for event in caller.seen("agent")[read_out:]] == ["Shall I send it?"]
    caller.turns = len(caller.seen("turn"))
    await caller.says("Yes, send it.")
    assert len(caller.session.state.transfers()) == 1
    await caller.hang_up()


@pytest.mark.parametrize("behind", [False, True])
async def test_taps_while_his_voice_is_on_its_way(google, monkeypatch, behind):  # noqa: F811
    """The same button again, before a sound of his answer is there. Each tap threw it away and asked for it once more. `behind`: his "one
    moment" can still be heard, so the page hasn't shown the words of the answer yet, and a tap takes them away."""
    asked = []

    def stream(line, live, model=""):
        asked.append(line)
        time.sleep(1.2)
        for _ in range(3):
            yield b"\x10\x10" * 24_000

    caller = Caller()
    await caller.turn()
    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    line, lines, sounds = "What does it cost to send 250 dollars to Panama?", len(caller.seen("agent")), len(caller.transport.audio)
    await caller.transport.inbox.put({"type": "text", "text": line})
    await _until(lambda: len(caller.seen("agent")) > lines)
    if behind:
        caller.session.sounds_until = caller.session.clock() + 5
    for _ in range(3):
        await asyncio.sleep(0.25)
        for message in ({"type": "barge_in"}, {"type": "text", "text": line}):
            await caller.transport.inbox.put(message)
    await _until(lambda: len(caller.transport.audio) > sounds, 1.5)
    assert len(asked) == 1 and len(caller.transport.audio) > sounds
    words = [event["text"] for event in caller.seen("agent")[lines:]]
    assert len(caller.seen("you")) == 1 and len(set(words)) == 1 and len(words) == (4 if behind else 1)
    await caller.transport.inbox.put({"type": "text", "text": "And to India?"})
    await _until(lambda: caller.seen("you")[-1]["text"] == "And to India?")
    await caller.hang_up()
