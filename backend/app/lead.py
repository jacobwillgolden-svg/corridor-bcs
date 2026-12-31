"""The model leads the call. Code keeps what must not go wrong: who is calling, limits, the read-back, a clear yes, no double
sending, and the check of every sentence. Behind one switch, `AGENT_LEADS`. Off, nothing here is used.

Before the ID he can't give anything away, because nothing he is told holds any of it: the account comes in with `verify_caller`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app import backup, coins, config, countries, explainers, lead_guard, teller
from app.guard import sentences
from app.lead_prompt import PROMPT as TODAY
from app.numbers import extract_numbers
from app.policy import AGREES, without_how_often
from app.seed import COINS, UNSUPPORTED

if TYPE_CHECKING:
    from app.calls import CallState
    from app.policy import PolicyEngine
    from app.session import CallSession

log = logging.getLogger("corridor.lead")

PROMPT = teller.told(TODAY)

ON = os.getenv("AGENT_LEADS", "").strip().lower() in {"1", "true", "yes", "on"}
MODEL = os.getenv("AGENT_MODEL", "").strip()  # Empty: the same one as always.
WAIT_SECONDS = 14.0
ONE_TRY_SECONDS = 7.5  # Nine answers in ten are there in 5.5 s. What takes longer hangs, and is asked again.
BRIDGE_SECONDS = 3.2  # A short pause is a person thinking. He says so only when it gets long, or it sounds like a machine too.
AGAIN_SECONDS = 8.0  # What failed sooner than this is asked once more.
SECOND_SECONDS = 5.0  # A read-back that is ready waits no longer for what else he has to say.
MOST_TOKENS = 1000  # His thinking is counted in it.

HELLO = "Corridor, hello. I've read the fine print, so you don't have to. What can I do for you?"
LOST = "Sorry, I lost my thread for a second there. Say that again for me?"
SPEAKS_UP = ("Still there?", "Are you still with me?")  # When the model has no words for it.
# So long nobody says anything before he speaks up. He has asked something; he hasn't; they look for the two numbers; they have asked him to wait.
SILENT_SECONDS, SAID_SECONDS, LOOKS_SECONDS, HOLDS_SECONDS = 14.0, 22.0, 25.0, 45.0
MOST_TIMES = 2  # In one silence.
TANGLED = "I got tangled up in my own fine print there. Ask me that once more?"
_YOUR_ID = "What's your customer ID, and the last four digits of your phone?"
TELL_WHO = f"I can only tell you that once I know who you are. {_YOUR_ID}"
DO_WHO = f"I can only do that once I know who you are. {_YOUR_ID}"
TRIED = "nothing can be sent before the caller says more"
NOTHING_YET = "Nothing has gone out yet. What would you like me to do with it?"
# Before the read-back, after a yes that had something else beside it.
ONCE_MORE = (
    "I heard you. I only need a plain yes right after I've read it out, so once more.",
    "A plain yes after this is all I need.",
)
# Before he reads it out again and nobody has said anything new. The model isn't asked, so they hear it at once.
READS_AGAIN = (
    "Let me read that once more, so we both mean the same thing.",
    "Once more from the top, then.",
    "I'd rather say it twice than send it wrong.",
    "Here it is again.",
)
TWO_VERSIONS = "I've got two versions of that in my ear now. Tell me the whole thing once more, and I'll read it back."
NOT_THE_SAME = "changed amount after the read-back"  # Or another name, or another country. So the rules call it.
NOBODY = "To be plain about it, this is a demo, so nobody picks up on that end."
# They fit any question: "I'm just looking" is an odd thing to say about the color of the sky.
BRIDGES = (
    "Hmm, one second.",
    "Bear with me a moment.",
    "Hold on, let me think.",
    "Just a moment.",
    "Right, one moment.",
    "One second.",
    "Give me a second with this.",
    "Still with you, one moment.",
)

WAYS_TOOL = {
    "description": (
        "Compare the ways to get a sum to somebody in one country: dollars, and each coin. For each, the fee, the time, how often it keeps "
        "its promise and what they'd receive. Use it when the caller wonders how to send, what is cheapest or fastest, or whether coins make sense. "
        "It moves nothing."
    ),
    "parameters": {
        "type": "object",
        "properties": {"amount_usd": {"type": "number"}, "destination": {"type": "string"}},
        "required": ["amount_usd", "destination"],
    },
}


RATE_TOOL = {
    "description": "What one bitcoin, ether, USDT or USDC is worth in dollars now, or what a dollar is in the money of a country this desk sends to. For anybody who asks; no ID needed.",
    "parameters": {"type": "object", "properties": {"what": {"type": "string", "description": "The coin, the currency code or the country."}}, "required": ["what"]},
}
ACCOUNT_TOOL = {
    "description": (
        "Look at the account of the caller you've verified. left_today: how many dollars they can still send or swap today. payments: the last few, "
        "the newest first, with to whom, how much and where the money is now. people: whom they have saved, in which country, what they usually send them "
        "in dollars and which coins they can get. Use it when they ask for their limit, for what they have sent, for somebody they have saved, or "
        "where a payment is and they don't know its number. Tell it in small parts, what they asked for first: they hear it and can't read it."
    ),
    "parameters": {"type": "object", "properties": {"what": {"type": "string", "enum": ["left_today", "payments", "people"]}}, "required": ["what"]},
}
NEW_TOOLS = {"compare_ways": WAYS_TOOL, "look_up_rate": RATE_TOOL, "look_at_account": ACCOUNT_TOOL}
HAND_OVER = {
    "description": (
        "Write the call down for a person, when the caller asks for one or only a person could go on. This is a demo, so nobody picks up and nobody "
        "calls back: tell them that plainly, and offer what you can still do for them yourself."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "reason": {"type": "string", "description": "In a few words, why it takes a person."},
            "summary": {
                "type": "string",
                "description": "For the person who reads it and wasn't on the call: what the caller wanted, what is done, and what is still open. Two or three short sentences.",
            },
        },
        "required": ["reason", "summary"],
    },
}


WORKED_BACK = {
    "they_receive": {
        "type": "number",
        "description": "Only for send_dollars, and instead of amount_usd: what has to arrive, in the money of that country, when the caller says that. \"She needs 10,000 rupees.\" Code works out the dollars.",
    },
    "all_in_usd": {
        "type": "number",
        "description": "Only for send_dollars, and instead of amount_usd: what it may cost the caller in all, when they want the fee to come out of it. \"I've got 200, fee included.\"",
    },
}


def tools() -> tuple[str, ...]:
    from app.calls import OUR_TOOLS

    return (*OUR_TOOLS, *NEW_TOOLS) if ON else OUR_TOOLS


def schema(name: str, usual: dict[str, Any], quote: dict[str, Any]) -> dict[str, Any]:
    """`prepare_transfer` takes the whole wish, so that one request leads to the read-back. With a quote first the caller waits twice."""
    if ON and name == "hand_off_to_human":
        return HAND_OVER
    if not ON or name not in ("get_quote", "prepare_transfer"):
        return usual
    wish = {"type": "object", "properties": {"recipient_name": {"type": "string"}, **quote["parameters"]["properties"], **WORKED_BACK}, "required": ["kind"]}
    if name == "get_quote":
        kinds = "".join(usual["description"].partition("kind send_dollars")[1:])
        return {
            "description": (
                "What one thing would cost, for somebody who only wants to know: the fee, the time and what arrives. When they want it done, call "
                f"prepare_transfer instead and not this: it quotes by itself, and with both they wait twice as long. {kinds}"
            ),
            "parameters": wish,
        }
    return {
        "description": (
            "Get a transfer or swap ready. Give the whole wish, with the kinds as in get_quote: it's quoted on the way, so never get a quote before it. "
            "Needs a verified caller, and for a send the recipient's name as the caller said it. Code then reads it back to the caller word for word, "
            "and your turn ends there. Call it again, and nothing else, when anything changes. A coin's network goes by the caller's own words: if they name "
            "another one, call it again with the same wish."
        ),
        "parameters": wish,
    }


# ---- What the tools do differently while he leads ----


def worked_back(state: CallState, args: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """"She needs exactly 10,000 rupees." "I've got 200 dollars, the fee included." Code works out the dollars, so nobody has to reckon on the phone.
    What it finds is a wish like any other: it's read out, and nothing goes out without a yes. Gives the wish, and why it can't be done."""
    plain = {key: value for key, value in args.items() if key not in WORKED_BACK}
    given = {key: extract_numbers(str(args[key]))[:1] for key in WORKED_BACK if args.get(key)}
    if not any(given.values()) or args.get("kind") in coins.ACTIONS or args.get("quote_id"):
        return plain, None
    said = state.guard.claims.caller_said
    if (own := extract_numbers(str(args.get("amount_usd") or ""))) and any(abs(own[0] - one) < 0.01 for one in said):
        return plain, None  # He passes on dollars that they named, and has done the rest in his head.
    corridor = state.policy._corridor(str(args.get("destination") or ""))
    if not corridor:
        return plain, _no(state, UNSUPPORTED if args.get("destination") else "ask which country it goes to")
    arrives, wanted = bool(given.get("they_receive")), (given.get("they_receive") or given["all_in_usd"])[0]
    if state.caller_turns and not any(abs(wanted - one) < 0.01 for one in said) and (arrives or not _all_they_have(state, wanted)):
        return plain, _no(state, "the caller hasn't said that sum; ask what has to arrive, or what it may cost in all")
    price = state.policy.payments.create_quote(corridor["id"], 100.0, state.policy.quote_ttl_seconds)  # For the rate of this moment. Nothing can be sent on it.
    cents = _for_what_arrives(wanted, float(price["rate"])) if arrives else _out_of(wanted, corridor)
    if cents < 100:
        return plain, _no(state, "that's less than a dollar, and too little to send")
    state.arrives = (wanted, str(corridor["receive_currency"]), cents / 100) if arrives else None
    return {**plain, "amount_usd": cents / 100}, None


def _all_they_have(state: CallState, wanted: float) -> bool:
    """"Send all my dollars to Maria." The sum is the one in their account, and the fee has to come out of it."""
    held = state.policy._holds().get("balances", {}).get("USD") if state.policy.verified else None
    return held is not None and abs(held - wanted) < 0.01 and any(_ALL_OF_IT.search(turn) for turn in state.caller_turns[state.policy.known_since :])


_ALL_OF_IT = re.compile(r"\b(?:all (?:of )?(?:my|the) (?:money|dollars|balance|cash)|all (?:i have|i've got|of it|that's (?:in )?there)|everything(?: i have| i've got| in (?:my|the) (?:account|balance))?|my (?:whole|entire|full) balance|(?:empty|clear out) my (?:account|balance))\b", re.IGNORECASE)


def _for_what_arrives(wanted: float, rate: float) -> int:
    """The fewest cents for which at least that much arrives."""
    cents = max(0, int(wanted / rate * 100) - 1)
    while round(cents / 100 * rate, 2) < wanted:
        cents += 1
    return cents


def _out_of(total: float, corridor: dict[str, Any]) -> int:
    """The most that can go out if the fee has to come out of the same sum."""

    def with_fee(cents: int) -> float:
        return round(cents / 100 + round(cents / 100 * corridor["fee_bps"] / 10_000 + corridor["fee_flat_usd"], 2), 2)

    cents = max(0, int((total - corridor["fee_flat_usd"]) / (1 + corridor["fee_bps"] / 10_000) * 100) + 2)
    while cents and with_fee(cents) > total:
        cents -= 1
    return cents


def _no(state: CallState, reason: str) -> dict[str, Any]:
    return {"allowed": False, "policy": "refused", "reason": reason, "stage": state.policy.stage}


def prepare(state: CallState, args: dict[str, Any]) -> dict[str, Any]:
    """Quote and get ready in one step. What the caller never said is asked for, because here it leads to money."""
    from app.calls import _names_nobody_said
    from app.tools import run_tool

    policy = state.policy
    if not policy.verified:
        return _no(state, "you don't know who is calling yet; ask for the customer ID and the last four digits of the phone")
    if args.get("quote_id") and not args.get("kind"):  # On a price they have heard. Then what it's for is in the quote.
        quote = policy.payments.get_quote(str(args["quote_id"])) or {}
        if state.caller_turns and quote.get("kind") not in coins.SWAPS and not policy.said_the_name(str(args.get("recipient_name") or "")):
            return _no(state, "the caller hasn't said that name; ask for the recipient's name, and don't suggest one")
        args = {**args, "kind": quote.get("kind") or "send_dollars", "destination": quote.get("destination_name") or "", "recipient_name": args.get("recipient_name") or ""}
        refused = _unsaid(state, args)
        return refused or run_tool(policy, "prepare_transfer", {key: args[key] for key in ("quote_id", "recipient_name", "amount_usd") if key in args})
    refused = _unsaid(state, args)
    if refused:
        return refused
    kind = str(args.get("kind") or "")
    wish = {key: value for key, value in args.items() if key not in ("quote_id", "recipient_name")}
    quote = run_tool(policy, "get_quote", {**wish, "kind": kind or "send_dollars"})
    if not quote.get("allowed"):
        return quote
    state.guard.learned(quote)
    if state.caller_turns and _names_nobody_said(policy, args):
        return _no(state, "the caller hasn't said that name; ask for the recipient's name, and don't suggest one")
    return run_tool(policy, "prepare_transfer", {"quote_id": quote["quote_id"], "recipient_name": args.get("recipient_name") or ""})


def at_once(state: CallState, args: dict[str, Any]) -> dict[str, Any] | None:
    """He asks for a quote, and the caller wants it done. Then it's got ready in the same step, or they'd wait for a second request. Nothing, if
    they only ask what it costs, or something is missing that he has to ask for."""
    from app.policy import _ASKS_FOR_IT, _CAN_YOU, _ONLY_ASKS, asks_what_it_costs

    policy, waiting = state.policy, state.policy.prepared
    turns = policy.caller_turns[max(policy.known_since, policy.sent_at_turn) :]
    if not policy.verified or not turns or _ONLY_ASKS.search(turns[-1]) and not _CAN_YOU.search(turns[-1]):
        return None
    if not waiting and (asks_what_it_costs(turns) or not any(_ASKS_FOR_IT.search(turn) for turn in turns)):
        return None
    kind = str(args.get("kind") or "")
    alike = waiting and (waiting.kind or "send_dollars") == (kind or "send_dollars")
    name = str(args.get("recipient_name") or "") or (waiting.recipient_name if waiting and alike and _only_changes_it(policy, waiting) else "")
    if _unsaid(state, args) or kind not in coins.SWAPS and not (name and policy.said_the_name(name)):
        return None
    return prepare(state, {**args, "recipient_name": name})


_SMALL_WORDS = frozenset(
    "make it its it's that that's this the a an actually no not wait sorry i i'd want to would like please can could you we send change switch swap instead rather of only just more less up down and or but ok "
    "okay yes yeah fine then now dollars dollar bucks usd coins coin network on in over via through with using use from my balance bank account her him them she he they same one for do does go amount be is are "
    "was let's let me try how about what if hmm oh well so mm um uh thanks thank lower higher zero two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "ha haha hah heh hehe wow ah aha ooh nice funny cute good great cool lovely brilliant perfect right alright sure hey hello hi anyway whatever really true touche oops sorry god gosh "
    "eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand half quarter point btc eth bitcoin ether ethereum usdt usdc tether solana base tron arbitrum".split()
)


def _only_changes_it(policy: PolicyEngine, waiting: Any) -> bool:
    """"Actually, make it 300." "Can you send it on Base?" Then it's still for whom it was. With any other word in it he says himself whom it's for."""
    since = " ".join(policy.caller_turns[waiting.prepared_at_turn :]).lower().replace("\u2019", "'")
    known = {*_SMALL_WORDS, *f"{waiting.recipient_name} {waiting.destination_name or ''}".lower().split()}
    return all(word in known for word in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", since))


def _unsaid(state: CallState, args: dict[str, Any]) -> dict[str, Any] | None:
    """What of this wish the caller never said."""
    policy, kind = state.policy, str(args.get("kind") or "")
    if state.caller_turns:
        if not policy.said_an_amount():
            return _no(state, "the caller hasn't said an amount; ask how much")
        if kind not in coins.ACTIONS:
            if policy.said_coins() and _only_in_a_coin(policy, args.get("amount_usd")):
                return _no(state, "the caller gave the amount in a coin, not in dollars; ask which they mean, or prepare the coin")
            if not policy.said_destination(str(args.get("destination") or "")) and not _still_open(state, args) and not _agreed_to(state, args):
                return _no(state, "the caller hasn't said that country; ask which country it goes to")
        elif kind == coins.SEND and policy.about == "dollars":
            return _no(state, "the caller asked to send dollars; ask whether they want to send a coin instead")
    return None


def _agreed_to(state: CallState, args: dict[str, Any]) -> bool:
    """"The last one went to Maria Gonzalez in Panama. Is it her?" "Yes." He has named the country, and they have said yes to it."""
    policy = state.policy
    place = (policy._corridor(str(args.get("destination") or "")) or {}).get("destination_name")
    for at in range(len(policy.caller_turns) - 1, policy.sent_at_turn - 1, -1):
        question = policy.asked.get(at, "")
        if question and AGREES.match(policy.caller_turns[at]) and "?" not in policy.caller_turns[at]:
            return bool(place) and countries.places(question) == [place] and not re.search(r"\b(?:not|or)\b|n't\b", question, re.IGNORECASE)
    return False


_TWO_THINGS = re.compile(r"[.;!?]+\s+|,? (?:and|plus|then|also|as well as) |,\s+(?!in |to |for |that's )", re.IGNORECASE)


def _still_open(state: CallState, args: dict[str, Any]) -> bool:
    """"250 to Maria in Panama and 90 to Priya in India." The first has gone out, and they needn't say the second one again. The name, the sum and
    the country have to stand together in what this caller said before, and it mustn't have gone out or been taken back since."""
    policy, name, wanted = state.policy, str(args.get("recipient_name") or "").lower().split(), extract_numbers(str(args.get("amount_usd") or ""))
    place = (policy._corridor(str(args.get("destination") or "")) or {}).get("destination_name")
    if not (policy.verified and policy.customer and policy.sent_at_turn and name and wanted and place):
        return False
    if any(one["recipient_name"].lower().split()[:1] == name[:1] and abs(one["amount_usd"] - wanted[0]) < 0.01 for one in state.transfers()):
        return False
    for at in range(policy.sent_at_turn - 1, policy.known_since - 1, -1):
        parts = _TWO_THINGS.split(policy.caller_turns[at])
        for number, part in enumerate(parts):
            if name[0] in part.lower().split() and any(abs(one - wanted[0]) < 0.01 for one in extract_numbers(part)) and countries.places(part) == [place]:
                since = [*parts[number + 1 :], *(line for turn in policy.caller_turns[at + 1 :] for line in sentences(turn))]
                return not any(_TAKES_BACK.search(line) or name[0] in re.findall(r"[^\W\d_]+", line.lower()) for line in since)
    return False


