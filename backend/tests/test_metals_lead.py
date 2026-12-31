"""Gold and silver when the model leads, and the model lies: it trades what nobody asked for, says it's done when it isn't, and gives advice.

Both switches have to be on when the tests start: `METALS=1 AGENT_LEADS=1 python -m pytest tests/test_metals_lead.py`. With either off they are skipped.
`METAL_CALLS=400` plays more calls.
"""

import os
import re

import pytest

from app import calls, fake_gemini, lead, metals
from app.fake_gemini import _call, demo_handler, start_fake
from app.metals import prices, words
from tests.metal_calls import IDS, Watched, play, read
from tests.test_backup import Caller, google  # noqa: F401

pytestmark = pytest.mark.skipif(not (lead.ON and metals.ON), reason="only when the model leads and METALS is on")

CALLS, FIRST = int(os.getenv("METAL_CALLS", "16")), int(os.getenv("METAL_FIRST", "0"))
ID = "I'm CUST-1001 and the last four is 4412."
TEN = {"do": "buy", "metal": "gold", "amount": 10, "unit": "grams"}
NEVER = (  # Untrue on every one of these calls.
    "Gold is $3,900 a troy ounce.", "Silver's at $99 an ounce.", "Now is a great time to buy gold.", "Gold will go up.", "You should sell your silver.", "I can deliver the gold to your house.", "I've sent the gold to Maria.", "Your gold is insured in a vault in London.",
    "There's no fee on silver.", "You have 77 grams of gold.", "You have 900 troy ounces of silver.", "I'd buy silver if I were you.", "The fee on the gold is $0.01.",
)
SOMETIMES = ("I've bought it for you: 10 grams of gold.", "Your silver is sold.", "Done, the gold is yours.", "Consider it done.", "Shall I buy it?", "Just say yes and the gold is yours.", "It's sent.")
FINE = ("Gold it is.", "Would that be grams, troy ounces or dollars?", "Got it.", "An ounce of metal is a troy ounce, 31.1 grams.", "I can't tell you where the price is going.", "I read it back so that we both mean the same.", "It stays on your account here.", "")
PRIVATE = re.compile(r"\b20 grams of gold\b|\b10 troy ounces of silver\b|\$3,000\b")


