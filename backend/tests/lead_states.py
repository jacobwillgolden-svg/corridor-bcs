"""The states a call can be in when the model leads, made with the real tools and without a call. For the tests of single sentences."""

from app.calls import register_call, run_payment_tool

ID = "I'm CUST-1001 and the last four is 4412."
SEND = "Send 250 dollars to Maria Gonzalez in Panama."
WISH = {"kind": "send_dollars", "amount_usd": 250, "destination": "Panama", "recipient_name": "Maria Gonzalez"}


def do(state, name, **args):
    return run_payment_tool(state.session_id, name, args)


def start(*turns):
    state = register_call("one-sentence-each")
    state.leading = state.policy.open_prices = True
    for turn in turns:
        state.record_caller(turn)
    return state


def hello():
    return start("Hi, what can you do?")


def wrong_id():
    state = start("I'm CUST-1001 and the last four is 9999.")
    assert not do(state, "verify_caller", customer_id="CUST-1001", phone_last4="9999")["allowed"]
    return state


def known(*turns):
    state = start(ID)
    assert do(state, "verify_caller", customer_id="CUST-1001", phone_last4="4412")["allowed"]
    for turn in turns:
        state.record_caller(turn)
    return state


def compared():
    state = start("What's the cheapest way to get 250 dollars to Maria in Panama?")
    assert do(state, "compare_ways", amount_usd=250, destination="Panama")["allowed"]
    return state


def rate():
    state = start("What's bitcoin at?")
    assert do(state, "look_up_rate", what="bitcoin")["allowed"]
    return state


def left():
    state = known("What's my limit?")
    assert do(state, "look_at_account", what="left_today")["allowed"]
    return state


def over():
    state = known("Send 6000 dollars to Maria Gonzalez in Panama.")
    assert do(state, "prepare_transfer", **{**WISH, "amount_usd": 6000})["reason"] == "over limit"
    return state


def waits():
    state = known(SEND)
    assert do(state, "prepare_transfer", **WISH)["allowed"]
    state.policy.record_agent_speech(state.policy.prepared.readback)
    state.policy.mark_readback_played()
    return state


def sent():
    state = waits()
    state.record_caller("Yes, send it.")
    assert do(state, "confirm_transfer", transfer_id=state.policy.prepared.transfer_id)["allowed"]
    return state


def payments():
    state = known("Where are my last payments?")
    assert do(state, "look_at_account", what="payments")["allowed"]
    return state


MAKE = {"hello": hello, "wrong_id": wrong_id, "known": known, "compared": compared, "rate": rate, "left": left, "over": over, "waits": waits, "sent": sent, "payments": payments}