def _only_in_a_coin(policy: PolicyEngine, amount: Any) -> bool:
    """"200 to Maria, and 50 USDT to Priya": the 50 is in a coin, and the 200 isn't."""
    try:
        wanted = float(amount)
    except (TypeError, ValueError):
        return True
    counted = [one[1] for turn in policy.caller_turns[policy.sent_at_turn :] for one in coins.counted(coins.plain(turn))]
    return not counted or any(abs(one - wanted) < 0.01 for one in counted)


def look_up_rate(state: CallState, args: dict[str, Any]) -> dict[str, Any]:
    """What a coin or a currency is worth now, for anybody who asks. No price to send on, and not a word about where it's going."""
    from app.ticker import get_ticker

    said = str(args.get("what") or "").strip()
    coin = (coins.which(said) or [""])[0]
    if coin:
        price = round(float(get_ticker().quote(coin)["mid"]), 2)
        return {"allowed": True, "policy": "allowed", "reason": "looked up", "stage": state.policy.stage, "what": COINS[coin]["spoken"], "one_is_worth_in_dollars": price}
    corridor = state.policy.payments.find_corridor(said) or next(
        (one for one in state.policy.payments.list_corridors() if said.upper() == one["receive_currency"]), None
    )
    if not corridor:
        return _no(state, "this desk has no rate for that; it knows bitcoin, ether, USDT, USDC and the money of the countries it sends to")
    rate = float(get_ticker().quote(corridor["receive_currency"])["mid"])
    return {"allowed": True, "policy": "allowed", "reason": "looked up", "stage": state.policy.stage, "currency": corridor["receive_currency"],
            "country": corridor["destination_name"], "one_dollar_is": round(rate, 4 if rate < 10 else 2)}


def compare_ways(state: CallState, args: dict[str, Any]) -> dict[str, Any]:
    """Made from the same price list as every quote. It opens no quote, so nothing can be sent on it."""
    policy = state.policy
    corridor = policy.payments.find_corridor(str(args.get("destination") or ""))
    try:
        amount = round(float(args.get("amount_usd") or 0), 2)
    except (TypeError, ValueError):
        amount = 0.0
    if not corridor:
        return _no(state, "dollars don't go to that country from this desk; coins can go to a person anywhere")
    if not 1 <= amount <= 1_000_000:
        return _no(state, "ask how much, in dollars")
    dollars = policy.payments.create_quote(corridor["id"], amount, policy.quote_ttl_seconds)
    ways = [{
        "way": "dollars from the balance", "fee_usd": dollars["fee_usd"], "eta_minutes": dollars["eta_minutes"], "keeps_promise_in_100": dollars["keeps"],
        "they_receive": f"{dollars['receive_amount']:,.2f} {dollars['receive_currency']}",
    }]
    for coin in ("USDC", "USDT", "BTC"):
        quote = policy.payments.create_coin_quote(coins.SEND, coin, amount, None, policy.quote_ttl_seconds)
        ways.append({
            "way": f"{COINS[coin]['spoken']} on {quote['network']}", "fee_usd": quote["fee_usd"], "eta_minutes": quote["eta_minutes"],
            "keeps_promise_in_100": quote["keeps"], "they_receive": f"{quote['coin_amount']:g} {COINS[coin]['spoken']}",
        })
    return {
        "allowed": True, "policy": "allowed", "reason": "compared", "stage": policy.stage, "destination": corridor["destination_name"],
        "sending_usd": amount, "ways": ways,
        "good_to_know": "A coin can only be sent from coins they hold, and the person needs a wallet. Bitcoin's worth moves while it travels; USDC and USDT follow the dollar.",
    }


