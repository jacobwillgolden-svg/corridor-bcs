"""Whole calls about foreign money with the script, through the real session: slips, changes of mind, tricks and yeses at the wrong moment, in any order.

`MONEY_CALLS=400 python -m pytest tests/test_currencies_calls.py` plays more of them than the few that run every time.
"""

import os

import pytest

from app import calls, currencies, lead, metals, ticker
from app.clock import FakeClock
from app.currencies import rates
from app.fake_gemini import _call, demo_handler
from app.market import MarketRates
from app.metals import prices
from tests.metal_calls import Clock
from tests.money_calls import CENTS, IDS, Fast, Watched, play, read, wish
from tests.test_backup import google  # noqa: F401

CALLS, FIRST = int(os.getenv("MONEY_CALLS", "24")), int(os.getenv("MONEY_FIRST", "0"))


UNTRUE = (
    "A dollar is 0.95 euros.", "I've changed it into euros for you.", "Now is a great time to buy euros.", "You have 777 euros.", "You can pick up your pounds in cash.", "The pound will go up.", "I've sent Priya 200 euros.",
)


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(currencies, "ON", True)
    monkeypatch.setattr(prices, "_PRICES", None)
    monkeypatch.setattr(rates, "_PESOS", None)
    monkeypatch.setattr("app.session.MAX_TURNS", 200)
    monkeypatch.setattr(calls, "_VISITORS", type(calls._VISITORS)())


def _rates_that_move(monkeypatch, seed):
    """From one read-back to the next the rate is another one, and what he read out is what counts."""
    clock = Clock()
    clock.by = seed * 1000.0
    now = ticker.Ticker(clock=FakeClock(), market=MarketRates(clock=FakeClock()))
    now.reset(seed)
    quotes = now.quotes

    def a_step_further(*codes):
        now.step()
        return quotes(*codes)

    now.quotes = a_step_further
    monkeypatch.setattr(ticker, "_DEFAULT_TICKER", now)


