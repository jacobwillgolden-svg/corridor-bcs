"""The clerk without a model, for foreign money: what he says to what they want (`wish.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from app import coins, metals
from app.currencies import EXCHANGE, SENDS, TOOL, ears, is_money, rates, words
from app.currencies.ears import OTHER
from app.currencies.money import AUD, CAD, DOLLARS, FAMILIES, HELD, USD, name, one, said, units
from app.currencies.wish import _OFF, Desk, _as_dollars
from app.metals.desk import _AGAIN, _NO, _NOT_A_NO, _RUSH, _SAID_YES, _UNDO, _WHY, _YES_WORD

if TYPE_CHECKING:
    from app.calls import CallState
    from app.currencies.policy import MoneyRules
    from app.session import CallSession

_I = re.IGNORECASE
_ELSEWHERE = re.compile(  # What the script, or the model, has an answer to.
    r"\b(?:pay-?\d|payment|contacts?|person|human|manager|supervisor|agent|bye|goodbye|hang up|that's (?:all|it)|who are you|are you (?:a|an|real|human)|limits?|scam)\b", _I
)
_A_MOMENT = re.compile(r"\W*(?:(?:um+|uh+|well|okay|ok|please|just|sorry|no|oh)\W+)*(?:let me think(?: about (?:it|that))?|(?:just )?(?:one|a) (?:moment|second|sec|minute)|give me (?:a|one) (?:moment|second|sec|minute)|hold on|hang on|wait)(?:\W+(?:please|a (?:moment|second|sec|minute)|one (?:moment|second|sec|minute)|let me think(?: about (?:it|that))?))*\W*", _I)
_IN_DOLLARS = re.compile(r"\b(?:cost|costs|cheaper|price|pay|be)\b[^.?!]*\b(?:in|from|out of|with)(?: my| US)* dollars\b[^.!]*\?|\b(?:which|what)(?: one| way)?(?: is|'s) (?:the )?cheaper\b", _I)
_IS_IT_DONE = re.compile(r"\b(?:is|was|has) (?:it|that|this)(?: been)?(?: all)? (?:done|exchanged|changed|sent|through|gone(?: through)?|settled)\b|\b(?:did|have) you (?:already |just )?(?:change|changed|exchange|exchanged|send|sent|do|done) (?:it|that)\b", _I)
_WHAT_WAS_IT = re.compile(r"\b(?:how much|what) (?:did|have) i (?:just )?(?:pay|paid|spend|spent|get|got|change|changed|send|sent)\b|\b(?:how much|what) (?:did|was) (?:it|that)(?: all)?(?: cost)?(?: me)?\b(?=\W*(?:$|in|all|altogether|with))", _I)
_NAMES_WHOM = re.compile(r"(?:first and last name|last name|who is it going to|which country|say your .* name)", _I)
_ONLY_A_CURRENCY = re.compile(rf"\W*({ears.MARK})\W*", _I)


# ---- What he says ----


def purse(policy: MoneyRules) -> dict[str, int] | None:
    """What they hold, in smallest units, and None as long as nobody knows whose account it is."""
    return policy.in_the_purse() if policy.verified else None


def _use(state: CallState, name_: str, **args: Any) -> dict[str, Any]:
    from app.calls import run_payment_tool

    desk = state.policy.money  # type: ignore[attr-defined]
    state.ending, state.leading, desk.sure = None, False, True
    try:
        return run_payment_tool(state.agent_id, name_, args)
    finally:
        desk.sure = False


def _say(*lines: str) -> str:
    return " ".join(line for line in lines if line)


def reply(state: CallState, text: str) -> str | None:
    """His answer to what they have just said, or None when it's about something else."""
    from app.config import AFTER_NO, CLEAR_YES, GOODBYE, RUSHED
    from app.script import ANYTHING_ELSE, NOTHING_MOVES, TAKE_YOUR_TIME, WHAT_NEXT, WHY_READ_BACK, signs_off

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    desk, heard = policy.money, policy.money.heard
    waiting = bool(policy.prepared) and is_money(policy.prepared)
    if waiting and policy._clear_yes(text):
        return _yes(state, desk)
    if desk.other:
        if desk.other == "wants":
            desk.clear()
            policy.discard_quotes() if waiting or is_money(policy.current_quote or {}) else None
        return None
    if desk.strange:
        desk.strange = False
        if waiting:  # They want yen now, and no longer what was read out.
            policy.discard_quotes()
            desk.clear()
        return words.NOT_HELD
    ours = heard.of_money or heard.asks or heard.also or desk.changed
    done = policy.confirmed_transfer if is_money(policy.confirmed_transfer or {}) else None
    if desk.asks_what and not waiting:
        if policy.prepared and metals.is_metal(policy.prepared):
            policy.discard_quotes()  # "Actually, 100 euros." The gold isn't what they want any more.
        return words.ASK_WAY
    if not (ours or waiting or desk.at_hand):
        if done and _WHAT_WAS_IT.search(text):
            return words.paid_line(done)
        if policy.line.endswith(ANYTHING_ELSE) and desk.spoke_last:  # The script hasn't heard his question, because it was asked in here.
            if signs_off(text, policy.line):
                return GOODBYE
            if re.fullmatch(r"\W*(?:yes|yeah|yep|sure|ok|okay)\b(?: please| there is)?\W*", text, _I):
                return WHAT_NEXT
        if done and done["kind"] == EXCHANGE and _UNDO.search(text) and not policy.current_quote:
            return words.IS_DONE
        return None
    if policy.objection == "change" and desk.at_hand and not desk.changed:
        return AFTER_NO  # "That's not what I said."
    told = _tells(state, desk, text)
    if told and not (waiting or desk.at_hand):
        return _say(told, _their_transfer(state))
    if waiting and heard.also:
        return _say("One at a time.", _ready(state, desk)[1])
    if desk.at_hand and not desk.changed and not told and any(part.back for part in heard.parts):
        return AFTER_NO  # "Change it back", and nothing has been changed yet.
    if waiting and not desk.changed and not told and _A_MOMENT.fullmatch(text):
        return TAKE_YOUR_TIME
    if not desk.changed and not told and (_OFF.search(text) or _NO.search(text) and not _NOT_A_NO.search(text)):
        off = bool(_OFF.search(text)) or desk.offered
        policy.discard_quotes() if waiting or policy.current_quote else None
        if off or not waiting:
            desk.clear()
            return _say(NOTHING_MOVES, ANYTHING_ELSE)
        return AFTER_NO
    if waiting and not desk.changed and not told:
        if _RUSH.search(text):
            return RUSHED
        if _WHY.search(text) and re.search(r"\b(?:read|yes|confirm|again|ask)\b", text, _I):
            return _say(WHY_READ_BACK, _ready(state, desk)[1])
        if _SAID_YES.search(text) or _YES_WORD.search(text) and "?" not in text:
            return _say("" if policy.line.endswith(TAKE_YOUR_TIME) else CLEAR_YES, _ready(state, desk)[1])
        if _AGAIN.search(text):
            return _ready(state, desk)[1]
        return None if "?" in text or _ELSEWHERE.search(text) or not ours else _say(CLEAR_YES, _ready(state, desk)[1])
    if not (ours or told) and (_ELSEWHERE.search(text) or "?" in text and not _NAMES_WHOM.search(policy.line)):
        return None
    return _next(state, desk, told)


