"""The words of a teller in a London bank, behind `TELLER_WORDS`. Whether it's on or off for the whole run, both ways are tried here."""

import pytest

from app import hearing, teller
from app.config import CLEAR_YES
from app.script import ONLY_NOW, RIGHT_AGAIN
from tests.test_corrections import _call

BOTH = pytest.mark.parametrize("on", [False, True], ids=["today", "teller"])
SEND = "Send 200 dollars to Priya Shah in India"
READ = "Please confirm: send $200 to Priya Shah in India, the fee is $1.65, and they receive 16,680 rupees. Shall I send it?"


@pytest.fixture
def words(monkeypatch):
    def switch(on):
        for place in ("app.teller.ON", "app.hearing.TELLER_WORDS"):
            monkeypatch.setattr(place, on)

    return switch


# ---- What a caller in London says ----


@BOTH
@pytest.mark.parametrize("said, amount", [
    ("two and a half thousand", "2,500"), ("two and a half thousand dollars", "2,500"), ("a hundred and fifty", "150"), ("a hundred and fifty dollars", "150"), ("one and a half thousand", "1,500"), ("a thousand and fifty", "1,050"),
    ("two hundred and fifty", "250"), ("a hundred and one dollars", "101"), ("half a thousand dollars", "500"), ("a hundred and twenty-five", "125"),
])
@pytest.mark.parametrize("turns", [("Send {} to Priya Shah in India",), ("I'd like to send money to Priya Shah in India", "{}"), (SEND, "No, make it {}")])
def test_amounts_as_they_are_said_in_london(words, on, turns, said, amount):
    words(on)
    heard, sent = _call(*(turn.format(said) for turn in turns))
    assert f"Please confirm: send ${amount} to Priya Shah in India" in heard[-1] and not sent


@BOTH
@pytest.mark.parametrize("day", ["the third of January", "the 3rd of January", "3 January"])
def test_a_date_is_no_amount_and_no_yes(words, on, day):
    words(on)
    assert READ in _call(f"{SEND} on {day}")[0][-1]
    for answer in (f"On {day}", f"Yes, on {day}", f"Yes, send it on {day}", f"Can it go on {day}?"):
        heard, sent = _call(SEND, answer)
        assert not sent, answer
        if on or answer != "On 3 January":  # Today that's a name to him, and he asks for the last one.
            assert heard[-1].endswith(READ), (answer, heard[-1])


@BOTH
@pytest.mark.parametrize("yes", ["Yes, send it", "Yes please", "Yes", "Yes, please do", "Yes, go on then", "Yeah, go ahead"])
def test_a_yes_is_the_same_yes(words, on, yes):
    words(on)
    assert _call(SEND, yes)[1] == [("dollars", 200.0, "", "Priya Shah")]


@pytest.mark.parametrize("said, amount", [("two and a quarter thousand", "2,250"), ("two and three quarter thousand dollars", "2,750"), ("one and three-quarters of a thousand", "1,750")])
def test_a_quarter_of_a_thousand_more(words, said, amount):
    """Without the setting it's $2 or $250. He reads it back, so nobody sent that, but they had to say it again."""
    words(True)
    assert f"send ${amount} to Priya Shah" in _call(f"Send {said} to Priya Shah in India")[0][-1]


@pytest.mark.parametrize("day", ["the third of January", "the 3rd of January", "3 January", "January the third", "the twenty-first of March", "the thirty-first of May"])
def test_he_says_that_it_goes_now(words, day):
    """As he does to "tomorrow". And "the twenty-first" isn't twenty dollars."""
    words(True)
    for turns in ((f"Send a hundred and fifty to Priya Shah in India on {day}",), ("Send a hundred and fifty to Priya Shah in India", f"Yes, send it on {day}")):
        heard, sent = _call(*turns)
        assert heard[-1].startswith(f"{ONLY_NOW} Please confirm: send $150 to Priya Shah") and not sent, heard


@pytest.mark.parametrize("line, name", [
    ("Send 60 dollars to April Jones in India", "April Jones"), ("Send 60 dollars to May Lee in India", "May Lee"), ("Send 60 to June Carter in India, the rent is due on the 21st of January", "June Carter"),
    ("It's for the third of January. Send 60 dollars to Priya Shah in India", "Priya Shah"), ("Send 60 dollars to Priya Shah in India, she needs it by the third of January", "Priya Shah"),
])
def test_a_month_can_be_a_name_and_a_date_can_be_an_aside(words, line, name):
    words(True)
    heard = _call(line)[0][-1]
    assert f"send $60 to {name} in India" in heard and ONLY_NOW not in heard


def test_the_rules_for_a_yes_hear_every_word(words):
    """The date is only left out where he works out what they want."""
    words(True)
    assert hearing.clean("Yes, on the third of January") == "Yes, on the third of January"
    assert "third" not in hearing.without_dates("150 on the third of January")
    assert {CLEAR_YES, RIGHT_AGAIN}.isdisjoint(teller.WORDS)
