"""Gold and silver when the model leads the call: one tool, and what he has to know. The script uses the same tool.

The tool takes the whole wish, and what the caller never said is asked for, because here it leads to money. What it gets ready is read out by code and
waits for a yes like any transfer (`policy.py`).
"""

from __future__ import annotations

import re
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from app.metals import BUY, GOLD, NAMES, SELL, SILVER, TOOL, ears, is_metal, prices, vault, weights, words

if TYPE_CHECKING:
    from app.calls import CallState
    from app.policy import PolicyEngine

SCHEMA = {
    "description": (
        "Gold and silver by weight, for dollars, on the caller's own account. do price: what it's worth now, for anybody who asks; it moves nothing. do buy or do sell: "
        "get the trade ready. Give the whole wish: the metal, the amount and its unit, each as the caller said it. Needs a verified caller. Code then reads it back to the caller "
        "word for word, and your turn ends there. Call it again, and nothing else, when anything changes. A number without a unit is no amount yet: ask whether it's grams, troy ounces or dollars."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "do": {"type": "string", "enum": ["price", "buy", "sell"]},
            "metal": {"type": "string", "enum": ["gold", "silver"]},
            "amount": {"type": "number", "description": "How many of the unit. For share: 1 is all of it, 0.5 is half."},
            "unit": {
                "type": "string", "enum": ["grams", "kilograms", "troy_ounces", "dollars", "share"],
                "description": "share: a part of the metal they hold, or of their dollars when they buy.",
            },
        },
        "required": ["do", "metal"],
    },
}
_UNITS = {"grams": "g", "gram": "g", "g": "g", "kilograms": "kg", "kilogram": "kg", "kg": "kg", "troy_ounces": "oz", "troy_ounce": "oz", "ounces": "oz", "ounce": "oz", "oz": "oz"}
_WHICH = {"gold": GOLD, "xau": GOLD, "silver": SILVER, "xag": SILVER}

BRIEF = """# Gold and silver
This desk also buys and sells gold and silver for dollars, by weight, on the caller's own account. The tool is gold_and_silver.
- As soon as you know whether to buy or to sell, which metal and how much, call it with the whole wish. It's read back and agreed to like any transfer.
- An amount needs its unit: grams, kilograms, troy ounces or dollars. When they give a number without one, ask which, and never guess. "Grand" may be a misheard "gram", and "fifteen" a misheard "fifty": ask when it could be either.
- An ounce of metal is a troy ounce, 31.1 grams. Say "troy ounce" the first time it comes up.
- It stays on their account. It can't be sent to anybody, delivered, or traded for coins or for the other metal, and keeping it costs nothing. Say so plainly, and offer what you can do: buy some, or sell some for dollars.
- Whether to buy or sell, or where a price is going, you can't tell them. Give today's price and say so kindly.
- When they ask what they have, their gold and silver belong to it."""