def _their_transfer(state: CallState) -> str:
    """A transfer in dollars waits for a yes. After an answer to something else he reads it out again, because a yes is for what they heard last."""
    from app import metals
    from app.lead import _read_again

    waits = state.policy.prepared
    return _read_again(state) if waits and not metals.is_metal(waits) and state.policy.readback_played else ""


def _that(policy: MoneyRules, desk: Desk) -> tuple[int, str] | None:
    """The sum that "How many shekels is that?" asks about."""
    if desk.at_hand and (many := desk.many()):
        code = USD if desk.worth else desk.gives if desk.of == "gives" else desk.gets
        return many, USD if code == DOLLARS else code
    trade = policy.current_quote or (vars(policy.prepared) if policy.prepared else None)
    if trade and is_money(trade):
        return trade["gives_units"], trade["gives"]
    if trade:
        return round(float(trade["amount_usd"]) * 100), USD
    if desk.spoken_of and desk.spoken_of[0]:
        return desk.spoken_of
    if done := policy.confirmed_transfer:
        return round(float(done["amount_usd"]) * 100), USD
    return None


def _tells(state: CallState, desk: Desk, text: str) -> str:
    """The answer to a question, or to what can't be done here."""
    from app.coin_script import NOT_UNTIL

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    heard = desk.heard
    named = [each.code for each in ears.mentions(heard.text) if each.code != OTHER]
    foreign = next((code for code in [*named, desk.gets, desk.gives, *(code for code in desk.named)] if code in HELD), "")
    if _IN_DOLLARS.search(text) and (quote := policy.current_quote) and quote.get("kind") == SENDS:
        return policy._which_way(quote)
    if heard.asks == "advice":
        return _say(words.NO_PICKS, words.rate_line(foreign) if foreign else "")
    if heard.asks == "coin":
        return words.NO_COINS
    if heard.asks == "cash":
        return words.NO_CASH
    if heard.asks == "which":
        if any(each.code == OTHER for each in ears.mentions(heard.text)):
            return words.NOT_HELD
        return _say("Yes.", words.rate_line(foreign)) if named and foreign else words.WHICH_ONES
    if heard.asks == "source":
        return words.source_line(foreign or "EUR")
    if heard.asks == "held":
        held = purse(policy)
        return NOT_UNTIL if held is None else words.held_line(held, *dict.fromkeys(named))
    if heard.asks == "fee":
        trade = policy.prepared
        return f"The fee is {words.dollars(words.in_cents(trade.fee_usd))}." if trade and is_money(trade) else words.HALF_A_PERCENT
    if heard.asks == "rate":
        return _rate(policy, desk, foreign)
    if heard.asks == "how":
        eta = (policy.current_quote or {}).get("eta_minutes") if desk.kind == SENDS else 0
        return f"It takes about {eta} minutes." if eta else "It's done as soon as you say yes." if desk.kind == EXCHANGE else ""
    if _IS_IT_DONE.search(text) and (desk.at_hand or policy.prepared):
        return "Nothing has moved yet."
    return ""