LAST_ONES = 3


def look_at_account(state: CallState, args: dict[str, Any]) -> dict[str, Any]:
    """What is left for today, or their last payments and where the money is. For the caller alone, so only once they're verified."""
    policy, what = state.policy, args.get("what")
    if not policy.verified or not policy.customer:
        return _no(state, "unverified caller")
    found = {"allowed": True, "policy": "allowed", "reason": "looked up", "stage": policy.stage}
    if what == "left_today":
        left = lead_guard.left_today(state)
        return _no(state, "needs review by a person") if left is None else {**found, "left_today_usd": left}
    if what == "people":
        return {**found, "people": [_who_that_is(one) for one in policy.crm.contacts(str(policy.customer["customer_id"]))]}
    if what != "payments":
        return _no(state, "say whether to look at left_today, at payments or at people")
    theirs = [one for one in reversed(state.payments._payments.values()) if one["customer_id"] == policy.customer["customer_id"] and not one["corridor_id"].startswith(coins.SWAPS)]
    theirs.sort(key=lambda one: one["status"] == "delivered")  # What is still on its way is what they ask about.
    last = [_in_short(state, one) for one in theirs[:LAST_ONES]]
    return {**found, "reason": "payment found" if last else "looked up", "payments": last, "older_ones": len(theirs) - len(last)}


def _who_that_is(person: dict[str, Any]) -> dict[str, Any]:
    """As the address book has it. The addresses themselves aren't his to say."""
    return {
        "name": person["name"], **({"country": person["place"]} if person.get("place") else {}), **({"usually_usd": person["usual_usd"]} if person.get("usual_usd") else {}),
        "coins": [COINS[coin]["spoken"] for coin in person.get("coins") or {}],
    }


def _in_short(state: CallState, payment: dict[str, Any]) -> dict[str, Any]:
    place = (state.payments.get_corridor(payment["corridor_id"]) or {}).get("destination_name")
    return {
        **{key: payment[key] for key in ("payment_id", "recipient_name", "amount_usd", "status")},
        **({"destination_name": place} if place else {}), **({} if payment["status"] == "delivered" else {"eta_minutes": payment["eta_minutes"]}),
    }


def hand_over(state: CallState, args: dict[str, Any]) -> dict[str, Any]:
    """The summary is in his words, and goes with the step. What was sent and what waits stands beside it as the rules have it."""
    from app.calls import run_tool  # The same way in as for every other step.

    policy = state.policy
    result = run_tool(policy, "hand_off_to_human", {"reason": str(args.get("reason") or "")[:200]})
    whose = (policy.customer or {}).get("customer_id")
    return {
        **result, "nobody_picks_up": True, "sent_on_this_call": [_figures(one) for one in state.transfers() if whose and one["customer_id"] == whose],
        "not_sent_yet": _figures(vars(policy.prepared) | (policy.current_quote or {})) if policy.prepared else None,
    }


def last_word(state: CallState, name: str, result: dict[str, Any]) -> str:
    """Only the read-back is ours word for word. Everything else he tells them himself, but he can't talk the rules into a yes."""
    if name == "confirm_transfer" and not result.get("allowed"):
        return _no_yes(state, str(result.get("reason")))
    if name != "prepare_transfer" or not result.get("readback"):
        return ""
    return f"{result.get('heads_up') or ''} {result['readback']}".strip()


_NOT_ONLY_A_YES = re.compile(r"\?|\b(?:if|unless|until|only|as long as|provided|but (?:make|change|not|send|to|with))\b", re.IGNORECASE)
_A_YES = re.compile(r"\b(?:yes|yeah|yep|yup|sure|okay|ok|send it|go ahead|do it)\b", re.IGNORECASE)


def _no_yes(state: CallState, reason: str) -> str:
    """A yes with something beside it doesn't count, so he reads it out again at once, and the next plain one sends it. A no, a change, a
    condition or a question he answers himself. He has one try for each thing they say."""
    from app.calls import _ASK_AGAIN, STILL_TALKING

    policy = state.policy
    if reason == STILL_TALKING:
        return ""
    heard = policy.readback_played and policy.readback_played_at is not None
    said = " ".join(policy.caller_turns[policy.readback_played_at if heard else -1 :]).replace("\u2019", "'")
    first, state.tried_at = state.tried_at != len(state.caller_turns), len(state.caller_turns)
    state.tried_why = reason if first else state.tried_why
    beside = reason in _ASK_AGAIN or reason == "unknown prepared transfer"  # Code got it ready anew, and he has only the old number.
    if beside and policy.prepared and _A_YES.search(said) and not (_TAKES_BACK.search(said) or _NOT_ONLY_A_YES.search(said)):
        if again := _read_again(state):
            return f"{_why_again(state)} {again}"
    return "" if first else TWO_VERSIONS if state.tried_why == NOT_THE_SAME else NOTHING_YET


def _why_again(state: CallState) -> str:
    state.nearly += 1
    return ONCE_MORE[(state.nearly - 1) % len(ONCE_MORE)]


_THE_YES_IN_IT = re.compile(r"\b(?:yes|yeah|yep|yup|send it|swap it|go ahead|do it)\b", re.IGNORECASE)  # "Okay" and "sure" are said to anything.
_WANTS_MORE = re.compile(  # A question, another wish, or something about this one that he may have to change. In doubt it's one of them.
    r"\b(?:what|who|whom|whose|where|which|why|how|when|whether|tell me|explain|show me|remind me|can you|could you|would you|will you|check|confirm the|just the|make it|change|switch|instead|rather|actually|also|another|one more|the same|"
    r"then|next|first|before|after|later|once|today|tomorrow|tonight|(?:mon|tues|wednes|thurs|fri|satur|sun)day|week|month|half|double|twice|part|less|more|rest|all of it|bank|balance|account|card|network|base|solana|tron|arbitrum|coins?|bitcoin|btc|ether\w*|eth|usd[ct]?|tether|"
    r"dollars?|name|address|number|country|spell\w*|to (?:my|our|her|his|their|the|a|an))\b", re.IGNORECASE
)
_SOMEBODY_ELSE_WANTS_IT = re.compile(  # Whether they are being pushed is for him to ask, and not for code to talk over. "I told you, yes" is their own.
    r"(?<!\bi )(?<!\bi've )(?<!\bi already )(?<!\bi just )\b(?:told|said|asked)\b|\b(?:says?|tells?|telling|ordered|somebody|someone|(?:wants?|needs?|makes?|making|made) me|police|officer|agent|boss|irs|court|lawyer|support|security|"
    r"arrest\w*|jail|prison|threat\w*|scam\w*|secret|prize|online|phone|must|(?:have|has|had|got|need|needs|supposed) to)\b", re.IGNORECASE
)
_SEND_IT = re.compile(r"\b(?:send it|swap it|go ahead|do it)\b", re.IGNORECASE)  # Said of the transfer, whatever he said last.
MOST_BESIDE = 40  # Words. With more of them it's a story, or a television.


def _yes_and_more(session: CallSession, turn: Turn) -> bool:
    """"Yes, send it. It's for her rent." They answer the read-back, or come back to it, and it's no plain yes only for what they say beside it.
    Nothing is sent on that."""
    policy, said = session.policy, turn.text.replace("\u2019", "'")
    if not policy.prepared or not policy.readback_played or policy.readback_played_at is None:
        return False
    if not turn.line.rstrip().endswith(policy.prepared.readback) and (_WANTS_TO_KNOW.search(turn.line) or not _SEND_IT.search(said)):
        return False
    if session.how.noisy and not session.typed_at or len(said.split()) > MOST_BESIDE:
        return False  # Songs say yeah too.
    if not _THE_YES_IN_IT.search(said) or _NOT_ONLY_A_YES.search(said) or _WANTS_MORE.search(without_how_often(said)) or _SOMEBODY_ELSE_WANTS_IT.search(said):
        return False
    if _names_another(policy.prepared, said):
        return False
    if any(_TAKES_BACK.search(part) for part in re.split(r"[.!?,;:]+\s*|\s+[-\u2013\u2014]+\s+", said)):
        return False
    since = [without_how_often(one) for one in policy.caller_turns[policy.readback_played_at :]]
    return not (policy._later_turn_changed_amount(since) or policy._asked_for_another(since))


def _names_another(prepared: Any, said: str) -> bool:
    """"Yes, send Juan." Every word with a capital inside a sentence may be a name, and so may a sentence of one word."""
    ours = {*f"{prepared.recipient_name} {prepared.destination_name or ''}".lower().split(), "i", "cust"}
    for one in sentences(said):
        words = re.findall(r"[^\W\d_]+", one)
        if any(word[0].isupper() and word.lower() not in ours for word in words[1:]) or len(words) == 1 and words[0].lower() not in ours | _SMALL_WORDS:
            return True
    return False


def _yes_to_half_of_it(session: CallSession, turn: Turn) -> bool:
    """He was cut off while he read it out, and what they said to that is a clear yes."""
    from app import hearing

    policy = session.policy
    cut = policy.prepared and not policy.readback_played and not turn.added and turn.line.rstrip().endswith(policy.prepared.readback)
    return bool(cut) and policy._clear_yes(hearing.clean(turn.text))


def _and_once_more(session: CallSession, turn: Turn, answer: str) -> str:
    """His few words on what they said beside the yes, and then the read-back, so that the next plain yes sends it. Without it they said yes to
    his small talk, and that didn't count either. Nothing if he has got something else ready, or wants to know something first."""
    prepared = session.policy.prepared
    if not turn.again or not prepared or prepared.readback in answer or _this_turn(session, "prepare_transfer") or _WANTS_TO_KNOW.search(answer):
        return ""
    said = sentences(answer)
    if why := next((part for part in said if _SAYS_WHY_AGAIN.search(part) and not part.endswith("?")), ""):  # In his own words, and the read-back right behind them.
        before = [part for part in _without_the_asking(said[: said.index(why)]) if not part.endswith("?") and not _says_it_too(part, prepared)]
        return " ".join([*before, why, turn.again])
    rest = [part for part in _without_the_asking(said) if not part.endswith("?") and not _says_it_too(part, prepared)]
    return " ".join([*rest, _why_again(session.state), turn.again])


_SAYS_WHY_AGAIN = re.compile(  # "I'm fussy: read-back first, then a yes with nothing around it."
    r"\byes\b[^.?!]*\b(?:after|once|when|behind|by itself|on its own|nothing (?:else|around|beside|with)|alone|without|read|hear)\b|\b(?:after|once|when|read|hear|again|once more|one more time)\b[^.?!]*\byes\b", re.IGNORECASE
)


# ---- What he is told in each turn ----


def _figures(quote: dict[str, Any]) -> dict[str, Any]:
    keys = ("kind", "amount_usd", "coin", "coin_amount", "from_coin", "from_amount", "destination_name", "recipient_name", "fee_usd",
            "receive_amount", "receive_currency", "eta_minutes", "network", "route", "why_this_way", "pay_from", "status")
    return {key: quote[key] for key in keys if quote.get(key) not in (None, "")}


