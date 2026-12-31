"""How he speaks of foreign money: the read-backs, the rates, what they hold, and his set lines."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from app.currencies import SENDS, rates
from app.currencies.money import AUD, CAD, FAMILIES, HELD, USD, WHICH, among_dollars, list_of, name, said, single
from app.guard import sentences
from app.seed import SPOKEN_CURRENCY

# The lines that would be recorded. The last two are the ones for gold and silver, so one recording serves both.
ASK_WAY = "Would you like to buy that, change it or send it?"
ASK_INTO = "Into which currency?"
ASK_FROM = "From which currency?"
ASK_FOR = "For which currency?"
WHICH_ONES = "I have euros, pounds, shekels, Swiss francs, Mexican and Colombian pesos, Indian rupees, and Canadian and Australian dollars. I change them into US dollars, or into one another."
NOT_HELD = "I don't have that currency. I have euros, pounds, shekels, Swiss francs, Mexican and Colombian pesos, Indian rupees, and Canadian and Australian dollars."
NO_CASH = "It stays on your account here, and there's no cash and no card. I can change it for you, or send it to somebody."
NO_COINS = "I can't trade foreign money for coins, gold or silver directly. I can change it into US dollars first."
HALF_A_PERCENT = "The fee is half a percent, and you hear it in dollars before you say yes."
IS_DONE = "That one is done already. I can change it back at today's rate, if you like."
SAME_MONEY = "That's the same money on both sides."
NO_PICKS = "I can't tell you where a currency is going, or when to change it."
NOT_THERE = "I can't send it there. Which country would work instead?"
THIS_TOO = "And I change dollars into foreign money and back, and send it."
DONE = "Done. It's on your account. Anything else?"
DONE_DOLLARS = "Done. The dollars are in your balance. Anything else?"
LINES = (ASK_WAY, ASK_INTO, ASK_FROM, ASK_FOR, WHICH_ONES, NOT_HELD, NO_CASH, NO_COINS, HALF_A_PERCENT, IS_DONE, SAME_MONEY, NO_PICKS, NOT_THERE, THIS_TOO, DONE, DONE_DOLLARS)


def dollars(cents: int, us: bool = False) -> str:
    return said(cents, USD, us)


def in_cents(usd: float) -> int:
    return round(usd * 100)


def _fee(quote: dict[str, Any], us: bool) -> str:
    cents = in_cents(quote["fee_usd"])
    return f"a fee of {dollars(cents, True)}" if us else f"a {dollars(cents)} fee"


def upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def ask_which(family: str, among: tuple[str, ...] = ()) -> str:
    """"US, Canadian or Australian dollars?" Only those that it can be."""
    return f"{list_of([WHICH[code] for code in (among or FAMILIES[family])], 'or')} {family}?"


def ask_unit(number: Decimal, gives: str, gets: str) -> str:
    """Of a number that came without a currency: "300 dollars, or 300 euros?\""""
    us = among_dollars(gives, gets)
    return f"{number:,f} {name(gives, us)}, or {number:,f} {name(gets, us)}?"


def ask_much(gives: str, gets: str = "") -> str:
    us = among_dollars(gives, gets)
    return f"How much, in {name(gives, us)} or in {name(gets, us)}?" if gives and gets else f"How much, in {name(gives or gets, us)}?"


def at(price: rates.Price) -> str:
    """"0.86 euros to the dollar". What he says is what is reckoned with."""
    us = among_dollars(price.of, price.per)
    return f"{rates.figure(price.number)} {single(price.of, us) if price.number == 1 else name(price.of, us)} to the {single(price.per, us)}"


def what(quote: dict[str, Any]) -> str:
    """"all your 500 euros", "$300", "200 pounds"."""
    return f"all your {quote['gives_said']}" if quote.get("all_of_it") else quote["gives_said"]


def read_back(quote: dict[str, Any], recipient: str = "") -> str:
    """Both sums, the one price between them, the fee, and what it comes to. A send: how much, to whom, out of which money, and that nothing is exchanged."""
    if quote["kind"] == SENDS:
        from app.countries import spoken

        fee, mine = dollars(in_cents(quote["fee_usd"])), name(quote["gives"], among_dollars(quote["gives"]))
        out_of = "" if quote.get("all_of_it") else f" out of your {mine}"
        return f"Please confirm: send {what(quote)} to {recipient} in {spoken(quote['destination_name'])}{out_of}, with no exchange. The fee is {fee}. Shall I send it?"
    us = among_dollars(quote["gives"], quote["gets"])
    into, brings, fee = name(quote["gets"], us), quote["gets_said"], _fee(quote, us)
    lead = f"Please confirm: change {what(quote)} into {into} at {quote['price_said']}, that's {brings}"
    if quote["gives"] == USD:
        return f"{lead}, plus {fee}, so {quote['total_said']} in all. Shall I exchange it?"
    if quote["gets"] == USD:
        return f"{lead}, less {fee}, so you get {quote['total_said']}. Shall I exchange it?"
    return f"{lead}, plus {fee}{'' if us else ' from your dollars'}. Shall I exchange it?"


def cheaper_line(quote: dict[str, Any], dollar_fee: int, arrives: str) -> str:
    """Both ways to pay are open, so he names the cheaper one with its figures."""
    mine, fee = name(quote["gives"], among_dollars(quote["gives"])), in_cents(quote["fee_usd"])
    as_what = "" if arrives == quote["gives"] else f", and arrive as {SPOKEN_CURRENCY.get(arrives, 'their own money')}"
    if fee <= dollar_fee:
        return f"Your {mine} are the cheaper way: {dollars(fee)} to send and nothing to exchange, where dollars would cost {dollars(dollar_fee)}{as_what}."
    return f"From your dollars it would be cheaper: {dollars(dollar_fee)}, where your {mine} cost {dollars(fee)} to send."


