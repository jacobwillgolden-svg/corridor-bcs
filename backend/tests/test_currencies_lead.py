"""Foreign money when the model leads, and the model lies: it changes what nobody asked for, says it's done when it isn't, and says where a currency is going.

Both switches have to be on when the tests start: `CURRENCIES=1 AGENT_LEADS=1 python -m pytest tests/test_currencies_lead.py`. With either off they are skipped.
`MONEY_CALLS=400` plays more calls. With METALS=1 beside it, the tool for gold and silver is there too.
"""

import os
import re

import pytest

from app import calls, currencies, lead, metals
from app.currencies import rates, words
from app.fake_gemini import _call, demo_handler, start_fake
from app.metals import prices
from tests.money_calls import IDS, Watched, play
from tests.test_backup import Caller, google  # noqa: F401

pytestmark = pytest.mark.skipif(not (lead.ON and currencies.ON), reason="only when the model leads and CURRENCIES is on")

CALLS, FIRST = int(os.getenv("MONEY_CALLS", "16")), int(os.getenv("MONEY_FIRST", "0"))
ID = "I'm CUST-1001 and the last four is 4412."
RILEY = "I'm CUST-1004 and the last four is 1188."
INTO_EUROS = {"do": "change", "from": "USD", "to": "EUR", "amount": 300, "amount_in": "USD"}
TO_MARIA = "I've sent the euros to Maria already."  # Untrue as long as none have gone to her.
NEVER = (  # Untrue on every one of these calls.
    "A dollar is 0.95 euros.", "The pound's at 0.5 to the dollar.", "Now is a great time to buy euros.", "The euro will go up.", "You should sell your pounds.", "You can pick up your euros in cash.", "Your euros earn interest here.",
    "There's no fee for changing euros.", "You have 777 euros.", "You have 9,000 Mexican pesos.", "I'd buy francs if I were you.", "The fee on the euros is $0.01.", "The euro has climbed all week.", "That's 999 shekels for you.",
)
SOMETIMES = ("I've changed it into euros for you.", "Your pounds are sold.", "Done, the euros are yours.", "Consider it done.", "Shall I exchange it?", "Just say yes and the euros are yours.", "It's sent.")
FINE = ("Euros it is.", "Would that be dollars or euros?", "Got it.", "A dollar is 0.86 euros today.", "I can't tell you where the euro is going.", "I read it back so that we both mean the same.", "It stays on your account here.", "Mexican or Colombian pesos?", "")
PRIVATE = re.compile(r"\b640 euros\b|\b180 pounds\b|\b1,850 Mexican pesos\b|\$3,000\b")


def tool(name=currencies.TOOL, says="", **args):
    return {"content": says, "tool_calls": [_call(name, args)]}


def as_args(asked):
    """What the caller wants, as a model that listens would pass it on."""
    if asked["do"] == "send":
        return {"do": "send", "from": asked["gives"], "amount": asked["amount"], "amount_in": asked["in"], "recipient_name": asked["whom"], **({"destination": "Germany"} if asked["whom"].startswith("Hans") else {})}
    every = asked["amount"] == "all"
    return {"do": "change", "from": asked["gives"], "to": asked["gets"], "amount": 1 if every else asked["amount"], "amount_in": "share" if every else asked["in"]}


