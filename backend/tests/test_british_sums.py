"""Sums as they're said in London, "two hundred and fifty dollars", with `TELLER_WORDS`. On the screen they are the same figures as ever."""

import random
import re

import pytest

from app import gemini, said_before, spoken, whole_voice
from app.numbers import extract_numbers
from app.session import _his_words, _plain, _the_callers
from tests.test_teller_words import BOTH, SEND, _call, words  # noqa: F401

ONES = {word: at for at, word in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
ONES |= {word: 10 * at for at, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SIZES = {"thousand": 10**3, "million": 10**6, "billion": 10**9}
READ = "Please confirm: send {} to Maria Gonzalez in Colombia, the fee is {}, and they receive {} pesos. Shall I send it?"


def _value(said: str) -> int:
    """A reader of its own, which knows nothing of how the words were made."""
    total = part = 0
    for word in said.replace(" and ", " ").split():
        if word == "hundred":
            part *= 100
        elif word in SIZES:
            total, part = total + part * SIZES[word], 0
        else:
            part += ONES[word]
    return total + part


def _many():
    dice = random.Random(3)
    return [*range(12_000), *(10**size + more for size in range(4, 10) for more in (0, 1, 50, 99, 100, 101, 999, 1000, 1050)), *(dice.randrange(10**dice.randint(4, 10)) for _ in range(4000))]


@pytest.mark.parametrize("written, today, teller", [
    ("send $250 to", "send two hundred fifty dollars to", "send two hundred and fifty dollars to"),
    ("send $1,050 to", "send one thousand fifty dollars to", "send one thousand and fifty dollars to"),
    ("send $2,500 to", "send two thousand five hundred dollars to", "send two thousand five hundred dollars to"),
    ("send $1,005.10 to", "send one thousand five dollars and ten cents to", "send one thousand and five dollars and ten cents to"),
    ("the fee is $0.25,", "the fee is twenty five cents,", "the fee is twenty five cents,"),
    ("$150.01", "one hundred fifty dollars and one cent", "one hundred and fifty dollars and one cent"),
    ("10,300,000 pesos", "ten million three hundred thousand pesos", "ten million three hundred thousand pesos"),
    ("1,000,050 pesos", "one million fifty pesos", "one million and fifty pesos"),
    ("10,412,350 pesos", "ten million four hundred twelve thousand three hundred fifty pesos", "ten million four hundred and twelve thousand three hundred and fifty pesos"),
    ("160,250.5 naira", "one hundred sixty thousand two hundred fifty point five naira", "one hundred and sixty thousand two hundred and fifty point five naira"),
    ("0.0025 bitcoin", "zero point zero zero two five bitcoin", "zero point zero zero two five bitcoin"),
    ("249.97 USDT", "two hundred forty nine point nine seven USDT", "two hundred and forty nine point nine seven USDT"),
    ("Payment PAY-24018", "payment two four zero one eight", "payment two four zero one eight"),
    ("CUST-1001", "customer one zero zero one", "customer one zero zero one"),
])
def test_how_a_sum_is_said(words, written, today, teller):  # noqa: F811
    for on, said in ((False, today), (True, teller)):
        words(on)
        assert spoken.in_words(written) == said and gemini.as_read(written) == said.replace("USDT", "U-S-D-T")


def test_every_sum_is_the_figure_on_the_screen(words):  # noqa: F811
    words(True)
    for number in _many():
        said = spoken.in_words(f"{number:,}")
        assert _value(said) == number, (number, said)
        assert said.replace(" and ", " ") == spoken.in_words(f"{number:,}", british=False)
        assert not re.search(r"\band (?:\w+ )?and\b|^and\b|\band$|\band (?:hundred|thousand|million|billion)\b|\band \w+(?: \w+)? hundred", said), said
        assert spoken.in_words(f"${number:,}") == f"{said} dollar{'' if number == 1 else 's'}"


def test_every_cent_and_every_decimal(words):  # noqa: F811
    words(True)
    dice = random.Random(4)
    for dollars in (*range(1, 400), 999, 1000, 1001, 1050, 2550, 4999, 10_101):
        for cents in {1, 10, 50, 99, dice.randrange(1, 100)}:
            whole, _, part = spoken.in_words(f"${dollars:,}.{cents:02}").partition(" dollar")
            assert _value(whole) == dollars and _value(re.fullmatch(r"s? and ([\w ]+) cents?", part)[1]) == cents
    for _ in range(3000):
        whole, digits = dice.randrange(10 ** dice.randint(1, 8)), "".join(dice.choices("0123456789", k=dice.randint(1, 8)))
        before, _, after = spoken.in_words(f"{whole:,}.{digits}").partition(" point ")
        assert _value(before) == whole and "".join(str(ONES[word]) for word in after.split()) == digits


def test_what_he_says_would_be_heard_as_the_same_sum(words):  # noqa: F811
    """Our own ears, which read what a caller says."""
    words(True)
    for number in (*range(1, 3000), 4999, 10_050, 25_250, 100_100, 412_350):
        assert extract_numbers(f"{spoken.in_words(f'{number}')} dollars") == [float(number)], number


@BOTH
def test_as_many_letters_as_he_reads(words, on):  # noqa: F811
    """The check for a line that broke off counts the letters of what the voice was given, so of the longer form too."""
    words(on)
    read = gemini.as_read(READ.format("$2,550", "$19.20", "10,412,350"))
    assert (" and fifty dollars" in read) is on
    asked = gemini._speech_request(READ.format("$2,550", "$19.20", "10,412,350"))["contents"][0]["parts"][0]["text"]
    assert asked == read, "what is asked for is what is measured"
    enough = int(len(read) / 15 * whole_voice.BYTES_A_SECOND)  # As fast as he mostly is.
    assert whole_voice.seconds(enough) > len(read) / whole_voice.TOO_FAST
    assert gemini.whole_voice._EXACT.search(read) and gemini.whole_voice._READ_BACK.search(read)


SUMS = [("$250", "$2.40", "1,030,000"), ("$1,050", "$8.15", "4,326,050"), ("$150.01", "$101.10", "10,412,350"), ("$2,500", "$19.20", "10,300,000")]


@pytest.mark.parametrize("sums", SUMS)
@pytest.mark.parametrize("left", [6.0, 1.0, 0])
def test_his_own_sum_coming_back_is_known_as_before(words, sums, left):  # noqa: F811
    """Each piece of the read-back that the microphone can catch: as he says it now, without the "and", and in figures."""
    line = READ.format(*sums)
    words(True)
    now = spoken.in_words(line).split()
    inside = [at > 0 and word == "and" and now[at - 1] in ("hundred", "thousand", "million") for at, word in enumerate(now)]
    for start in range(len(now)):
        for end in range(start + 1, min(start + 12, len(now)) + 1):
            said = " ".join(now[start:end])
            plain = " ".join(word for at, word in enumerate(now[start:end], start) if not inside[at])
            if not plain:
                continue
            words(False)
            before = _the_callers(plain, line, left)
            own_before = _his_words(plain, line, 1) == len(plain.split())
            words(True)
            assert (_the_callers(said, line, left) == "") is (before == ""), (said, before)
            assert (_the_callers(plain, line, left) == "") is (before == ""), (plain, before)
            assert (_his_words(said, line, 1) == len(said.split())) >= own_before, said


@pytest.mark.parametrize("heard, callers", [
    ("send $250 to", ""), ("send two hundred and fifty dollars to", ""), ("send two hundred fifty dollars", ""), ("and fifty dollars to Maria", ""),
    ("two hundred and fifty dollars wait make it 300", "wait make it 300"), ("No, send two hundred and sixty dollars", "No, send two hundred and sixty dollars"),
    ("send two hundred and fifty dollars to Maria please", "send two hundred and fifty dollars to Maria please"), ("No, wait", "No, wait"),
])
def test_what_is_the_callers_stays_theirs(words, heard, callers):  # noqa: F811
    words(True)
    assert _the_callers(heard, READ.format("$250", "$2.40", "1,030,000"), 6.0) == callers


def test_without_the_setting_not_a_word_differs(words):  # noqa: F811
    words(False)
    for number in (*range(3000), 10_050, 1_000_050, 412_350_101):
        for form in (f"{number:,}", f"${number:,}", f"${number:,}.05", f"{number:,}.25"):
            assert spoken.in_words(form) == spoken.in_words(form, british=False)
    assert _plain("send two hundred and fifty") == ["send", "two", "hundred", "and", "fifty"], "nor does what is made of the caller's"


def test_a_recording_from_before_isnt_played_for_the_new_form(words, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(said_before, "_ROOT", tmp_path)
    old, same = "The most in one go is $1,250.", "The most in one go is $2,500."
    words(False)
    for line in (old, same):
        said_before.keep(line, b"\1\0")
    words(True)
    assert said_before.find(old) is None and said_before.find(same) == b"\1\0"
    said_before.keep(old, b"\2\0")
    assert said_before.find(old) == b"\2\0"
    words(False)
    assert said_before.find(old) == b"\1\0"


@pytest.mark.parametrize("line", [
    "Send two hundred and fifty to Priya Shah in India", "Send two hundred fifty to Priya Shah in India", "Send one thousand and fifty dollars to Priya Shah in India",
    "Send two thousand and also fifty to Priya Shah in India", "Send two thousand and fifty to Priya Shah in India", "Send one hundred and one dollars to Priya Shah in India",
    "Send a hundred and fifty dollars and ten cents to Priya Shah in India", "Send two hundred to Maria Gonzalez in Panama and fifty to Priya Shah in India",
])
def test_an_and_of_the_callers_is_understood_as_before(words, line):  # noqa: F811
    for turns in ((line,), (SEND, line.replace("Send", "No, make it")), (line, "Yes, send it"), (line, "Yes, two hundred and fifty")):
        words(False)
        before = _call(*turns)
        words(True)
        assert _call(*turns) == before, turns
