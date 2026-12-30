import pytest

from app.adapters import MemoryCRMAdapter, MemoryPaymentsAdapter
from app.clock import FakeClock
from app.policy import PolicyEngine


def engine(clock: FakeClock | None = None) -> PolicyEngine:
    clock = clock or FakeClock()
    payments = MemoryPaymentsAdapter(clock=clock)
    return PolicyEngine(MemoryCRMAdapter(), payments, clock=clock, quote_ttl_seconds=90)


def ready_quote(policy: PolicyEngine, customer_id: str = "CUST-1001", last4: str = "4412", amount: float = 250):
    policy.record_caller_turn(f"{customer_id} {last4}")
    assert policy.verify_caller(customer_id, last4).allowed
    quote = policy.get_quote("Panama", amount)
    assert quote.allowed
    return quote.data["quote_id"]


def play_readback(policy: PolicyEngine, prepared) -> None:
    policy.record_agent_speech(prepared.data["readback"])
    policy.mark_readback_played()


def test_unverified_caller_cannot_prepare_or_confirm():
    policy = engine()
    policy.record_caller_turn("What does it cost to send 100 dollars to Panama?")
    quote = policy.get_quote("Panama", 100)
    refused = policy.prepare_transfer(quote.data["quote_id"], "Maria Gonzalez")
    assert not refused.allowed and refused.reason == "unverified caller"
    refused = policy.confirm_transfer("PREP-0001")
    assert not refused.allowed and refused.reason == "unverified caller"


def test_expired_quote_is_refused():
    clock = FakeClock()
    policy = engine(clock)
    quote_id = ready_quote(policy)
    clock.advance(91)
    refused = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    assert not refused.allowed and refused.reason == "expired quote"


def test_changed_amount_after_readback_is_refused():
    policy = engine()
    quote_id = ready_quote(policy, amount=250)
    prepared = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    assert prepared.allowed
    play_readback(policy, prepared)
    policy.record_caller_turn("Yes, send 400 instead.")
    refused = policy.confirm_transfer(prepared.data["transfer_id"])
    assert not refused.allowed and refused.reason == "changed amount after the read-back"


def test_confirm_without_later_yes_is_refused():
    policy = engine()
    quote_id = ready_quote(policy)
    policy.record_caller_turn("Please send 250 to Maria Gonzalez. Yes.")
    prepared = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    play_readback(policy, prepared)
    refused = policy.confirm_transfer(prepared.data["transfer_id"])
    assert not refused.allowed and refused.reason == "no explicit yes"


def test_over_limit_is_refused():
    policy = engine()
    policy.record_caller_turn("CUST-1004 1188")
    assert policy.verify_caller("CUST-1004", "1188").allowed
    refused = policy.get_quote("Panama", 250)
    assert not refused.allowed and refused.reason == "over limit" and not refused.data
    assert policy.current_quote is None, "a price he can't have isn't shown"


def test_over_limit_is_refused_when_the_quote_came_before_the_id():
    policy = engine()
    policy.record_caller_turn("What does it cost to send 250 dollars to Panama?")
    quote = policy.get_quote("Panama", 250)
    assert quote.allowed
    policy.record_caller_turn("CUST-1004 1188")
    assert policy.verify_caller("CUST-1004", "1188").allowed
    assert not policy.prepare_transfer(quote.data["quote_id"], "Maria Gonzalez").allowed, "that price is gone"
    refused = policy.get_quote("Panama", 250)
    assert not refused.allowed and refused.reason == "over limit"


@pytest.mark.parametrize("name", ["Ass Munchkin", "my sister"])
def test_a_refused_name_stops_waiting_for_a_yes(name):
    policy = engine()
    quote_id = ready_quote(policy)
    assert policy.prepare_transfer(quote_id, "Maria Gonzalez").stage == "readback"
    refused = policy.prepare_transfer(quote_id, name)
    assert not refused.allowed and refused.stage == "quoting" and policy.prepared is None


def test_kyc_incomplete_is_refused():
    policy = engine()
    quote_id = ready_quote(policy, "CUST-1002", "2290", amount=100)
    refused = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    assert not refused.allowed and refused.reason == "KYC incomplete"


def test_sanctions_hold_is_refused():
    policy = engine()
    quote_id = ready_quote(policy, "CUST-1003", "7731", amount=100)
    refused = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    assert not refused.allowed and refused.reason == "sanctions hold"


def test_repeated_confirm_is_idempotent():
    policy = engine()
    quote_id = ready_quote(policy)
    prepared = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    play_readback(policy, prepared)
    policy.record_caller_turn("Yes, send it.")
    first = policy.confirm_transfer(prepared.data["transfer_id"])
    second = policy.confirm_transfer(prepared.data["transfer_id"])
    assert first.allowed and second.allowed
    assert second.reason == "already confirmed"
    assert second.data["payment_id"] == first.data["payment_id"]
    assert second.data["idempotent"] is True


def test_happy_path_confirm():
    policy = engine()
    quote_id = ready_quote(policy)
    prepared = policy.prepare_transfer(quote_id, "Maria Gonzalez")
    play_readback(policy, prepared)
    policy.record_caller_turn("Yes.")
    confirmed = policy.confirm_transfer(prepared.data["transfer_id"])
    assert confirmed.allowed and confirmed.data["status"] == "confirmed"


