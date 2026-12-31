"""Foreign money: nine currencies that a caller holds beside dollars, changes, and sends to somebody as they are. Behind one switch, `CURRENCIES`. Off,
nothing in here is used, and "change 300 dollars into euros" gets the answer it always got.

A trade is a quote like any other, and the money rules that guard a transfer guard it (`policy.py`): who is calling, the limits, the price that holds, the
read-back to its end, a clear yes, never twice. What is new is that there are two currencies in it, and what people call them.

    money.py     the nine, their names, and amounts in whole numbers
    rates.py     what each is worth now, and every sum with it
    purse.py     who holds how much
    ears.py      what a caller says about foreign money, and what may only sound like it
    policy.py    the quote, the read-back and the yes
    wish.py      what they want, as far as they have said
    desk.py      the clerk without a model
    lead.py      the tool and the notes for the model, when it leads the call
    claims.py    his own sentences about foreign money, each held against what code knows
    page.py      the events for the page

This file is the door: all that the rest of the app calls is in here, and each of it does nothing while the switch is off.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any

from app import config  # noqa: F401  Reads .env, before the switch is looked at.

if TYPE_CHECKING:
    from app.calls import CallState
    from app.policy import PolicyEngine
    from app.session import CallSession

ON = os.getenv("CURRENCIES", "").strip().lower() in {"1", "true", "yes", "on"}

EXCHANGE, SENDS = "change_money", "send_money"
KINDS = (EXCHANGE, SENDS)
TOOL = "foreign_money"  # The one tool, for the model and for the script.
FACTS = ("gives", "gives_amount", "gives_said", "gets", "gets_amount", "gets_said", "of", "price_said", "total_said", "all_of_it")  # Of a quote, beside those that every quote has.
UNITS = ("gives_units", "gets_units")  # The same amounts in smallest units. They stay in the quote: in a tool's answer 30000 would be a figure that he may say.


def with_purses(customers: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Every made-up customer holds some."""
    if ON:
        from app.currencies import purse

        purse.fill(customers)
    return customers


def engine(under: Any, *args: Any, **more: Any) -> PolicyEngine:
    """`under`: who makes the money rules without foreign money."""
    if not ON:
        return under(*args, **more)
    from app.currencies import policy

    return policy.engine(*args, **more)


def overhear(policy: PolicyEngine, text: str) -> None:
    """Their words as they came. Tidied up, "a grand of pounds" is a thousand dollars."""
    if ON and hasattr(policy, "heard_raw"):
        policy.heard_raw = text


def about(text: str) -> str:
    """For the desk with gold and silver: they "want" something done with foreign money, or only "ask" about it. A sum alone is neither, because
    "a hundred pounds" is a weight beside gold."""
    if not ON:
        return ""
    from app.currencies import ears, money

    heard = ears.hear(text)
    if not heard.of_money:
        return ""
    if any(part.verb or part.sends or part.gives and part.gets or part.number is not None and part.loose in money.HELD and part.loose != money.GBP for part in heard.parts):
        return "wants"  # "Actually, 100 euros", with 10 grams on the table.
    return "asks" if heard.asks else ""


# ---- For the money rules ----


def is_money(trade: Any) -> bool:
    """Of a prepared trade, a quote or what has been done."""
    return ON and (trade.get("kind") if isinstance(trade, dict) else getattr(trade, "kind", "")) in KINDS


def goes_to_somebody(quote: dict[str, Any]) -> bool:
    return ON and quote.get("kind") == SENDS


def changes(quote: dict[str, Any]) -> dict[str, float]:
    from app.currencies import purse

    return purse.changes(quote)


def read_back(quote: dict[str, Any], recipient: str) -> str:
    from app.currencies import words

    return words.read_back(quote, recipient)


# ---- For the tools ----


def tools() -> dict[str, dict[str, Any]]:
    """What the model is offered when it leads."""
    if not ON:
        return {}
    from app.currencies import lead

    return {TOOL: lead.SCHEMA}


def run(state: CallState, name: str, args: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """What came of this tool, and under which name it goes on. None: it isn't about foreign money."""
    if not ON:
        return None
    from app.currencies import lead

    return lead.run(state, args) if name == TOOL else lead.unclear(state, name, args)


# ---- For the call ----


async def answer(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    """What he says to something about foreign money, without the model. None: it's about something else."""
    if not ON:
        return None
    from app.currencies import desk

    return await desk.turn(session, text, before)


def and_the_money(session: CallSession, line: str) -> str:
    """Behind an answer to something else: what they hold, if he has told them their balance, and the trade that still waits."""
    if not ON:
        return line
    from app.currencies import desk

    return desk.and_the_money(session, line)


def heard(session: CallSession) -> dict[str, Any] | None:
    """The event for the page: what lies on the counter, as soon as they have said it."""
    if not ON:
        return None
    from app.currencies import page

    return page.counting(session.policy)


EMPTY = {"type": "currency", "doing": "nothing"}  # The first word a page hears of it: foreign money is traded here, and nothing lies on the counter.


def on_page(name: str, result: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    if not ON:
        return event
    from app.currencies import page

    return page.step(name, result, event)


# ---- For the model's lead ----


def brief(policy: PolicyEngine) -> str:
    if not ON:
        return ""
    from app.currencies import lead

    return lead.brief(policy)


def claim(state: CallState, sentence: str) -> tuple[str, str]:
    """Why his sentence can't be said, or nothing, and the sentence without what is right in it about foreign money."""
    if not ON:
        return "", sentence
    from app.currencies import claims

    return claims.check(state, sentence)


def from_one_to_the_other(sentence: str) -> str:
    """Asked of the whole sentence, before what is right about gold is taken out of it."""
    if not ON:
        return ""
    from app.currencies import claims

    return claims.from_one_to_the_other(sentence)


def wrong_claim(state: CallState, said: list[str]) -> tuple[str, str] | None:
    """The same for a model that doesn't lead, or the script: the first that can't be said."""
    from app.guard import FIXED_LINE

    return next(((why, FIXED_LINE) for one in said if ON and (why := claim(state, one)[0])), None)


def done_line(session: CallSession) -> str:
    """"Done. It's on your account." When the last thing done was about foreign money."""
    done = session.policy.confirmed_transfer
    if not is_money(done or {}):
        return ""
    from app.currencies import words

    return words.done_line(done)


def says_done(state: CallState, said: list[str]) -> bool:
    if not ON:
        return False
    from app.currencies import claims

    return claims.says_done(state, said)


def done_note(result: dict[str, Any]) -> str:
    """What the model is told of a trade that code has just made."""
    if not is_money(result):
        return ""
    from app.currencies import words

    return words.done_note(result)


def asks_for_a_yes(line: str) -> bool:
    if not ON:
        return False
    from app.currencies import words

    return words.asks_for_a_yes(line)


def says_it_too(line: str, prepared: Any) -> bool:
    from app.currencies import claims

    return claims.says_it_too(line, prepared)


def lines() -> tuple[str, ...]:
    """His fixed ones, to be recorded. "Done. It's on your account." belongs to gold too, and is made once."""
    if not ON:
        return ()
    from app import metals
    from app.currencies import words

    return tuple(line for line in words.LINES if line not in metals.lines())


