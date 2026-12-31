"""Foreign money when the model leads the call: one tool, and what he has to know. The script uses the same tool.

The tool takes the whole wish, and what the caller never said is asked for, because here it leads to money. What it gets ready is read out by code and waits for a yes like any
transfer (`policy.py`).
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from app import coins, countries
from app.currencies import EXCHANGE, SENDS, TOOL, ears, is_money, rates, words
from app.currencies.desk import purse
from app.currencies.money import ALL, DOLLARS, FAMILIES, HELD, NAMES, USD, WHICH, list_of, name, said, units

if TYPE_CHECKING:
    from app.calls import CallState
    from app.currencies.wish import Desk
    from app.policy import PolicyEngine

SCHEMA = {
    "description": (
        "Foreign money on the caller's own account: euros, pounds, shekels, Swiss francs, Mexican and Colombian pesos, Indian rupees, Canadian and Australian dollars, beside US dollars. "
        "do rate: what a sum of one is in another now, for anybody who asks; it moves nothing. do change: change one into another. do send: send some of what they hold to somebody as it is, with no exchange. "
        "Give the whole wish, each part as the caller said it. Change and send need a verified caller. Code then reads it back to the caller word for word, and your turn ends there. "
        "Call it again, and nothing else, when anything changes. The amount belongs to the currency it was said with: 'put 300 dollars into euros' is amount 300 in USD, 'buy 300 euros' is 300 in EUR."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "do": {"type": "string", "enum": ["rate", "change", "send"]},
            "from": {"type": "string", "enum": list(ALL), "description": "What goes out. USD when they buy with their dollars and name nothing else."},
            "to": {"type": "string", "enum": list(ALL), "description": "What comes in. USD when they sell and name nothing else. Not for send."},
            "amount": {"type": "number", "description": "How many of amount_in. For share: 1 is all of it, 0.5 is half of what they hold."},
            "amount_in": {"type": "string", "enum": [*ALL, "share"], "description": "The currency the amount was said in, or share: a part of what they hold of `from`."},
            "recipient_name": {"type": "string", "description": "Only for send, as the caller said it."},
            "destination": {"type": "string", "description": "Only for send: the country. Leave it out for somebody they have saved."},
        },
        "required": ["do", "from"],
    },
}

BRIEF = f"""# Foreign money
This desk also holds {list_of([name(code) for code in HELD])} for callers, beside US dollars. It changes them into dollars or into one another, and sends them to somebody as they are. The tool is {TOOL}.
- As soon as you know what goes out, what comes in and how much, call it with the whole wish. It's read back and agreed to like any transfer.
- "Dollars" may be US, Canadian or Australian, and "pesos" Mexican or Colombian. When neither their account nor the sentence before says which, ask, and never guess. "Pounds" are money here, and a weight only beside gold.
- "Put 300 dollars into euros" and "buy 300 euros" are two different things: keep the amount with the currency it came with. A number without a currency is no amount yet, so ask which it is.
- "Send Priya 200 euros" goes out of the euros they hold, with no exchange and no exchange fee: do send. Only when they hold none of it, or want it paid from their dollars, is it a transfer in dollars.
- You can't tell them where a currency is going, or whether now is a good time. Give today's rate and say so kindly.
- There's no cash, no card and no trading foreign money for coins or metal directly. When they ask what they have, their foreign money belongs to it."""


