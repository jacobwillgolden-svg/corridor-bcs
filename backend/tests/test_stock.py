"""His fixed lines are made once, slowly, and never at a caller's expense."""

from collections import OrderedDict

import pytest

from app import gemini, limits, said_before, stock
from app.config import TTS_MODEL
from tests.test_backup import google  # noqa: F401


@pytest.fixture
def shelf(google, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(said_before, "_ROOT", tmp_path / "said")
    monkeypatch.setattr(gemini, "_spoken", OrderedDict())
    monkeypatch.setattr(limits.tts, "MINUTE", 1000)
    return google


def test_each_is_made_once(shelf):
    days = []

    def wait(seconds):
        if seconds == stock.LOOK_AGAIN:  # The day has had its share. The next one begins.
            days.append(shelf.hits)
            assert len(days) < 5, "it never ends"
            limits.tts._entry(TTS_MODEL)["total"] = 0

    stock.fill(wait)
    assert all(said_before.find(line) for line in stock.LINES), [line for line in stock.LINES if not said_before.find(line)]
    assert shelf.hits == len(stock.LINES) == len(set(stock.LINES))
    assert days == list(range(stock.MOST_A_DAY, len(stock.LINES), stock.MOST_A_DAY)), "never more in a day than its share"
    stock.fill(wait)
    assert shelf.hits == len(stock.LINES), "a new start of the server makes none again"


def test_it_waits_while_somebody_calls_and_on_a_busy_day(shelf, monkeypatch):
    monkeypatch.setattr(stock, "LINES", stock.LINES[:1])
    assert limits.tts.admit(TTS_MODEL, "a call")
    seen = []

    def wait(seconds):
        seen.append((seconds, shelf.hits))
        if len(seen) == 1:
            limits.tts.release("a call")
            limits.tts._entry(TTS_MODEL)["total"] = stock.MOST_A_DAY
        elif len(seen) == 2:
            limits.tts._entry(TTS_MODEL)["total"] = 0

    stock.fill(wait)
    assert seen == [(stock.LOOK_AGAIN, 0), (stock.LOOK_AGAIN, 0), (stock.EVERY, 1)]


def test_without_a_place_to_keep_them_none_is_made(google, monkeypatch):  # noqa: F811
    monkeypatch.setattr(said_before, "_ROOT", None)
    stock.fill(lambda seconds: pytest.fail("nothing to wait for"))
    assert google.hits == 0


def test_a_line_that_fails_doesnt_stop_the_others(shelf, monkeypatch):
    monkeypatch.setattr(stock, "LINES", stock.LINES[:3])
    real = gemini.speak_stream
    monkeypatch.setattr(stock, "speak_stream", lambda line, live: 1 / 0 if line == stock.LINES[1] else real(line, live))
    stock.fill(lambda seconds: None)
    assert [bool(said_before.find(line)) for line in stock.LINES] == [True, False, True]