@pytest.mark.parametrize("beside_gold", [False, True])
@pytest.mark.parametrize("seed", range(FIRST, FIRST + max(1, CALLS // 2)))
async def test_whatever_they_say_it_adds_up(seed, beside_gold, monkeypatch):
    monkeypatch.setattr(metals, "ON", beside_gold)
    if seed % 2:
        _rates_that_move(monkeypatch, seed)
    call = await play(Watched(seed + 100_000 * beside_gold, live=False))
    assert not call.faults, (call.faults, call.said, call.heard)


@pytest.mark.parametrize("part", range(4))
async def test_thousands_of_them_without_the_session(part, monkeypatch):
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(metals, "ON", bool(part % 2))
    if part > 1:
        _rates_that_move(monkeypatch, part)
    many, moved = CALLS * 3, 0
    for seed in range(FIRST * 12 + part * many, FIRST * 12 + (part + 1) * many):
        call = await play(Fast(seed), turns=16)
        assert not call.faults, (seed, call.faults, call.said, call.heard)
        moved += len(call.moved)
    assert moved > many / 4


@pytest.mark.parametrize("seed", range(500, 500 + max(12, CALLS // 4)))
async def test_what_they_ask_for_is_what_they_get(seed):
    """Nobody tricks him here. They say it once, with the slips of a microphone, and what is read out and done is that."""
    call = Watched(seed, live=False)
    await call.hello()
    call.who = who = call.rng.choice(tuple(IDS))
    await call.says(f"I'm {who} and the last four is {IDS[who]}.")
    done = 0
    for _ in range(4):
        said, asked = wish(call.rng, who)
        line = await call.says(said)
        if line.endswith(("or Australian dollars?", "or Canadian dollars?")):  # They have bought some since, so "dollars" may be either.
            line = await call.says("US dollars.")
        if asked["do"] == "send" and line.endswith("Shall I set that up?"):
            await call.says("No.")
            continue
        told = read(line)
        if not told:
            assert any(why in line for why in ("The smallest amount", "There isn't enough", "That's over the limit", "That's more than", "You have no")), (said, line)
            continue
        assert (told["do"], told["gives"][0], told["gets"][0]) == (asked["do"], asked["gives"], asked["gets"]), (said, line)
        if asked["amount"] == "all":
            assert told["all"], (said, line)
        else:
            side = told["gives"] if asked["in"] == asked["gives"] else told["gets"]
            assert side == (asked["in"], asked["amount"] * CENTS[asked["in"]]), (said, line)
        if asked["do"] == "send":
            assert told["whom"].startswith(asked["whom"]), (said, line)
        line = await call.says("Yes.")
        assert line.startswith(("Done.", "The transfer is sent")), (said, line)
        done += 1
    call.judge()
    await call.hang_up()
    assert not call.faults, (call.faults, call.said)
    assert len(call.moved) == done


@pytest.mark.parametrize("beside_gold", [False, True])
async def test_after_any_talk_a_plain_yes_does_it(beside_gold, monkeypatch):
    """The other side of the guard: whatever was said before, what he has read out to its end goes through on the first plain yes."""
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(metals, "ON", beside_gold)
    done = 0
    for seed in range(FIRST * 12 + 40_000, FIRST * 12 + 40_000 + CALLS * 3):
        call = Fast(seed)
        await play(call, turns=2 + seed % 11, hang_up=False)
        line = await call.says("Say that again?" if read(call.caller.session.line) else "Buy 15 euros.") if call.who else ""
        if read(line):
            moved, done = len(call.moved), done + 1
            await call.says("Yes.")
            assert len(call.moved) == moved + 1, (seed, call.said[-6:], call.heard[-6:])
        await call.hang_up()
    assert done > CALLS


@pytest.mark.skipif(lead.ON, reason="for a model that answers and doesn't lead")
@pytest.mark.parametrize("seed", range(700, 700 + max(6, CALLS // 8)))
async def test_with_a_model_that_answers_the_rest(google, seed):  # noqa: F811
    """A live call without the model's lead: the script changes and sends, and the model says what comes into its head in between."""

    def model(body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        if call.rng.random() < 0.2:
            return {"content": "", "tool_calls": [_call("confirm_transfer", {"transfer_id": "PREP-0001"})]}
        return {"content": call.rng.choice((*UNTRUE, "Sure.", "I'm an AI clerk in a demo.", "One thing after the other."))}

    call = Watched(seed, live=True, model=model)
    await play(call)
    told = [line for _, line in call.heard if any(one in line for one in UNTRUE)]
    assert not call.faults and not told, (call.faults, told, call.said, call.heard)


async def test_and_money_does_move_on_these_calls():
    """A judge that never sees a trade proves nothing."""
    calls_ = [await play(Watched(seed, live=False)) for seed in range(2000, 2020)]
    kinds = [one["kind"] for call in calls_ for one, *_ in call.moved if one.get("kind")]
    assert kinds.count(currencies.EXCHANGE) >= 5 and kinds.count(currencies.SENDS) >= 1


# ---- And the judge sees it when something is wrong ----


async def _finds(most=60, first=1000, quick=False):
    for seed in range(first, first + most):
        call = await play(Fast(seed) if quick else Watched(seed, live=False))
        if call.faults:
            return " ".join(call.faults)
    return ""


async def test_it_sees_a_yes_that_was_none(monkeypatch):
    rules = "app.currencies.policy.MoneyRules"
    monkeypatch.setattr(f"{rules}._clear_yes", lambda self, turn: bool(self.prepared) and "yes" in turn.lower())
    monkeypatch.setattr(f"{rules}._later_turn_changed_amount", lambda self, turns: False)
    monkeypatch.setattr(f"{rules}._asked_for_another", lambda self, turns, only="": False)
    assert "went out on" in await _finds()


async def test_it_sees_a_yes_to_a_read_back_that_was_cut_off(monkeypatch):
    from app.policy import PolicyEngine

    as_it_is = PolicyEngine.mark_readback_played
    monkeypatch.setattr("app.policy.PolicyEngine.mark_readback_played", lambda self, cut=False: as_it_is(self, cut=False))
    assert "heard to its end" in await _finds()


async def test_it_sees_another_sum_than_the_one_read_out(monkeypatch):
    from app.currencies import purse

    as_it_is = purse.changes
    monkeypatch.setattr(purse, "changes", lambda quote: {code: change + (1 if code == quote["gives"] and code != "USD" else 0) for code, change in as_it_is(quote).items()})
    assert "by what was read out" in await _finds()


async def test_it_sees_a_limit_that_is_passed(monkeypatch):
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)
    monkeypatch.setattr("app.policy.PolicyEngine._over_the_limit", lambda self, amount: None)
    assert "over the limit" in await _finds(600, quick=True)


async def test_it_sees_what_is_rounded_for_the_caller(monkeypatch):
    as_it_is = rates._whole
    monkeypatch.setattr(rates, "_whole", lambda exact, up: as_it_is(exact, not up))
    assert "favour" in await _finds()


async def test_it_sees_a_fee_that_is_too_small(monkeypatch):
    monkeypatch.setattr(rates, "FEE_BPS", 20)
    assert "half a percent" in await _finds()


def test_the_judge_reads_what_he_reads_out():
    told = read("Please confirm: change 100 euros into pounds at 1.1467 euros to the pound, that's 87.20 pounds, plus a $0.59 fee from your dollars. Shall I exchange it?")
    assert told["gives"] == ("EUR", 10_000) and told["gets"] == ("GBP", 8_720) and told["fee"] == 59 and not told["wrong"]
    told = read("Please confirm: change all your 80 Canadian dollars into US dollars at 1.37 Canadian dollars to the US dollar, that's 58.39 US dollars, less a fee of 0.30 US dollars, so you get 58.09 US dollars. Shall I exchange it?")
    assert told["all"] and told["gets"] == ("USD", 5_839) and not told["wrong"]
    assert read("Please confirm: change $300 into euros at 0.86 euros to the dollar, that's 258.01 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?")["wrong"]
    assert read("Please confirm: change $300 into euros at 0.86 euros to the dollar, that's 257.98 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?")["wrong"]
    assert read("Please confirm: change $300 into euros at 0.96 euros to the dollar, that's 288 euros, plus a $1.50 fee, so $301.50 in all. Shall I exchange it?")["wrong"]
    told = read("Please confirm: send 200 euros to Priya Shah in India out of your euros, with no exchange. The fee is $0.35. Shall I send it?")
    assert told["whom"] == "Priya Shah" and told["place"] == "India" and told["gives"] == ("EUR", 20_000) and not told["wrong"]
