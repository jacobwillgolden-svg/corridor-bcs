"""A caller heard the last sentence of an answer twice. The voice had read 102 letters in 3.9 s, a little too fast for the rule that finds a voice
which broke off, so he took up the last sentence again. The words here are made up, the figures are from the log of that call."""

import pytest

from app import gemini, said_before, whole_voice
from app.gemini import as_read
from tests.test_short_lines import a_voice
from tests.test_whole_lines import WHOLE, desk  # noqa: F401

QUOTE = "A bank transfer to Panama is the one to take. The fee is two dollars, and it gets there in minutes, today."
READ_BACK = "Please confirm: send ten dollars to Maria Gonzalez in Panama, and the fee is two dollars. Shall I send it?"
QUICK = a_voice(1.6, -0.3, 0.7, -0.15, 0.6, -0.15, 0.3, -0.1)  # 3.9 s, three pauses, and silence at the end.

QUICK_ONE = a_voice(2.0, -0.3, 1.8, -0.1)  # 4.2 s.


async def says(session, monkeypatch, line, *takes):
    asked, kept, takes = [], [], list(takes)

    def stream(text, live, model):
        asked.append(text)
        yield takes.pop(0) if takes else a_voice(len(text) / 18, -0.1)

    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    monkeypatch.setattr(said_before, "keep", lambda text, *_: kept.append(text))
    await session._say_line(line, fixed=False)
    return asked, kept


async def test_an_answer_that_was_quickly_read_is_said_once(desk, monkeypatch):  # noqa: F811
    asked, kept = await says(desk[0], monkeypatch, QUOTE, QUICK)
    assert asked == [QUOTE], "the last sentence isn't read again"
    assert kept == [], "but nobody after them hears one that may lack something"


FEE = "The fee to Panama is $2.40. Would you like me to go ahead and set that up for you, or is there something else?"
FEE_LAST = "I can set that up for you right away, if you like. For a bank transfer to Panama the fee is $2.40."


async def test_one_with_figures_too_if_none_of_them_can_be_missing(desk, monkeypatch):  # noqa: F811
    """"$2.40" is written with five signs and spoken with 27."""
    for line in (FEE, FEE_LAST):
        assert 28 < len(as_read(line)) / whole_voice.seconds(QUICK_ONE) < 32
    assert (await says(desk[0], monkeypatch, FEE, QUICK_ONE))[0] == [FEE]
    assert len((await says(desk[0], monkeypatch, FEE_LAST, QUICK_ONE))[0]) == 2


async def test_a_read_back_still_has_to_be_long_enough(desk, monkeypatch):  # noqa: F811
    asked, _ = await says(desk[0], monkeypatch, READ_BACK, QUICK)
    assert asked == [READ_BACK, READ_BACK], "a yes hangs on it, so he reads it out again"


@pytest.mark.parametrize("take", [
    a_voice(1.6, -0.3, 2.0),  # In the middle of a sound.
    a_voice(3.8, -0.1),  # Without the pause after its first sentence.
    a_voice(1.6, -0.3, 1.0, -0.1),  # Much too short.
])
async def test_one_that_broke_off_is_taken_up_again(desk, monkeypatch, take):  # noqa: F811
    asked, _ = await says(desk[0], monkeypatch, QUOTE, take)
    assert len(asked) == 2 and QUOTE.endswith(asked[1])


def test_the_rule_for_what_is_kept_is_as_before():
    assert not WHOLE(as_read(QUOTE), QUICK) and whole_voice.TOO_FAST == 25.0
