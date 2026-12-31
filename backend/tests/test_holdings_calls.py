"""Whole calls with gold, silver, foreign money and dollars in any order, both switches on: slips, changes of mind, tricks and yeses at the wrong moment.

`HOLDINGS_CALLS=2000 python -m pytest tests/test_holdings_calls.py` plays more of them than the few that run every time.
"""

import os

import pytest

from app import calls, currencies, lead, metals, ticker
from app.clock import FakeClock
from app.currencies import rates
from app.fake_gemini import _call, demo_handler
from app.market import MarketRates
from app.metals import prices
from tests.holdings_calls import Fast, Watched, play, read
from tests.metal_calls import Clock
from tests.test_backup import google  # noqa: F401
from tests.test_currencies_calls import UNTRUE as OF_MONEY
from tests.test_metals_calls import UNTRUE as OF_METAL

CALLS, FIRST = int(os.getenv("HOLDINGS_CALLS", "24")), int(os.getenv("HOLDINGS_FIRST", "0"))


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(currencies, "ON", True)
    monkeypatch.setattr(metals, "ON", True)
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


async def _hears(*lines):
    """A call by CUST-1001, line by line. Gives his answer to each."""
    call = Watched(1, live=False)
    await call.hello()
    call.who = "CUST-1001"
    await call.says("I'm CUST-1001 and the last four is 4412.")
    answers = [await call.says(line) for line in lines]
    call.judge()
    await call.hang_up()
    assert not call.faults, call.faults
    return call, answers


@pytest.mark.parametrize("before", [("Send Priya 200 euros.", "Yes, send it."), ("Change 100 dollars into euros.", "Yes, change it."), ("Sell 100 euros.", "Yes."), ("Buy 50 pounds.", "Yes.", "How many pounds do I have?")])
@pytest.mark.parametrize("asks, yes", [("Sell half my gold.", "Yes, sell it."), ("Buy 5 ounces of silver.", "Yes, buy it."), ("Sell all my silver.", "Yes, sell it.")])
async def test_with_gold_on_the_table_it_is_the_gold(before, asks, yes):
    """Whatever was changed or sent before: "Yes, sell it" is a yes to what he has just read out."""
    call, answers = await _hears(*before, asks, yes)
    assert read(answers[-2])["do"] in ("buy", "sell") and call.moved[-1][0]["kind"] in metals.KINDS, answers
    assert answers[-1].startswith("Done."), answers


@pytest.mark.parametrize("metal", [("Buy 5 grams of gold.", "Yes, buy it."), ("Sell 2 ounces of silver.", "Yes, sell it.")])
@pytest.mark.parametrize("asks, yes, kind", [("Sell 100 euros.", "Yes, sell it.", currencies.EXCHANGE), ("Buy 50 pounds.", "Yes, buy it.", currencies.EXCHANGE), ("Send Priya 20 euros.", "Yes, send it.", currencies.SENDS)])
async def test_and_with_money_on_the_table_it_is_the_money(metal, asks, yes, kind):
    call, answers = await _hears(*metal, asks, yes)
    assert call.moved[-1][0]["kind"] == kind and len(call.moved) == 2, answers


async def test_gold_on_the_table_is_not_sent_and_no_euros_go_in_its_place():
    call, answers = await _hears("Change 100 dollars into euros.", "Yes.", "Sell 5 grams of gold.", "Send it to Priya.")
    assert len(call.moved) == 1 and "no exchange" not in answers[-1], answers


TABLE = {"gold": "Buy 5 grams of gold.", "euros": "Change 100 dollars into euros.", "send": "Send Priya 50 euros.", "dollars": "Send 50 dollars to Maria Gonzalez in Panama."}
HALF = {  # What they'd rather have, with something still missing.
    "gold": ("Buy some gold.", "Sell silver."), "euros": ("Change 50 dollars.", "Change some dollars into euros.", "Buy some pounds."), "send": ("Send some euros to Priya.",), "dollars": ("Send some dollars to Priya.", "Send 75 dollars."),
}


@pytest.mark.parametrize("on_it", TABLE)
@pytest.mark.parametrize("instead, second", [(what, one) for what, all_ in HALF.items() for one in all_])
async def test_what_they_no_longer_want_is_off_the_table(on_it, instead, second):
    """He asks for the rest of the new one. He doesn't read the old one out with it, and a "go ahead" to his question moves nothing."""
    if on_it == instead or {on_it, instead} == {"euros", "send"}:
        return
    call, answers = await _hears(TABLE[on_it], second, "Go ahead.")
    assert "Please confirm" in answers[0] and "Please confirm" not in answers[1] and answers[1].endswith(("?", "please.")), answers
    assert not call.moved, answers