def _rate(policy: MoneyRules, desk: Desk, foreign: str) -> str:
    number, code, into = desk.heard.convert or (None, "", "")
    if not (code or into):
        pair = (desk.gives, desk.gets) if desk.gives in (*HELD, USD) and desk.gets in (*HELD, USD) and desk.gives != desk.gets else (USD, foreign) if foreign else None
        return words.rate_line(pair[1], pair[0]) if pair else words.ASK_FOR
    if number is None:
        that = _that(policy, desk)
        if not that:
            return " ".join(words.rate_line(one_) for one_ in _members(desk, into) if one_ != USD) or words.ASK_FOR
        lines = [words.worth_line(that[0], that[1], one_) for one_ in _members(desk, into) if one_ != that[1]]
        desk.told |= {that}
        return " ".join(lines) or words.rate_line(that[1] if that[1] != USD else foreign or "EUR")
    lines = []
    for one_ in _members(desk, code):
        for other in _members(desk, into) if into else (USD,) if one_ != USD else (foreign,) if foreign else ():
            if other == one_:
                continue
            many = units(number, one_)
            lines.append(words.rate_line(one_, other) if number == 1 or not many else words.worth_line(many, one_, other))
            if many:
                desk.told.add((many, one_))
                desk.spoken_of = (many, one_)
    return " ".join(lines) or words.ASK_FOR


def _members(desk: Desk, code: str) -> tuple[str, ...]:
    """Which one it is doesn't matter for a price, so nobody has to be asked: of pesos he gives both, and "dollars" are the American ones."""
    if code == DOLLARS:
        return (USD,)
    if code not in FAMILIES:
        return (code,) if code else ()
    named = [one_ for one_ in FAMILIES[code] if one_ in desk.named]
    return tuple(named) if len(named) == 1 else FAMILIES[code]


