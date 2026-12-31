"""The events for the page: what lies on the balance, the price and when it runs out, each gate, a no and why, and when it's done.

They look like the others (`shown.py`): a step of the clerk's is a "tool" with its reason in plain words. What is being weighed is no step, so it has
a kind of its own, "metal". handover/gold-and-silver.md has an example of each.
"""

from __future__ import annotations

from typing import Any

from app.metals import BUY, KINDS, METALS, NAMES, TOOL, ears, prices, weights
from app.metals.policy import NO_AMOUNT, NO_KIND, NO_METAL, NOTHING_THERE, TOO_SMALL, MetalPolicy
from app.policy import WHO_FIRST, PolicyEngine

_STEP = {TOOL: "quote_metal", "get_quote": "quote_metal", "prepare_transfer": "prepare_metal", "confirm_transfer": "confirm_metal"}
_UNITS = {"g": "gram", "kg": "kilogram", "oz": "troy_ounce"}
_REASONS = {
    "quote issued": "The price holds for a while, and nothing has moved.",
    "looked up": "The price of this moment. Nothing can be bought on it.",
    NO_KIND: "It isn't clear yet whether to buy or to sell.",
    NO_METAL: "There's only gold and silver here.",
    NO_AMOUNT: "The caller hasn't given an amount that can be weighed.",
    TOO_SMALL: "Ten dollars' worth is the smallest trade.",
    NOTHING_THERE: "There's none of it on this account.",
    "not enough in the account": "There isn't enough in the account for that.",
    "over limit": "That's over the limit for gold and silver.",
    "no explicit yes": "The caller hasn't given a clear yes.",
}
_WHY = (  # One word for each kind of no, so the page needn't read the sentence.
    ("who", (WHO_FIRST, "unverified caller", "you don't know who is calling yet")), ("limit", ("over limit",)), ("balance", ("not enough", NOTHING_THERE)), ("expired", ("expired quote",)),
    ("changed", ("changed amount", "the caller changed the request")), ("not_heard", ("read-back was not played",)), ("no_yes", ("no explicit yes", "something else was said", "still talking")),
    ("small", (TOO_SMALL,)), ("person", ("review by a person",)), ("unclear", ("hasn't said", "no unit", "ask", NO_AMOUNT, NO_KIND, NO_METAL)),
)


def on_the_scale(weight: int, unit: str) -> dict[str, Any]:
    """`grams` for the pan and its weights, `said` for the label beside it."""
    return {"grams": float(weights.in_unit(weight, "g")), "amount": float(weights.in_unit(weight, unit)), "unit": _UNITS[unit], "said": weights.said(weight, unit)}


def weighing(policy: PolicyEngine) -> dict[str, Any] | None:
    """What they want on the balance, as soon as it's said and whenever it changes. Nothing new: no event."""
    if not isinstance(policy, MetalPolicy):
        return None
    desk = policy.metal
    weight, unit = desk.weight(), desk.unit
    if desk.share is not None and desk.metal and desk.kind != BUY and policy.verified:
        weight, _, unit, _ = policy._share_of(desk.kind, desk.metal, desk.share, desk.unit)
    now = {
        "metal": NAMES.get(desk.metal), "direction": {**dict.fromkeys(KINDS, "sell"), BUY: "buy"}.get(desk.kind), "weight": on_the_scale(weight, unit) if weight and unit else None,
        "dollars": desk.cents / 100 if desk.cents is not None else None,
    } if desk.at_hand else None
    if now == desk.shown:
        return None
    desk.shown = now
    return {"type": "metal", "doing": "weighing", **now} if now else {"type": "metal", "doing": "nothing"}


def step(name: str, result: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    allowed = bool(result.get("allowed"))
    if name == "verify_caller" and allowed and isinstance(result.get("gold_and_silver"), dict):
        event["result"]["metals"] = _in_the_vault(result["gold_and_silver"])
        return event
    if name not in _STEP or not (result.get("kind") in KINDS or result.get("metal") in METALS):
        return event
    reason = str(result.get("reason") or "")
    found: dict[str, Any] = {
        "allowed": allowed, "needs_person": bool(result.get("needs_person")) or "a person" in reason, "idempotent": bool(result.get("idempotent")),
        "metal": NAMES.get(str(result.get("metal"))), "direction": "buy" if result.get("kind") == BUY else "sell" if result.get("kind") in KINDS else None,
    }
    if result.get("weight") and result.get("unit"):
        found["weight"] = on_the_scale(int(result["weight"]), str(result["unit"]))
    if reason == "looked up":
        found["prices"] = {unit: result[f"a_{unit}_usd"] for unit in _UNITS.values()} | {"source": result["price_source"], "as_of": result["price_of"]}
        return {"type": "tool", "name": "price_metal", "reason": _REASONS[reason], "result": found}
    if result.get("price_usd"):
        found["price"] = {"usd": result["price_usd"], "a": _UNITS[str(result["unit"])], **({"source": result["rate_source"], "as_of": result["rate_as_of"]} if "rate_source" in result else {})}
        found |= {key: result[key] for key in ("amount_usd", "fee_usd", "total_usd", "all_of_it", "expires_at") if key in result}
    if allowed and result.get("slips"):
        found["slips"] = list(result["slips"])
    if not allowed:
        found["why"] = next((word for word, marks in _WHY if any(mark in reason for mark in marks)), "refused")
        if result.get("today"):
            found["why"] = "limit_today"
    if name == "confirm_transfer" and allowed:
        found["balances"] = event["result"].get("balances")
        found["metals"] = _in_the_vault(result.get("gold_and_silver") or {})
    if _STEP[name] == "quote_metal" and allowed:
        reason = "quote issued"
    said = "He points out that the weight is far from what's usual, once." if allowed and result.get("slips") else _REASONS.get(reason, event["reason"])
    return {"type": "tool", "name": _STEP[name], "reason": said, "result": found}


def _in_the_vault(held: dict[str, str]) -> dict[str, dict[str, Any]]:
    """What they hold, for the pan or a shelf beside it, and what it's worth at the price of this moment."""
    found = {}
    codes = {name: metal for metal, name in NAMES.items()}
    for name, said in held.items():
        weighed = ears.weighed(ears.plain(said))
        weight = weights.weigh(weighed[0].number, weighed[0].unit) if weighed else 0
        if weight:
            unit = weighed[0].unit
            found[name] = on_the_scale(weight, unit) | {"worth_usd": prices.worth(weight, unit, prices.a_unit(codes[name], unit)) / 100}
        else:
            found[name] = {"grams": 0.0, "amount": 0.0, "unit": "gram", "said": "none", "worth_usd": 0.0}
    return found


