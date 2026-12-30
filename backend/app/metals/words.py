"""How he speaks of gold and silver: the read-back, the prices, what they hold, and his set lines."""

from __future__ import annotations

import re
from typing import Any

from app.metals import BUY, METALS, NAMES, SELL
from app.metals import prices, weights

# The lines that would be recorded. Few, and each fits more than one question.
ASK_WAY = "Would you like to buy or to sell?"
ASK_METAL = "Gold or silver?"
ASK_MUCH = "How much? Grams, ounces or dollars, any of them works."
ASK_UNIT = "Is that grams, troy ounces or dollars?"
TROY = "An ounce of metal is a troy ounce, 31.1 grams."
NOT_THAT = "Gold and silver stay on your account here. I can't send them, deliver them or trade them for coins. I can buy and sell them for dollars."
NO_STORAGE = "Keeping them here costs nothing."
OTHER_METAL = "I only have gold and silver."
OVER_ONE = "That's more gold or silver than I can trade in one go. Would you like to do less?"
OVER_DAY = "That's more than I can still trade for you today. Would you like to do less?"
THIS_TOO = "And I buy and sell gold and silver for dollars."
IS_DONE = "That one is done already. I can trade it back at today's price, if you like."
DONE = {
    BUY: "Done, it's on your account. Anything else?",
    SELL: "Done, the dollars are in your balance. Anything else?",
}
LINES = (ASK_WAY, ASK_METAL, ASK_MUCH, ASK_UNIT, TROY, NOT_THAT, NO_STORAGE, OTHER_METAL, OVER_ONE, OVER_DAY, THIS_TOO, IS_DONE, *DONE.values())


def dollars(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}".removesuffix(".00")


def in_cents(usd: float) -> int:
    return round(usd * 100)


def list_of(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}" if parts else ""


def price_line(metals: list[str] | tuple[str, ...] = METALS) -> str:
    """Both units at once, so that nobody takes one for the other: "Gold is $3,600 a troy ounce, or $115.74 a gram.\""""
    said = []
    for metal in metals:
        now = prices.get_prices().quote(metal)
        said.append(f"{NAMES[metal].capitalize()} is {dollars(now['cents'])} a troy ounce, or {dollars(prices.a_unit(metal, 'g', now))} a gram.")
    return " ".join(said)


def kilo_line(metal: str) -> str:
    return f"{NAMES[metal].capitalize()} is {dollars(prices.a_unit(metal, 'kg'))} a kilogram."


def worth_line(metal: str, weight: int, unit: str) -> str:
    """"How much is 10 grams of gold?" Without a quote, so nothing can be bought on it."""
    price = prices.a_unit(metal, unit)
    be = "is" if weights.in_unit(weight, unit) <= 1 else "are"
    return f"{upper(weights.said(weight, unit))} of {NAMES[metal]} {be} worth {dollars(prices.worth(weight, unit, price))} right now, before the fee."


def for_dollars_line(metal: str, cents: int) -> str:
    """"How much gold do I get for 500 dollars?\""""
    price = prices.a_unit(metal, "g")
    weight = cents * weights.GRAM // price // weights.STEP["g"] * weights.STEP["g"]
    return f"{dollars(cents)} is worth {weights.said(weight, 'g')} of {NAMES[metal]} right now, before the fee." if weight else price_line([metal])


def held_line(balances: dict[str, Any], only: str = "", liked: dict[str, str] | None = None, more: bool = False) -> str:
    """"You also have 20 grams of gold and 10 troy ounces of silver.\""""
    also, has = " also" if more else "", [metal for metal in ((only,) if only else METALS) if balances.get(metal)]
    if not has:
        return f"You have no {NAMES[only]}." if only else "You have no gold or silver yet."
    said = [f"{weights.said(balances[metal], weights.best_unit(balances[metal], (liked or {}).get(metal, '')))} of {NAMES[metal]}" for metal in has]
    return f"You{also} have {list_of(said)}."


def upper(text: str) -> str:
    return text[:1].upper() + text[1:]


def read_back(quote: dict[str, Any]) -> str:
    """Buy or sell, the metal, the weight with its unit, the price of one, the fee, and the dollars all in all."""
    name, price = NAMES[quote["metal"]], quote["price_said"]
    worth, fee, total = (dollars(in_cents(quote[key])) for key in ("amount_usd", "fee_usd", "total_usd"))
    what = f"all your {name}, {quote['weight_said']}," if quote.get("all_of_it") else f"{quote['weight_said']} of {name}"
    if quote["kind"] == BUY:
        return f"Please confirm: buy {what} at {price}, that's {worth}, plus a {fee} fee, so {total} in all. Shall I buy it?"
    return f"Please confirm: sell {what} at {price}, that's {worth}, less a {fee} fee, so you get {total}. Shall I sell it?"


def quote_line(quote: dict[str, Any]) -> str:
    """The same figures for somebody who only asks, or whom he doesn't know yet."""
    worth, fee, total = (dollars(in_cents(quote[key])) for key in ("amount_usd", "fee_usd", "total_usd"))
    ends = f"plus a {fee} fee, so {total} in all" if quote["kind"] == BUY else f"less a {fee} fee, so you'd get {total}"
    return f"{upper(quote['weight_said'])} of {NAMES[quote['metal']]} at {quote['price_said']} comes to {worth}, {ends}."


def paid_line(done: dict[str, Any]) -> str:
    """"How much did I pay for it?\""""
    fee = dollars(in_cents(done["fee_usd"]))
    how = f"with the {fee} fee in it" if done["kind"] == BUY else f"after the {fee} fee"
    return f"{upper(done['weight_said'])} of {done['metal_name']} for {dollars(in_cents(done['total_usd']))}, {how}."


def done_note(result: dict[str, Any]) -> str:
    did = "bought" if result["kind"] == BUY else "sold"
    return (
        f"The caller said a clear yes, and code has {did} it: {result['weight_said']} of {result['metal_name']}, {dollars(in_cents(result['total_usd']))} "
        f"{'paid in all' if did == 'bought' else 'paid into their balance'}. It's done at once, and nothing travels. Tell them it's {did}, in your own words. "
        "If they had asked for something else before that, go on with it in the same message."
    )



_ASKS = re.compile(r"\b(?:shall|should|can|may|do) (?:I|we)\b(?:[^.?!]|\.(?=\d))*\b(?:buy|sell|trade|weigh)\b(?:[^.?!]|\.(?=\d))*\?|\b(?:want|like|ready for|okay for|ok for) (?:me|us) to (?:buy|sell|trade)\b(?:[^.?!]|\.(?=\d))*\?|\bready to (?:buy|sell|trade)\b(?:[^.?!]|\.(?=\d))*\?|^\W*(?:so,? |then )?(?:buy|sell) (?:it|that|them)\b(?:[^?.!]|\.(?=\d))*\?", re.IGNORECASE)


def asks_for_a_yes(line: str) -> bool:
    return bool(_ASKS.search(line))


