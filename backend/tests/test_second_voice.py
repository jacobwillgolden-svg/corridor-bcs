"""A second voice model goes on in the same voice when the first has made its lines for the day, and the caller hears no gap."""

import base64
import hashlib
import json
import logging
import re

import pytest

from app import backup, config, gemini, lead, limits, said_before, stock, teller
from app.config import AFTER_NO, HELLO, TTS_MODEL
from app.daily import Store, VoiceBudget
from app.db import EventLog
from app.session import CallSession
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_session import MemoryTransport

SECOND = "gemini-3.8-flash-lite-tts"
GREETING = teller.heard(lead.HELLO if lead.ON else HELLO)
SOUND = {TTS_MODEL: b"\1\0" * 2400, SECOND: b"\2\0" * 2400}
ID = "My customer id is CUST-1001 and the last four is 4412."
SEND = "Send 250 dollars to Panama for Maria Gonzalez."
DAY = (429, "Quota exceeded: requests for the day.")
MINUTE = (429, "Quota exceeded: requests per minute. Please retry in 20s.")


@pytest.fixture
def one_voice(google, monkeypatch):  # noqa: F811
    """Google with a sound of its own for each voice model. `refuses`: what a model says instead."""
    google.asked, google.refuses = [], {}
    passed_on = google.do_POST

    def do_post(self):
        model = re.search(r"models/([^:]*tts):", self.path)
        if not model:
            return passed_on(self)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        google.asked.append((model[1], body))
        if refusal := google.refuses.get(model[1]):
            return self._send(refusal[0], json.dumps({"error": {"code": refusal[0], "message": refusal[1]}}).encode())
        sound = {"inlineData": {"data": base64.b64encode(SOUND[model[1]]).decode()}}
        said = json.dumps({"candidates": [{"content": {"parts": [sound]}}]}).encode()
        self._send(200, b"data: " + said + b"\n\n" if "stream" in self.path else said)

    google.do_POST = do_post
    google.models = lambda: [model for model, _ in google.asked]
    return google


@pytest.fixture
def two_voices(one_voice, monkeypatch):
    monkeypatch.setattr(gemini, "TTS_SECOND", SECOND)
    monkeypatch.setattr(gemini, "_not_ours", set(), raising=False)
    return one_voice


async def call(*says, before=None):
    caller = Caller()
    await caller.turn()
    if before:
        before()
    for line in says:
        await caller.says(line)
    return caller


def heard(caller):
    """Which model's sound the page got, piece by piece."""
    return [next(model for model, sound in SOUND.items() if sound == piece) for piece in caller.transport.audio]


def use_up(model, left=0):
    limits.tts._entry(model).update(total=limits.tts.DAILY - left, recent=[])


# The setting.

@pytest.mark.parametrize("name, taken", [("", ""), (SECOND, SECOND), ("gemini-3.8-flash-tts", ""), ("a-key-in-the-wrong-place", "")])
def test_only_the_one_name_is_taken(caplog, name, taken):
    with caplog.at_level(logging.WARNING):
        assert config._second_voice(name) == taken
    assert len(caplog.records) == (name != taken)
    assert name == taken or name not in caplog.text, "whatever it was, it isn't written down"


async def test_without_the_setting_he_writes_as_before(one_voice):
    caller = await call(ID, SEND, before=lambda: use_up(TTS_MODEL))
    assert gemini.voices() == (TTS_MODEL,) and set(one_voice.models()) == {TTS_MODEL}
    assert heard(caller) == [TTS_MODEL] and len(caller.seen("voice")) == 2
    assert [one["back"] for one in caller.seen("no_voice")] == [limits.tts.back_at(TTS_MODEL)] != [""]
    await caller.hang_up()


async def test_the_second_isnt_asked_while_the_first_can_speak(two_voices):
    caller = await call(ID, SEND)
    assert set(two_voices.models()) == set(heard(caller)) == {TTS_MODEL}
    await caller.hang_up()


# The first is used up.

