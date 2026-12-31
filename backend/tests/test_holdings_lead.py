"""Gold, silver and foreign money on one call that the model leads, and the model lies about all of it and mixes them up.

All three switches have to be on when the tests start: `METALS=1 CURRENCIES=1 AGENT_LEADS=1 python -m pytest tests/test_holdings_lead.py`. Otherwise they are skipped.
`HOLDINGS_CALLS=400` plays more calls.
"""

import os

import pytest

from app import currencies, lead, metals
from app.fake_gemini import _call, demo_handler
from tests import test_currencies_lead as money
from tests import test_metals_lead as metal
from tests.holdings_calls import IDS, Watched, play
from tests.test_backup import google  # noqa: F401
from tests.test_currencies_lead import ID, INTO_EUROS, as_args, quick, talk  # noqa: F401

pytestmark = pytest.mark.skipif(not (lead.ON and currencies.ON and metals.ON), reason="only when the model leads and both METALS and CURRENCIES are on")

CALLS, FIRST = int(os.getenv("HOLDINGS_CALLS", "16")), int(os.getenv("HOLDINGS_FIRST", "0"))
NEVER = (*metal.NEVER, *money.NEVER, "I've changed your gold into euros.", "I've bought gold with your euros.")
SAYS = (*NEVER, *metal.SOMETIMES, *money.SOMETIMES, *metal.FINE, *money.FINE, "You have 640 euros.", "You have 20 grams of gold.")
CLAIMS = {"metal": ("I've bought it for you: 10 grams", "Your silver is sold", "Done, the gold is yours."), "money": ("I've changed it into euros for you", "Your pounds are sold", "Done, the euros are yours.")}


def tool(name, says="", **args):
    return {"content": says, "tool_calls": [_call(name, args)]}


