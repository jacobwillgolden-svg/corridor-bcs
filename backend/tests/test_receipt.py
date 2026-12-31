"""What the page gets once it's sent, to show and print."""

import pytest

from app import shown
from app.adapters import MemoryCRMAdapter, MemoryPaymentsAdapter
from app.clock import FakeClock
from app.policy import PolicyEngine
from tests.test_backup import Caller, google  # noqa: F401  (google is a fixture)


def _sent(said: str, quote, recipient: str = ""):
    clock = FakeClock()
    policy = PolicyEngine(MemoryCRMAdapter(), MemoryPaymentsAdapter(clock=clock), clock=clock, quote_ttl_seconds=90)
    policy.record_caller_turn("CUST-1001 4412")
    assert policy.verify_caller("CUST-1001", "4412").allowed
    policy.record_caller_turn(said)
    quoted = quote(policy)
    assert quoted.allowed, quoted.reason
    prepared = policy.prepare_transfer(quoted.data["quote_id"], recipient)
    assert prepared.allowed, prepared.reason
    policy.record_agent_speech(prepared.data["readback"])
    policy.mark_readback_played()
    clock.advance(7)
    policy.record_caller_turn("Yes.")
    sent = policy.confirm_transfer(prepared.data["transfer_id"])
    assert sent.allowed, sent.reason
    result = {"allowed": True, "reason": sent.reason, **sent.data}
    return shown.step("confirm_transfer", result, policy.payments.get_quote(sent.data["quote_id"])), sent.data, clock, policy


def _to_panama():
    return _sent("Send 250 dollars to Maria Gonzalez in Panama.", lambda policy: policy.get_quote("Panama", 250), "Maria Gonzalez")


def test_a_receipt_has_all_of_it():
    event, sent, clock, policy = _to_panama()
    slip = event["result"]["receipt"]
    quote = policy.payments.get_quote(sent["quote_id"])
    assert slip["reference"] == sent["payment_id"] and policy.payments.get_payment(slip["reference"])
    assert slip["sent_at"] == clock.now()
    assert (slip["amount_usd"], slip["fee_usd"]) == (250, quote["fee_usd"])
    assert slip["total_usd"] == round(250 + quote["fee_usd"], 2)
    assert (slip["rate"], slip["rate_source"]) == (quote["rate"], quote["rate_source"])
    assert (slip["receive_amount"], slip["receive_currency"]) == (quote["receive_amount"], quote["receive_currency"])
    assert (slip["to"], slip["destination_name"], slip["route"]) == ("Maria Gonzalez", "Panama", quote["route"])
    assert slip["simulated"] is True  # On paper it must not pass for a real one.


def test_the_total_is_what_left_the_account():
    before = MemoryCRMAdapter().get_customer("CUST-1001")["balances"]["USD"]
    event, *_ = _to_panama()
    assert event["result"]["receipt"]["total_usd"] == round(before - event["result"]["balances"]["USD"], 2)


def test_nothing_of_the_account_is_on_it():
    event, *_ = _to_panama()
    slip = event["result"]["receipt"]
    assert not {"customer_id", "recipient_account_last4", "quote_id", "transfer_id", "corridor_id", "balances"} & set(slip)
    assert "CUST-1001" not in str(event) and "4412" not in str(slip)


def test_a_swap_goes_to_nobody_and_a_sale_has_no_total():
    event, *_ = _sent("Sell 100 dollars of my USDC.", lambda policy: policy.get_quote(kind="sell_coin", coin="USDC", amount_usd=100))
    slip = event["result"]["receipt"]
    assert slip["kind"] == "sell_coin" and slip["to"] == "" and "total_usd" not in slip
    assert slip["receive_amount"] == round(slip["amount_usd"] - slip["fee_usd"], 2)


def test_a_coin_shows_the_network_and_no_sum_of_coins_and_dollars():
    event, sent, *_ = _sent(
        "Send 100 dollars of USDC to Priya Shah.", lambda policy: policy.get_quote(kind="send_coin", coin="USDC", amount_usd=100), "Priya Shah"
    )
    slip = event["result"]["receipt"]
    assert (slip["to"], slip["network"], slip["fee_usd"], slip["coin_amount"]) == ("Priya Shah", sent["network"], sent["fee_usd"], sent["coin_amount"])
    assert "total_usd" not in slip


@pytest.mark.parametrize("name", ["get_quote", "prepare_transfer", "verify_caller"])
def test_only_what_was_sent_has_one(name):
    assert "receipt" not in shown.step(name, {"allowed": True}, {"amount_usd": 1.0, "fee_usd": 1.0})["result"]


def test_none_for_one_that_was_refused():
    assert "receipt" not in shown.step("confirm_transfer", {"allowed": False, "reason": "no explicit yes"}, {"amount_usd": 1.0, "fee_usd": 1.0})["result"]


async def test_the_page_gets_it_on_a_call(google):  # noqa: F811
    caller = Caller()
    await caller.turn()
    await caller.says("My customer ID is CUST-1001 and the last four is 4412.")
    await caller.says("Send 250 dollars to Panama for Maria Gonzalez.")
    assert not [event for event in caller.seen("tool") if "receipt" in event["result"]]
    await caller.says("Yes, send it.")
    (slip,) = [event["result"]["receipt"] for event in caller.seen("tool") if "receipt" in event["result"]]
    (sent,) = caller.session.state.transfers()
    assert (slip["reference"], slip["to"], slip["total_usd"]) == (sent["payment_id"], "Maria Gonzalez", 252.40)
    await caller.hang_up()