@pytest.mark.parametrize("left", [0, limits.VoiceBudget.HEADROOM])
@pytest.mark.parametrize("kept", [True, False])
async def test_used_up_before_the_call(two_voices, monkeypatch, left, kept):
    """With five left a call has room, but not for a greeting that has to be made too."""
    use_up(TTS_MODEL, left)
    if kept:
        monkeypatch.setitem(gemini._spoken, GREETING, SOUND[TTS_MODEL])
    caller = await call(ID, SEND)
    says = TTS_MODEL if kept and left else SECOND
    assert heard(caller) == [TTS_MODEL if kept else SECOND, says, says]
    assert not caller.seen("voice") and not caller.seen("no_voice")
    await caller.hang_up()
    assert not limits.tts._calls


async def test_used_up_in_the_middle_of_a_call(two_voices):
    caller = await call(ID, SEND, before=lambda: use_up(TTS_MODEL, left=1))
    assert heard(caller) == [TTS_MODEL, TTS_MODEL, SECOND]
    assert not caller.seen("voice") and not caller.seen("no_voice")
    await caller.hang_up()
    assert not limits.tts._calls, "its place on the second is free again"


@pytest.mark.parametrize("refusal", [DAY, MINUTE])
async def test_refused_in_the_middle_of_a_call(two_voices, monkeypatch, refusal):
    """The line that the first was refused is the second's first one. After that the call stays there."""
    caller = await call(ID, before=lambda: two_voices.refuses.update({TTS_MODEL: refusal}))
    assert heard(caller) == [TTS_MODEL, SECOND]
    (_, asked), (_, again) = two_voices.asked[-2:]
    assert two_voices.models()[-2:] == [TTS_MODEL, SECOND] and asked == again, "the same request, but for the model's name"
    assert limits.tts.available(TTS_MODEL) is (refusal is MINUTE) and limits.tts.available(SECOND)
    assert not gemini.voice_available() and gemini.voice_available(SECOND)
    two_voices.refuses.clear()
    monkeypatch.setattr(gemini, "_resting", {})
    limits.tts._entry(TTS_MODEL)["spent"] = False
    await caller.says(SEND)
    assert heard(caller) == [TTS_MODEL, SECOND, SECOND], "never back to the first"
    assert not caller.seen("voice") and not caller.seen("no_voice")
    await caller.hang_up()


async def test_a_line_that_only_fails_stays_with_the_first(two_voices):
    caller = await call(ID, before=lambda: two_voices.refuses.update({TTS_MODEL: (500, "internal")}))
    two_voices.refuses.clear()
    await caller.says(SEND)
    assert heard(caller) == [TTS_MODEL, TTS_MODEL] and len(caller.seen("voice")) == 1
    await caller.hang_up()


@pytest.mark.parametrize("refusal", [DAY, MINUTE, (403, "Permission denied."), (404, "The model is not found.")])
async def test_a_refusal_of_the_second_is_its_own(two_voices, refusal):
    """Nobody has asked it anything on this account yet. If it isn't open to us, the call goes on in writing, as it does today."""
    use_up(TTS_MODEL, left=50)
    two_voices.refuses[SECOND] = refusal
    with pytest.raises(gemini.Refused):
        list(gemini.speak_stream("One.", True, model=SECOND))
    assert not gemini.voice_available(SECOND) and gemini.voice_available() and not backup.gemini_out()
    assert list(gemini.speak_stream("One.", True)) == [SOUND[TTS_MODEL]]


# Inside a line.

@pytest.fixture
def in_a_call(two_voices, monkeypatch, tmp_path):
    session = CallSession(MemoryTransport(), log=EventLog(tmp_path / "c.db"))
    session.live = session.google_voice = session._may_ask = True
    session.turn_index = 1
    limits.tts.admit(TTS_MODEL, session.call_id)
    yield session
    session.log.close()


async def test_the_voice_model_never_changes_inside_a_line(in_a_call, monkeypatch):
    line = "It takes about twelve minutes. Nothing moves before you say so. Which country are you sending the money to?"
    asked = []

    def stream(text, live, model):
        asked.append(model)
        yield b"\1\0" * 48_000
        if model == TTS_MODEL:
            use_up(TTS_MODEL)
            raise RuntimeError("requests for the day")

    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    await in_a_call._say_line(line, fixed=False)
    events = in_a_call.transport.events
    assert asked == [TTS_MODEL] and [one["type"] for one in events].count("voice") == 1, "the rest of it is written"
    assert [one["back"] for one in events if one["type"] == "no_voice"] == [""], "only for a moment"
    await in_a_call._say_line("Which coin is it?", fixed=False)
    assert asked == [TTS_MODEL, SECOND] and [one["type"] for one in events].count("voice") == 1