def _yes(state: CallState, desk: Desk) -> str:
    """They said yes to what he read out. The rules decide whether it counts."""
    from app.config import CLEAR_YES
    from app.script import NOT_HEARD, RAN_OUT

    policy, prepared = state.policy, state.policy.prepared
    result = _use(state, "confirm_transfer", transfer_id=prepared.transfer_id if prepared else "")
    if result.get("allowed"):
        done = words.done_line(result)
        if desk.at_hand and not result.get("idempotent"):
            return _say(done.removesuffix(" Anything else?"), "Now the other one.", _next(state, desk, "") or "")
        return done
    reason = str(result.get("reason"))
    if reason == "expired quote":
        return _say(RAN_OUT, _ready(state, desk)[1])
    if "limit" in reason or "enough" in reason:
        return _refused(policy, desk, result)
    if reason.startswith("changed amount"):
        policy.discard_quotes()
        policy.dropped = None  # Got ready anew: they hear it all once more, and the next yes is about that and not about what was said before it.
    return _say(NOT_HEARD if "played" in reason else CLEAR_YES, _ready(state, desk, prepared)[1])


def _next(state: CallState, desk: Desk, told: str) -> str | None:
    """The one thing that's missing, or the read-back."""
    from app.script import ASK_ID, EXACT, ON_SCREEN

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    if not desk.at_hand:
        only = _ONLY_A_CURRENCY.fullmatch(desk.heard.text)
        return told or (words.rate_line(only[1][1:]) if only and only[1][1:] in HELD else None)
    held = purse(policy)
    if desk.bad:
        desk.ask_again()
        return _say("It has to be more than zero.", desk.missing(held))
    if desk.rough:
        desk.ask_again()
        return _say(EXACT, desk.missing(held))
    if desk.gives and desk.gives == desk.gets and desk.gives not in FAMILIES:
        desk.gets = ""
        return _say(words.SAME_MONEY, words.ASK_INTO)
    if desk.number is not None and desk.of and desk.many() is None:
        desk.ask_again()
        return _say(EXACT, desk.missing(held))  # Finer than there is: a hundredth of a Colombian peso.
    if ask := desk.missing(held):
        return _say(told, ask)
    if not policy.verified:
        return _say(told or f"Got it, {desk.wish()}.", ASK_ID, ON_SCREEN)
    if desk.from_dollars and (many := desk.many()):
        offer = policy.offer_for(desk.gives, (held or {}).get(desk.gives, 0) + many)
        if offer:
            desk.first_buy(desk.gives, offer[0])
            return _say(told, offer[1])
        desk.from_dollars = False  # There aren't enough of them. What he can do is read out, and says where it comes from.
    ready, line = _ready(state, desk)
    return _say(told if told not in line else "", line)


def _ready(state: CallState, desk: Desk, was: Any = None) -> tuple[bool, str]:
    """Quoted, got ready and read out, or why not. One that's still good is read out again as it is. `was`: what they said yes to."""
    policy: MoneyRules = state.policy  # type: ignore[assignment]
    waits = policy.prepared
    if waits and is_money(waits) and not desk.changed and not policy._quote_expired(policy.payments.get_quote(waits.quote_id) or {"expires_at": 0}):
        result = _use(state, "prepare_transfer", quote_id=waits.quote_id, recipient_name=waits.recipient_name)
    elif not desk.at_hand and (waits or was) and is_money(waits or was):
        result = _use(state, TOOL, **_as_it_was(waits or was))
    else:
        result = _use(state, TOOL, **desk.arguments())
    if not result.get("allowed"):
        return False, _refused(policy, desk, result)
    return True, _say(str(result.get("heads_up") or ""), str(result["readback"]))


def _as_it_was(waits: Any) -> dict[str, Any]:
    args = {"do": "send" if waits.kind == SENDS else "change", "from": waits.gives, "amount": f"{Decimal(waits.gives_units) / one(waits.gives):f}", "amount_in": waits.gives}
    return {**args, "recipient_name": waits.recipient_name, "destination": waits.destination_name} if waits.kind == SENDS else {**args, "to": waits.gets}