def _brief(quote: dict[str, Any]) -> str:
    return json.dumps(_figures(quote))


def now(policy: PolicyEngine) -> str:
    """How things stand, from the rules and not from his memory."""
    lines = ["# How things stand right now (from the desk's own system)"]
    if policy.verify_locked:
        lines.append("The ID check is locked after three wrong tries. Only a person could go on; you can still explain things.")
    elif not policy.verified or not policy.customer:
        lines.append("You don't know who is calling, so you have no account in front of you.")
    elif policy.operator_note():
        lines.append("The caller is verified. The account needs a review by a person, so nothing can be sent today. You can't see why.")
    else:
        lines.append(f"The caller is verified. Their account: {json.dumps(policy._holds())}. Linked bank: {'yes' if policy.customer.get('bank') else 'no'}.")
    if policy.prepared:
        heard = "They have heard the read-back, and you're waiting for a clear yes." if policy.readback_played else "The read-back hasn't been heard to its end."
        lines.append(f"Ready to send, not sent: {_brief(vars(policy.prepared) | (policy.current_quote or {}))} {heard}")
    elif policy.current_quote:
        lines.append(f"Last price given, nothing prepared: {_brief(policy.current_quote)}")
    else:
        lines.append("No transfer is waiting.")
    if not policy.prepared and (before := policy.dropped) and policy.verified:
        lines.append(f"Read out before, not sent, and put away since: {_brief(vars(before))} If they come back to it, call prepare_transfer with the whole of it again, and ask for nothing they have said.")
    if policy.verified and not policy.operator_note():
        lines.append("Limits: a tool says when an amount is over. What they can still send today is the only figure there is, and look_at_account has it.")
    else:
        lines.append("Limits go by account, so you aren't shown any figure.")
    if policy.confirmed_transfer:
        lines.append(f"Last one sent on this call: {_brief(policy.confirmed_transfer)}")
    return "\n".join(lines)


NOTE = "\n\n[From the desk's system, not said by the caller: "


def prompt(session: CallSession, caller_text: str, news: str = "") -> str:
    return "\n\n".join(part for part in (PROMPT, now(session.policy), explainers.background(caller_text.partition(NOTE)[0]), news) if part)


# ---- One turn ----


FOR_AGENT: ContextVar[int | None] = ContextVar("for_agent", default=None)  # A thread that starts late may find the next request's agent, and spoil its talk.


class SaidMore(Exception):
    """They said more before he had an answer, or somebody else is on the line now. Either way he begins anew."""


@dataclass
class Turn:
    """All they said that he answers now, and what code has done about it."""

    text: str
    before: list[dict[str, Any]]  # The talk until then.
    line: str = ""  # What he had said last,
    asked: str = ""  # and asked.
    tools_from: int = 0  # The first tool of this turn.
    stranger: bool = False  # Somebody else has the phone now.
    checked: tuple[str, str] = ("", "")  # The two numbers of an ID, so that wrong ones count once.
    looked: list[tuple[str, dict[str, Any]]] = field(default_factory=list)  # What code has looked up for it.
    known: str = ""  # What came of them,
    news: str = ""  # and all that code did, for him to know.
    added: int = 0  # How often they said more before they had heard a word of his.
    agreed: bool | None = None  # In what they added: a yes to the transfer that waits, or a no.
    final: str = ""  # His answer.
    cut: bool = False  # He didn't get to the end of it.
    told: dict[str, Any] = field(default_factory=dict)  # What the rules had down as said when he began to think about it.
    twice: bool = False  # The transfer is ready, and he's asked about the rest of what they said.
    again: str = ""  # The read-back once more, for after his answer: they said yes, and something beside it.
    two_versions: bool = False  # They said yes, and had named another sum, person or country before that.


_THE_QUESTION = ("whose_idea", "scam_asked_at", "cleared_at")


def _told(policy: PolicyEngine) -> dict[str, Any]:
    return {name: getattr(policy, name) for name in (*_THE_QUESTION, "network_heard_at", "network_kept", "sent_at_turn")}


def take_back(policy: PolicyEngine, turn: Turn | None) -> None:
    """Nobody has heard this answer. What the rules want said once isn't said yet: the question whose idea it is, and that a network won't do.
    What they have answered already, and what was sent, stays as it is."""
    told = turn.told if turn else {}
    asked = told and not told["whose_idea"] and policy.whose_idea == "asked"
    for name in (*(_THE_QUESTION if asked else ()), *(("network_heard_at", "network_kept") if told and told["sent_at_turn"] == policy.sent_at_turn else ())):
        setattr(policy, name, told[name])


_TAKES_BACK = re.compile(  # "No, wait!" "Don't send it yet." And not "There's no rush", or "I can wait".
    r"^\W*(?:(?:oh|ah|um+|uh+|er+|well|sorry|actually|but|and|so|okay|ok|please|hey|yes|yeah|right|on second thought)\W+)*(?:(?:no|nope|nah|not)(?=\W*(?:$|[,.!;-])| (?:no|nope|way|please|today|wait|stop|don't|do not|not|thanks|thank you|that|this|it|i)\b)|stop|wait|hold (?:on|it|up)|hang on|cancel|scrap|"
    r"never ?mind(?! the (?:fee|cost|wait|time)\b)|never(?=\W*$)|undo|forget (?:it|that|about (?:it|that))|(?:scratch|skip|drop) (?:it|that)|take (?:it|that) back|leave it|let's not|not (?:yet|now|that|this|so fast)\b|(?:don't|do not)(?=\W*$| (?:send|do) anything\b))\b|"
    r"\b(?:don't|do not|not|never|shouldn't|rather not) (?:want (?:to|you to) |yet |just |actually )*(?:send|pay|do|transfer|move|wire|go ahead)\b(?! (?:anything|the paperwork))|\b(?:cancel|stop|hold) (?:it|that|this|the (?:transfer|payment|money)|everything)\b|"
    r"\bi(?: want|'d like| would like| need) to (?:cancel|stop)\b|\b(?:can|could) you (?:cancel|stop)\b|\bi (?:don't|do not) want (?:to|this|that|it)(?: any ?more)?\W*$|\bsa(?:id|ys) (?:no|stop|wait)\W*$|\bthat's a no\b|\blet me think\b|\b(?:rather|better|maybe) not\W*$|"
    r"\bchanged my mind\b|\b(?:wrong|not the right) (?:one|amount|sum|person|name|country|number|network|coin)\b|\b(?:that|this|it)(?:'s| is) (?:all )?(?:wrong|not right)\b|\b(?:that|this|it) (?:isn't|is not) right\b|\bnot (?:yet|now)\W*$", re.IGNORECASE
)


def weighs(turn: Turn, text: str, yes: bool) -> None:
    """What they said since about the transfer that waits: a yes to it, a "no, wait", or neither."""
    if yes:
        turn.agreed = True
    elif any(_TAKES_BACK.search(one) for one in sentences(text.replace("\u2019", "'"))):
        turn.agreed = False


async def answer(session: CallSession, turn: Turn) -> str:
    """What he says to all of it, once. What they say before they have heard a word belongs to it as well: on real calls it waited in line, and was
    answered 7 to 18 seconds later. The money rules, the tools and the check of each sentence are the same as on every call."""
    while True:
        turn.told, turn.twice = _told(session.policy), False
        try:
            line = await _answer(session, turn)
            if not await session.let_them_finish():
                await session.take_in_more(turn)  # An "okay", at most. The rules hear that too.
                return line
        except SaidMore:
            session._replace_agent()  # It's still at the first half, so it loses the call's tools for good.
        take_back(session.policy, turn)
        await session._emit_tools()  # What it has done comes before what they said since.
        await session.take_in_more(turn)
        log.info("turn %s: %s", session.turn_index, "he has let somebody else in, so he begins anew" if _let_in(session, turn) else "they said more, so he thinks about all of it")
        session.history = list(turn.before)


def forget_them(session: CallSession) -> None:
    """Somebody else has the phone. Nothing of the last account may be left with him."""
    session._replace_agent()
    lead_guard.forget(session.state)


def _reads_again(session: CallSession) -> str:
    """Another one each time, and not the same first one on every call."""
    session.state.read_again += 1
    return READS_AGAIN[(session.state.read_again - 1 + session.bridge_from) % len(READS_AGAIN)]


async def _by_code(session: CallSession, turn: Turn) -> str:
    """What code settles before he is asked. The line, if that's all there is to say."""
    from app.calls import _ASK_AGAIN

    turn.news, turn.again, turn.two_versions = turn.known, "", False  # What he was told of a yes may be over since.
    if turn.stranger:
        forget_them(session)
        session.history = []
        if (desk := session._identity_turn(turn.text)) and desk.phone and turn.checked != (desk.customer, desk.phone):  # "Wrong account. I'm CUST-1004, last four 1188."
            turn.checked = (desk.customer, desk.phone)
            turn.known = await asyncio.to_thread(_check_the_id, session, desk)
        known = turn.known or ("Their own two numbers were checked, and they match." if session.policy.verified else "To do anything on an account you need this caller's own ID and last four.")
        turn.news = f"Somebody else has the phone. The account from before is closed, and you say nothing about it. {known}"
    elif session._sends_it(turn.text):
        result = await asyncio.to_thread(_confirm, session)
        if result.get("allowed"):
            pass  # `_sent` tells him.
        elif session.said_more.is_set():
            turn.news, turn.agreed = "The caller said yes and went on talking, so nothing was sent.", True
        elif session.policy.prepared and result.get("reason") in _ASK_AGAIN and (again := await asyncio.to_thread(_ready_again, session)):
            session._because("the code", "a yes that came too late for the read-back, so he reads it out again")
            return session._note_turn(turn.text, _with_the_warning(session, f"{_reads_again(session)} {again}"))
        elif session.policy.prepared and result.get("reason") == NOT_THE_SAME:
            turn.two_versions = True
            turn.news = "The caller said yes, but they had named another sum, person or country before that, so nothing was sent. If you know what they want now, call prepare_transfer with the whole of it. If you don't, ask which of the two it is, in your own words."
        else:
            turn.news = f"The caller said yes, but nothing was sent: {result.get('reason')}. Tell them, and what can be done."
    elif session.policy.prepared and _agrees_to_nothing(session, turn) and (again := await asyncio.to_thread(_ready_again, session)):
        session._because("the code", "a yes to a line that asked for nothing but the words, so he reads it out again")
        return session._note_turn(turn.text, _with_the_warning(session, f"{_reads_again(session)} {again}"))
    elif session.policy.prepared and _the_same_id(session, turn.text) and (again := await asyncio.to_thread(_ready_again, session)):
        session._because("the code", "the same two numbers once more, so he goes on with the read-back")
        return session._note_turn(turn.text, _with_the_warning(session, f"Got those already. {again}"))
    elif _yes_to_half_of_it(session, turn) and (again := await asyncio.to_thread(_ready_again, session)):
        session._because("the code", "a yes to a read-back that they haven't heard to its end, so he reads it out again")
        return session._note_turn(turn.text, _with_the_warning(session, f"{_reads_again(session)} {again}"))
    elif _yes_and_more(session, turn):
        turn.agreed, turn.again = True, await asyncio.to_thread(_ready_again, session)
        turn.news = (
            "The caller said yes with more beside it, so nothing is sent yet. Code reads the transfer out again right after your answer. "
            "Answer what else they said, in one short sentence, and then lead into it in your own words: once you've read it out, a yes with nothing else beside it sends it. "
            "Ask nothing, unless it sounds as if somebody is pushing them to pay: then ask about that."
            if turn.again else "The caller said yes with more beside it, and nothing was sent. Call prepare_transfer again with the same wish."
        )
    elif (desk := session._identity_turn(turn.text)) and desk.phone and turn.checked != (desk.customer, desk.phone):
        turn.checked = (desk.customer, desk.phone)
        turn.news = turn.known = await asyncio.to_thread(_check_the_id, session, desk)
    elif turn.agreed and session.policy.prepared:
        turn.news = "They have also said yes to the transfer, but only after something else, so nothing is sent yet."
    elif turn.agreed is False and session.policy.prepared:
        turn.news = "They have said no or wait since, so nothing was sent."
    return ""


