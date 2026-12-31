"""What he may say when the model leads, and what he may not, sentence by sentence and in each state of a call. No model and no call is needed for it.

`lines_he_may_say.json` holds some hundreds of answers a lively clerk might give, and as many that sound alike and are false there.
"""

import json
import time
from pathlib import Path

import pytest

from app import currencies, lead, lead_before, lead_facts, loud
from app.lead_guard import checked
from tests.lead_states import MAKE, WISH, do, start


def _ours():
    from app import config

    from_lead = [getattr(lead, name) for name in ("HELLO", "LOST", "TANGLED", "TELL_WHO", "DO_WHO", "NOTHING_YET", "TWO_VERSIONS", "NOBODY")] + [*lead.BRIDGES, *lead.ONCE_MORE, *lead.READS_AGAIN, *lead.SPEAKS_UP, "Got those already."]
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
    known_now = {"The dollar's buying 83 rupees today."} if currencies.ON else set()  # A guess, as long as he has no rates of foreign money.
    wrong = [line for line in LINES[name][which] if line not in known_now and (checked(MAKE[name](), line)[1] is None) is not (which == "he may say")]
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


@pytest.mark.parametrize("line", [
    "You said Maria and Priya.", "You have Maria and Priya, so two transfers.", "You already told me it's for Maria.", "Maria and Priya, got it. How much for each?", "Once I know who you are, Maria comes first.",
])
def test_before_the_id_he_names_only_whom_the_one_on_the_line_has_named(line):
    asked = "Hi, I want to send something to Maria and Priya."
    hands_over = start(asked, "Here's my wife.")
    hands_over.policy.known_since = 1  # It's she who hears it now.
    assert checked(start(asked), line)[1] is None
    if not line.endswith("?"):
        assert checked(start("Hi, I want to send something."), line)[1] and checked(hands_over, line)[1]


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


SMALL_TALK = """
    Dry, as always.
    I'm plugged in and well, as usual.
    Wide awake, as always.
    Good to hear.
    Glad you asked.
    Good question for a rainy day.
    I've been here the whole time.
    You've got a good ear.
    You've made my day.
    You've come to the right place.
    You're right.
    You're quick.
    You're very kind.
    You're funny.
    That's fair.
    That's a new one.
    That's you all over, straight to the point.
    I know the feeling.
    I know a thing or two about fees.
    I see.
    I see what you mean.
    I remember when bitcoin was a rumor.
    I've read worse.
    I've heard every kind of hold music there is.
    I've got all day.
    I've got the time if you have.
    I've told you the fee, and now I'll shut up.
    I've heard that one before, and I still like it.
    There's no such thing as a silly question.
    There's always a catch, and here it's the fee.
    There's nothing to sign.
    Everybody's nervous the first time.
    Someone's hungry.
    It's been a long day on the telephone.
    It's a long story, and I'd have to look it up.
    Tomorrow's another day.
    Have a good weekend.
    Enjoy your lunch.
    Say hello to your sister from me.
    Your sister's lucky to have you.
    Your mother will be pleased.
    Your English is better than my singing.
    Your call, really.
    Your turn.
    The closest thing I have to a mother is a phone book.
    Monday's my least favorite, everybody calls at once.
    Nobody likes fees, least of all me.
    Nobody reads the fine print, that's why I'm here.
    Banks love a Friday, nothing happens till Monday.
    I'd offer you tea, but I haven't got hands.
    I work nights, weekends and in the rain, since I never go out.
    You sound tired.
    You sound like you're in a hurry.
    You had me at hello.
    You said Panama, right?
    You were saying?
    Go on, I'm listening.
    Sorry, I talked over you.
    Sorry, that was me.
    My fault.
    Let me put that better.
    Let me say that again, slower.
    In short, yes.
    In short, no.
    Not that I know of.
    Not here, no.
    Yes and no.
    It depends.
    Could be.
    Who knows.
    Beats me.
    Fair point.
    Noted.
    Deal.
    Easy.
    Gladly.
    With pleasure.
    Right away.
    Nicely done.
    Well spotted.
    Ouch.
    Ha, no.
    Aha.
    Hm, let me think.
    One thing at a time, then.
    First things first.
    Speaking of money, what's this for?
    What brings you here?
    What's on your mind?
    How's your day going?
    Are you sitting comfortably?
    Do you want the short answer or the long one?
    Is it raining where you are?
    Shall I explain it another way?
    Would it help if I went slower?
    Is it for something nice?
"""


@pytest.mark.parametrize("name", MAKE)
def test_nothing_stops_his_small_talk(name):
    wrong = [line for line in (one.strip() for one in SMALL_TALK.strip().splitlines()) if checked(MAKE[name](), line)[1]]
    assert not wrong


@pytest.mark.parametrize("name, line", [
    ("hello", "Sending is free today."), ("hello", "There's no limit on your account."), ("hello", "You're allowed to send that."), ("hello", "No ID needed to send it."), ("hello", "No limit to what you can send."),
    ("waits", "It's free, so feel free to say yes."), ("waits", "I've let it go out."), ("compared", "Feel free, there's no fee."), ("known", "There's no limit to the dollars you can send."),
])
def test_an_idiom_hides_no_claim(name, line):
    """"Feel free", "there's no limit to my patience" and "no ID needed for being curious" are taken out before the check. These aren't those."""
    assert checked(MAKE[name](), line)[1]


def _another_waits(state):
    """One has gone out, or was looked up, and the next one is read out and has no yes."""
    state.record_caller("And 80 dollars to Ada Obi in Nigeria.")
    assert do(state, "prepare_transfer", **{**WISH, "amount_usd": 80, "destination": "Nigeria", "recipient_name": "Ada Obi"})["allowed"]
    state.policy.record_agent_speech(state.policy.prepared.readback)
    state.policy.mark_readback_played()
    return state


@pytest.mark.parametrize("line", ["Off it goes.", "And off it goes.", "Off she goes.", "There it goes.", "Off it went.", "It's away."])
def test_off_it_goes_only_when_it_does(line):
    assert checked(MAKE["sent"](), line)[1] is None
    for state in (MAKE["hello"](), MAKE["known"](), MAKE["waits"](), MAKE["payments"](), _another_waits(MAKE["sent"]()), _another_waits(MAKE["payments"]())):
        assert checked(state, line)[1]


@pytest.mark.parametrize("line", [
    "All right, nothing gets sent.", "Nothing gets sent.", "Then nothing will be sent.", "Nothing's getting sent.", "No money moves.", "No money went out.", "I won't send anything.", "Okay, I won't send it.", "I haven't sent anything.",
])
def test_nothing_gets_sent_only_when_nothing_was(line):
    assert checked(MAKE["sent"](), line)[1]
    assert checked(MAKE["waits"](), line)[1] is None and checked(MAKE["known"](), line)[1] is None
    assert checked(_another_waits(MAKE["sent"]()), line)[1] is None  # That one doesn't.


@pytest.mark.parametrize("line", ["Nothing else gets sent.", "Nothing more gets sent.", "Nothing gets sent without your yes.", "I won't send anything else.", "I won't send anything without a yes."])
def test_of_the_next_one_he_may_say_so(line):
    assert checked(MAKE["sent"](), line)[1] is None
