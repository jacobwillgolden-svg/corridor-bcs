"""A voice that ends after a full stop, with a sentence still to come. It ends in silence, and at his usual pace the line is long enough for the
rule that goes by its length. Such a line was kept, and every later caller would have heard it without its last words.

The seconds are measured from recordings of his voice: pauses of 0.5 or more at a full stop, 0.1 to 0.2 inside a sentence."""

import pytest

from app import gemini, said_before, whole_voice
from app.gemini import as_read
from app.teller import heard
from tests.test_short_lines import a_voice
from tests.test_whole_lines import HAS_ITS_LAST, WHOLE, desk  # noqa: F401

ARRIVES = heard("The transfer is sent and should arrive in about twelve minutes. Anything else?")
TWO_NUMBERS = "To look at your account, I need your customer ID and the last four digits of your phone. Both of them are on your screen."
ENOUGH = "That's all I can take in one call. Nothing more will be sent. Call again whenever you like."
CUT = {
    ARRIVES: a_voice(1.2, -0.4, 2.4, -0.12),
    TWO_NUMBERS: a_voice(1.1, -0.15, 3.0, -0.1),
    ENOUGH: a_voice(1.6, -0.95, 1.0, -0.12),
}


@pytest.mark.parametrize("line, cut", CUT.items())
def test_a_line_without_its_last_sentence_is_noticed(line, cut):
    assert not HAS_ITS_LAST(as_read(line), cut)


@pytest.mark.parametrize("line, all_of_it", [
    (ARRIVES, a_voice(1.2, -0.36, 2.4, -0.86, 0.6, -0.1)),
    (TWO_NUMBERS, a_voice(1.1, -0.15, 2.4, -0.48, 1.0, -0.1)),  # Quickly read, and all there.
    (ENOUGH, a_voice(1.7, -0.94, 0.9, -1.1, 1.0, -0.2)),
    ("Is that all of it?", a_voice(1.1, -0.1)),
])
def test_one_that_is_all_there_passes(line, all_of_it):
    assert HAS_ITS_LAST(as_read(line), all_of_it)


async def says(session, monkeypatch, line, *takes):
    asked, kept, takes = [], [], list(takes)

    def stream(text, live, model):
        asked.append(text)
        yield takes.pop(0) if takes else a_voice(len(text) / 18, -0.1)

    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    monkeypatch.setattr(said_before, "keep", lambda text, *_: kept.append(text))
    await session._say_line(line, fixed=False)
    return asked, kept


async def test_one_at_his_usual_pace_is_said_once_and_not_kept(desk, monkeypatch):  # noqa: F811
    """It may be all there after all, so he doesn't say it twice. The next caller gets a new one."""
    cut = CUT[ARRIVES]
    assert WHOLE(as_read(ARRIVES), cut), "by its length alone it's whole"
    asked, kept = await says(desk[0], monkeypatch, ARRIVES, cut)
    assert asked == [ARRIVES] and kept == [] and gemini._cached(ARRIVES) is None


async def test_a_quick_one_without_its_last_sentence_is_taken_up_again(desk, monkeypatch):  # noqa: F811
    """Two pauses, as many as a line with one full stop needs. But they are a comma and a breath."""
    cut = a_voice(1.1, -0.15, 1.2, -0.16, 1.85, -0.1)
    asked, kept = await says(desk[0], monkeypatch, TWO_NUMBERS, cut)
    assert not WHOLE(as_read(TWO_NUMBERS), cut) and whole_voice._to_its_end(cut) == (True, 2)
    assert len(asked) == 2 and TWO_NUMBERS.endswith(asked[1]) and kept == []


async def test_a_whole_one_is_kept_as_before(desk, monkeypatch):  # noqa: F811
    asked, kept = await says(desk[0], monkeypatch, ARRIVES, a_voice(1.2, -0.36, 2.4, -0.86, 0.6, -0.1))
    assert asked == kept == [ARRIVES]
