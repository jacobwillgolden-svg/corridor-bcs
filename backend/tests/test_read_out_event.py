"""The page learns when a read-back was heard to its end, and when that doesn't count any more. It only shows it: the rules for a yes don't go by it."""

import asyncio

from app import teller
from app.config import MISHEARD
from tests.test_backup import Caller, google  # noqa: F401
from tests.test_noise import ID, hears  # noqa: F401
from tests.test_over_him import _said_over, _speaking

SEND = "Send 250 dollars to Maria Gonzalez in Panama."


def _told(caller):
    return [event["heard"] for event in caller.seen("read_out")]


async def _heard_out(caller):
    await caller.transport.inbox.put({"type": "played"})
    await asyncio.sleep(0.2)
    caller.turns = len(caller.seen("turn"))


async def _at_it():
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await _speaking(caller, SEND)
    assert "send $250 to Maria" in caller.seen("agent")[-1]["text"] and _told(caller) == [], "he is still saying it"
    return caller


async def test_from_the_read_back_to_the_transfer(google):  # noqa: F811
    caller = await _at_it()
    await _heard_out(caller)
    assert _told(caller) == [True] and caller.session.policy.readback_played
    kinds = [event["type"] for event in caller.transport.events if isinstance(event, dict)]
    assert kinds[-2:] == ["read_out", "state"], "before he listens"
    await caller.says("Yes, send it.")
    assert len(caller.session.state.transfers()) == 1 and _told(caller) == [True, False]
    await caller.hang_up()


async def test_one_that_was_cut_off_was_not_heard(google):  # noqa: F811
    caller = await _at_it()
    await caller.transport.inbox.put({"type": "barge_in"})
    await asyncio.sleep(0.3)
    assert _told(caller) == [] and not caller.session.policy.readback_played
    await caller.hang_up()


async def test_another_sum_puts_it_back(google):  # noqa: F811
    caller = await _at_it()
    await _heard_out(caller)
    await _speaking(caller, "No, make it 300 dollars.")
    assert "$300" in caller.seen("agent")[-1]["text"] and _told(caller) == [True, False]
    await _heard_out(caller)
    assert _told(caller) == [True, False, True]
    await caller.hang_up()


async def test_when_he_has_to_ask_again_it_counts_no_more(google, hears):  # noqa: F811
    caller = await _at_it()
    await _heard_out(caller)
    assert (await _said_over(caller, hears, "send two hundred and sixty dollars", 0))[-1] == teller.heard(MISHEARD)
    assert _told(caller) == [True, False] and not caller.session.policy.readback_played
    await caller.hang_up()


async def test_the_page_can_count_by_our_clock(google):  # noqa: F811
    """A visitor's clock may be minutes off. The page would say that a price has run out while it still holds here."""
    caller = await _at_it()
    now, ends = caller.seen("ready")[0]["now"], next(event["result"]["expires_at"] for event in caller.seen("tool") if event["name"] == "get_quote")
    assert 0 < ends - now <= caller.seen("ready")[0]["quote_seconds"] + 30
    await caller.hang_up()
