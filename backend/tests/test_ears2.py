"""Speech to text drops out, and comes back. On real calls it did in nearly every second turn: "TimeoutError", then "ConcurrencyError" while the
line was opened again, and then the slower way, a second or three later."""

import asyncio
import json
import time

import pytest
from websockets.asyncio.server import serve

from app import ears
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_ears import SOUND, _until, service  # noqa: F401


@pytest.fixture
def one_moment_later(monkeypatch):
    """The line that is opened again is there a moment after the one for the next words. In reality that's as likely as the other way round."""
    connect = ears.connect

    async def slower(*args, **more):
        if asyncio.current_task().get_coro().__name__ == "_reopen":
            await asyncio.sleep(0.03)
        return await connect(*args, **more)

    monkeypatch.setattr(ears, "connect", slower)


@pytest.mark.parametrize("after", [0.1, 0.3, 0.45])
async def test_two_sentences_never_use_one_line_at_once(service, one_moment_later, caplog, after):  # noqa: F811
    """They speak again before Google's time is up. Then the next words and the mending of the line opened one each, and both read from the same."""
    service.answers, service.set_up_after = [(3, "Too late."), "Send 250 dollars.", "Yes."], [0, 0.1, 0.1, 0.1]
    listener = ears.Ears()
    listener.hear(SOUND)
    first = asyncio.create_task(listener.words())
    await asyncio.sleep(after)
    listener.hear(SOUND)
    assert await first is None
    await asyncio.sleep(0.4)
    assert await listener.words() == "Send 250 dollars."
    listener.hear(SOUND)
    assert await listener.words() == "Yes."
    assert "ConcurrencyError" not in caplog.text and service.lines == 2, "one that hung, and one for all that came after it"
    assert len(listener._lines) == 1
    listener.close()
    assert not listener._lines


async def test_the_next_words_mostly_wait_for_the_same_line(service):  # noqa: F811
    service.answers = [(0.25, "Send 250 dollars."), "To Maria."]
    listener = ears.Ears()
    listener.hear(SOUND)
    first = asyncio.create_task(listener.words())
    await asyncio.sleep(0.1)
    listener.hear(SOUND)
    assert await first == "Send 250 dollars." and await listener.words() == "To Maria."
    assert service.lines == 1
    listener.close()


@pytest.fixture
async def says_it_twice(monkeypatch):
    """Google says "generationComplete", and "turnComplete" a moment later. By then they may be speaking again."""
    early: list[str] = []  # Words of the first sentence that come only then.

    async def google_live(line):
        await line.recv()
        await line.send(json.dumps({"setupComplete": {}}))
        said = 0
        async for message in line:
            if "activityEnd" in json.loads(message)["realtimeInput"]:
                said += 1
                await line.send(json.dumps({"serverContent": {"inputTranscription": {"text": f"Line {said}."}}}))
                await line.send(json.dumps({"serverContent": {"generationComplete": True}}))
                await asyncio.sleep(0.3)
                for late in early:
                    await line.send(json.dumps({"serverContent": {"inputTranscription": {"text": late}}}))
                await line.send(json.dumps({"serverContent": {"turnComplete": True}}))

    async with serve(google_live, "127.0.0.1", 0) as server:
        monkeypatch.setattr(ears, "EARS_URL", f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}")
        yield early


async def _goes_on_at_once(listener):
    listener.hear(SOUND)
    assert await listener.words() == "Line 1."
    for _ in range(5):
        listener.hear(SOUND)
        await asyncio.sleep(0.1)
    return await listener.words()


async def test_the_end_of_the_last_sentence_isnt_the_end_of_this_one(says_it_twice):
    """It came back as nothing at all, and he said that he hadn't caught it, or waited for them."""
    listener = ears.Ears()
    assert await _goes_on_at_once(listener) == "Line 2."
    listener.close()


@pytest.fixture
async def thinks(monkeypatch):
    """Google at its own pace: for each sentence how long it takes, what it was, and how much later the "turnComplete" comes."""
    pace: list[tuple[float, str, float]] = []

    async def google_live(line):
        async def says(after, text, later):
            await asyncio.sleep(after)
            await line.send(json.dumps({"serverContent": {"inputTranscription": {"text": text}}}))
            await line.send(json.dumps({"serverContent": {"generationComplete": True}}))
            await asyncio.sleep(later)
            await line.send(json.dumps({"serverContent": {"turnComplete": True}}))

        await line.recv()
        await line.send(json.dumps({"setupComplete": {}}))
        saying = [asyncio.create_task(says(*pace.pop(0))) async for message in line if "activityEnd" in json.loads(message)["realtimeInput"]]
        await asyncio.gather(*saying, return_exceptions=True)

    async with serve(google_live, "127.0.0.1", 0) as server:
        monkeypatch.setattr(ears, "EARS_URL", f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}")
        yield pace


async def test_nor_the_end_of_a_short_one_that_is_over_by_then(thinks):
    """"Hold on." is said in no time. It was over when the "turnComplete" of the sentence before came, and passed for a noise."""
    thinks += [(0.1, "Send 250 dollars.", 0.3), (0.4, "Hold on.", 0.3), (0.1, "To Maria.", 0)]
    listener = ears.Ears()
    for words in ("Send 250 dollars.", "Hold on.", "To Maria."):
        listener.hear(SOUND)
        assert await listener.words() == words
    listener.close()


