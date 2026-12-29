"""On a call somebody asked him what he can do. He said to how many countries he sends, which is true, and it was taken for an amount, twice. What
was left asked for their ID: "That one I can only do once I know who you are.\""""

import pytest

from app import countries, lead
from tests.test_backup import google  # noqa: F401
from tests.test_lead import _state, call, last, model  # noqa: F401

COUNTRIES = len(set(countries.PAYOUT_NAMES.values()))
WHAT_HE_DOES = (
    "I can send dollars from the States to about twenty-seven countries, or send bitcoin, ether, USDT, and USDC anywhere.",
    "I can send dollars from the US to over twenty countries, or send bitcoin, ether, USDT, and USDC anywhere.",
    "Dollars go to 27 countries.",
    "We cover twenty-seven different countries.",
)


@pytest.mark.parametrize("line", WHAT_HE_DOES)
def test_to_how_many_countries_he_sends_is_true(line):
    assert COUNTRIES == 27
    assert lead.lead_guard.checked(_state(), line)[1] is None


@pytest.mark.parametrize("line", [
    "I can send dollars from the US to about forty countries, or send USDC anywhere.",
    "I can send dollars from the US to over thirty countries, or send USDC anywhere.",
    "Your $27 is on its way to those countries.",
    "I can send 27 dollars to 27 countries.",
    "The fee is $27, and we cover 27 countries.",
    "It takes 27 minutes to reach 27 countries.",
])
def test_no_other_figure_gets_through_with_it(line):
    assert lead.lead_guard.checked(_state(), line)[1], line


@pytest.mark.skipif(not lead.ON, reason="only when the model leads")
@pytest.mark.parametrize("asked, says", [
    ("What can you do?", WHAT_HE_DOES[0]),
    ("Tell me what you can do. What abilities do you have?", WHAT_HE_DOES[1]),
    ("Who are you?", "I'm the clerk here, made of paper. I send dollars from the US to twenty-seven countries."),
    ("How does it work?", "You tell me who and where, and I read it back before anything moves."),
])
async def test_what_he_does_is_answered_without_an_id(model, asked, says):  # noqa: F811
    model.on(asked, says)
    caller = await call(asked)
    assert last(caller).endswith(says) and not caller.session.policy.verified
    await caller.hang_up()


@pytest.mark.skipif(not lead.ON, reason="only when the model leads")
@pytest.mark.parametrize("asked, says", [
    ("What's my balance?", "Your balance is 3,000 dollars."),
    ("What can I still send today?", "You can still send 3,000 dollars today."),
    ("Is Maria in my contacts?", "Yes, Maria Gonzalez is in your contacts."),
])
async def test_what_is_theirs_waits_for_the_id(model, asked, says):  # noqa: F811
    model.on(asked, says)
    model.on("wasn't spoken", says)
    caller = await call(asked)
    assert last(caller).endswith(lead.TELL_WHO), last(caller)
    assert not any(private in str(caller.seen("agent")) for private in ("3,000", "Gonzalez"))
    await caller.hang_up()


@pytest.mark.parametrize("asked, line", [
    ("What's my balance?", lead.TELL_WHO),
    ("Tell me what you can do. What abilities do you have?", lead.TELL_WHO),
    ("So, can you tell me if my payment arrived?", lead.TELL_WHO),
    ("Hi, has my money arrived?", lead.TELL_WHO),
    ("Can you show me my past transfers?", lead.TELL_WHO),
    ("Send 200 to Maria.", lead.DO_WHO),
    ("Can you cancel my last payment?", lead.DO_WHO),
    ("I want to swap a hundred USDC.", lead.DO_WHO),
    ("Do the same transfer as last time.", lead.DO_WHO),
    ("", lead.DO_WHO),
])
def test_he_says_what_they_asked_for(asked, line):
    assert lead.who_is_it(asked) == line