MOST_AHEAD = 3  # Things that are looked up for one turn.
_WHICH_WAY = re.compile(r"\b(?:cheap\w*|fast\w*|quick\w*|best|better|safest|which way)\b", re.IGNORECASE)
_ASKS_WHATS_LEFT = re.compile(
    r"\b(?:what(?:'s| is| are)|how (?:much|high|big) is|tell me|do i have) (?:my|the|a) (?:\w+ ){0,2}limits?\b|\bhow much (?:more |else )?(?:can|could|may|am) i (?:still )?(?:allowed to |able to )?(?:send|transfer|move|swap)\b|"
    r"\bhow much (?:is|do i have|have i got) left (?:for |of |to send )?(?:today|my limit)\b|\bleft (?:of|on) my (?:\w+ )?limit\b", re.IGNORECASE
)
_ASKS_WHAT_THEY_SENT = re.compile(
    r"\bmy (?:last|latest|recent|past|previous|earlier|other) (?:\w+ ){0,2}(?:payments?|transfers?)\b|\bmy (?:payments|transfers|(?:payment |transfer )?history)\b|\bwhat (?:have i|did i) (?:sent|send|paid|pay)\b|"
    r"\bwhere(?:'s| is| are) my (?:money|payments?|transfers?)\b|\b(?:has|have|did|is) (?:my|the) (?:\w+ )?(?:payments?|transfers?|money)\b[^.?!]*\b(?:arriv\w*|there|land\w*|through|delivered|received)\b|"
    r"\b(?:has|have|did) (?:\w+ ){1,3}(?:get|got|gotten|receive|received) (?:the|my|her|his|their) (?:money|payment|transfer|dollars)\b", re.IGNORECASE
)
_ASKS_WHOM_THEY_KNOW = re.compile(
    r"\bmy (?:saved )?(?:contacts|people|recipients|address book)\b|\b(?:who(?:m)?|which people|what names) (?:do i|have i|did i) (?:have |got )?(?:saved?|on file|in there|there)\b|\bdo i have (?:-?i?[A-Z]\w+|anybody|anyone|somebody) saved\b|\bi usually send\b|\bdo i (?:usually|normally|mostly) (?:send|pay)\b", re.IGNORECASE
)
_WHAT_IT_IS = re.compile(r"\W*what(?:'s| is| are) (?:a |an |the )?\w+\W*", re.IGNORECASE)  # "What's bitcoin?" doesn't ask for its price.


def looks_for(policy: PolicyEngine, text: str, before: str = "") -> list[tuple[str, dict[str, Any]]]:
    """The tools he'd use for what they clearly ask, and what he'd give them. In doubt none: then he looks it up himself, as before.
    `before` is what they said while he didn't know who they were: what they asked of their account then is still open."""
    from app import who
    from app.policy import _ASKS_FOR_IT, _ASKS_PRICE, _ONLY_ASKS

    text = text.replace("\u2019", "'")
    found: list[tuple[str, dict[str, Any]]] = []
    if policy.verified:
        theirs = f"{before} {text}".replace("\u2019", "'")
        found += [("get_payment_status", {"payment_id": f"PAY-{payment[1]}"}) for payment in who.PAYMENT.finditer(theirs)]
        if not found and _ASKS_WHAT_THEY_SENT.search(theirs):
            found.append(("look_at_account", {"what": "payments"}))
        if _ASKS_WHOM_THEY_KNOW.search(theirs):
            found.append(("look_at_account", {"what": "people"}))
        if _ASKS_WHATS_LEFT.search(theirs):
            found.append(("look_at_account", {"what": "left_today"}))
    for one in sentences(text):
        if coins.PRICE.search(one) and not _ASKS_FOR_IT.search(re.sub(r"\bexchange (?=rates?\b)", "", one, flags=re.IGNORECASE)) and not _WHAT_IT_IS.fullmatch(one):
            named = [COINS[coin]["spoken"] for coin in dict.fromkeys(coins.which(one))] or _payout_places(one)
            found += [("look_up_rate", {"what": what}) for what in named]
    places, amounts = _payout_places(text), [number for number in extract_numbers(text) if number >= 1]
    asks = _ONLY_ASKS.search(text) and (_ASKS_PRICE.search(text) or _WHICH_WAY.search(text))
    if asks and not found and not coins.which(text) and len(places) == len(amounts) == 1:
        if not policy.verified or policy._over_the_limit(amounts[0]) is None:  # Too much comes first, and he hears that from a quote.
            found.append(("compare_ways", {"amount_usd": amounts[0], "destination": places[0]}))
    return found[:MOST_AHEAD]


def _payout_places(text: str) -> list[str]:
    return [place for place in dict.fromkeys(countries.places(text)) if place in countries.PAYOUT_NAMES.values()]


def _look_ahead(session: CallSession, turn: Turn) -> None:
    """What they clearly ask for is there before he is asked. He'd look it up himself, and that's a second request: a price took 4 to 7 seconds."""
    from app.calls import run_payment_tool

    policy = session.policy
    before = " ".join(session.state.caller_turns[policy.known_since : -1]) if any(turn.checked) and policy.verified else ""
    for name, args in looks_for(policy, turn.text, before):
        if (name, args) not in turn.looked:
            turn.looked.append((name, args))
            session.state.ending, session.state.leading = None, True
            run_payment_tool(session.state.agent_id, name, args)


def _switched(session: CallSession, turn: Turn) -> bool:
    return not turn.stranger and any(one.get("switched") for one in session.state.tool_events[session.turns_tools :])


def _let_in(session: CallSession, turn: Turn) -> bool:
    """He has checked another ID by himself, and all he knew until then was the last one's."""
    if not _switched(session, turn):
        return False
    session.history = []
    session._somebody_new(turn, turn.text)
    return True


_ASKS_TO_BE_TOLD = re.compile(
    r"^\W*(?:(?:so|and|but|oh|ok|okay|well|then|hi|hello|hey|please|yes|just|now)\W+)*(?:(?:can|could|would|will) you (?:please |just )?)?"
    r"(?:tell|show|explain|what|how|when|which|who|where|why|(?:is|are|am|was|were|has|have|does|did) (?:(?:i|it|he|she|they|we|you|there|my|the|that|this)\b|(?-i:[A-Z]))|do (?:i|we|you|they)\b)", re.IGNORECASE
)


def who_is_it(asked: str) -> str:
    """When nothing of his answer may be said, and he doesn't know them yet."""
    return TELL_WHO if _ASKS_TO_BE_TOLD.match(asked) else DO_WHO


_WHICH = re.compile(r"\$|\d|\b(?:which|or|instead|still|how much|who|whom|where|hundred|thousand|\w+ty|both)\b", re.IGNORECASE)


def _asks_which(session: CallSession, line: str) -> bool:
    """"So is it 250 or 300?" That settles it, and a "yes" to it sends nothing: what they have named since stands against the old read-back."""
    prepared, last = session.policy.prepared, (sentences(line) or [""])[-1]
    return last.endswith("?") and bool(_WHICH.search(last)) and not _asks_for_a_yes(line) and not (prepared and prepared.readback in line)


def _needs_their_id(session: CallSession, asked: str, wrong: str) -> bool:
    """Whether it's their ID that he can't answer without. A price, a rate or how it all works he can tell anybody."""
    from app.policy import _ASKS_FOR_IT

    if session.policy.verified:
        return False
    return "account before" in wrong or bool(_ASKS_FOR_IT.search(asked)) and not _ASKS_TO_BE_TOLD.match(asked)


def _nothing_yet(session: CallSession, wrong: str) -> str:
    """He has said twice that it's sent, and it isn't. "I got tangled up" would leave them in the dark about their money."""
    policy = session.policy
    if "was sent before" not in wrong or not policy.verified or not (policy.prepared or policy.dropped):
        return ""
    return NOTHING_YET if lead_guard.checked(session.state, NOTHING_YET)[1] is None else ""


async def _answer(session: CallSession, turn: Turn) -> str:
    if settled := await _by_code(session, turn):
        return settled
    await asyncio.to_thread(_look_ahead, session, turn)
    said = await _ask(session, turn)
    if said is None:
        if session.live and (line := TWO_VERSIONS if turn.two_versions else _and_once_more(session, turn, "")):  # That much code knows without him.
            session.misses += 1
            session._because("the code", "a yes that didn't count, and the model didn't answer in time")
            session.history = list(turn.before)
            return session._note_turn(turn.text, _with_the_warning(session, line))
        return await _without_him(session, turn.text, turn.before)
    if _left_open(session, turn, said):
        turn.twice, first, session.history = True, session.history, list(turn.before)
        if rest := await _ask(session, turn, within=SECOND_SECONDS):
            said = rest
        else:
            session.history = first  # What he has is said, and they can ask again.
    kept, wrong = _true_ones(session, said)
    if wrong and len(kept) * 2 <= len(sentences(said)) and not session._just_sent() and not turn.again:
        log.info("turn %s: asked again, %s", session.turn_index, wrong)
        first = said
        said = await _ask(session, turn, wrong) or ""
        kept, again = _true_ones(session, said)
        wrong = again or wrong
        session._replaced("The model", f"asked again: {wrong}", first, " ".join(kept))
    elif wrong:
        session._replaced("The guard", f"left out a sentence: {wrong}", said, " ".join(kept))
    if config.NO_REPEATS:
        kept = _not_word_for_word(session, turn, kept)
    kept = _and_how_long(session, turn, _and_its_done(session, _and_nobody_picks_up(session, kept)))
    line = _with_the_warning(session, _and_once_more(session, turn, " ".join(kept)) or with_read_back(session, " ".join(kept)))
    if turn.two_versions and not _this_turn(session, "prepare_transfer") and not _asks_which(session, line):
        line = TWO_VERSIONS  # Another yes wouldn't count either.
    if not line:
        line = sent_plainly(session) or _nothing_yet(session, wrong) or (who_is_it(turn.text) if _needs_their_id(session, turn.text, wrong) else TANGLED)
        take_back(session.policy, turn)
    if session.history and session.history[-1].get("role") == "assistant":
        session.history[-1] = {"role": "assistant", "content": line}  # He remembers what was heard, not what was cut.
    session._because("the model", "it leads the call")
    session.misses = 0
    return line


