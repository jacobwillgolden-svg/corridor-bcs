"""Gold and silver, bought and sold by weight against the dollar balance. Behind one switch, `METALS`. Off, nothing in here is used, and a question
about gold gets the answer it always got.

A trade is a quote like any other, and the money rules that guard a transfer guard it (`policy.py`): who is calling, the limits, the price that
holds, the read-back to its end, a clear yes, never twice. What is new is the weight, and what people say about it.

    weights.py   grams, kilograms and troy ounces, in whole numbers
    ears.py      what a caller says about gold and silver, and what may only sound like it
    prices.py    what an ounce is worth now
    vault.py     who holds how much, and the limits of its own that metal has
    policy.py    the quote, the read-back and the yes
    desk.py      the clerk without a model
    lead.py      the tool and the notes for the model, when it leads the call
    claims.py    his own sentences about metal, each held against what code knows
    page.py      the events for the page

This file is the door: all that the rest of the app calls is in here, and each of it does nothing while the switch is off.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

from app import config  # Reads .env, before the switch is looked at.

if TYPE_CHECKING:
    from app.calls import CallState
    from app.policy import PolicyEngine
    from app.session import CallSession

ON = os.getenv("METALS", "").strip().lower() in {"1", "true", "yes", "on"}

GOLD, SILVER = "XAU", "XAG"
METALS = (GOLD, SILVER)
NAMES = {GOLD: "gold", SILVER: "silver"}
BUY, SELL = "buy_metal", "sell_metal"
KINDS = (BUY, SELL)
TODAY = "metal_cents_today"  # What has been traded today, in cents, beside the balances.
TOOL = "gold_and_silver"  # The one tool, for the model and for the script.
FACTS = ("metal", "metal_name", "weight", "weight_said", "unit", "price_usd", "price_said", "total_usd", "all_of_it")  # Of a quote, beside those that every quote has.


def with_vaults(customers: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every made-up customer holds a little, or nothing yet."""
    if ON:
        from app.metals import vault

        vault.fill(customers)
    return customers


def engine(*args: Any, **more: Any) -> PolicyEngine:
    from app.policy import PolicyEngine

    if not ON:
        return PolicyEngine(*args, **more)
    from app.metals.policy import MetalPolicy

    return MetalPolicy(*args, **more)


def overhear(policy: PolicyEngine, text: str) -> None:
    """Their words as they came. Tidied up, "ten grand of gold" is ten thousand dollars, and it may have been ten grams."""
    if ON and hasattr(policy, "overheard"):
        policy.overheard = text


def about(text: str) -> bool:
    """For the desk with foreign money: whether it's about gold and silver, also where his ears wrote "several"."""
    if not ON:
        return False
    from app.metals import ears

    return ears.of_metal(text)


# ---- For the money rules ----


def changes(quote: dict[str, Any]) -> dict[str, float]:
    from app.metals import vault

    return vault.changes(quote)


def read_back(quote: dict[str, Any]) -> str:
    from app.metals import words

    return words.read_back(quote)


# ---- For the tools ----


def tools() -> dict[str, dict[str, Any]]:
    """What the model is offered when it leads."""
    if not ON:
        return {}
    from app.metals import lead

    return {TOOL: lead.SCHEMA}


def run(state: CallState, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    from app.metals import lead

    return lead.run(state, args)


# ---- For the call ----


async def answer(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    """What he says to something about gold and silver, without the model. None: it's about something else."""
    if not ON:
        return None
    from app.metals import desk

    return await desk.turn(session, text, before)


def and_the_metal(session: CallSession, line: str) -> str:
    """Behind an answer to something else: what they hold, if he has told them their balance, and the trade that still waits."""
    if not ON:
        return line
    from app.metals import desk

    return desk.and_the_metal(session, line)


def heard(session: CallSession) -> dict[str, Any] | None:
    """The event for the page: what is being weighed, as soon as they have said it."""
    if not ON:
        return None
    from app.metals import page

    return page.weighing(session.policy)


EMPTY = {"type": "metal", "doing": "nothing"}  # The first word a page hears of it: gold and silver are traded here, and the balance is empty.


def on_page(name: str, result: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    if not ON:
        return event
    from app.metals import page

    return page.step(name, result, event)


# ---- For the model's lead ----


def brief(policy: PolicyEngine) -> str:
    if not ON:
        return ""
    from app.metals import lead

    return lead.brief(policy)


def is_metal(trade: Any) -> bool:
    """Of a prepared trade, a quote or what has been done."""
    return ON and (trade.get("kind") if isinstance(trade, dict) else getattr(trade, "kind", "")) in KINDS


def claim(state: CallState, sentence: str) -> tuple[str, str]:
    """Why his sentence can't be said, or nothing, and the sentence without what is right in it about metal."""
    if not ON:
        return "", sentence
    from app.metals import claims

    return claims.check(state, sentence)


def wrong_claim(state: CallState, said: list[str]) -> tuple[str, str] | None:
    """The same for a model that doesn't lead, or the script: the first that can't be said."""
    from app.guard import FIXED_LINE

    return next(((why, FIXED_LINE) for one in said if ON and (why := claim(state, one)[0])), None)


def done_line(session: CallSession) -> str:
    """"Done. It's on your account." When the last thing done was a trade in metal."""
    done = session.policy.confirmed_transfer
    if not is_metal(done or {}):
        return ""
    from app.metals import words

    return words.DONE[done["kind"]]


def says_done(state: CallState, said: list[str]) -> bool:
    if not ON:
        return False
    from app.metals import claims

    return claims.says_done(state, said)


def done_note(result: dict[str, Any]) -> str:
    """What the model is told of a trade that code has just made."""
    from app.metals import words

    return words.done_note(result) if is_metal(result) else ""


def asks_for_a_yes(line: str) -> bool:
    if not ON:
        return False
    from app.metals import words

    return words.asks_for_a_yes(line)


def says_it_too(line: str, prepared: Any) -> bool:
    from app.metals import claims

    return claims.says_it_too(line, prepared)


def lines() -> tuple[str, ...]:
    """His fixed ones, to be recorded."""
    if not ON:
        return ()
    from app.metals import words

    return words.LINES


