"""A short line is quickly said. "Still with you, one moment." took 0.9 s on real calls, which was too fast for the rule that finds a voice that
broke off. So he said it twice, and then it was only written."""

import math
from array import array

import pytest

from app import gemini, lead, whole_voice
from app.gemini import as_read
from tests.test_whole_lines import LINE, WHOLE, desk  # noqa: F401

READ_BACK = "Please confirm: swap 5 USDT for ether. Shall I swap it?"


def a_voice(*seconds):
    """So many seconds of speech, or of silence where it's less than nothing. A word has short gaps in it, and they are no pause."""
    sound = array("h")
    for part in seconds:
        for at in range(int(abs(part) * 24_000)):
            gap = part < 0 or at % 6000 > 5000  # 40 ms in a quarter of a second.
            sound.append(0 if gap else int(5000 * math.sin(at / 20)))
    return sound.tobytes()


@pytest.mark.parametrize("line, sound, is_whole", [
    ("Still with you, one moment.", a_voice(0.81, -0.08), True),
    ("Give me a second with this.", a_voice(1.0, -0.1), True),
    (lead.LOST, a_voice(1.5, -0.2, 0.7, -0.1), True),  # 66 letters in 2.5 s.
    ("Still with you, one moment.", a_voice(0.89), False),  # In the middle of a word.
    ("Still with you, one moment.", a_voice(0.6, -0.1), False),  # "Still with you."
    (lead.LOST, a_voice(2.4, -0.1), False),  # Without the pause after its first sentence.
    (lead.LOST, a_voice(1.6, -0.9), False),  # Silence isn't the second one.
])
def test_it_can_be_heard_whether_a_quick_one_is_whole(line, sound, is_whole):
    assert WHOLE(as_read(line), sound) is is_whole


@pytest.mark.parametrize("line", [READ_BACK, "It can't be called back. Shall I send it?", "The fee is $2.40.", "It takes 12 minutes.", "One ether is $2,500.00 right now."])
def test_one_with_a_transfer_or_a_figure_has_to_be_as_long_as_before(line):
    """A yes counts for what was heard to its end, so there nobody goes by how it sounds."""
    read = as_read(line)
    quick, enough = len(read) / 30, len(read) / 24
    pauses = [part for _ in range(len(read) // 20) for part in (0.3, -0.15)]
    assert not WHOLE(read, a_voice(*pauses, -0.1)[: int(quick * 24_000) * 2])
    assert WHOLE(read, a_voice(enough))


def test_a_long_one_too():
    assert len(LINE) > whole_voice.SHORT and not WHOLE(LINE, a_voice(1.0, -0.2, 1.0, -0.2, 1.0, -0.1))


async def test_he_says_a_quick_one_once(desk, monkeypatch):  # noqa: F811
    session, _, _ = desk
    asked = []

    def stream(line, live, model):
        asked.append(line)
        yield a_voice(0.81, -0.08)

    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    for _ in range(2):
        await session._say_line("Still with you, one moment.", fixed=True)
    assert asked == ["Still with you, one moment."], "and it's kept for the next time"
    assert not [event for event in session.transport.events if event["type"] == "voice"], "nothing of it is only written"


async def test_the_log_says_how_one_ended_that_was_too_short(desk, monkeypatch, caplog):  # noqa: F811
    session, _, _ = desk
    monkeypatch.setattr(gemini, "_stream_pcm", lambda line, live, model: iter([a_voice(0.3, -0.2, 0.2)]))
    await session._say_line("Still with you, one moment.", fixed=True)
    assert "of a line of 27 letters, and said it was finished: it ends in the middle of a sound, with 1 pauses in it" in caplog.text