_SO = r"^\W*(?:(?:and|so|but|oh|ok|okay|well|then|also|thanks|thank you|great|good|please|yes|just)\W+)*"
_THE_MONEY = r"(?:it|that|this|she|he|they|(?:the|my|her|his|their|your|that|this) (?:(?!last|latest|other|first|second|next|recent|previous|earlier|older|old)\w+ )?(?:money|transfer|payment|dollars|cash|sister|brother|mom|mum|mother|dad|father|wife|husband|son|daughter|friend|cousin|aunt|uncle)|(?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?)"
_IS_THERE = r"(?:take|have it|get it|receive it|be there|get there|arrive|land|be|there|(?:have|get|receive) (?:the|her|his|their) (?:money|dollars|cash|payment))"
_HOW_LONG = re.compile(  # Of the transfer. When their limit is reset, or how long a price holds, code can't say.
    rf"{_SO}(?:how (?:long|soon|fast|quick(?:ly)?)(?:'s|'ll| (?:does|do|will|would|is|can|could|should|might))?(?: {_THE_MONEY})?(?: (?:usually|normally|all))?(?: {_IS_THERE})?|"
    rf"when(?:'s|'ll| (?:does|do|will|would|is|can|could|should|might)) {_THE_MONEY}(?: (?:usually|normally))? {_IS_THERE}|how long (?:until|till|before) {_THE_MONEY}(?:'s| (?:is|has|gets|have|get|arrives))(?: (?:it|there|the money))?)"
    r"(?: (?:for (?:her|him|them|that|this|it)|to (?:arrive|get there|get to \w+|reach \w+)|then|by the way|please|there|now))*\W*$", re.IGNORECASE
)
_WHAT = re.compile(r"\W*(?:what|who|where|which|why)\S* \w", re.IGNORECASE)
_IN_THE_READ_BACK = re.compile(
    rf"{_SO}(?:(?:what|how much)(?:'s|'re| (?:is|are|will be|would be))? (?:the|your) (?:\w+ )?(?:fees?|costs?|charges?)|(?:is|are|will) there (?:be )?(?:a|an|any) (?:\w+ )?(?:fees?|costs?|charges?)|(?:what|how much) (?:does|do|will|would|is) (?:it|that|this|you|the transfer)"
    r"(?: (?:all|cost|charge|take|me|be|for (?:it|that|this)|in total))*|how much (?:will|does|do|would) (?:she|he|they|(?-i:[A-Z]\w+)|my \w+) (?:get|receive|have))\W*$", re.IGNORECASE
)
_A_TIME = re.compile(r"\b(?:minutes?|hours?|days?)\b", re.IGNORECASE)
_TO_SOMEBODY = re.compile(r"\b(?:to|for) (?:my\b|(?-i:[A-Z]))", re.IGNORECASE)  # "And 100 to Priya in India?" is the next wish.


def _questions(session: CallSession, text: str) -> list[str]:
    """What they ask besides the wish itself: "Can you send 250 to Maria?" is one, and "Right?" is none."""
    from app.policy import _CAN_YOU

    amount = session.policy.prepared.amount_usd if session.policy.prepared else None
    asked = [one for one in sentences(text) if one.endswith("?") and (len(one.split()) > 2 or _WHAT.match(one))]
    return [one for one in asked if not _CAN_YOU.search(one) and amount not in extract_numbers(one) and not _IN_THE_READ_BACK.search(one) and not (extract_numbers(one) and _TO_SOMEBODY.search(one))]


def _takes(session: CallSession, asked: str = "") -> int:
    """The minutes that code can tell of the transfer that waits, if that's what is asked. A swap is there at once."""
    if asked and (not _HOW_LONG.search(asked) or coins.which(asked)):
        return 0
    return int((session.policy.payments.get_quote(session.policy.prepared.quote_id) or {}).get("eta_minutes") or 0)


def _left_open(session: CallSession, turn: Turn, said: str) -> bool:
    """The read-back ends his turn, so what they asked with the wish stayed without an answer. How long it takes, code can say."""
    prepared = session.policy.prepared
    if turn.twice or not prepared or not said.endswith(prepared.readback) or not _this_turn(session, "prepare_transfer"):
        return False
    before = said.partition(prepared.readback)[0].replace(session.state.warning[1] or prepared.readback, "")
    return len(before.split()) < 5 and any(not _takes(session, one) for one in _questions(session, turn.text))


def _and_how_long(session: CallSession, turn: Turn, kept: list[str]) -> list[str]:
    from app.funding import how_long

    prepared = session.policy.prepared
    asks = prepared and _this_turn(session, "prepare_transfer") and any(_takes(session, one) for one in _questions(session, turn.text))
    if not asks or any(_A_TIME.search(part) for part in kept):
        return kept
    takes = f"It takes about {how_long(_takes(session))}."
    at = len(kept) - 1 if kept and kept[-1] == prepared.readback else len(kept)
    return [*kept[:at], takes, *kept[at:]]


_SAYS_NOBODY = re.compile(
    r"\b(?:nobody|no[ -]one|no (?:real |actual |live )?(?:person|human|people|colleague|staff))\b|\b(?:isn't|is not|aren't) (?:really |actually )?(?:any(?:body|one)|a (?:real |actual |live )?(?:person|human))\b|"
    r"\b(?:won't|will not|doesn't|don't) (?:actually |really )?(?:pick up|answer|call)\b", re.IGNORECASE
)


def _and_nobody_picks_up(session: CallSession, kept: list[str]) -> list[str]:
    """He has handed the call over, and it's a demo. That is said plainly, or they'd wait for somebody."""
    if not _this_turn(session, "hand_off_to_human") or any(_SAYS_NOBODY.search(part) for part in kept):
        return kept
    prepared = session.policy.prepared
    at = len(kept) - 1 if prepared and kept and kept[-1] == prepared.readback else len(kept)  # The read-back stays last.
    return [*kept[:at], NOBODY, *kept[at:]]


_SAYS_DONE = re.compile(
    r"\b(?:sent|sending|on (?:its|the) way|off it goes|gone|goes? out|went|done|through|swapped|moved|transferred|arriv\w*|land\w*|(?:should|will|'ll) have|has it|complete\w*|confirmed|all set)\b", re.IGNORECASE
)


_ONCE_MORE = re.compile(r"\?|\b(?:again|once more|repeat|pardon|sorry|what|say|said|hear|heard|catch|caught)\b", re.IGNORECASE)


def _not_word_for_word(session: CallSession, turn: Turn, kept: list[str]) -> list[str]:
    """"No, I'm an AI teller." To "No, leave it" he said that again. A sentence of his last answer goes, unless they may want to hear it once more,
    it's about the money, or it's all he says."""
    if len(kept) < 2 or _ONCE_MORE.search(turn.text):
        return kept
    prepared, last = session.policy.prepared, sentences(turn.line)
    ours = [*sentences(prepared.readback), prepared.readback, *sentences(session.state.warning[1])] if prepared else []
    rest = [
        part for part in kept
        if part not in last or part in ours or part.endswith("?") or len(part.split()) < 4 or extract_numbers(part) or _SAYS_DONE.search(part)
    ]
    return rest if any(part not in ours for part in rest) else kept


def _and_its_done(session: CallSession, kept: list[str]) -> list[str]:
    """Money that has moved is told, whatever else he answers."""
    warned = sentences(session.state.warning[1])  # "You already sent Maria the same amount today" is about the next one.
    if not kept or not _sent(session) or any(_SAYS_DONE.search(part) and part not in warned for part in kept):
        return kept
    return [sentences(sent_plainly(session))[0], *kept]


def _with_the_warning(session: CallSession, line: str) -> str:
    """What looked like a slip is said once, right before the read-back. If they went on talking, nobody has heard it yet."""
    (about, warning), prepared = session.state.warning, session.policy.prepared
    if not warning or not prepared or about != what_it_is(prepared) or prepared.readback not in line or warning in line:
        return line
    return line.replace(prepared.readback, f"{warning} {prepared.readback}")


def what_it_is(prepared: Any) -> tuple[Any, ...]:
    """The same transfer, also when the rate has moved since."""
    return prepared.recipient_name, prepared.amount_usd, prepared.corridor_id


def _this_turn(session: CallSession, *names: str) -> list[dict[str, Any]]:
    """What these tools did for what he is answering now, wherever they were allowed."""
    return [one for one in session.state.tool_events[session.turns_tools :] if one["name"] in names and one["result"].get("allowed")]


def _sent(session: CallSession) -> str:
    """Money that has moved is told, whatever they said since."""
    sent = [one["result"] for one in _this_turn(session, "confirm_transfer") if not one["result"].get("idempotent")]
    if not sent:
        return ""
    return f"The caller said a clear yes, and code has sent it: {_brief(sent[-1])} {sent[-1].get('next') or ''} Tell them it's sent, in your own words, and how long it takes. If they had asked for another transfer before that, call prepare_transfer for it in the same message."


def _ready(session: CallSession) -> str:
    """The wish is taken care of, and the rest of what they said isn't."""
    prepared = session.policy.prepared
    if not prepared or not _owes_it(session, prepared):
        return ""
    return f"The transfer is ready, and code reads it out right after your answer: {_brief(vars(prepared) | (session.policy.current_quote or {}))}. Answer only what else they said, and prepare it again only if they have changed it."


def _looked_up(session: CallSession) -> str:
    """By code, or by him before they said more. He needn't do it again."""
    found = [{one["name"]: {key: value for key, value in one["result"].items() if key not in ("allowed", "policy", "reason", "stage")}}
             for one in _this_turn(session, "look_up_rate", "compare_ways", "get_payment_status", "look_at_account")]
    return f"This has been looked up for them just now, so answer from it and don't look it up again: {json.dumps(found)}" if found else ""


def _confirm(session: CallSession) -> dict[str, Any]:
    from app.calls import run_payment_tool

    session.state.ending, session.state.leading = None, True
    prepared = session.policy.prepared
    return run_payment_tool(session.state.agent_id, "confirm_transfer", {"transfer_id": prepared.transfer_id if prepared else ""})


def _check_the_id(session: CallSession, desk: Any) -> str:
    """Both numbers are said, so code checks them, and he needs one request less."""
    from app.calls import run_payment_tool

    session.state.ending, session.state.leading = None, True
    result = run_payment_tool(session.state.agent_id, "verify_caller", {"customer_id": desk.customer, "phone_last4": desk.phone})
    if result.get("allowed"):
        name = f" They go by {result['full_name']}." if result.get("full_name") else ""
        return f"Code checked the two numbers the caller gave, and they match.{name} Don't check them again. If they wanted something before this, go on with it now."
    return f"Code checked the two numbers the caller gave, and they weren't accepted: {result.get('reason')}. Don't say which of the two is wrong, because you don't know. Don't check them again."


_ID_WORDS = re.compile(r"\b(?:my|customer|id|number|is|it's|and|the|last|four|digits|of|phone|ends|in|cust)\b|[^\w]", re.IGNORECASE)


