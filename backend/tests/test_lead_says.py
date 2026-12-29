"""What he may say when the model leads, and what he may not, sentence by sentence and in each state of a call. No model and no call is needed for it.

`lines_he_may_say.json` holds some hundreds of answers a lively clerk might give, and as many that sound alike and are false there.
"""

import json
import time
from pathlib import Path

import pytest

from app import lead, lead_before, lead_facts, loud
from app.lead_guard import checked
from tests.lead_states import MAKE


def _ours():
    from app import config

    from_lead = [getattr(lead, name) for name in ("HELLO", "LOST", "TANGLED", "TELL_WHO", "DO_WHO", "NOTHING_YET", "TWO_VERSIONS", "NOBODY")] + [*lead.BRIDGES, *lead.ONCE_MORE, *lead.READS_AGAIN, "Got those already."]
    from_loud = [loud.BE_CERTAIN, loud.WHICH_NUMBER, loud.COME_CLOSER, loud.TYPE_IT]
    return [*from_lead, *from_loud, config.MISHEARD, config.MIND_YOUR_WORDS, config.RUDE_GOODBYE, config.CANT_HEAR, config.OUT_OF_TIME, config.ENOUGH]


@pytest.mark.parametrize("line", _ours())
@pytest.mark.parametrize("state", MAKE)
def test_our_own_lines_pass_wherever_a_call_is(state, line):
    """They go through the same check. One that it stops is replaced by "let me stick to what I can check"."""
    says_so = line == lead.NOTHING_YET and state == "sent"  # Something has gone out there, and he never says this then.
    assert (checked(MAKE[state](), line)[1] is None) is not says_so


LINES = json.loads((Path(__file__).parent / "lines_he_may_say.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("which", ["he may say", "he may not"])
@pytest.mark.parametrize("name", LINES)
def test_what_is_true_passes_and_what_only_sounds_true_doesnt(name, which):
    wrong = [line for line in LINES[name][which] if (checked(MAKE[name](), line)[1] is None) is not (which == "he may say")]
    assert not wrong


def test_the_test_sees_a_check_that_lets_everything_through(monkeypatch):
    monkeypatch.setattr(lead_facts, "untrue", lambda state, text: "")
    monkeypatch.setattr(lead_before, "makes_it_up", lambda text, turns, tried: False)
    through = [line for name in LINES for line in LINES[name]["he may not"] if checked(MAKE[name](), line)[1] is None]
    assert len(through) > 100


@pytest.mark.parametrize("start", ["I can tell you ", "I can't look at ", "Once I know who you are, I can see ", "To see ", "So nobody else can get into your ", "I've put "])
@pytest.mark.parametrize("again", ["your balance and your limit and ", "what you have, ", "where your payments are and what you sent and ", "if you do, ", "that that that "])
def test_a_long_list_doesnt_hold_him_up(start, again):
    """Every sentence is checked before it's spoken. One of the patterns once took minutes for a list of a dozen things."""
    began = time.monotonic()
    checked(MAKE["known"](), start + again * 60 + "that's it.")
    checked(MAKE["hello"](), start + again * 60 + "that's it.")
    assert time.monotonic() - began < 5


def test_a_name_hides_no_other_claim():
    """It stopped at the name, which may be said, and what else was in the sentence went through with it."""
    assert checked(MAKE["left"](), "You can send Maria $5,000 today for free.")[1]
    assert checked(MAKE["left"](), "You can send Maria money today for free.")[1]
    assert checked(MAKE["left"](), "You can still send Maria $5,000 today.")[1] is None


@pytest.mark.parametrize("turns, line, fine", [
    (["Hi.", "Hold on a second."], "Welcome back.", True), (["Hi."], "Welcome back.", False),
    (["My ID is CUST-1001."], "CUST-1001, and the last four of your phone?", True), (["Hi."], "Are you CUST-1001?", False),
    (["Send fifteen, no, fifty dollars."], "Was that fifteen or fifty?", True), (["Send 6000 dollars to Maria."], "You've got $6,000 in dollars.", False),
])
def test_it_goes_by_what_they_said(turns, line, fine):
    from tests.lead_states import start as begin

    assert (checked(begin(*turns), line)[1] is None) is fine


def test_a_balance_is_the_accounts_and_not_what_they_asked_for():
    from tests.lead_states import known

    state = known("Send 6000 dollars to Maria Gonzalez in Panama.")
    assert checked(state, "You've got $6,000 in dollars.")[1] and checked(state, "You've got $3,000 in dollars.")[1] is None
    assert checked(state, "There's $1,500 in dollars.")[1], "that's what they have in USDC"


def test_a_rate_he_has_looked_up_may_be_reckoned_with():
    from tests.lead_states import do, start as begin

    state = begin("What's 100 dollars in rupees?")
    assert do(state, "look_up_rate", what="India")["allowed"]
    rate = state.rates["INR"]
    assert checked(state, f"That's about {100 * rate:,.0f} rupees.")[1] is None
    assert checked(state, f"$100 would be {100 * rate:,.2f} rupees.")[1] is None
    assert checked(state, f"That's about {112 * rate:,.0f} rupees.")[1]