async def test_the_second_says_the_rest_of_its_own_line(in_a_call, monkeypatch):
    """The rest may be a line that the first has made before. It isn't taken: that would be another model in the middle."""
    line = "It takes about twelve minutes. Which country is it?"
    monkeypatch.setitem(gemini._spoken, "Which country is it?", b"\7\0")
    use_up(TTS_MODEL)
    asked = []

    def stream(text, live, model):
        asked.append((model, text))
        yield b"\2\0" * 60_000
        if len(asked) == 1:
            raise RuntimeError("connection closed")

    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    await in_a_call._say_line(line, fixed=False)
    assert asked == [(SECOND, line), (SECOND, "Which country is it?")]
    assert set(b"".join(in_a_call.transport.audio)) == {0, 2}


# Both are used up.

async def test_the_page_is_told_only_when_both_are_used_up(two_voices):
    caller = await call(ID, before=lambda: use_up(TTS_MODEL))
    assert not caller.seen("no_voice")
    use_up(SECOND)
    await caller.says(SEND)
    await caller.says("No.")
    assert [one["back"] for one in caller.seen("no_voice")] == [limits.tts.back_at(SECOND)] == [limits.tts.back_at(TTS_MODEL)] != [""]
    assert len(caller.seen("voice")) == 2 and not caller.seen("mode")
    await caller.hang_up()


@pytest.mark.parametrize("refusal, hour", [((403, "Permission denied."), True), ((404, "The model is not found."), True), (MINUTE, False)])
async def test_the_page_hears_the_hour_if_the_second_isnt_open_to_us(two_voices, refusal, hour):
    """Nobody goes on for the first then, today or ever. "For a moment" is true only of a minute that is full."""
    two_voices.refuses[SECOND] = refusal
    caller = await call(ID, SEND, before=lambda: use_up(TTS_MODEL))
    assert [one["back"] for one in caller.seen("no_voice")] == [limits.tts.back_at(TTS_MODEL) if hour else ""]
    await caller.hang_up()
    if hour:  # Whoever calls next hears it before he starts, and the second is still asked now and then: it may be opened.
        after = await call()
        assert [one["back"] for one in after.seen("no_voice")] == [limits.tts.back_at(TTS_MODEL)]
        await after.hang_up()
        two_voices.refuses.clear()
        gemini._resting.clear()
        assert list(gemini.speak_stream("One.", True, model=SECOND)) == [SOUND[SECOND]] and gemini.is_open(SECOND)


@pytest.mark.parametrize("left", [0, 1])
async def test_both_used_up_before_the_call(two_voices, monkeypatch, left):
    """What either of them has made before is still heard. One request left is no room for a call."""
    monkeypatch.setitem(gemini._spoken, GREETING, SOUND[TTS_MODEL])
    monkeypatch.setitem(gemini._spoken, gemini._key(AFTER_NO, SECOND), SOUND[SECOND])
    use_up(TTS_MODEL, left)
    use_up(SECOND, left)
    caller = await call(ID, SEND, "No.")
    assert not two_voices.asked and heard(caller) == [TTS_MODEL, SECOND]
    assert [one["back"] for one in caller.seen("no_voice")] == [limits.tts.back_at(TTS_MODEL, new_call=True)] != [""]
    kinds = [event["type"] for event in caller.transport.events if isinstance(event, dict)]
    assert kinds.index("no_voice") < kinds.index("agent"), "before he starts"
    await caller.hang_up()


# Counts and places.

async def test_two_calls_at_the_end_of_the_firsts_day(two_voices, monkeypatch):
    monkeypatch.setitem(gemini._spoken, GREETING, SOUND[TTS_MODEL])
    use_up(TTS_MODEL, left=limits.tts.HEADROOM + 1)
    one, other = await call(), await call()
    assert [limits.tts._calls[caller.session.call_id] for caller in (one, other)] == [TTS_MODEL, SECOND]
    for caller in (other, one):  # The same line, and the first doesn't take what the second has just made.
        await caller.says(ID)
    assert heard(one) == [TTS_MODEL, TTS_MODEL] and heard(other) == [TTS_MODEL, SECOND]
    for caller in (one, other):
        await caller.hang_up()
    assert not limits.tts._calls