def _refused(policy: MoneyRules, desk: Desk, result: dict[str, Any]) -> str:
    from app.calls import last_word, over_limit
    from app.coin_script import SMALLEST
    from app.config import MISHEARD
    from app.script import ASK_NAME, HOLD

    reason, held = str(result.get("reason") or ""), purse(policy)
    if reason == "over limit":
        desk.ask_again()
        return over_limit(result, desk.kind != SENDS)
    if reason.startswith("under the smallest"):
        desk.ask_again()
        return _say(SMALLEST, desk.missing(held))
    if "review by a person" in reason:
        desk.clear()
        return f"{HOLD} Shall I hand you over?"
    if reason.startswith("not enough") or reason == "there is nothing of it":
        return _short(policy, desk, result, held or {})
    if reason.startswith("unsupported corridor"):
        whom = desk.recipient()[0]
        desk.talk = [{"role": "user", "content": f"Send {_as_dollars(ears.plain(desk.much()))} to {whom}."}] if whom else []
        return words.NOT_THERE
    if result.get("recipient_question"):
        return str(result["recipient_question"])
    if "name" in reason:
        return ASK_NAME
    if "scam" in reason or "told the caller" in reason:
        return last_word("prepare_transfer", result)
    return MISHEARD


def _short(policy: MoneyRules, desk: Desk, result: dict[str, Any], held: dict[str, int]) -> str:
    """There isn't that much. Of a send he offers to buy the rest first, if their dollars would do."""
    short = str(result.get("short_of") or desk.gives)
    if desk.kind == SENDS and short == desk.gives and (offer := policy.offer_for(short, policy.needs)):
        return offer[1]
    us = any(code in (CAD, AUD) for code in (desk.gives, desk.gets))
    if short in HELD and not held.get(short):
        desk.clear()
        return f"You have no {name(short, us)}."
    there = held.get(short, 0)
    desk.ask_again()
    return _say("There isn't enough for that.", f"You have {said(there, short, us and short == USD)}.", desk.missing(held))


# ---- In the call ----


