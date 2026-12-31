"""What the microphone took from his own voice is taken off what the caller said over him. A sum isn't taken apart for it: he asks again."""

import random

import pytest

from app import spoken
from app.config import MISHEARD
from app.numbers import extract_numbers
from app.session import _cuts_a_sum, _the_callers
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_noise import ID, hears  # noqa: F401
from tests.test_over_him import _said_over, _speaking

LINE = "Please confirm: send $250 to Maria Gonzalez in Panama, the fee is $2.40, so that's $252.40 in all, and they receive 250 balboas. Shall I send it?"


@pytest.mark.parametrize("heard, unclear", [
    ("send two hundred and sixty dollars", True), ("send two hundred sixty dollars", True), ("send two hundred, sixty dollars", True), ("confirm send two hundred thousand", True),
    ("send two hundred fifty dollars and ten cents", True), ("send two hundred fifty dollars fifty", True), ("the fee is two hundred", True), ("the fee is 2 hundred", True), ("they receive 250 thousand", True), ("send two hundred fifty dollars and", False), ("they receive two hundred fifty dollars and ten cents", True),
    ("the fee is wait make it 300", False), ("the fee is two dollars no make it three hundred", False), ("they receive $250 $300 please", False), ("send $260 to Maria", False),
    ("send two hundred fifty dollars", False), ("send two hundred and fifty dollars to Maria please", None), ("No, send two hundred and sixty dollars", False), ("two hundred and sixty", False), ("No, wait!", False), ("", False),
])
def test_where_a_sum_would_be_cut(heard, unclear):
    if unclear is not None:
        assert _cuts_a_sum(heard, _the_callers(heard, LINE, 6.0)) is unclear


@pytest.mark.parametrize("line, heard, callers", [
    ("May I have the last four digits of your phone number, please?", "last four 4412", "4412"), ("It's the customer ID I need, and it starts with CUST.", "it starts with CUST 1001", "1001"),
    ("The least in one go is $50. How much?", "go is $50. 300 to Maria", "300 to Maria"), ("That's another payment, so I make a new one.", "make a new one 300", "300"),
])
def test_a_number_of_theirs_after_his_words_is_no_cut(line, heard, callers):
    assert _the_callers(heard, line, 6.0) == callers and not _cuts_a_sum(heard, callers)


def test_no_part_of_a_sum_is_ever_left():
    dice = random.Random(5)
    sums = [50, 60, 200, 250, 260, 1000, 1050, 1200, 2000, 2050, 2500, 2550, 5000]
    cut = 0
    for _ in range(6000):
        his, theirs = (dice.choice(sums) if dice.random() < 0.5 else dice.randrange(1, 10_000) for _ in range(2))
        said = spoken.in_words(f"{theirs}")
        if dice.random() < 0.5:
            said = said.replace("hundred ", "hundred and ")
        cents = dice.choice(["", "", " and ten cents"])
        whole = f"{dice.choice(['please confirm send', 'confirm: send', 'send', ''])} {said} dollars{cents} to Priya".strip()
        left = _the_callers(whole, LINE.replace("$250", f"${his:,}"), dice.choice([0, 1.0, 6.0]))
        if left in ("", whole):
            continue
        if _cuts_a_sum(whole, left):
            cut += 1
        else:
            assert extract_numbers(left) in ([], extract_numbers(whole)), (his, whole, left)
    assert cut > 50


@pytest.mark.parametrize("words", ["send two hundred and sixty dollars", "send two hundred sixty dollars", "send two hundred thousand dollars to Maria"])
@pytest.mark.parametrize("left", [6.0, 1.0])
async def test_he_asks_again_and_reads_it_out_before_a_yes_counts(google, hears, words, left):  # noqa: F811
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await _speaking(caller, "Send 250 dollars to Maria Gonzalez in Panama.")
    assert "send $250 to Maria" in caller.seen("agent")[-1]["text"]
    assert (await _said_over(caller, hears, words, left))[-1] == MISHEARD
    assert caller.seen("you")[-1]["text"].startswith("Send 250"), "nothing of it counts as said"
    caller.turns = len(caller.seen("turn"))  # His question was one.
    await caller.transport.inbox.put({"type": "played"})
    await caller.says("Yes, send it.")
    assert not caller.session.state.transfers() and "$250" in caller.seen("agent")[-1]["text"], "he reads it out again first"
    await caller.transport.inbox.put({"type": "played"})
    await caller.says("Yes, send it.")
    assert [item["amount_usd"] for item in caller.session.state.transfers()] == [250.0]
    await caller.hang_up()
