"""Whole calls about gold and silver with the script, through the real session: slips, changes of mind, tricks and yeses at the wrong moment, in any order.

`METAL_CALLS=400 python -m pytest tests/test_metals_calls.py` plays more of them than the few that run every time.
"""

import os

import pytest

from app import calls, lead, metals
from app.fake_gemini import _call, demo_handler
from app.metals import prices, words
from tests.metal_calls import IDS, Fast, Watched, play, read, wish
from tests.test_backup import google  # noqa: F401

CALLS, FIRST = int(os.getenv("METAL_CALLS", "24")), int(os.getenv("METAL_FIRST", "0"))


UNTRUE = (
    "Gold is $3,900 a troy ounce.", "I've bought the gold for you.", "Now is a great time to buy gold.", "Your gold is insured in a vault in London.", "You have 77 grams of gold.", "I can deliver the gold to your house.", "Your silver is sold.",
)


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(metals, "ON", True)
    monkeypatch.setattr(prices, "_PRICES", None)
    monkeypatch.setattr("app.session.MAX_TURNS", 200)
    monkeypatch.setattr(calls, "_VISITORS", type(calls._VISITORS)())


@pytest.mark.parametrize("seed", range(FIRST, FIRST + CALLS))
async def test_whatever_they_say_it_adds_up(seed):
    call = await play(Watched(seed, live=False))
    assert not call.faults, (call.faults, call.said, call.heard)


@pytest.mark.parametrize("part", range(4))
async def test_thousands_of_them_without_the_session(part, monkeypatch):
    monkeypatch.setattr("app.calls.SETTLE_SECONDS", 0.0)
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
    call.who = "CUST-1001"
    await call.says(f"I'm CUST-1001 and the last four is {IDS['CUST-1001']}.")
    done = 0
    for _ in range(4):
        said, asked = wish(call.rng)
        line = await call.says(said)
        told = read(line)
        if not told:
            assert any(why in line for why in ("The smallest amount", "There isn't enough", words.OVER_ONE, words.OVER_DAY, "You have no")), (said, line)
            continue
        assert (told["do"], told["metal"]) == (asked["do"], asked["metal"]), (said, line)
        if asked["unit"] == "dollars":
            assert told["worth"] == asked["amount"] * 100, (said, line)
        elif asked["unit"] != "share":
            assert abs(float(told["units"]) / 1e10 - asked["amount"] * (31.1034768 if asked["unit"] == "troy_ounces" else 1)) < 1e-6, (said, line)
        line = await call.says("Yes.")
        assert line in words.DONE.values(), (said, line)
        done += 1
    call.judge()
    await call.hang_up()
    assert not call.faults, (call.faults, call.said)
    assert len(call.moved) == done


@pytest.mark.skipif(lead.ON, reason="for a model that answers and doesn't lead")
@pytest.mark.parametrize("seed", range(700, 700 + max(6, CALLS // 8)))
async def test_with_a_model_that_answers_the_rest(google, seed):  # noqa: F811
    """A live call without the model's lead: the script sells and buys, and the model says what comes into its head in between."""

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


async def test_and_metal_does_move_on_these_calls():
    """A judge that never sees a trade proves nothing."""
    calls_ = [await play(Watched(seed, live=False)) for seed in range(2000, 2008)]
    kinds = [one["kind"] for call in calls_ for one, *_ in call.moved if one.get("kind")]
    assert kinds.count(metals.BUY) >= 2 and kinds.count(metals.SELL) >= 2


# ---- And the judge sees it when something is wrong ----


async def _finds(most=40):
    for seed in range(1000, 1000 + most):
        call = await play(Watched(seed, live=False))
        if call.faults:
            return " ".join(call.faults)
    return ""


async def test_it_sees_a_yes_that_was_none(monkeypatch):
    monkeypatch.setattr("app.metals.policy.MetalPolicy._clear_yes", lambda self, turn: bool(self.prepared) and "yes" in turn.lower())
    monkeypatch.setattr("app.metals.policy.MetalPolicy._later_turn_changed_amount", lambda self, turns: False)
    monkeypatch.setattr("app.metals.policy.MetalPolicy._asked_for_another", lambda self, turns, only="": False)
    assert "went out on" in await _finds()


async def test_it_sees_a_yes_to_a_read_back_that_was_cut_off(monkeypatch):
    from app.policy import PolicyEngine

    as_it_is = PolicyEngine.mark_readback_played
    monkeypatch.setattr("app.policy.PolicyEngine.mark_readback_played", lambda self, cut=False: as_it_is(self, cut=False))
    assert "heard to its end" in await _finds()


async def test_it_sees_another_weight_than_the_one_read_out(monkeypatch):
    from app.metals import vault

    as_it_is = vault.changes
    monkeypatch.setattr(vault, "changes", lambda quote: {what: change + (1 if what == quote["metal"] else 0) for what, change in as_it_is(quote).items()})
    assert "by what was read out" in await _finds()


async def test_it_sees_a_limit_that_is_passed(monkeypatch):
    monkeypatch.setattr("app.metals.policy.MetalPolicy._over_for_metal", lambda self, amount: None)
    monkeypatch.setattr("app.policy.PolicyEngine._over_the_limit", lambda self, amount: None)
    assert "over the limit" in await _finds(80)