def no_exchange_line(quote: dict[str, Any]) -> str:
    return f"It goes out of your {name(quote['gives'], among_dollars(quote['gives']))} as it is, so there's no exchange and no exchange fee."


# ---- Rates ----


def rate_line(code: str, other: str = USD) -> str:
    """Both ways round, so that nobody takes one for the other: "A dollar is 0.86 euros, and a euro is about $1.16.\""""
    price = rates.between(other, code)
    us = among_dollars(price.of, price.per)
    first = f"{_a(single(price.per, us))} is {rates.figure(price.number)} {name(price.of, us)}"
    back = round(1 / float(price.number), 2)
    if back < 0.05 or price.number == 1:
        return f"{upper(first)}."
    turned = dollars(round(back * 100), us) if price.per == USD else f"{back:.2f} {name(price.per, us)}"
    return f"{upper(first)}, and {_a(single(price.of, us))} is about {turned}."


def _a(what_: str) -> str:
    return f"{'an' if what_[0] in 'AI' else 'a'} {what_}"


def worth_line(many: int, code: str, into: str) -> str:
    """"How much is 300 dollars in euros?" Without a quote, so nothing can be changed on it."""
    price = rates.between(code, into)
    brings, us = rates.brings(many, price, code, into), among_dollars(code, into)
    if not brings:
        return rate_line(code if code != USD else into, into if code != USD else code)
    return f"{upper(said(many, code, us))} is {said(brings, into, us)} right now, before the fee."


def source_line(code: str) -> str:
    price = rates.between(USD, code)
    if price.source == "simulated":
        return "That's a simulated rate, close to the market of these days. The live ones come from Frankfurter, once a day."
    return f"It comes from Frankfurter, once a day. This one is from {price.as_of}, and between two of them it moves a little here."


# ---- What they hold ----


def held_line(held: dict[str, int], *only: str, more: bool = False) -> str:
    """"You also have 500 euros, 120 pounds and 1,500 Mexican pesos.\""""
    if only:
        members = [code for each in only for code in FAMILIES.get(each, (each,)) if held.get(code)]
        if not members:
            return f"You have no {' and no '.join(name(each, True) for each in only)}."
        us = CAD in members or AUD in members
        return f"You have {list_of([said(held[code], code, us) for code in members])}."
    has = [said(held[code], code) for code in HELD if held.get(code)]
    if not has:
        return "You have no foreign money yet."
    return f"You{' also' if more else ''} have {list_of(has)}."


def paid_line(done: dict[str, Any]) -> str:
    fee = dollars(in_cents(done["fee_usd"]))
    if done["kind"] == SENDS:
        return f"{upper(done['gives_said'])} to {done['recipient_name']}, and {fee} to send it."
    return f"{upper(done['gives_said'])} for {done['gets_said']}, and the fee was {fee}."


def done_line(done: dict[str, Any]) -> str:
    if done["kind"] == SENDS:
        from app.funding import how_long

        eta = done.get("eta_minutes")
        return f"The transfer is sent{f' and should arrive in about {how_long(eta)}' if eta else ''}. Anything else?"
    return DONE_DOLLARS if done["gets"] == USD else DONE


def done_note(result: dict[str, Any]) -> str:
    """What the model is told of a trade that code has just made."""
    ends = "If they had asked for something else before that, go on with it in the same message."
    if result["kind"] == SENDS:
        return (
            f"The caller said a clear yes, and code has sent it: {result['gives_said']} to {result['recipient_name']} in {result['destination_name']}, out of what they hold, with no exchange, and a "
            f"{dollars(in_cents(result['fee_usd']))} fee. It takes about {result['eta_minutes']} minutes. Tell them it's sent, in your own words, and how long it takes. {ends}"
        )
    paid = {USD: f"{result.get('total_said')} paid in all"}.get(result["gives"], f"{result.get('total_said')} paid into their balance" if result["gets"] == USD else f"and a {dollars(in_cents(result['fee_usd']))} fee from their dollars")
    return f"The caller said a clear yes, and code has exchanged it: {result['gives_said']} into {result['gets_said']}, {paid}. It's done at once, and nothing travels. Tell them it's done, in your own words. {ends}"


_ASKS = re.compile(
    r"\b(?:shall|should|can|may|do) (?:I|we)\b(?:[^.?!]|\.(?=\d))*\b(?:exchange|change|convert)\b(?:[^.?!]|\.(?=\d))*\?|\b(?:want|like|ready for|okay for|ok for) (?:me|us) to (?:exchange|change|convert)\b(?:[^.?!]|\.(?=\d))*\?|\bready to (?:exchange|change|convert)\b(?:[^.?!]|\.(?=\d))*\?|"
    r"^\W*(?:so,? |then )?(?:exchange|change|convert) (?:it|that|them)\b(?:[^?.!]|\.(?=\d))*\?", re.IGNORECASE
)


_OF_THE_WISH = re.compile(r"\b(?:what|which|how|when|why|where|who)\b(?:[^.?!]|\.(?=\d))*\b(?:exchange|change|convert)\b|\bchange (?:the|your|her|his|their) (?:amount|sum|name|number|country|order|mind)\b", re.IGNORECASE)  # "What should I change?"


def asks_for_a_yes(line: str) -> bool:
    return any(_ASKS.search(part) and not _OF_THE_WISH.search(part) for part in sentences(line))