async def test_a_no_right_behind_the_yes_is_heard(google, thinks, monkeypatch):  # noqa: F811
    from tests.test_noise import ID, SEND
    from tests.test_whole_lines import _until as _in_time

    monkeypatch.setattr("app.session.transcribe", lambda pcm, live: time.sleep(1) or "Yes, send it.")
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await caller.says(SEND)
    thinks += [(0.2, "Yes, send it.", 0.5), (0.6, "No, wait!", 0.5)]
    for _ in range(2):
        for message in ({"type": "audio", "pcm": SOUND}, {"type": "speech_end"}):
            await caller.transport.inbox.put(message)
        await asyncio.sleep(0.35)
    await _in_time(lambda: caller.seen("you")[-1]["text"] == "No, wait!")
    assert caller.seen("you")[-1]["text"] == "No, wait!" and not caller.session.state.transfers()
    await caller.hang_up()


async def test_words_that_may_be_of_the_last_sentence_are_left_to_the_recording(says_it_twice):
    says_it_twice.append("Send 900 dollars.")
    listener = ears.Ears()
    assert await _goes_on_at_once(listener) is None
    assert await _until(lambda: listener._line), "and there's a new line for the next ones"
    listener.close()


async def test_after_a_scrap_of_sound_there_is_a_line_again_before_they_speak(service):  # noqa: F811
    service.answers = ["Send 250 dollars."]
    listener = ears.Ears()
    listener.hear(SOUND)
    assert await _until(lambda: listener._lines)
    listener.forget()
    assert await _until(lambda: service.lines == 2 and listener._line)
    listener.hear(SOUND)
    assert await listener.words() == "Send 250 dollars." and service.lines == 2
    listener.close()


async def test_noises_dont_count_against_the_line(service):  # noqa: F811
    """After two misses it does without the line once. Google said nothing to a cough, and the words after it took the slower way."""
    service.answers = [(3, ""), (3, ""), "Send 250 dollars."]
    listener = ears.Ears()
    for at in range(2):
        listener.hear(SOUND)
        sound = listener.stop()
        if at:
            listener.was_a_noise(sound)  # It can be known before its time is up, or after.
        assert await listener.words() is None
        listener.was_a_noise(sound)
    listener.hear(SOUND)
    assert await listener.words() == "Send 250 dollars."
    listener.close()


async def _says(caller, seconds=15.0):
    said, began = len(caller.seen("you")), time.monotonic()
    for message in ({"type": "audio", "pcm": SOUND}, {"type": "speech_end"}):
        await caller.transport.inbox.put(message)
    while len(caller.seen("you")) == said:
        assert time.monotonic() - began < seconds
        await asyncio.sleep(0.02)
    return caller.seen("you")[-1]["text"], time.monotonic() - began


async def test_late_words_are_looked_for_in_the_recording_meanwhile(google, service, monkeypatch):  # noqa: F811
    """He waited 1.5 s for Google's line, and only then sent the recording."""
    monkeypatch.setattr(ears, "EARS_SECONDS", 1.5)
    monkeypatch.setattr("app.session.LATE_WORDS_SECONDS", 0.3)
    monkeypatch.setattr("app.session.transcribe", lambda pcm, live: time.sleep(0.3) or "How long does it take?")
    service.answers = [(3, "Too late."), "And to India?"]
    caller = Caller()
    await caller.turn()
    words, took = await _says(caller)
    assert words == "How long does it take?" and took < 1.3
    await caller.hang_up()


async def test_and_if_they_come_first_after_all_they_count_once(google, service, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ears, "EARS_SECONDS", 1.5)
    monkeypatch.setattr("app.session.LATE_WORDS_SECONDS", 0.2)
    monkeypatch.setattr("app.session.transcribe", lambda pcm, live: time.sleep(1.5) or "How long did it take?")
    service.answers = [(0.5, "How long does it take?")]
    caller = Caller()
    await caller.turn()
    words, _ = await _says(caller)
    await asyncio.sleep(1.5)
    assert words == "How long does it take?" and len(caller.seen("you")) == 1 and service.lines == 1
    await caller.hang_up()


@pytest.mark.parametrize("broken", ["the recording", "both"])
async def test_one_that_breaks_leaves_it_to_the_other(google, service, monkeypatch, broken):  # noqa: F811
    from app.config import MISHEARD

    def breaks(pcm, live):
        raise RuntimeError("busy")

    monkeypatch.setattr(ears, "EARS_SECONDS", 1.2)
    monkeypatch.setattr("app.session.LATE_WORDS_SECONDS", 0.2)
    monkeypatch.setattr("app.session.transcribe", breaks)
    service.answers = [(0.6 if broken == "the recording" else 3, "How long does it take?")]
    caller = Caller()
    await caller.turn()
    if broken == "the recording":
        assert (await _says(caller))[0] == "How long does it take?"
    else:
        await caller.turn({"type": "audio", "pcm": SOUND}, {"type": "speech_end"})
        assert caller.seen("agent")[-1]["text"] == MISHEARD and not caller.seen("you")
    await caller.hang_up()


@pytest.mark.parametrize("answer, stream, route", [("How long does it take?", "some words had come", "words from the stream"), ((3, "Too late."), "TimeoutError", "words from the recording")])
async def test_the_log_says_which_way_the_words_came_and_never_what_they_were(google, service, monkeypatch, caplog, answer, stream, route):  # noqa: F811
    caplog.set_level("INFO")
    monkeypatch.setattr("app.session.transcribe", lambda pcm, live: "How long does it take?")
    service.answers = [answer]
    caller = Caller()
    await caller.turn()
    await _says(caller)
    await caller.hang_up()
    said = [record.getMessage() for record in caplog.records]
    assert any(line.startswith("streaming speech to text") and stream in line for line in said), said
    assert any(line.startswith("a sound of 0.2 s: " + route) for line in said) or any(line.startswith("a sound of 0.3 s: " + route) for line in said), said
    assert not any("how long does" in line.lower() for line in said if line.startswith(("streaming", "a sound"))), said