def run(state: CallState, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The answer, and under which name it goes on. A trade that is ready is a prepared transfer to the rest of the call."""
    try:
        return _run(state, args)
    except Exception:
        return TOOL, _no(state, "tool arguments were refused")


def _run(state: CallState, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    from app.currencies.policy import NO_AMOUNT, NO_SUCH, MoneyRules
    from app.tools import _for_model, run_tool

    policy = state.policy
    if not isinstance(policy, MoneyRules):
        return TOOL, _no(state, f"unknown tool {TOOL}")
    if any(isinstance(value, (list, dict, bool)) or isinstance(value, str) and len(value) > 80 for value in args.values()):
        return TOOL, _no(state, "tool arguments were refused")
    do, gives, gets = (str(args.get(key) or "").strip() for key in ("do", "from", "to"))
    do, gives, gets = do.lower(), gives.upper(), gets.upper()
    if gives not in ALL or gets and gets not in ALL:
        return TOOL, _no(state, NO_SUCH)
    if do == "rate":
        return TOOL, _rate(state, gives, gets, args)
    kind = {"change": EXCHANGE, "send": SENDS}.get(do, "")
    about = {"kind": kind, "gives": gives, "gets": gets if kind == EXCHANGE else ""}
    sure = policy.money.sure
    if kind and not sure and not policy.verified:
        return TOOL, {**_no(state, "you don't know who is calling yet; ask for the customer ID and the last four digits of the phone"), **about}
    if not kind or kind == EXCHANGE and not gets:
        return TOOL, {**_no(state, "say whether it is change or send, and for change what it goes into"), **about}
    if kind == SENDS and gives == USD:
        return TOOL, {**_no(state, "US dollars are sent with prepare_transfer"), **about}
    wish = _amount(args, gives, gets, kind)
    if wish is None:
        return TOOL, {**_no(state, NO_AMOUNT), **about}
    whom, where = str(args.get("recipient_name") or "").strip(), str(args.get("destination") or "").strip()
    if kind == SENDS:
        saved = coins.contact(whom, policy.crm.contacts(str(policy.customer["customer_id"]))) if policy.customer and whom else None
        if saved:
            whom, where = saved["name"], where or str(saved.get("place") or "")
    if not sure and (refused := _unsaid(state, kind, gives, gets, wish, whom, where)):
        return TOOL, {**_no(state, refused), **about}
    if not sure:
        wish = _all_of_it(policy, gives, kind, wish)
    if kind == SENDS:
        if not where:
            return TOOL, {**_no(state, "the caller hasn't said which country it goes to; ask"), **about}
        found = policy.quote_send(gives, where, wish.get("many"), wish.get("share"), wish.get("of") == "worth")
    else:
        found = policy.quote_exchange(gives, gets, **wish)
    quote = _for_model(found.as_tool_payload(), policy)
    if not quote.get("allowed"):
        return TOOL, quote
    state.guard.learned(quote)
    ready = run_tool(policy, "prepare_transfer", {"quote_id": quote["quote_id"], "recipient_name": whom if kind == SENDS else ""})
    return ("prepare_transfer" if ready.get("allowed") else TOOL), ready


def _no(state: CallState, reason: str) -> dict[str, Any]:
    return {"allowed": False, "policy": "refused", "reason": reason, "stage": state.policy.stage}


def _amount(args: dict[str, Any], gives: str, gets: str, kind: str) -> dict[str, Any] | None:
    """What the tool was given, exactly. None: that's no amount."""
    in_, said_ = str(args.get("amount_in") or "").strip(), str(args.get("amount")).strip().replace(",", "")
    if in_.lower() == "share":
        if not re.fullmatch(r"\d{1,4}(?:\.\d{1,12}|/[1-9]\d{0,3})?", said_):
            return None
        share = Fraction(said_)
        return {"share": share} if 0 < share <= 1 else None
    code = in_.upper() or gives
    try:
        number = Decimal(said_)
    except InvalidOperation:
        return None
    if not number.is_finite() or code not in (gives, gets, *((USD,) if kind == SENDS else ())):
        return None
    many = units(number, code)
    return None if many is None else {"many": many, "of": "gives" if code == gives else "worth" if kind == SENDS else "gets"}


# ---- What the caller has said themselves ----


def _unsaid(state: CallState, kind: str, gives: str, gets: str, wish: dict[str, Any], whom: str, where: str) -> str:
    """What of this wish the caller never said, or has taken back since. Only their own words count: both currencies, which way, how much, and to whom."""
    policy = state.policy
    desk: Desk = policy.money  # type: ignore[attr-defined]
    if not state.caller_turns:
        return ""
    held = purse(policy)  # type: ignore[arg-type]
    for side, code in (("gives", gives), ("gets", gets)):
        if (open_ := getattr(desk, side)) in FAMILIES and code in FAMILIES[open_]:
            return f"it isn't clear which {open_} the caller means; ask: {words.ask_which(open_, desk.could_be(side, held))}"
    if desk.which_side:
        return f"the caller named {name(desk.which_side)}, and not whether to change into them or out of them; ask which"
    if desk.kind != kind:
        doing = {EXCHANGE: "changing", SENDS: "sending"}
        return f"the caller last spoke of {doing[desk.kind]} money; ask them if it isn't clear" if desk.kind else f"the caller hasn't asked for {doing[kind]} any foreign money; ask what they'd like"
    if desk.gives != gives:
        return f"by the caller's own words it's {name(desk.gives)} that go out; ask them if it isn't clear" if desk.gives else "the caller hasn't said what is to go out; ask"
    if kind == EXCHANGE and desk.gets != gets:
        return f"by the caller's own words it's changed into {name(desk.gets)}; ask them if it isn't clear" if desk.gets else "the caller hasn't said which currency it's changed into; ask"
    if desk.from_dollars:
        return f"the caller wants it paid from their dollars: buy the {name(gives)} for them first, or make it a transfer in dollars with prepare_transfer; ask which"
    if desk.rough:
        return "the caller gave no exact amount; ask how much"
    if desk.number is not None and not desk.of:
        return f"the caller gave a number and no currency; ask: {words.ask_unit(desk.number, desk.gives, desk.gets)}"
    if refused := _unsaid_amount(desk, policy, gives, wish):
        return refused
    if kind == SENDS:
        if not whom or not policy.said_the_name(whom) and not _still_open(state, whom):
            return "the caller hasn't said that name; ask for the recipient's name, and don't suggest one"
        saved = coins.contact(whom, desk.contacts)
        there = (policy._corridor(where) or {}).get("destination_name") if where else ""
        before = _still_open(state, whom) and there and any(there in countries.places(turn) for turn in policy.caller_turns[policy.known_since :])
        if where and not policy.said_destination(where) and not (saved and there and saved.get("place") == there and not policy.country_said()) and not before:
            return "the caller hasn't said that country; ask which country it goes to"
    return ""


def _unsaid_amount(desk: Desk, policy: Any, gives: str, wish: dict[str, Any]) -> str:
    if desk.number is None and desk.share is None:
        return "the caller hasn't said how much; ask"
    if "share" in wish:
        if desk.share == wish["share"]:
            return ""
        return f"the last amount the caller gave is {desk.much()}" if desk.number is not None else "the caller hasn't said that part of it; ask how much"
    side = "worth" if desk.worth else desk.of
    if desk.share is not None:
        whole = policy.in_the_purse().get(gives, 0)
        return "" if desk.share == 1 and wish["of"] == "gives" and wish["many"] == whole else f"the caller said {desk.much()}: pass that on as a share, 1 for all of it"
    if wish["many"] == desk.many() and wish["of"] == side:
        return ""
    return f"the last amount the caller gave is {desk.much()}: keep it with that currency. If they want another one now, ask how much"


def _still_open(state: CallState, whom: str) -> bool:
    """"Send Priya 200 euros", when some had to be bought first. The name was said before that, and it hasn't gone out since."""
    policy = state.policy
    first = whom.lower().split()[:1]
    turns = policy.caller_turns[policy.known_since :]
    return bool(first) and any(first[0] in re.findall(r"[^\W\d_]+", turn.lower()) for turn in turns) and not any(one["recipient_name"].lower().split()[:1] == first for one in state.transfers() if one.get("recipient_name"))


def _all_of_it(policy: Any, gives: str, kind: str, wish: dict[str, Any]) -> dict[str, Any]:
    return {"share": Fraction(1)} if "many" in wish and policy.money.share == 1 and gives != USD and wish["many"] == policy.in_the_purse().get(gives) else wish


def unclear(state: CallState, tool: str, args: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """"Send 100 dollars to Maria", from somebody with Canadian ones too. A transfer in US dollars waits until they have said which."""
    from app.currencies.policy import MoneyRules

    policy = state.policy
    if tool not in ("prepare_transfer", "get_quote") or not state.leading or not isinstance(policy, MoneyRules) or not policy.verified or args.get("kind") in coins.ACTIONS:
        return None
    desk = policy.money
    if desk.kind == SENDS and desk.at_hand and desk.gives == DOLLARS:
        return tool, _no(state, f"it isn't clear which dollars the caller means; ask: {words.ask_which(DOLLARS, desk.could_be('gives', purse(policy)))}")
    return None


# ---- For him to know ----


def _rate(state: CallState, gives: str, gets: str, args: dict[str, Any]) -> dict[str, Any]:
    """For anybody who asks. No quote, so nothing can be changed on it."""
    gets = gets or (USD if gives != USD else "EUR")
    if gives == gets:
        return _no(state, "both sides are the same currency")
    price = rates.between(gives, gets)
    found = {
        "allowed": True, "policy": "allowed", "reason": "looked up", "stage": state.policy.stage, "gives": gives, "gets": gets, "rate": f"{words.at(price)}", "rate_of": price.as_of, "rate_source": price.source,
        "good_to_know": "The fee for changing is half a percent, named in dollars before they say yes. What counts is the read-back.",
    }
    wish = _amount(args, gives, gets, EXCHANGE) if args.get("amount") else None
    if wish and "many" in wish:
        out, back = (wish["many"], rates.brings(wish["many"], price, gives, gets)) if wish["of"] == "gives" else (rates.takes(wish["many"], price, gives, gets), wish["many"])
        state.policy.money.told |= {(out, gives), (back, gets)}  # type: ignore[attr-defined]
        found |= {"asked_about": said(out, gives, True), "is_now": said(back, gets, True), "before_the_fee": True}
    return found


def _afterwards(text: str) -> str:
    """What was heard of a second wish. Never their own words: these notes are instructions to him, and nobody on the phone writes in them."""
    if not text:
        return ""
    heard = ears.hear(text)
    parts = heard.parts[-1:] or []
    if not parts:
        return ""
    part = parts[0]
    much = f"{part.number:,f} {name(part.of_code)}" if part.number is not None and part.of_code in (*NAMES, *FAMILIES) else "all or a part of it" if part.share or part.it else ""
    into = f" into {name(part.gets)}" if part.gets in (*NAMES, *FAMILIES) and part.gets != part.of_code else ""
    return f"{'send' if part.sends else 'change'} {much or 'some foreign money'}{into}"


def brief(policy: PolicyEngine) -> str:
    """What he has to know, the rates of this moment, and how far they have got."""
    from app.currencies.policy import MoneyRules

    if not isinstance(policy, MoneyRules):
        return ""
    rates.refresh()
    now = {code: rates.between(USD, code) for code in HELD}
    source = {price.source for price in now.values()}
    lines = [BRIEF, f"Now: a US dollar is {', '.join(f'{rates.figure(price.number)} {name(code)}' for code, price in now.items())}. {'These are simulated rates. ' if source == {'simulated'} else ''}The fee for changing is half a percent, in dollars."]
    desk, held = policy.money, purse(policy)
    if desk.at_hand and not (policy.prepared and is_money(policy.prepared)):
        if wish := desk.wish():
            lines.append(f"What code has heard of it so far: {wish}.")
        for side in ("gives", "gets"):
            if (open_ := getattr(desk, side)) in FAMILIES and held is not None:
                lines.append(f"Not clear yet: which {open_}. It can be {list_of([WHICH[code] for code in desk.could_be(side, held)], 'or')}. Ask.")
    if later := _afterwards(desk.later):
        lines.append(f"They also want something after that: {later}.")
    return "\n".join(lines)