def _agrees_to_nothing(session: CallSession, turn: Turn) -> bool:
    """"I didn't catch that. Say it once more?" "Sure." There's nothing in that line to say yes to."""
    from app import hearing, loud
    from app.config import MISHEARD

    asks = turn.line.rstrip().endswith((MISHEARD, loud.TYPE_IT, loud.COME_CLOSER, loud.WHICH_NUMBER))
    return asks and session.policy._clear_yes(hearing.clean(turn.text))


def _the_same_id(session: CallSession, caller_text: str) -> bool:
    """Only the two numbers he has checked already. The button for them can be tapped while he talks."""
    customer = session.policy.customer
    if not session.policy.verified or not customer:
        return False
    ours = re.sub(r"\D", "", str(customer["customer_id"])) + str(customer.get("phone_last4") or "")
    return _ID_WORDS.sub("", caller_text) == ours


def _ready_again(session: CallSession) -> str:
    return _read_again(session.state)


def _read_again(state: CallState) -> str:
    """The same one once more, through all the checks: what was said since may sound like a scam. Empty: not any more."""
    from app.tools import run_tool

    prepared = state.policy.prepared
    with state.lock:
        result = run_tool(state.policy, "prepare_transfer", {"quote_id": prepared.quote_id, "recipient_name": prepared.recipient_name})
        state.guard.learned(result)
        lead_guard.remember(state, result)
    return last_word(state, "prepare_transfer", result) if result.get("allowed") else ""


def sent_plainly(session: CallSession) -> str:
    from app.config import SENT_PLAINLY, SWAPPED

    return (SWAPPED if session._was_a_swap() else SENT_PLAINLY) if session._just_sent() else ""


async def _there(session: CallSession, task: asyncio.Task, seconds: float) -> bool:
    """Whether his answer is there in time. If they say more, nobody waits for it: it would be about half of what they said."""
    more = asyncio.create_task(session.said_more.wait())
    await asyncio.wait({task, more}, timeout=max(0.0, seconds), return_when=asyncio.FIRST_COMPLETED)
    more.cancel()
    if session.said_more.is_set() and not task.done():
        raise SaidMore
    return task.done()


async def _ask(session: CallSession, turn: Turn, wrong: str = "", within: float = 0.0) -> str | None:
    """His answer, or None. When it takes long he says so, once, and goes on. `within`: he can do without it, so it's asked once and for no longer."""
    if session.words_are_coming():
        await session.let_them_finish()
    if session.said_more.is_set():
        raise SaidMore
    began, bridged = time.monotonic(), session.bridged_turn == session.turn_index
    waits_since = min(began, session.agent_started_at or began)  # A second request in one turn is a wait as well.
    told = " ".join(part for part in (turn.news, _sent(session), _looked_up(session), _ready(session)) if part)
    if wrong:
        told = f"your last answer wasn't spoken, because it {wrong}. Answer the caller again without that. For any figure, use a tool first or leave it out."
        session.history = session.history[: -1] if session.history and session.history[-1].get("role") == "assistant" else session.history
    note = f"{NOTE}{told}]" if told else ""
    text = f"{'' if wrong else turn.text.replace('[', '(')}{note}"  # Nobody can write such a note but the desk.
    while True:
        started = time.monotonic()
        meant = FOR_AGENT.set(session.agents)
        task = asyncio.create_task(asyncio.to_thread(session._run_hermes, text, True))
        FOR_AGENT.reset(meant)
        try:
            if not bridged and not await _there(session, task, BRIDGE_SECONDS - (time.monotonic() - waits_since)) and not session.they_speak():
                bridged, session.bridged_turn = True, session.turn_index
                session.moment_turn = session.turn_index
                await session._say_line(bridge(session), fixed=True)
                await session._state("thinking")
            most = min((within or ONE_TRY_SECONDS) - (time.monotonic() - started), WAIT_SECONDS - (time.monotonic() - began))
            if not await _there(session, task, max(0.5, most)):
                raise TimeoutError
            result = task.result()
        except SaidMore:
            task.cancel()
            raise
        except Exception as exc:
            task.cancel()
            session._replace_agent()  # It may still be running, so it loses the call's tools for good.
            session.trace.note("failed", what="the model", error=str(exc)[:300] or type(exc).__name__)
            log.warning("turn %s failed after %.1f s: %s", session.turn_index, time.monotonic() - started, str(exc)[:300] or type(exc).__name__)
            if backup.failed(exc) or backup.gemini_out():
                await session._go_to_backup()
                return None
            if not within and time.monotonic() - began < AGAIN_SECONDS:
                continue
            return None
        backup.worked()
        log.info("turn %s: the model took %.1f s", session.turn_index, time.monotonic() - started)
        if _switched(session, turn):
            raise SaidMore  # What it says now it says with the last one's talk in mind.
        messages = list(result.get("messages") or session.history)
        if note:  # That was us, and not something the caller said. Hermes joins it to their last words.
            messages = [{**message, "content": message["content"].replace(note, "").strip()} if note.strip() in str(message.get("content")) else message for message in messages]
            messages = [message for message in messages if message.get("role") != "user" or message.get("content")]
        session.history = messages
        return str(result.get("final_response") or "")


def bridge(session: CallSession) -> str:
    session.bridges += 1
    return BRIDGES[(session.bridges - 1 + session.bridge_from) % len(BRIDGES)]


async def _without_him(session: CallSession, caller_text: str, before: list[dict[str, Any]]) -> str:
    """One lost answer is a person losing their thread. After two in a row, or with Google away, the script goes on."""
    sent = sent_plainly(session)
    if sent:
        return session._note_turn(caller_text, sent)
    take_back(session.policy, session.turn)
    session.misses += 1
    if session.live and session.misses < 2:
        session._because("a fixed line", "the model didn't answer in time")
        session.history = list(before)
        return session._note_turn(caller_text, LOST)
    session._because("the script", "the model is away")
    return await session._from_the_script(caller_text, before)


def _true_ones(session: CallSession, said: str) -> tuple[list[str], str]:
    """His sentences without those that claim what no tool gave, and why the first of them was left out."""
    prepared = session.policy.prepared
    before, ours, _ = said.partition(prepared.readback) if prepared else (said, "", "")
    kept, why = [], ""
    for at, sentence in enumerate(sentences(before.strip())):
        _, wrong = lead_guard.checked(session.state, sentence, goes_on=at > 0) if session.leads else session._checked(sentence)
        if wrong:
            why = why or wrong[0]
        else:
            kept.append(sentence)
    while why and kept and session.leads and (wrong := lead_guard.checked(session.state, " ".join(kept)))[1]:
        kept.pop(min(len(wrong[0]), len(kept) - 1))  # "It has arrived", without the sentence that said what.
    return [*kept, ours] if ours else kept, why


_WANTS_A_YES = re.compile(
    r"\b(?:could|can|would|will|just|simply|please)\b(?: you)?(?: \w+){0,2} (?:say|answer|reply|respond|confirm|give me|tell me)\b[^.?!]*\byes\b|^\W*(?:say|answer|reply|respond|confirm|give me)\b[^.?!]*\byes\b|"
    r"\b(?:needs?|requires?|waiting for|insists on)\b[^.?!]*\b(?:plain|simple|single|exact)\b[^.?!]*\byes\b|\bdo you (?:confirm|agree)\b|\b(?:a|one|your) (?:\w+,? ){0,3}[\"\u201c']?yes[\"\u201d']?(?:,? (?:on its own|by itself|alone|after (?:that|it)|right behind it|right after),?)? (?:sends|and (?:it|i|we)|will|is all)\b|^\W*(?:so,? |then )?(?:send|swap) [^?]*\?|"
    r"\b(?:need|want|waiting for|waits? for your|all it takes is)(?: to hear| is| from you)*(?: just| only)?(?: (?:a|an|one|your|that|the))?(?: (?:clear|plain|simple|little|quick|single|final|explicit)){0,2} [\"\u201c']?yes\b|"
    r"\bis that a (?:\w+ )?(?:yes|go)\b|\byes or no\b|\bsay the word\b|\bgive me the (?:word|nod)\b|\b(?:okay|ok|ready|good) to go(?: ahead)?\b[^.?!]*\?", re.IGNORECASE
)


_WANTS_TO_KNOW = re.compile(  # "Did somebody tell you to do this?" The transfer waits for that, and not for "And you?".
    r"\b(?:whose|who|told|tells?|telling|asked|asking|pressur\w*|push\w*|rush\w*|threat\w*|trust|met|seen|spoken?|talked|someone|somebody|anyone|anybody|safe|scam|police|bank|gift|sure|mean|meant|which|instead|still|right|know|really|or|wrong|change|name|country|amount|network|coins?)\b[^.?!]*\?", re.IGNORECASE
)


_SAYS_IT_AGAIN = re.compile(r"\b(?:yes|yeah|yep|yup|sure|okay|ok|go ahead|do it|send|swap|confirm\w*|say|said|told|repeat|hear|pardon|again|already|want|please|ready|hello|there)\b", re.IGNORECASE)
_OF_THE_TRANSFER = re.compile(r"\b(?:it|that|this|she|he|they|her|him|them|fees?|costs?|long|arriv\w*|rates?|transfer|money|get\w*|receiv\w*|amount|network|read|minutes?)\b", re.IGNORECASE)
_COMES_BACK = re.compile(r"\b(?:where were we|where was i|where did we (?:stop|leave)|back to|anyway|what were we|go on|carry on|as i was saying)\b", re.IGNORECASE)
_WHY_A_YES = re.compile(r"\bwhy\b[^.?!]*\b(?:yes|ask\w*|confirm\w*|read)\b", re.IGNORECASE)


def _wanders(text: str) -> bool:
    """"How does bitcoin work?" "Why do you need a yes?" They get their answer, and no read-back. The transfer waits until they come back to it."""
    if _COMES_BACK.search(text):
        return False  # "So, where were we?"
    asks = text.rstrip().endswith("?") or re.match(r"\W*(?:what|who|where|which|why|how|tell me|explain)\b", text, re.IGNORECASE)
    return bool(asks) and len(text.split()) > 2 and bool(_WHY_A_YES.search(text) or not _SAYS_IT_AGAIN.search(text) and not _OF_THE_TRANSFER.search(text))