async def turn(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    from app.currencies.policy import MoneyRules
    from app.script import HOLD

    policy = session.policy
    if not isinstance(policy, MoneyRules) or policy.money.silent:
        return None
    desk = policy.money
    if policy.operator_note() and (desk.at_hand or desk.heard.of_money and desk.heard.wish):
        desk.clear()
        return _ours(session, f"{HOLD} Shall I hand you over?")
    if policy.verify_locked or policy.operator_note():
        return None
    said_ = policy.caller_turns[-1] if policy.caller_turns else text
    if not policy.verified and (desk.at_hand or desk.heard.asks == "held") and (line := await _who_is_it(session, said_, before)) is not None:
        return _ours(session, line)
    if (dollars := _american_after_all(policy, desk)) is not None:
        desk.clear()
        desk.silent = True
        try:
            return await session._from_the_script(dollars, before)
        finally:
            desk.silent = False
    if desk.heard.asks in ("rate", "advice", "which") or desk.at_hand:
        await asyncio.to_thread(rates.refresh)
    line = await asyncio.to_thread(reply, session.state, said_)
    if policy.confirmed_transfer and is_money(policy.confirmed_transfer):
        from app.metals.desk import _script_knows

        _script_knows(session)
    if policy.prepared and not is_money(policy.prepared):
        _read_out_again(session)
    return None if line is None else _ours(session, line)


def _read_out_again(session: CallSession) -> None:
    """The script knows the transfer that waits by its number, from the talk. Read out again, it has a new one."""
    waits = session.policy.prepared
    for at in range(len(session.history) - 1, -1, -1):
        message = session.history[at]
        if message.get("role") == "tool" and '"transfer_id"' in str(message.get("content")):
            with contextlib.suppress(ValueError):
                result = json.loads(message["content"])
                if waits and result.get("quote_id") == waits.quote_id and result.get("readback") == waits.readback:
                    session.history[at] = {**message, "content": json.dumps({**result, "transfer_id": waits.transfer_id})}
            return


def _american_after_all(policy: MoneyRules, desk: Desk) -> str | None:
    """"Send 100 dollars to Maria", from somebody with Canadian ones too, and it's the American ones they meant. That's a transfer like any other."""
    if desk.kind != SENDS or not desk.at_hand or desk.gives != USD or policy.prepared:
        return None
    whom, where = desk.recipient()
    return f"Send {desk.much()}{f' to {whom}' if whom else ''}{f' in {where}' if where else ''}.".replace("  ", " ") if desk.much() else "Send US dollars."


async def _who_is_it(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    """They want to change something, and say who they are, or a part of it. The numbers are checked as they always are, and then he goes on with what they wanted."""
    from app.metals.desk import _who_is_it as checks_them

    policy, desk = session.policy, session.policy.money  # type: ignore[attr-defined]
    got_it = f"Got it, {desk.wish()}." if desk.changed and desk.wish() and not desk.missing(None) else ""

    def goes_on(state: CallState) -> str:
        desk.contacts = policy.crm.contacts(str(policy.customer["customer_id"]))  # type: ignore[index]
        desk.settle(purse(policy))
        told = _tells(state, desk, "") if desk.heard.asks else ""
        return _next(state, desk, told) or ""

    return await checks_them(session, text, before, desk, _only_who(desk.heard.text or text), got_it, goes_on)


def _only_who(text: str) -> str:
    """Their words without the trade in them: "Change 300 dollars, I'm 1001, 4412" has no 300 in it for the ID."""
    for each in reversed(ears.mentions(text)):
        text = f"{text[: each.start]} {text[each.end :]}"
    return re.sub(r"\b(?:buy|sell|send|change|exchange)\b", " ", text, flags=_I)


def _ours(session: CallSession, line: str) -> str:
    from app.guard import sentences

    desk = session.policy.money  # type: ignore[attr-defined]
    desk.answered = desk.spoke_last = True
    desk.ours = set(sentences(line))
    session.guard.claims.our_words |= desk.ours
    session._because("the script", "it's about foreign money, and code knows the way")
    return line


def and_the_money(session: CallSession, line: str) -> str:
    """Something else has been answered. If they asked what they have, the foreign money belongs to it. And a trade that waits is read out again: a yes
    counts only for what they heard last."""
    from app.config import GOODBYE, HANDED_OVER
    from app.currencies.policy import MoneyRules
    from app.guard import sentences
    from app.script import CAN_DO, NOT_FOLLOWED, NOT_FOLLOWED_AGAIN

    policy = session.policy
    if session.turn or not isinstance(policy, MoneyRules) or policy.money.answered:
        return line
    desk, added = policy.money, ""
    if CAN_DO in line and words.THIS_TOO not in line:
        line = line.replace(CAN_DO, f"{CAN_DO} {words.THIS_TOO}")
        session.guard.claims.our_words.add(words.THIS_TOO)
    if not policy.verified:
        return line
    desk.spoke_last = False
    balances = (policy.crm.get_customer(str((policy.customer or {}).get("customer_id"))) or {}).get("balances")
    if balances and not policy.operator_note() and (told := coins.balance_line(balances)) in line:
        added = words.held_line(policy.in_the_purse(), more=True)
        rest = line.partition(told)[2]
        metal = next((part.strip() for part in sentences(rest)[:1] if re.search(r"\bgold\b|\bsilver\b", part)), "")
        added = f"{metal.rstrip('.')}, and {added.removeprefix('You also have ')}" if metal and added.startswith("You also") else added  # In one sentence with the gold.
        line = line.replace(f"{told} {metal}".strip(), f"{told} {added}", 1)
    if policy.prepared and is_money(policy.prepared) and GOODBYE not in line and HANDED_OVER not in line:
        ready, again = _ready(session.state, desk)
        if ready:
            kept = [part for part in sentences(line) if not part.endswith("?") and part not in (NOT_FOLLOWED, NOT_FOLLOWED_AGAIN)]
            line, added = _say(*kept, again), _say(added, again)
    desk.ours = set(sentences(added)) if added else set()
    session.guard.claims.our_words |= desk.ours
    return line