async def test_a_restart_keeps_both_counts(two_voices, monkeypatch, tmp_path):
    path = tmp_path / "caps.json"
    monkeypatch.setattr(limits, "tts", VoiceBudget(Store(path)))
    use_up(TTS_MODEL, left=1)
    assert limits.tts.take(TTS_MODEL) and limits.tts.take(SECOND)
    monkeypatch.setattr(limits, "tts", VoiceBudget(Store(path)))
    assert not limits.tts.available(TTS_MODEL) and limits.tts._entry(SECOND)["total"] == 1
    caller = await call(ID)
    assert set(heard(caller)) == {SECOND} and limits.tts._entry(SECOND)["total"] == 3
    await caller.hang_up()


# Kept lines.

@pytest.mark.parametrize("on_disk", [True, False])
def test_what_the_second_made_isnt_heard_from_the_first(two_voices, monkeypatch, tmp_path, on_disk):
    if on_disk:
        monkeypatch.setattr(said_before, "_ROOT", tmp_path / "said")

    def says(line, **more):
        if on_disk:
            gemini._spoken.clear()
        return b"".join(gemini.speak_stream(line, True, **more))

    assert says(AFTER_NO, model=SECOND) == says(AFTER_NO, model=SECOND) == SOUND[SECOND]
    with pytest.raises(gemini.Refused):
        says(AFTER_NO, kept_only=True)
    assert says(AFTER_NO) == SOUND[TTS_MODEL] and two_voices.models() == [SECOND, TTS_MODEL]
    assert says(HELLO) == says(HELLO, model=SECOND) == SOUND[TTS_MODEL], "the first one's costs nothing on any call"
    assert len(two_voices.asked) == 3


def test_the_files_that_are_there_are_the_firsts(monkeypatch, tmp_path):
    monkeypatch.setattr(said_before, "_ROOT", tmp_path)
    folder = hashlib.sha256(f"{config.PREBUILT_VOICE}\n{config.TTS_STYLE}".encode()).hexdigest()[:12]
    file = tmp_path / folder / f"{hashlib.sha256(HELLO.encode()).hexdigest()[:32]}.pcm"
    file.parent.mkdir()
    file.write_bytes(b"\1\0")
    assert said_before.find(HELLO) == b"\1\0" and said_before.find(HELLO, SECOND) is None


def test_the_second_makes_none_of_the_fixed_lines(two_voices, monkeypatch, tmp_path):
    monkeypatch.setattr(said_before, "_ROOT", tmp_path)
    monkeypatch.setattr(stock, "LINES", stock.LINES[:2])
    use_up(TTS_MODEL)
    waits = []

    def wait(seconds):
        waits.append(seconds)
        assert not two_voices.asked
        limits.tts._entry(TTS_MODEL)["total"] = 0
        monkeypatch.setattr(stock.limits.tts, "MINUTE", 1000)

    stock.fill(lambda seconds: wait(seconds) if not waits else None)
    assert waits == [stock.LOOK_AGAIN] and two_voices.models() == [TTS_MODEL] * 2


# The greeting.

def test_the_greeting_is_made_ahead_and_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(said_before, "_ROOT", tmp_path)
    assert GREETING in stock.LINES
    for line in map(teller.heard, (HELLO, lead.HELLO, *lead.BRIDGES)):
        said_before.keep(line, b"\1\0")
        assert said_before.find(line), line


@pytest.mark.skipif(lead.ON, reason="the model that leads has a greeting of its own")
async def test_he_says_the_greeting_of_this_call(two_voices):
    caller = Caller()
    caller.session.hello = "Payments desk. Good to hear you."
    await caller.turn()
    assert caller.seen("agent")[0]["text"] == caller.session.history[0]["content"] == "Payments desk. Good to hear you."
    assert len(two_voices.asked) == 1 and heard(caller) == [TTS_MODEL]
    await caller.hang_up()