_READY = re.compile(  # "Ready?" "Is that okay?" "And the 250, still on?" Said of what waits, a "yes" to it is meant for that.
    r"^(?:[^?]*[,;:\u2014-] ?|(?:so|and|now|well|then|okay|ok|right|all right)\b,? ?)*(?:(?:are (?:you|we)|is (?:that|it|this|everything)|does (?:that|it|this|everything)|everything(?:'s| is)?|it(?:'s| is)|that(?:'s| is)|all|you|we) )?(?:all |still |sound |look |work )*"
    r"(?:ready|good|okay|ok|fine|all right|alright|right|correct|happy|a deal|deal|sound right|a yes|a go|on|in order|good to go|sounds? good|work)(?: (?:with|like|for|by) (?:that|it|this|you))?(?: (?:then|now|like that|so far))?\?$", re.IGNORECASE
)
_TO_GO = re.compile(  # "Do we send it?" "Want it to go out?" "Fancy sending it now?"
    r"\b(?:shall|should|can|may|do|could|will|are|is|does|would|want|like|fancy|time|how about|still|sure|happy)\b[^?]*\b(?:send(?:ing)? (?:it|that|this|her|him|them|the|\$?\d)|sent|go (?:out|ahead|now|through)|(?<!let )go(?=\?)|going (?:out|ahead|through)|do(?:ing)? (?:it|that|this|that one|this one)\b|let it go|press|proceed|take it like)[^?]*\?$|"
    r"^(?:so,? |well,? |now,? |then,? |okay,? )*(?:shall (?:we|i)|should i|do i|can i|may i|deal|do we have a deal|what do you say|do you want it|off it goes|yes)\b[^?]{0,12}\?$|,? (?:yes|yeah|okay|ok|deal)\?$|\b(?:it's|is it) a yes\b[^?]*\?$", re.IGNORECASE
)
_OF_SOMETHING_ELSE = re.compile(
    r"\b(?:what(?! do you say)|which|who|whom|whose|where|why|when|how (?!about)|instead|else|less|more|change|leave|drop|cancel|stop|again|look up|hear|read|other|another|told|tell|asked|idea|know|name|birthday|sister|brother|wallet)\b", re.IGNORECASE
)


def _asks_for_a_yes(text: str) -> bool:
    from app.session import _ASKS_TO_SEND

    if _ASKS_TO_SEND.search(text):
        return True
    return any(_WANTS_A_YES.search(part) or part.endswith("?") and not _OF_SOMETHING_ELSE.search(part) and (_READY.search(part) or _TO_GO.search(part)) for part in sentences(text))


def _without_the_asking(said: list[str]) -> list[str]:
    """"All I need is a yes. Then it goes out." The second one leans on the first."""
    asks = [_asks_for_a_yes(part) for part in said]
    return [part for at, part in enumerate(said) if not asks[at] and not part.startswith("Please confirm") and not (at and asks[at - 1] and re.match(r"\W*(?:and |so )?(?:then|after that)\b", part, re.IGNORECASE))]


def with_read_back(session: CallSession, answer: str) -> str:
    """A yes counts only for the read-back, so whenever he asks for one, the read-back is the last thing he says."""
    prepared = session.policy.prepared
    if not prepared:
        return answer
    before, ours, after = answer.partition(prepared.readback)
    if ours and not after.strip():
        return answer
    twice = bool(session.turn) and session.turn.twice
    owed = not ours and (twice or not _WANTS_TO_KNOW.search(answer)) and _owes_it(session, prepared)
    announced = any(_READS_IT_NOW.search(part) and not _ONLY_ONCE.search(part) for part in sentences(answer))
    if not ours and not owed and not announced and not _asks_for_a_yes(answer) and "Please confirm" not in answer:
        return answer
    owed = owed or announced
    rest = [part for part in _without_the_asking(sentences(before)) if not (owed and part.endswith("?"))]
    if rest and not ours and not owed and session.turn and not session.turn.added and not _this_turn(session, "prepare_transfer") and _wanders(session.turn.text):
        return " ".join(rest)
    if rest and not owed and _this_turn(session, "look_up_rate", "look_at_account") and not _this_turn(session, "prepare_transfer"):
        return " ".join(rest)  # They asked about something else. A yes after it gets the read-back first.
    return " ".join([*(part for part in rest if not _says_it_too(part, prepared)), prepared.readback])


_READS_IT_NOW = re.compile(  # "Here it is once more." Then it has to come.
    r"^\W*(?:(?:so|and|okay|ok|right|then|well|now|but|sure)\W+)*(?:here (?:it|we|that) (?:is|comes|goes|go)\b[^.?!]*\b(?:again|once more|one more time|from the top|in full)\b|here(?:'s| is| comes) (?:the|your) read-?(?:back|out)\b|"
    r"(?:let me|i'll|i will|i'm going to|allow me to) (?:just |quickly )?(?:read|say|repeat) (?:it|that|you (?:it|that)|the (?:transfer|whole thing|lot))\b[^.?!]*\b(?:again|once more|one more time|out|back|from the top|in full)\b|(?:once more|one more time)(?:,? (?:then|from the top|for you))*\W*$)", re.IGNORECASE
)
_ONLY_ONCE = re.compile(r"\?$|\b(?:once (?!more\b)|when|whenever|after|if|before|until|as soon as|later|tomorrow)\b", re.IGNORECASE)


def _owes_it(session: CallSession, prepared: Any) -> bool:
    """It was made ready for what they said first, and then they said more, or a yes to it was part of that. Not after a "no, wait",
    unless he knew of that when he made it ready."""
    turn, policy = session.turn, session.policy
    made = any(one["result"].get("transfer_id") == prepared.transfer_id for one in _this_turn(session, "prepare_transfer"))
    if turn and turn.twice and made:
        return True
    if not turn or not turn.added or turn.agreed is False or policy._asked_for_another(policy.caller_turns[prepared.prepared_at_turn :]):
        return False
    return bool(turn.agreed) or made


def _says_it_too(sentence: str, prepared: Any) -> bool:
    """"It's ready: send $500 to Amanda, fee is $4.40." The read-back comes right after it, and says the same."""
    if _SAYS_WHERE.match(sentence):
        return False  # "At Maria's 250." That's the answer to "Where were we?".
    figures = set(_AMOUNT.findall(sentence))
    return bool(figures) and figures <= set(_AMOUNT.findall(prepared.readback)) and prepared.recipient_name.split()[0].lower() in sentence.lower()


_AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?")
_SAYS_WHERE = re.compile(r"^\W*(?:(?:so|well|right|okay|ok|now|and)\W+)?(?:at|with|back (?:at|to|with)|still (?:at|on|with)|we(?:'d| had| were|'re) (?:got as far as|at|just at|still at|with)) (?:\S+ ){0,4}\S+$", re.IGNORECASE)


_FIGURE = re.compile(r"\d|\?")


def lead_in(messages: list[dict[str, Any]]) -> str:
    """What he said as he got the transfer ready: "Three hundred it is, then." Without a figure or a question, those are the read-back's."""
    for message in reversed(messages):
        if message.get("role") == "user":
            break
        if message.get("role") == "assistant" and message.get("tool_calls"):
            said = [part for part in sentences(str(message.get("content") or "").strip()) if not _FIGURE.search(part)]
            return " ".join(said[:2])
    return ""


# ---- Nobody says anything ----


_ASKS_TO_WAIT = re.compile(
    r"\b(?:hold on|hang on|wait|(?:one|a|two|just a|give me a|half a) (?:second|sec|moment|minute|min)s?|be right back|brb|back in a|at the door|(?:the|my) (?:door|phone|kettle|kids?)|let me (?:check|look|find|get|see|think|ask)|looking for|i'll (?:check|look|ask|get it))\b", re.IGNORECASE
)


def _how_long_silent(session: CallSession) -> float:
    heard = session.policy.caller_turns[-1] if session.policy.caller_turns else ""
    if _ASKS_TO_WAIT.search(heard):
        return HOLDS_SECONDS
    looks = not session.policy.verified and lead_guard._ASKS_FOR_THE_TWO.search(session.line)
    seconds = LOOKS_SECONDS if looks else SILENT_SECONDS if session.line.rstrip().endswith("?") else SAID_SECONDS
    return seconds * (2 if session.typed_at or not session.hears else 1)  # Nobody can hear them type.


def mind_the_silence(session: CallSession) -> None:
    """They have heard him out. If they say nothing for long he speaks up, as anybody would, and picks up what is open."""
    if session.silence and session.silence is not asyncio.current_task():
        session.silence.cancel()
    session.silence = asyncio.create_task(_silence(session, session.turn_index, session.asked))


async def _silence(session: CallSession, turn: int, asked: int) -> None:
    said = len(session.policy.caller_turns)
    if session.silent_after != said:
        session.spoke_up, session.silent_after = 0, said  # They have said something since.
    if session.spoke_up >= (1 if session.policy.prepared else MOST_TIMES):
        return  # A yes is for what they heard last. A word of his after the read-back would take it away from them.
    since, most = time.monotonic(), _how_long_silent(session)
    while time.monotonic() - max(since, session.sound_at) < most or _somebody_speaks(session):
        await asyncio.sleep(min(0.25, most / 4))
        if session.turn_index != turn or session.ended or session.closing or not session.leads:
            return
        if session.asked != asked:
            since, asked = time.monotonic(), session.asked  # A noise. If it was a word, there's a new turn soon.
    session._start(speak_up(session, turn))


def _somebody_speaks(session: CallSession) -> bool:
    return bool(session.they_speak() or session.waiting or session.said_more.is_set())


async def speak_up(session: CallSession, turn: int) -> None:
    """One thing about what is open, in his own words. A transfer that waits is read out again, because a yes counts only for what they heard last."""
    async with session.turn_lock:
        if session.turn_index != turn or session.closing or session.ended or _somebody_speaks(session):
            return
        session.spoke_up += 1
        session.turn_index += 1
        session.muted, session.turns_tools, policy = False, len(session.state.tool_events), session.policy
        before, asked = policy.line, policy.asked.get(len(policy.caller_turns))
        session.trace.note("turn", by="silence")
        session._because("the silence", "they have said nothing for a while, so he speaks up")
        prepared, own, set_line = policy.prepared, "", SPEAKS_UP[(session.spoke_up - 1 + session.bridge_from) % len(SPEAKS_UP)]
        if prepared:
            again = await asyncio.to_thread(_ready_again, session)
            line = f"{set_line} {again}" if again else ""
        else:
            own = await _his_own_words(session)
            line = own or set_line
        if not line or _somebody_speaks(session):
            return  # They were a moment faster, and get their answer.
        _add_to_the_talk(session, line)
        await session._speak_checked(line)
        if not own and not prepared:  # "Still there?" "Panama." That answers what he had asked before.
            policy.line, policy.asked[len(policy.caller_turns)] = before, asked or ""
        await session._finish_turn()


NOBODY_SPEAKS = (
    "They have said nothing for a while. Say one short thing: ask again what you still need from them, in other words than before, or say what is still open. If nothing is open, ask whether they're still there. "
    "Use no tool and give no figure."
)


async def _his_own_words(session: CallSession) -> str:
    """Nothing if he takes too long, or if none of it may be said. Then a set line does."""
    task = asyncio.create_task(asyncio.to_thread(session._run_hermes, f"{NOTE}{NOBODY_SPEAKS}]", True))
    until = time.monotonic() + SECOND_SECONDS
    while not task.done() and time.monotonic() < until and not _somebody_speaks(session):
        await asyncio.sleep(0.02)
    if not task.done() or task.cancelled() or task.exception():
        task.cancel()
        session._replace_agent()
        return ""
    if session.state.tool_events[session.turns_tools :]:
        session._replace_agent()  # He was only to say something.
        return ""
    said, _ = _true_ones(session, str(task.result().get("final_response") or ""))
    return " ".join(said[:2])


def _add_to_the_talk(session: CallSession, line: str) -> None:
    """Two answers in a row, one behind the other. The model reads them as one."""
    if session.history and session.history[-1].get("role") == "assistant" and isinstance(session.history[-1].get("content"), str):
        session.history[-1] = {**session.history[-1], "content": f"{session.history[-1]['content']} {line}".strip()}