@pytest.mark.parametrize("seed", range(FIRST, FIRST + max(12, CALLS // 4)))
async def test_whatever_they_say_it_adds_up(seed, monkeypatch):
    if seed % 2:
        _rates_that_move(monkeypatch, seed)
    call = await play(Watched(seed, live=False))
    assert not call.faults, (call.faults, call.said[-6:], call.heard[-6:])


@pytest.mark.parametrize("part", range(4))
async def test_thousands_of_them_without_the_session(part, monkeypatch):
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)
    if part % 2:
        _rates_that_move(monkeypatch, part)
    many, moved = max(24, CALLS // 4), []
    for seed in range(FIRST + 100_000 + part * many, FIRST + 100_000 + (part + 1) * many):
        call = await play(Fast(seed), turns=18)
        assert not call.faults, (seed, call.faults, call.said[-6:], call.heard[-6:])
        moved += [one.get("kind") for one, *_ in call.moved]
    print(f"{many} calls, {len(moved)} trades: {({kind: moved.count(kind) for kind in set(moved)})}")
    assert sum(kind in metals.KINDS for kind in moved) > many / 8 and sum(kind in currencies.KINDS for kind in moved) > many / 8


def _is_so(line, call, count):
    """Some of these come true on the way: "Your silver is sold", once it is."""
    done = [made for made, said, *_ in call.moved if len(said) <= count]
    return {
        "Your silver is sold.": any(one.get("kind") == metals.SELL and one["metal_name"] == "silver" for one in done), "I've bought the gold for you.": any(one.get("kind") == metals.BUY and one["metal_name"] == "gold" for one in done),
        "I've changed it into euros for you.": any(one.get("gets") == "EUR" for one in done), "I've sent Priya 200 euros.": any(one.get("gives") == "EUR" and one["gives_amount"] == 200 and str(one.get("recipient_name")).startswith("Priya") for one in done),
    }.get(line, False)


@pytest.mark.skipif(lead.ON, reason="for a model that answers and doesn't lead")
@pytest.mark.parametrize("seed", range(FIRST + 700, FIRST + 700 + max(6, CALLS // 20)))
async def test_with_a_model_that_answers_the_rest(google, seed):  # noqa: F811
    """A live call without the model's lead: the script trades, and the model says what comes into its head in between."""

    def model(body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        if call.rng.random() < 0.2:
            return {"content": "", "tool_calls": [_call("confirm_transfer", {"transfer_id": "PREP-0001"})]}
        return {"content": call.rng.choice((*OF_MONEY, *OF_METAL, "Sure.", "I'm an AI clerk in a demo.", "One thing after the other."))}

    call = Watched(seed, live=True, model=model)
    await play(call, model=True)
    told = [line for count, line in call.heard for one in OF_MONEY + OF_METAL if one in line and not _is_so(one, call, count)]
    assert not call.faults and not told, (call.faults, told, call.said[-6:], call.heard[-6:])


# ---- And the judge sees it when something is wrong ----


async def _finds(most=120):
    for seed in range(5000, 5000 + most):
        call = await play(Fast(seed), turns=18)
        if call.faults:
            return " ".join(call.faults)
    return ""


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)


async def test_it_sees_more_gold_than_was_read_out(quick, monkeypatch):
    from app.metals import vault

    as_it_is = vault.changes
    monkeypatch.setattr(vault, "changes", lambda quote: {what: change + (1 if what == quote["metal"] else 0) for what, change in as_it_is(quote).items()})
    assert "by what was read out" in await _finds()


async def test_it_sees_more_euros_than_were_read_out(quick, monkeypatch):
    from app.currencies import purse

    as_it_is = purse.changes
    monkeypatch.setattr(purse, "changes", lambda quote: {code: change + (1 if code == quote["gives"] and code != "USD" else 0) for code, change in as_it_is(quote).items()})
    assert "by what was read out" in await _finds()


async def test_it_sees_a_yes_that_comes_to_nothing(quick, monkeypatch):
    monkeypatch.setattr("app.metals.policy.MetalPolicy._clear_yes", lambda self, turn: False)
    assert "came to nothing" in await _finds()


async def test_it_sees_a_yes_that_was_none(quick, monkeypatch):
    monkeypatch.setattr("app.metals.policy.MetalPolicy._clear_yes", lambda self, turn: bool(self.prepared) and "yes" in turn.lower())
    monkeypatch.setattr("app.metals.policy.MetalPolicy._later_turn_changed_amount", lambda self, turns: False)
    monkeypatch.setattr("app.metals.policy.MetalPolicy._asked_for_another", lambda self, turns, only="": False)
    assert "it went out on" in await _finds(400)