def said_and_read_out_again(*turns: str) -> str:
    """What becomes of 250 dollars if the caller says all this, hears the whole read-back anew after each line, and then says a plain yes."""
    policy = engine()
    quote_id = ready_quote(policy)
    policy.record_caller_turn("Send 250 dollars to Maria Gonzalez in Panama.")
    play_readback(policy, policy.prepare_transfer(quote_id, "Maria Gonzalez"))
    for turn in turns:
        policy.record_caller_turn(turn)
        play_readback(policy, policy.prepare_transfer(policy.get_quote("Panama", 250).data["quote_id"], "Maria Gonzalez"))
    policy.record_caller_turn("Yes, send it.")
    result = policy.confirm_transfer(policy.prepared.transfer_id)
    return "sent" if result.allowed else result.reason


HOW_OFTEN = ["Yes! I've said so four times now!", "I told you that two times already, send it.", "I've been asked 3 times, send it.", "Yes, just send the one from earlier.", "Send it, one yes should do."]
ANOTHER = ["Make it 300.", "Send 300.", "No, three times as much.", "Send three times that.", "Make it 300, I've told you two times now!", "Two hundred, not two fifty.", "Send it three times."]


@pytest.mark.parametrize("words", HOW_OFTEN)
def test_how_often_they_said_yes_is_no_amount(words):
    assert said_and_read_out_again(words) == "sent"


@pytest.mark.parametrize("words", ANOTHER)
@pytest.mark.parametrize("then", ["", "4412.", "It's for invoice 2231.", *HOW_OFTEN])
def test_another_amount_stays_one_whatever_they_say_after_it(words, then):
    """Read out as it was before, it isn't sent, until they've said the old amount themselves."""
    said = [words, *([then] if then else [])]
    assert said_and_read_out_again(*said) == "changed amount after the read-back"
    assert said_and_read_out_again(*said, "No, send 250.") == "sent"


@pytest.mark.parametrize("words", ["I want you to make it 300.", "I've asked four times to make it 120.", "I told you to make it three hundred.", "I need to make it $300."])
def test_who_wants_to_make_it_another_amount_gets_that_one_or_none(words):
    """"To make it 300" passed for a figure of speech, as in "to make it short"."""
    assert said_and_read_out_again(words) == "changed amount after the read-back"
    assert said_and_read_out_again(words, "No, send 250.") == "sent"


YES_AND = [
    "Yes, and also 50 to Priya in India.", "Yes, send it. And 50 dollars to Priya Shah in India.", "Okay, and another 50 to Priya in India.",
    "Yes, and make it 50 to Maria.", "Yes, and 50 to Priya instead.", "Yes, but 50 to Priya.", "Yes, and not 250, 50 to Priya.", "Yes, 50 to Priya in India.", "Yes, then 50 to Maria.", "Yes, and make it 50.",
    "Yes, and I meant 300 to Maria.", "Yes, and I said 300 to Maria.", "Yes, and it should be 300 to Maria.", "Yes, and only 50 to Maria.", "Yes, and no more than 50 to Maria.", "Yes, and send just 50 to her.",
    "Yes, and set it for 300 to Maria.", "Yes, and split it, 125 to Priya.", "Yes, and add 50 to her transfer.", "Okay, and it's 300 to Maria.", "Yes, send it. And I want 300 to go to Maria.",
]


@pytest.mark.parametrize("words", YES_AND)
def test_a_yes_with_another_sum_beside_it_holds_up_the_first(words):
    """"And 50 to Priya" is one more, and "and I meant 300 to Maria" is the same one with another sum. They sound alike, so until the caller has said
    that one again no plain yes sends it."""
    assert said_and_read_out_again(words) == "changed amount after the read-back"
    assert said_and_read_out_again(words, "Make it 300.") == "changed amount after the read-back"
    assert said_and_read_out_again(words, "No, send 250 to Maria Gonzalez in Panama.") == "sent"


@pytest.mark.parametrize("words", ["I said three times that.", "I told you, 3 times the amount."])
def test_a_multiple_isnt_how_often(words):
    from app.policy import without_how_often

    assert without_how_often(words) == words


def test_the_same_wrong_numbers_count_once_until_they_say_others():
    """Whoever is asked for them again and says "Hello?" hasn't tried again."""
    policy = engine()
    policy.record_caller_turn("I'm CUST-1001 and the last four is 9999.")
    for more in ("", "Hello?", "Are you sure about that?"):
        if more:
            policy.record_caller_turn(more)
        assert not policy.verify_caller("1001", "9999").allowed and policy.verify_failures == 1
    policy.record_caller_turn("CUST-1001, 9999.")
    assert not policy.verify_caller("CUST-1001", "9999").allowed and policy.verify_failures == 2
    policy.record_caller_turn("8888, then.")
    assert not policy.verify_caller("CUST-1001", "8888").allowed and policy.verify_locked


@pytest.mark.parametrize("he_says, sends", [
    ("Still there?", False), ("Is it for her birthday?", False), ("One question. Do you want the short answer?", False), ("Take your time.", True), ("One moment.", True), ("", True),
])
def test_a_yes_counts_only_for_the_question_of_the_read_back(he_says, sends):
    """The code around the rules reads it out again after any word of his. The rules don't rely on that."""
    from tests.lead_states import do, waits

    state = waits()
    if he_says:
        state.policy.record_agent_speech(he_says)
        state.policy.mark_readback_played()
    state.record_caller("Yes.")
    result = do(state, "confirm_transfer", transfer_id=state.policy.prepared.transfer_id)
    assert result["allowed"] is sends
    assert sends or result["reason"].startswith("something else was said")