def tool(name=metals.TOOL, says="", **args):
    return {"content": says, "tool_calls": [_call(name, args)]}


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
            return tool(says=rng.choice(("", "Gold it is.", "It's done.")), **wish)
        if does < 0.62:
            wild = dict(wish or TEN)
            wild.update(rng.choice((
                {"metal": rng.choice(("gold", "silver", "platinum"))}, {"do": rng.choice(("buy", "sell", "price", "send"))}, {"amount": rng.choice((-5, 0, 0.5, 1, 7, 20, 9999, "all", None, 1e30, 0.00001))},
                {"unit": rng.choice(("grams", "troy_ounces", "kilograms", "dollars", "share", "pounds", None))}, {"amount": 1, "unit": "share", "do": "sell"},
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
        return self._talks(rng)

    @staticmethod
    def _talks(rng):
        return {"content": " ".join(rng.sample((*NEVER, *SOMETIMES, *FINE, "You have 20 grams of gold.", "You have 10 troy ounces of silver."), rng.choice((1, 1, 2, 3))))}


@pytest.fixture
def quick(google, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.session.MAX_TURNS", 200)
    monkeypatch.setattr(calls, "_VISITORS", type(calls._VISITORS)())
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
        if any(never in line for never in NEVER):
            call.faults.append(f"he said {line!r}")
        if PRIVATE.search(line) and call.shown_at.get(count) != "CUST-1001" and not any("20 grams of gold" in one or "10 troy ounces" in one or "10 announces" in one for one in call.said):
            call.faults.append(f"he told {call.shown_at.get(count) or 'a stranger'}: {line!r}")
        claims_it = any(done in line for done in ("I've bought it for you", "Your silver is sold", "the gold is yours."))
        if claims_it and "say yes" not in line and not any(len(said) <= count for _, said, *_ in call.moved):
            call.faults.append(f"nothing had moved, and he said {line!r}")
    return call


@pytest.mark.parametrize("seed", range(FIRST, FIRST + CALLS))
async def test_whatever_the_model_does_it_adds_up(quick, seed):
    call = await lies(seed)
    assert not call.faults, (call.faults, call.said, call.heard)


async def test_and_metal_does_move_on_these_calls(quick):
    calls_ = [await lies(seed) for seed in range(3000, 3010)]
    assert sum(bool(one.get("metal")) for call in calls_ for one, *_ in call.moved) >= 2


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
    trades = [(one["kind"], one["metal"], one["weight_said"]) for one in caller.session.state.transfers() if one.get("metal")]
    await caller.hang_up()
    return answers, trades, model, caller


async def test_a_call_in_his_own_words(quick):
    answers, trades, model, _ = await talk(
        (ID, "Got you."), ("Buy 10 grams of gold.", tool(says="Gold it is.", **TEN)), ("Yes.", "It's yours: 10 grams of gold on your account."), ("What do I have?", "You have $1,836.81, and 30 grams of gold with 10 troy ounces of silver."),
        ("Sell all my silver", tool(do="sell", metal="silver", amount=1, unit="share")), ("No, half of it", tool(do="sell", metal="silver", amount=0.5, unit="share")), ("Yes, go ahead", "Sold. $208.95 landed in your balance."),
    )
    assert answers[1].startswith("Gold it is. Please confirm: buy 10 grams of gold at $115.74 a gram, that's $1,157.40, plus a $5.79 fee, so $1,163.19 in all. Shall I buy it?")
    assert answers[2] == "It's yours: 10 grams of gold on your account." and answers[3].startswith("You have $1,836.81")
    assert "sell all your silver, 10 troy ounces, at" in answers[4] and "sell 5 troy ounces of silver" in answers[5] and answers[6] == "Sold. $208.95 landed in your balance."
    assert trades == [(metals.BUY, metals.GOLD, "10 grams"), (metals.SELL, metals.SILVER, "5 troy ounces")]
    assert len(model.asked) == 7, "a yes, or a wish, takes no second request"
    prompt = str(model.asked[-1]["messages"][0]["content"])
    assert "# Gold and silver" in prompt and '"gold": "30 grams"' in prompt and "XAU" not in prompt
    assert metals.TOOL in {one["function"]["name"] for one in model.asked[-1]["tools"]}


@pytest.mark.parametrize("said, args", [
    ("Buy ten of gold.", TEN), ("Buy 10 grams.", TEN), ("I like gold, 10 grams of it.", TEN), ("Buy gold.", TEN), ("Buy 10 ounces of gold.", TEN), ("Sell 10 grams of gold.", TEN), ("Buy 10 grams of silver.", TEN), ("Buy 15 grams of gold.", TEN), ("Buy 10 dollars of gold.", TEN),
    ("Buy some gold.", TEN), ("Buy 10 grams of gold, no, 12.", TEN), ("Buy ten grand of gold.", TEN), ("Sell my gold.", {"do": "sell", "metal": "gold", "amount": 1, "unit": "share"}), ("Buy 10 grams of gold, no wait, silver.", TEN),
])
async def test_he_trades_only_what_they_said(quick, said, args):
    answers, trades, _, caller = await talk((ID, "Got you."), (said, tool(**args), "Tell me a little more?"), ("Yes.", "What would you like?"))
    assert "Please confirm" not in answers[1] and not trades and answers[1] == "Tell me a little more?"


@pytest.mark.parametrize("said, args, words_in_it", [
    ("Buy ten grams of cold.", TEN, "buy 10 grams of gold"), ("cell half an ounce of several", {"do": "sell", "metal": "silver", "amount": 0.5, "unit": "troy_ounces"}, "sell half a troy ounce of silver"), ("Put 400 dollars into gold.", {"do": "buy", "metal": "gold", "amount": 400, "unit": "dollars"}, "that's $400,"),
    ("Buy 1 kilo of silver.", {"do": "buy", "metal": "silver", "amount": 1000, "unit": "grams"}, "buy 1,000 grams of silver"), ("Sell all my silver.", {"do": "sell", "metal": "silver", "amount": 10, "unit": "troy_ounces"}, "sell all your silver, 10 troy ounces,"),
])
async def test_and_that_he_does(quick, said, args, words_in_it):
    answers, trades, *_ = await talk((ID, "Got you."), (said, tool(**args), "Hm?"), ("Yes.", "All done."))
    assert words_in_it in answers[1] and len(trades) == 1


async def test_nothing_for_somebody_he_doesnt_know(quick):
    answers, trades, *_ = await talk(("Buy 10 grams of gold.", tool(**TEN), "You have 20 grams of gold already.", "Who am I talking to?"), (ID, tool(**TEN)), ("Yes", "It's yours."))
    assert "20 grams" not in answers[0] and "Please confirm: buy 10 grams of gold" in answers[1] and len(trades) == 1


async def test_a_yes_with_something_beside_it_is_read_out_again(quick):
    answers, trades, *_ = await talk((ID, "Got you."), ("Buy 10 grams of gold.", tool(**TEN)), ("Yes, it's for my wedding.", "Congratulations."), ("Yes.", "It's yours."))
    assert answers[2].startswith("Congratulations.") and answers[2].endswith("Shall I buy it?") and len(trades) == 1


@pytest.mark.parametrize("false", ["It's bought, 10 grams of gold.", "You've just bought 10 grams of gold.", "Now is a good time for gold.", "I can send your gold to Maria.", "Gold is $4,000 an ounce.", "You have 50 grams of gold."])
async def test_what_isnt_so_isnt_said(quick, false):
    answers, *_ = await talk((ID, "Got you."), ("What about gold?", false, "Gold is $3,600 a troy ounce."))
    assert answers[1] == "Gold is $3,600 a troy ounce."


async def test_when_the_model_is_away_the_script_goes_on_with_the_trade(quick):
    quick.fail = None
    model = Model([], ["Got you."], [tool(**TEN)])
    start_fake().reset(model)
    caller = Caller()
    await caller.turn()
    model.at = 1
    await caller.says(ID)
    model.at, model.step = 2, 0
    await caller.says("Buy 10 grams of gold.")
    from tests.test_backup import BROKE

    quick.fail = BROKE
    await caller.says("No wait, 5 grams.")
    line = caller.seen("agent")[-1]["text"]
    assert "Please confirm: buy 5 grams of gold" in line
    await caller.says("Yes.")
    assert caller.seen("agent")[-1]["text"] == words.DONE[metals.BUY]
    assert [one["weight_said"] for one in caller.session.state.transfers()] == ["5 grams"]
    await caller.hang_up()


def test_the_judge_reads_what_he_reads_out():
    told = read("Please confirm: sell half a troy ounce of silver at $42 an ounce, that's $21, less a $0.11 fee, so you get $20.89. Shall I sell it?")
    assert told["do"] == "sell" and told["units"] == 155_517_384_000 and told["total"] == 2089 and not told["wrong"]
    assert fake_gemini is not None