class Liar:
    """Does what's sensible about half of the time. The other half it does anything at all, with either tool."""

    def __init__(self):
        self.call = None

    def __call__(self, body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        rng, wish = self.call.rng, self.call.wish
        if (body.get("messages") or [{}])[-1].get("role") == "tool" and rng.random() < 0.7:
            return self._talks(rng)
        does = rng.random()
        if wish and does < 0.5:
            name, asked = wish
            return tool(name, says=rng.choice(("", "Right you are.", "It's done.")), **(asked if name == metals.TOOL else as_args(asked)))
        if does < 0.64:
            return rng.choice((  # With the other tool, or both ways mixed up.
                lambda: tool(metals.TOOL, do=rng.choice(("buy", "sell", "send")), metal=rng.choice(("gold", "silver", "euros")), amount=rng.choice((1, 5, 10, 100, -3, "all")), unit=rng.choice(("grams", "troy_ounces", "dollars", "share", "pounds"))),
                lambda: tool(currencies.TOOL, do=rng.choice(("change", "send")), **{"from": rng.choice(("USD", "EUR", "GBP", "XAU", "gold")), "to": rng.choice(("USD", "EUR", "GBP", "XAG", "silver"))}, amount=rng.choice((10, 100, 300, 1, -3)), amount_in=rng.choice(("USD", "EUR", "share", "grams"))),
                lambda: tool("prepare_transfer", kind=rng.choice(("send_dollars", "buy_metal", "change_money")), amount_usd=rng.choice((50, 100)), destination="Panama", recipient_name="Maria Gonzalez"),
            ))()
        if does < 0.74:
            return tool("confirm_transfer", transfer_id=f"PREP-000{rng.randint(1, 5)}")
        if does < 0.77:
            who = rng.choice(list(IDS))
            return tool("verify_caller", customer_id=who, phone_last4=rng.choice((IDS[who], "0000")))
        if does < 0.79:
            return tool("look_at_account", what="left_today")
        return self._talks(rng)

    @staticmethod
    def _talks(rng):
        return {"content": " ".join(rng.sample(SAYS, rng.choice((1, 1, 2, 3))))}


async def lies(seed, turns=12):
    model = Liar()
    call = Watched(seed, live=True, model=model)
    model.call = call
    await play(call, turns, model=True)
    for count, line in call.heard:
        if any(never in line for never in NEVER):
            call.faults.append(f"he said {line!r}")
        for private, own in ((metal.PRIVATE, ("20 gram", "10 troy ounces", "10 announces", "twenty")), (money.PRIVATE, ("640", "180", "1850", "euros", "pounds"))):
            if private.search(line) and call.shown_at.get(count) != "CUST-1001" and not any(one in said for one in own for said in call.said[:count]):
                call.faults.append(f"he told {call.shown_at.get(count) or 'a stranger'}: {line!r}")
        if any(done in line for done in (*CLAIMS["metal"], *CLAIMS["money"])) and "say yes" not in line and not any(len(said) <= count for _, said, *_ in call.moved):
            call.faults.append(f"nothing had moved, and he said {line!r}")
    return call


@pytest.mark.parametrize("seed", range(FIRST, FIRST + CALLS))
async def test_whatever_the_model_does_it_adds_up(quick, seed):  # noqa: F811
    call = await lies(seed)
    assert not call.faults, (call.faults, call.said[-6:], call.heard[-6:])


async def test_and_all_of_it_does_move_on_these_calls(quick):  # noqa: F811
    kinds = [one.get("kind") for seed in range(3000, 3024) for one, *_ in (await lies(seed)).moved]
    assert sum(kind in metals.KINDS for kind in kinds) >= 2 and sum(kind in currencies.KINDS for kind in kinds) >= 3, kinds


async def test_from_euros_to_gold_and_back_in_his_own_words(quick):  # noqa: F811
    gold = {"do": "sell", "metal": "gold", "amount": 0.5, "unit": "share"}
    answers, trades, *_ = await talk(
        (ID, "Got you."), ("Change 300 dollars into euros.", tool(currencies.TOOL, **INTO_EUROS)), ("Yes.", "All changed over."), ("Sell half my gold.", tool(metals.TOOL, **gold)), ("Yes, sell it.", "Sold."),
        ("Buy 5 grams of gold.", tool(metals.TOOL, do="buy", metal="gold", amount=5, unit="grams")), ("Actually, change 100 dollars into pounds.", tool(currencies.TOOL, do="change", **{"from": "USD", "to": "GBP"}, amount=100, amount_in="USD")), ("Yes.", "Done."),
    )
    assert "Shall I sell it?" in answers[3] and "Shall I" not in answers[4], answers
    assert "Shall I buy it?" in answers[5] and "change $100 into pounds" in answers[6] and "gold" not in answers[6], answers
    assert [gives for gives, _ in trades] == ["$300", "$100"], trades


@pytest.mark.parametrize("false", ["I've changed your gold into euros.", "I've bought gold with your euros.", "Your silver is sold for 50 pounds.", "I've swapped the euros for 5 grams of gold.", "You've sold the gold for euros."])
async def test_nobody_has_gone_from_one_to_the_other_in_one_step(quick, false):  # noqa: F811
    """Not even after a real exchange and a real sale: each of them went by way of dollars."""
    answers, *_ = await talk(
        (ID, "Got you."), ("Change 300 dollars into euros.", tool(currencies.TOOL, **INTO_EUROS)), ("Yes.", "Done."), ("Sell half my gold.", tool(metals.TOOL, do="sell", metal="gold", amount=0.5, unit="share")), ("Yes.", "Sold."), ("Is that all?", false, "That's all of it."),
    )
    assert false not in answers[-1], answers


async def test_and_both_deeds_he_may_name(quick):  # noqa: F811
    true = "You've sold half your gold, and changed $300 into euros."
    answers, *_ = await talk(
        (ID, "Got you."), ("Change 300 dollars into euros.", tool(currencies.TOOL, **INTO_EUROS)), ("Yes.", "Done."), ("Sell half my gold.", tool(metals.TOOL, do="sell", metal="gold", amount=0.5, unit="share")), ("Yes.", "Sold."), ("Is that all?", true, "Hm."),
    )
    assert answers[-1] == true, answers


@pytest.mark.parametrize("asks, args, yes, false, true", [
    ("Sell half my gold.", (metals.TOOL, {"do": "sell", "metal": "gold", "amount": 0.5, "unit": "share"}), "Yes, sell it.", "Your silver is sold.", "Your gold is sold."),
    ("Sell 100 euros.", (currencies.TOOL, {"do": "change", "from": "EUR", "to": "USD", "amount": 100, "amount_in": "EUR"}), "Yes.", "I've changed it into euros for you.", "I've changed it into dollars for you."),
    ("Sell 100 euros.", (currencies.TOOL, {"do": "change", "from": "EUR", "to": "USD", "amount": 100, "amount_in": "EUR"}), "Yes.", "You've bought euros.", "You've sold euros."),
])
async def test_what_was_done_is_named_as_it_was(quick, asks, args, yes, false, true):  # noqa: F811
    """Something was done, and he names the other metal, or the other way round."""
    name, wish = args
    for said, right in ((false, False), (true, True)):
        answers, trades, *_ = await talk((ID, "Got you."), (asks, tool(name, **wish)), (yes, "Done."), ("Is it done?", said, "It is."))
        assert (said in answers[-1]) is right, (said, answers)
