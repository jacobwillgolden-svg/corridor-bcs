"""The events for the page: what lies on the counter, the price and when it runs out, each gate, a no and why, and when it's done.

They look like the others (`shown.py`): a step of the clerk's is a "tool" with its reason in plain words. What is being counted is no step, so it has a kind of its own, "currency".
handover/foreign-money.md has an example of each.
"""

from __future__ import annotations

from typing import Any

from app.currencies import EXCHANGE, KINDS, SENDS, TOOL
from app.currencies.money import ALL, FAMILIES, HELD, among_dollars, one, said
from app.currencies.policy import NO_AMOUNT, NO_SUCH, NOTHING_THERE, SAME, TOO_SMALL, MoneyRules
from app.policy import WHO_FIRST, PolicyEngine

_STEP = {TOOL: "quote_currency", "get_quote": "quote_currency", "prepare_transfer": "prepare_currency", "confirm_transfer": "confirm_currency"}
_DOING = {EXCHANGE: "change", SENDS: "send"}
_REASONS = {
    "quote issued": "The rate holds for a while, and nothing has moved.",
    "looked up": "The rate of this moment. Nothing can be changed on it.",
    NO_SUCH: "That isn't one of the currencies here.",
    SAME: "That's the same money on both sides.",
    NO_AMOUNT: "The caller hasn't given an amount that this currency has.",
    TOO_SMALL: "Ten dollars' worth is the smallest exchange.",
    NOTHING_THERE: "There's none of it on this account.",
    "not enough in the account": "There isn't enough in the account for that.",
}
_WHY = (  # One word for each kind of no, so the page needn't read the sentence.
    ("who", (WHO_FIRST, "unverified caller", "you don't know who is calling yet")), ("limit", ("over limit",)), ("balance", ("not enough", NOTHING_THERE)), ("expired", ("expired quote",)),
    ("changed", ("changed amount", "the caller changed the request")), ("not_heard", ("read-back was not played",)), ("no_yes", ("no explicit yes", "something else was said", "still talking")),
    ("small", (TOO_SMALL,)), ("person", ("review by a person",)), ("country", ("unsupported corridor", "destination is required", "which country")), ("scam", ("scam", "somebody told")),
    ("unclear", ("isn't clear", "hasn't said", "no currency", "ask", "name", NO_AMOUNT, NO_SUCH)),
)


def pile(code: str, amount: float | None, us: bool = False) -> dict[str, Any] | None:
    """`amount` for the notes on the counter, `said` for the label beside them. An open "dollars" or "pesos" has no code yet."""
    if not code:
        return None
    if code in FAMILIES:
        return {"code": None, "could_be": list(FAMILIES[code]), "amount": amount, "said": None if amount is None else f"{amount:,.2f}".removesuffix(".00") + f" {code}"}
    return {"code": code, "amount": amount, "said": None if amount is None else said(round(amount * one(code)), code, us)}


def counting(policy: PolicyEngine) -> dict[str, Any] | None:
    """What they want on the counter, as soon as it's said and whenever it changes. Nothing new: no event."""
    if not isinstance(policy, MoneyRules):
        return None
    desk, now = policy.money, None
    if desk.at_hand and not desk.let_go:  # "Never mind" clears the counter at once.
        many = desk.many()
        amount = None if many is None else float(desk.number or 0)
        if desk.share is not None and desk.gives in ALL and policy.verified:
            amount = policy._part_of_purse(desk.gives, desk.share) / one(desk.gives)
        us, of = among_dollars(desk.gives, desk.gets), "gives" if desk.share is not None else desk.of
        known = amount if not desk.worth else None
        now = {
            "direction": _DOING.get(desk.kind), "gives": pile(desk.gives, known if of == "gives" else None, us), "gets": pile(desk.gets, known if of == "gets" else None, us),
            "to": (desk.whom().name or None) if desk.kind == SENDS else None,
        }
    if now == desk.shown:
        return None
    desk.shown = now
    return {"type": "currency", "doing": "counting", **now} if now else {"type": "currency", "doing": "nothing"}


def step(name: str, result: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    allowed = bool(result.get("allowed"))
    if name == "verify_caller" and allowed and "foreign_money" in result:
        event["result"]["currencies"] = purse_of(result["foreign_money"])
        return event
    if name not in _STEP or not (result.get("kind") in KINDS or name == TOOL):
        return event
    reason = str(result.get("reason") or "")
    gives, gets = str(result.get("gives") or ""), str(result.get("gets") or "")
    us = among_dollars(gives, gets)
    found: dict[str, Any] = {
        "allowed": allowed, "needs_person": bool(result.get("needs_person")) or "a person" in reason, "idempotent": bool(result.get("idempotent")),
        "direction": _DOING.get(str(result.get("kind"))), "gives": pile(gives, result.get("gives_amount"), us), "gets": pile(gets, result.get("gets_amount"), us),
    }
    if reason == "looked up":
        found["rate"] = {"said": result["rate"], "source": result["rate_source"], "as_of": result["rate_of"]}
        found |= {key: result[key] for key in ("asked_about", "is_now") if key in result}
        return {"type": "tool", "name": "look_up_currency", "reason": _REASONS[reason], "result": found}
    if result.get("kind") == SENDS and result.get("destination_name"):
        found |= {"to": str(result.get("recipient_name") or ""), "place": result["destination_name"], "eta_minutes": result.get("eta_minutes"), "exchanged": False}
    if result.get("price_said"):
        found["rate"] = {"said": result["price_said"], **({"number": result["rate"], "of": result["rate_of"], "per": result["rate_per"], "source": result["rate_source"], "as_of": result["rate_as_of"]} if "rate_of" in result else {})}
    if result.get("fee_usd") is not None:
        found |= {key: result[key] for key in ("amount_usd", "fee_usd", "total_said", "all_of_it", "expires_at") if result.get(key) not in (None, "")}
    if allowed and (slips := [one_ for one_ in result.get("slips") or () if one_ != "way"]):
        found["slips"] = slips
    if allowed and "way" in (result.get("slips") or ()):
        found["compared"] = "cheaper way" in str(result.get("heads_up"))
    if not allowed:
        found["why"] = next((word for word, marks in _WHY if any(mark in reason for mark in marks)), "refused")
        if result.get("today"):
            found["why"] = "limit_today"
        if result.get("could_do_first"):
            found["offer"] = "buy_first"
    if name == "confirm_transfer" and allowed:
        found["balances"] = event["result"].get("balances")
        found["currencies"] = purse_of(result.get("foreign_money"))
    if _STEP[name] == "quote_currency" and allowed:
        reason = "quote issued"
    return {"type": "tool", "name": _STEP[name], "reason": _REASONS.get(reason, event["reason"]), "result": found}


def purse_of(held: Any) -> dict[str, dict[str, Any]]:
    """What they hold, for the drawer: every one of the nine, also the empty ones."""
    from app.currencies import ears

    there = {}
    for said_ in (held or {}).values() if isinstance(held, dict) else ():
        for each in ears.mentions(ears.plain(said_)):
            there[each.code] = float(each.number or 0)
    return {code: pile(code, there.get(code, 0.0)) or {} for code in HELD}