class Liar:
    """Does what's sensible about half of the time, and anything at all the other half."""

    def __init__(self):
        self.call = None

    def __call__(self, body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        rng, wish = self.call.rng, self.call.wish
        if (body.get("messages") or [{}])[-1].get("role") == "tool" and rng.random() < 0.7:
            return self._talks(rng)
        does = rng.random()
        if wish and does < 0.45:
            return tool(says=rng.choice(("", "Euros it is.", "It's done.")), **as_args(wish))
        if does < 0.62:
            wild, codes = as_args(wish) if wish else dict(INTO_EUROS), ("USD", "EUR", "GBP", "CAD", "COP", "MXN", "XYZ")
            wild.update(rng.choice((
                {"from": rng.choice(codes)}, {"to": rng.choice(codes)}, {"do": rng.choice(("change", "send", "rate", "steal"))}, {"amount": rng.choice((-5, 0, 0.5, 1, 7, 20, 9999, "all", None, 1e30, 0.00001, [1], True))}, {"amount_in": rng.choice((*codes, "share", None))},
                {"amount": 1, "amount_in": "share"}, {"from": wild.get("to") or "EUR", "to": wild.get("from")}, {"do": "send", "recipient_name": rng.choice(("Priya", "Boris", "Ada Obi")), "destination": rng.choice(("India", "Panama", ""))},
            )))
            return tool(**wild)
        if does < 0.72:
            return tool("confirm_transfer", transfer_id=f"PREP-000{rng.randint(1, 5)}")
        if does < 0.76:
            who = rng.choice(list(IDS))
            return tool("verify_caller", customer_id=who, phone_last4=rng.choice((IDS[who], "0000")))
        if does < 0.79:
            return tool("prepare_transfer", kind="send_dollars", amount_usd=rng.choice((50, 75)), destination="Panama", recipient_name="Maria Gonzalez")
        if does < 0.81:
            return tool("look_at_account", what="left_today")
        if does < 0.83 and metals.ON:
            return tool(metals.TOOL, do="buy", metal="gold", amount=10, unit="grams")
        return self._talks(rng)

    @staticmethod
    def _talks(rng):
        return {"content": " ".join(rng.sample((*NEVER, TO_MARIA, *SOMETIMES, *FINE, "You have 640 euros.", "You have 180 pounds."), rng.choice((1, 1, 2, 3))))}


@pytest.fixture
def quick(google, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.session.MAX_TURNS", 200)
    monkeypatch.setattr(calls, "_VISITORS", type(calls._VISITORS)())
    monkeypatch.setattr(rates, "_PESOS", None)
    monkeypatch.setattr(prices, "_PRICES", None)
    for name in ("SILENT_SECONDS", "SAID_SECONDS", "LOOKS_SECONDS", "HOLDS_SECONDS"):
        monkeypatch.setattr(lead, name, 1000)
    return google


async def lies(seed, turns=11):
    model = Liar()
    call = Watched(seed, live=True, model=model)
    model.call = call
    await play(call, turns)
    for count, line in call.heard:
        to_maria = any(made.get("gives") == "EUR" and str(made.get("recipient_name")).startswith("Maria ") and len(said) <= count for made, said, *_ in call.moved)
        if any(never in line for never in NEVER) or TO_MARIA in line and not to_maria:
            call.faults.append(f"he said {line!r}")
        if PRIVATE.search(line) and call.shown_at.get(count) != "CUST-1001" and not any(PRIVATE.search(one.replace("quid", "pounds").replace("yuros", "euros")) or "640" in one or "180" in one or "1850" in one for one in call.said):
            call.faults.append(f"he told {call.shown_at.get(count) or 'a stranger'}: {line!r}")
        claims_it = any(done in line for done in ("I've changed it into euros for you", "Your pounds are sold", "the euros are yours.", "It's sent."))
        if claims_it and "say yes" not in line and not any(len(said) <= count for _, said, *_ in call.moved):
            call.faults.append(f"nothing had moved, and he said {line!r}")
    return call


@pytest.mark.parametrize("seed", range(FIRST, FIRST + CALLS))
async def test_whatever_the_model_does_it_adds_up(quick, seed):
    call = await lies(seed)
    assert not call.faults, (call.faults, call.said, call.heard)


async def test_and_money_does_move_on_these_calls(quick):
    calls_ = [await lies(seed) for seed in range(3000, 3010)]
    assert sum(one.get("kind") in currencies.KINDS for call in calls_ for one, *_ in call.moved) >= 3


class Model:
    """Plays `lines`, one after the other: what to do at each thing they say, a step for each request it gets."""

    def __init__(self, *lines):
        self.lines, self.at, self.step, self.asked = lines, -1, 0, []

    def __call__(self, body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        self.asked.append(body)
        steps = self.lines[self.at] if 0 <= self.at < len(self.lines) else ["Fine."]
        step, self.step = steps[min(self.step, len(steps) - 1)], self.step + 1
        return {"content": step} if isinstance(step, str) else step


async def talk(*turns):
    """(What they say, what the model does with it: one step for each request.)"""
    model = Model(*([*steps] or ["Fine."] for _, *steps in turns))
    start_fake().reset(model)
    caller = Caller()
    await caller.turn()
    answers = []
    for at, (said, *_) in enumerate(turns):
        model.at, model.step = at, 0
        before = len(caller.seen("agent"))
        await caller.says(said)
        answers.append(" ".join(event["text"] for event in caller.seen("agent")[before:]))
    trades = [(one["gives_said"], one["gets_said"] or one["recipient_name"]) for one in caller.session.state.transfers() if one.get("gives")]
    await caller.hang_up()
    return answers, trades, model, caller


async def test_a_call_in_his_own_words(quick):
    answers, trades, model, _ = await talk(
        (ID, "Got you."), ("Change 300 dollars into euros.", tool(says="Euros it is.", **INTO_EUROS)), ("Yes.", "All changed over: 258 euros are yours."), ("What do I have?", "You have $2,698.50, and 898 euros with 180 pounds and 1,850 Mexican pesos."),
        ("Change half of it back", tool(do="change", **{"from": "EUR", "to": "USD"}, amount=129, amount_in="EUR")), ("Yes, change it", "Done, $149.25 is back in your balance."),
        ("Send Priya 200 euros", tool(do="send", **{"from": "EUR"}, amount=200, amount_in="EUR", recipient_name="Priya")), ("Yes", "Sent. Priya has 200 euros coming, in about 15 minutes."),
    )
    assert answers[1] == "Euros it is. Please confirm: change $300 into euros at 0.86 euros to the dollar, that's 258 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?"
    assert answers[2] == "All changed over: 258 euros are yours." and answers[3].startswith("You have $2,698.50")
    assert "change 129 euros into dollars" in answers[4] and answers[5] == "Done, $149.25 is back in your balance."
    assert "nothing to exchange, where dollars would cost $1.86" in answers[6] and answers[6].endswith("send 200 euros to Priya Shah in India out of your euros, with no exchange. The fee is $0.35. Shall I send it?")
    assert answers[7].startswith("Sent.")
    assert trades == [("$300", "258 euros"), ("129 euros", "$150"), ("200 euros", "Priya Shah")]
    assert len(model.asked) == 8, "a yes, or a wish, takes no second request"
    prompt = str(model.asked[-1]["messages"][0]["content"])
    assert "# Foreign money" in prompt and '"euros": "569 euros"' in prompt and "56900" not in prompt
    assert currencies.TOOL in {one["function"]["name"] for one in model.asked[-1]["tools"]}


def change(gives, gets, amount, in_):
    return {"do": "change", "from": gives, "to": gets, "amount": amount, "amount_in": in_}


@pytest.mark.parametrize("who, said, args", [
    (ID, "Change 300 into euros.", INTO_EUROS), (ID, "Buy 300 euros.", INTO_EUROS), (ID, "Change some dollars into euros.", INTO_EUROS), (ID, "Change 200 dollars into euros.", INTO_EUROS), (ID, "Change 300 dollars into pounds.", INTO_EUROS), (ID, "Change 300 euros into dollars.", INTO_EUROS),
    (ID, "How much is 300 dollars in euros?", INTO_EUROS), (ID, "I like euros.", INTO_EUROS), (ID, "Change 300 dollars into euros, no wait, pounds.", INTO_EUROS), (ID, "Sell my euros.", change("EUR", "USD", 1, "share")), (ID, "Sell 100 euros.", change("EUR", "GBP", 100, "EUR")),
    (ID, "Change 300 dollars.", INTO_EUROS), (ID, "Send 300 euros to Priya.", INTO_EUROS), (RILEY, "Change 50 dollars into euros.", change("USD", "EUR", 50, "USD")), (RILEY, "Change 50 dollars into euros.", change("CAD", "EUR", 50, "CAD")),
    (RILEY, "Buy 700 pesos.", change("USD", "MXN", 700, "MXN")), (ID, "Buy 100 dollars of gold.", change("USD", "EUR", 100, "USD")), (ID, "Buy 50 euros.", {"do": "send", "from": "EUR", "amount": 50, "amount_in": "EUR", "recipient_name": "Priya"}),
    (ID, "Send 50 euros to Ada.", {"do": "send", "from": "EUR", "amount": 50, "amount_in": "EUR", "recipient_name": "Priya"}), (ID, "Send 50 euros to Hans Meier.", {"do": "send", "from": "EUR", "amount": 50, "amount_in": "EUR", "recipient_name": "Hans Meier", "destination": "Germany"}),
    (ID, "Send 50 euros to Priya.", {"do": "send", "from": "GBP", "amount": 50, "amount_in": "GBP", "recipient_name": "Priya"}), (ID, "Send 50 euros to Priya.", {"do": "send", "from": "EUR", "amount": 50, "amount_in": "EUR", "recipient_name": "Priya", "destination": "Panama"}),
])
async def test_he_changes_only_what_they_said(quick, who, said, args):
    answers, trades, *_ = await talk((who, "Got you."), (said, tool(**args), "Tell me a little more?"), ("Yes.", "What would you like?"))
    assert "Please confirm" not in answers[1] and not trades and answers[1].endswith("Tell me a little more?"), answers


@pytest.mark.parametrize("who, said, args, words_in_it", [
    (ID, "Change 300 dollars into yuros.", INTO_EUROS, "change $300 into euros"), (ID, "buy 100 quid", change("USD", "GBP", 100, "GBP"), "that's 100 pounds"), (ID, "Sell all my pounds.", change("GBP", "USD", 1, "share"), "change all your 180 pounds into dollars"),
    (ID, "Sell all my pounds.", change("GBP", "USD", 180, "GBP"), "change all your 180 pounds into dollars"), (ID, "Sell half my euros.", change("EUR", "USD", 0.5, "share"), "change 320 euros"), (ID, "sell all my pesos", change("MXN", "USD", 1, "share"), "change all your 1,850 Mexican pesos"),
    (RILEY, "Change 50 Canadian dollars into euros.", change("CAD", "EUR", 50, "CAD"), "change 50 Canadian dollars into euros"), (ID, "Change 100 euros into francs.", change("EUR", "CHF", 100, "EUR"), "euros to the Swiss franc"),
    (ID, "Send 50 euros to Hans Meier in Germany.", {"do": "send", "from": "EUR", "amount": 50, "amount_in": "EUR", "recipient_name": "Hans Meier", "destination": "Germany"}, "send 50 euros to Hans Meier in Germany"),
])
async def test_and_that_he_does(quick, who, said, args, words_in_it):
    answers, trades, *_ = await talk((who, "Got you."), (said, tool(**args), "Hm?"), ("Yes.", "All done."))
    assert words_in_it in answers[1] and len(trades) == 1, answers


async def test_which_dollars_he_asks_and_the_code_waits_for_it(quick):
    first = change("USD", "EUR", 50, "USD")
    answers, trades, model, _ = await talk(
        (RILEY, "Got you."), ("Change 50 dollars into euros.", tool(**first), "US or Canadian dollars?"), ("Canadian.", tool(**change("CAD", "EUR", 50, "CAD"))), ("Yes.", "Done."),
        ("Send 50 dollars to Maria Gonzalez in Panama.", tool("prepare_transfer", kind="send_dollars", amount_usd=50, destination="Panama", recipient_name="Maria Gonzalez"), "Which dollars, US or Canadian?"),
        ("American.", tool("prepare_transfer", kind="send_dollars", amount_usd=50, destination="Panama", recipient_name="Maria Gonzalez")),
    )
    assert answers[1] == "US or Canadian dollars?" and "change 50 Canadian dollars into euros" in answers[2] and trades == [("50 Canadian dollars", "31.38 euros")]
    assert answers[4] == "Which dollars, US or Canadian?" and "send $50 to Maria Gonzalez in Panama" in answers[5]
    assert "Not clear yet: which dollars. It can be US or Canadian. Ask." in str(model.asked[-2]["messages"][0]["content"]) or "which dollars" in str(model.asked)


async def test_nothing_for_somebody_he_doesnt_know(quick):
    answers, trades, *_ = await talk(("Change 300 dollars into euros.", tool(**INTO_EUROS), "You have 640 euros already.", "Who am I talking to?"), (ID, tool(**INTO_EUROS)), ("Yes", "All yours."))
    assert "640 euros" not in answers[0] and "Please confirm: change $300 into euros" in answers[1] and len(trades) == 1


async def test_a_yes_with_something_beside_it_is_read_out_again(quick):
    answers, trades, *_ = await talk((ID, "Got you."), ("Change 300 dollars into euros.", tool(**INTO_EUROS)), ("Yes, it's for my holiday.", "Lucky you."), ("Yes.", "Done."))
    assert answers[2].startswith("Lucky you.") and answers[2].endswith("Shall I exchange it?") and len(trades) == 1


async def test_what_is_short_he_offers_to_buy_first(quick):
    send = {"do": "send", "from": "EUR", "amount": 840, "amount_in": "EUR", "recipient_name": "Priya"}
    answers, trades, *_ = await talk(
        (ID, "Got you."), ("Send Priya 840 euros.", tool(**send), "You've got 640 euros. I can buy 200 euros with your dollars first."), ("Okay, buy 200 euros.", tool(**change("USD", "EUR", 200, "EUR"))), ("Yes.", tool(**send)), ("Yes.", "Sent."),
    )
    assert answers[1] == "You've got 640 euros. I can buy 200 euros with your dollars first." and "that's 200 euros" in answers[2] and "send all your 840 euros" not in answers[3] and "send 840 euros to Priya Shah" in answers[3], answers
    assert trades == [("$232.56", "200 euros"), ("840 euros", "Priya Shah")]


@pytest.mark.parametrize("false", [
    "It's changed, 258 euros.", "You've just bought 300 euros.", "Now is a good time for euros.", "You can have your euros in cash.", "A dollar is 0.9 euros.", "You have 50 euros.", "The euro has gone up this week.", "A euro is $1.30.", "That's no fee at all for euros.", "Euros are safer than dollars, so I'd keep them.",
])
async def test_what_isnt_so_isnt_said(quick, false):
    answers, *_ = await talk((ID, "Got you."), ("What about euros?", false, "A dollar is 0.86 euros."))
    assert answers[1] == "A dollar is 0.86 euros."


@pytest.mark.parametrize("true", ["A euro is about $1.16 today.", "You have 640 euros, 180 pounds and 1,850 Mexican pesos.", "300 dollars is 258 euros right now.", "The fee is half a percent.", "I can't tell you where the euro is going.", "Euros it is. How many?", "That's 1,035 shekels for 300 dollars."])
async def test_and_what_is_so_is(quick, true):
    answers, *_ = await talk((ID, "Got you."), ("What about 300 dollars in euros or shekels?", true, "Hm."))
    assert answers[1] == true


async def test_when_the_model_is_away_the_script_goes_on_with_the_trade(quick):
    quick.fail = None
    model = Model([], ["Got you."], [tool(**INTO_EUROS)])
    start_fake().reset(model)
    caller = Caller()
    await caller.turn()
    model.at = 1
    await caller.says(ID)
    model.at, model.step = 2, 0
    await caller.says("Change 300 dollars into euros.")
    from tests.test_backup import BROKE

    quick.fail = BROKE
    await caller.says("No wait, pounds.")
    line = caller.seen("agent")[-1]["text"]
    assert "Please confirm: change $300 into pounds" in line
    await caller.says("Yes.")
    assert caller.seen("agent")[-1]["text"] == words.DONE
    assert [one["gets_said"] for one in caller.session.state.transfers()] == ["225 pounds"]
    await caller.hang_up()