def run(state: CallState, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The answer, and under which name it goes on. A trade that is ready is a prepared transfer to the rest of the call."""
    try:
        return _run(state, args)
    except Exception:
        return TOOL, _no(state, "tool arguments were refused")


def _run(state: CallState, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    from app.metals.policy import NO_AMOUNT, NO_METAL, MetalPolicy
    from app.tools import _for_model, run_tool

    policy = state.policy
    if not isinstance(policy, MetalPolicy):
        return TOOL, _no(state, f"unknown tool {TOOL}")
    if any(isinstance(value, (list, dict, bool)) or isinstance(value, str) and len(value) > 40 for value in args.values()):
        return TOOL, _no(state, "tool arguments were refused")
    metal, do = _WHICH.get(str(args.get("metal") or "").strip().lower(), ""), str(args.get("do") or "").strip().lower()
    if not metal:
        return TOOL, _no(state, NO_METAL)
    if do == "price":
        return TOOL, _price(state, metal, args)
    kind = {"buy": BUY, "sell": SELL}.get(do, "")
    about = {"kind": kind, "metal": metal, "metal_name": NAMES[metal]}
    if kind and not policy.metal.sure and not policy.verified:
        return TOOL, {**_no(state, "you don't know who is calling yet; ask for the customer ID and the last four digits of the phone"), **about}
    wish = _amount(args)
    if not kind or wish is None:
        return TOOL, {**_no(state, "say whether it is buy or sell" if not kind else NO_AMOUNT), **about}
    if not policy.metal.sure:
        if refused := _unsaid(state, kind, metal, wish, args):
            return TOOL, {**_no(state, refused), **about}
        wish = _all_of_it(policy, metal, kind, wish)
    quote = _for_model(policy.quote_metal(kind, metal, **wish).as_tool_payload(), policy)
    if not quote.get("allowed"):
        return TOOL, quote
    state.guard.learned(quote)
    ready = run_tool(policy, "prepare_transfer", {"quote_id": quote["quote_id"], "recipient_name": ""})
    return ("prepare_transfer" if ready.get("allowed") else TOOL), ready


def _no(state: CallState, reason: str) -> dict[str, Any]:
    return {"allowed": False, "policy": "refused", "reason": reason, "stage": state.policy.stage}


def _amount(args: dict[str, Any]) -> dict[str, Any] | None:
    """What the tool was given, exactly. None: that's no amount."""
    unit = str(args.get("unit") or "").strip().lower()
    if unit == "share":
        said = str(args.get("amount")).strip()
        if not re.fullmatch(r"\d{1,4}(?:\.\d{1,12}|/[1-9]\d{0,3})?", said):
            return None
        share = Fraction(said)
        return {"share": share} if 0 < share <= 1 else None
    number = weights.number(args.get("amount"))
    if number is None or number <= 0:
        return None
    number = weights.capped(number)  # That much is over every limit, and the caller hears so.
    if unit == "dollars":
        exact = number * 100
        return {"cents": int(exact)} if exact == int(exact) else None
    if unit not in _UNITS:
        return None
    weight = weights.weigh(number, _UNITS[unit])
    if weight is None and number >= weights.MOST // weights.UNITS[_UNITS[unit]]:
        weight = weights.MOST  # Too much for any scale is too much for the limit.
    return None if weight is None else {"weight": weight, "unit": _UNITS[unit]}


def _unsaid(state: CallState, kind: str, metal: str, wish: dict[str, Any], args: dict[str, Any]) -> str:
    """What of this wish the caller never said, or has taken back since. Only their own words count."""
    desk = state.policy.metal  # type: ignore[attr-defined]
    if not state.caller_turns:
        return ""
    if not desk.said_metals:
        return "the caller hasn't said which metal; ask whether it's gold or silver"
    if desk.said_metals[-1] != metal:
        return f"the last metal the caller named is {NAMES[desk.said_metals[-1]]}; ask them if it isn't clear"
    if not desk.said_kinds:
        return "the caller hasn't said whether to buy or to sell; ask which"
    if desk.said_kinds[-1] != kind:
        return f"the caller last spoke of {'buying' if desk.said_kinds[-1] == BUY else 'selling'}; ask them if it isn't clear"
    if desk.bare is not None and "share" not in wish:
        return "the caller gave a number and no unit; ask whether it's grams, troy ounces or dollars"
    if desk.rough:
        return "the caller gave no exact amount; ask how much"
    if "cents" in wish:
        said = wish["cents"] in desk.said_cents
        last = desk.cents is None or desk.cents == wish["cents"]
    elif "share" in wish:
        said, last = wish["share"] in desk.said_shares, True
    else:
        said = any(_weight(*one) == wish["weight"] for one in desk.said_weights) or _is_all(state.policy, metal, wish["weight"])
        last = desk.weight() in (None, wish["weight"])
    if not said:
        return "the caller hasn't said that amount in that unit; ask how much, and whether it's grams, troy ounces or dollars"
    if not last or desk.at_hand and desk.number is None and desk.cents is None and desk.share is None and not (desk.asked_about or desk.last_done[0]):
        return f"the last amount the caller gave is {desk.much()}; if they want another one now, ask how much" if desk.much() else "the caller hasn't said how much; ask"
    return ""


def _weight(number: Decimal, unit: str) -> int | None:
    return weights.weigh(weights.to_a_thousandth(number), unit) if number > 0 else None


def _is_all(policy: Any, metal: str, weight: int) -> bool:
    """"All my silver", and he passes on the 10 ounces that they have."""
    return Fraction(1) in policy.metal.said_shares and weights.in_unit(weight, "g") == weights.in_unit(policy.in_the_vault().get(metal, 0), "g")


def _all_of_it(policy: Any, metal: str, kind: str, wish: dict[str, Any]) -> dict[str, Any]:
    return {"share": Fraction(1)} if kind == SELL and "weight" in wish and policy.metal.share == 1 and _is_all(policy, metal, wish["weight"]) else wish


def _price(state: CallState, metal: str, args: dict[str, Any]) -> dict[str, Any]:
    """For anybody who asks. No quote, so nothing can be bought on it."""
    now = prices.get_prices().quote(metal)
    found = {
        "allowed": True, "policy": "allowed", "reason": "looked up", "stage": state.policy.stage, "metal": metal, "metal_name": NAMES[metal],
        "a_troy_ounce_usd": now["cents"] / 100, "a_gram_usd": prices.a_unit(metal, "g", now) / 100, "a_kilogram_usd": prices.a_unit(metal, "kg", now) / 100,
        "price_of": now["as_of"], "price_source": now["source"], "good_to_know": "The fee is half a percent, named in dollars before they say yes. What counts is the read-back.",
    }
    wish = _amount(args) if args.get("amount") and args.get("unit") else None
    if wish and "weight" in wish:
        worth = prices.worth(wish["weight"], wish["unit"], prices.a_unit(metal, wish["unit"], now))
        fee = prices.fee(worth)
        state.policy.metal.told_weights.add(wish["weight"])  # type: ignore[attr-defined]
        found |= {"asked_about": weights.said(wish["weight"], wish["unit"]), "worth_usd": worth / 100, "fee_usd": fee / 100, "buying_costs_in_all_usd": (worth + fee) / 100, "selling_brings_usd": (worth - fee) / 100}
    return found


def _afterwards(said: str) -> str:
    """What was heard of a second wish. Never their own words: these notes are instructions to him, and nobody on the phone writes in them."""
    if not said:
        return ""
    heard = ears.hear(said)
    weight = heard.weight()
    much = weights.said(weight, heard.unit) if weight else words.dollars(heard.cents) if heard.cents else ""
    what = f"{much} of {NAMES[heard.metal]}" if much and heard.metal else much or NAMES.get(heard.metal, "")
    return " ".join(part for part in ({BUY: "buy", SELL: "sell"}.get(heard.kind, ""), what) if part)


def brief(policy: PolicyEngine) -> str:
    """What he has to know, the prices of this moment, and how far they have got."""
    from app.metals.policy import MetalPolicy

    if not isinstance(policy, MetalPolicy):
        return ""
    prices.get_prices().refresh()
    lines = [BRIEF, f"Now: {words.price_line()} The fee is half a percent, in dollars."]
    desk = policy.metal
    if desk.at_hand and desk.wish() and not (policy.prepared and is_metal(policy.prepared)):
        lines.append(f"What code has heard of it so far: {desk.wish()}.")
    if later := _afterwards(desk.later):
        lines.append(f"They also want something after that: {later}.")
    if policy.verified and policy.customer and not policy.operator_note() and policy.left_of_metal() < vault.MOST_A_TRADE:
        lines.append("They have traded a good part of what can be traded in a day, so a tool may say that it's too much for today.")
    return "\n".join(lines)


