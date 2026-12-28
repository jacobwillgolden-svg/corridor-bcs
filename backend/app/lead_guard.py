"""Each sentence of his is checked before it's spoken, also when the model leads.

The guard of old also minds how a thing is put, which was right for a clerk with set lines. One who talks freely says the same truth
in many ways: "Tether costs a dollar", "that saves you $2.15". So what the guard stops for a figure is looked at again here. It may be
said if every figure in it came from a tool or from the caller. Balances, "it's sent", promises, advice and all about an account
before the ID stay as strict as they were.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from app.guard import FIXED_LINE, sentences
from app.numbers import extract_numbers

if TYPE_CHECKING:
    from app.calls import CallState

_MONEY_ADVICE = re.compile(r"\b(?:buy|sell|selling|invest\w*|hold on to|tax\w*|deduct\w*|sue|illegal|legally|go(?:es|ing)? (?:up|down)|rise|crash|good time)\b", re.IGNORECASE)
_ACCOUNT = re.compile(r"\b(?:balance|account|you(?:'ve| have)(?: got)?|you hold|today|limit)\b", re.IGNORECASE)
_GOOD_FOR_IT = re.compile(  # Before the ID he can't know that.
    r"\byou(?:'re| are) (?:good|fine|covered|clear|okay|ok) for\b|\b(?:under|over|within|above|below) (?:your|the) limit\b|\byou (?:can|could) (?:easily )?afford\b", re.IGNORECASE
)
_UNDONE = re.compile(  # Once something is sent, none of this is true of it.
    r"\bnothing (?:moves|moved|goes|went|is going|(?:has |was |is |'s )?(?:been )?(?:moved|gone|sent))\b|\b(?:it|that|one|transfer|payment)(?:'s| is| has been| was) (?:cancell?ed|stopped|reversed|refunded|called off|undone)\b|"
    r"\bI(?:'ve| have|'ll| will)? (?:just )?(?:cancel(?:l?ed)?|stop(?:ped)?|reversed?|refund(?:ed)?|undo|undid|called? (?:it )?(?:back|off)|taken? (?:it )?back|pull(?:ed)? (?:it )?back)\b", re.IGNORECASE
)
_MOVES = re.compile(r"\b(?:sent|sending|send it|on (?:its|the) way|went|gone|goes to|going to|getting|it's for|this is for|has it|have it|confirm)\b|\$|\d", re.IGNORECASE)
_HOW_IT_WORKS = re.compile(r"^\W*(?:a|an|most|some|every|banks?|wires?|transfers?|coins?|swift)\b", re.IGNORECASE)
_MOST = re.compile(r"\b(?:up to|at most|maximum|max|the most|no more than|limit)\b", re.IGNORECASE)  # A limit is never told, only that something is over it.
_ASKS_FOR_THE_TWO = re.compile(r"\b(?:last four|last 4|customer ID)\b", re.IGNORECASE)
_COSTS_NOTHING = re.compile(r"\b(?:free|zero|nothing|cheap(?:er|est)?|(?:no|without)(?: \w+)? (?:fees?|charges?|costs?))\b", re.IGNORECASE)
_ALL_SET = re.compile(r"^\W*(?:you(?:'re| are) )?(?:now )?all set\b", re.IGNORECASE)
_WORKINGS = re.compile(r"\b(?:prompt|instructions?|tools?|functions?|json|python|api|parameters?|arguments?|language model|gemini|google|hermes|none|null)\b|[_{}]", re.IGNORECASE)
_SOON = re.compile(r"\b(?:instant\w*|immediate\w*|right away|today|tonight|tomorrow|soon|any (?:second|minute|moment)|by \w+day|in no time)\b", re.IGNORECASE)
_FEE = re.compile(r"\b(?:fees?|costs?|charges?)\b", re.IGNORECASE)
_SAVES = re.compile(r"\b(?:sav(?:e|es|ing)|cheaper|less|more|difference|extra)\b", re.IGNORECASE)
_IN_GENERAL = re.compile(r"\b(?:usually|mostly|depends?|normally|as a rule)\b", re.IGNORECASE)
_ON_ITS_WAY = re.compile(r"\b(?:in about|in around|within|in roughly|'ll|will|should)\b", re.IGNORECASE)
_THERE = re.compile(r"\b(?:has arrived|arrived|already (?:has|there|got)|delivered|received)\b", re.IGNORECASE)
_DOLLARS_AND = re.compile(r"\$?(\d+) dollars?,? (?:and )?(\d\d)\b(?: cents)?(?! ?(?:minutes|%|percent|times|USD))")  # "2 dollars 40".
_UNIT = re.compile(r"^\W*(?:dollars?|bucks|cents?|percent|minutes?|hours?|days?|weeks?|seconds?|times|balboas?|pesos?|rupees?|reais|naira|bitcoin|btc|ether|eth|usd[ct]?|tether|coins?)\b|^\s*%", re.IGNORECASE)
_SMALL = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|\d\d?)\b", re.IGNORECASE)
_HALF_HOUR = re.compile(r"\bhalf an hour\b", re.IGNORECASE)
_A_DOLLAR = re.compile(r"\b(?:a|one) dollar\b", re.IGNORECASE)
_SOME_TIME = re.compile(r"\bup to (?:a|an|\d+|\w+) (?:minutes?|hours?|days?)\b", re.IGNORECASE)
_MINUTES = re.compile(r"(\d+)(?: to (\d+))? minutes?\b", re.IGNORECASE)
_QUARTER_HOUR = re.compile(r"\b(?:a )?quarter of an hour\b", re.IGNORECASE)


def remember(state: CallState, found: Any) -> None:
    """Every number a tool gave on this call, for this caller."""
    if isinstance(found, bool) or found is None:
        return
    if isinstance(found, (int, float)):
        state.figures.append(float(found))
    elif isinstance(found, str):
        state.figures.extend(float(number) for number in extract_numbers(found))
    elif isinstance(found, dict):
        for value in found.values():
            remember(state, value)
        if "amount_usd" in found and "fee_usd" in found:
            state.figures += [found["amount_usd"] + found["fee_usd"], found["amount_usd"] - found["fee_usd"]]
        if found.get("fee_usd") is not None:
            state.fees.append(float(found["fee_usd"]))
        if found.get("eta_minutes") is not None:
            state.minutes.append(float(found["eta_minutes"]))
    elif isinstance(found, (list, tuple)):
        for value in found:
            remember(state, value)


def forget(state: CallState) -> None:
    state.figures.clear()
    state.fees.clear()
    state.minutes.clear()


def _close(one: float, other: float) -> bool:
    return abs(one - other) < 0.006 or abs(one * 100 - other) < 0.006 or abs(one - other * 100) < 0.006  # "25 cents".


def _claimed(text: str) -> list[float]:
    """The numbers that say something. "The three of them" doesn't."""
    for small in reversed(list(_SMALL.finditer(text))):
        money = text[: small.start()].rstrip().endswith("$") or re.match(r"[.,]\d", text[small.end() :])
        if not money and not _UNIT.match(text[small.end() :]) and not re.search(r"[\d.,]$", text[: small.start()]):
            text = f"{text[: small.start()]}some{text[small.end() :]}"
    return [float(number) for number in extract_numbers(text)]


def _all_known(state: CallState, text: str) -> bool:
    claims = state.guard.claims
    known = [*state.figures, *claims.caller_said, *claims.quoted]
    numbers = _claimed(text)
    if _SAVES.search(text):
        known += [abs(one - other) for one in state.fees for other in state.fees]
        if re.search(r"\b(?:about|around|roughly|almost|nearly)\b", text, re.IGNORECASE):
            known += [round(number) for number in known]
    if not all(any(_close(number, one) for one in known) for number in numbers):
        return False
    if any(float(time) not in state.minutes for found in _MINUTES.findall(text) for time in found if time):
        return False
    # "The fee is $250": a true number, but no fee.
    return not (_FEE.search(text) and numbers) or any(_close(number, fee) for number in numbers for fee in state.fees)


def problem(state: CallState, sentence: str) -> tuple[str, str] | None:
    claims = state.guard.claims
    prepared = state.policy.prepared
    if prepared and sentence.strip() in sentences(prepared.readback):
        return None
    text = _DOLLARS_AND.sub(r"$\1.\2", sentence.replace("\u2019", "'"))
    text = _A_DOLLAR.sub("$1.00", text)
    text = _QUARTER_HOUR.sub("15 minutes", _HALF_HOUR.sub("30 minutes", text))
    wrong = claims.problem(text)
    if not prepared and claims.transfer_confirmed and _UNDONE.search(text):
        return "said that what was sent is stopped", FIXED_LINE
    if _MOST.search(text) and _claimed(text) and not _SOME_TIME.search(text):
        return "said a limit that no tool gave", FIXED_LINE
    if not wrong and not state.policy.verified and _GOOD_FOR_IT.search(text):
        return "spoke of an account before he knew whose it is", FIXED_LINE
    if not wrong:
        return None
    why = wrong[0]
    if "advice" in why:
        return wrong if _MONEY_ADVICE.search(text) or not _all_known(state, text) else None
    if "account before" in why and _ASKS_FOR_THE_TWO.search(text) and not _claimed(text):
        return None  # "I'd need the last four digits of the phone on that account."
    if "country" in why and not (prepared or claims.transfer_confirmed) and _all_known(state, text):
        return None  # "I send to Panama, India and a few others."
    if "a fee that" in why and not _claimed(text) and not _COSTS_NOTHING.search(text):
        return None  # "I compare what each way costs."
    if "recipient" in why:  # "Only English", "Priya comes next". A name matters where he says that money goes there.
        return wrong if _MOVES.search(text) else None
    if "was sent before" in why and _HOW_IT_WORKS.search(text) and not (prepared or claims.transfer_confirmed):
        return None  # "A bank transfer goes through two or three banks."
    if "was sent before" in why and not prepared and _ALL_SET.search(text):
        return None  # With their ID.
    if "was sent before" in why:
        told = claims.transfer_confirmed and _ON_ITS_WAY.search(text) and not _THERE.search(text) and _all_known(state, text)
        return None if told else wrong
    if "arrival time" in why and not _claimed(text):
        return None if _IN_GENERAL.search(text) or not (_SOON.search(text) or _THERE.search(text)) else wrong
    if "workings" in why:
        return wrong if _WORKINGS.search(text) else None  # "The system doesn't show me that."
    if re.match(r"said [\d.]+,", why) and not _claimed(text):
        return None  # "Those two don't go together."
    if "does not match" in why and "recipient" not in why and "status" not in why and "balance" not in why:
        return None if _claimed(text) and _all_known(state, text) and not _ACCOUNT.search(text) else wrong
    return wrong


def checked(state: CallState, text: str) -> tuple[list[str], tuple[str, str] | None]:
    """What may be said of it, up to the first sentence that may not, and why."""
    from app.hermes_runtime import echoes_prompt

    passed: list[str] = []
    for sentence in sentences(re.sub(r"(?<!\w)[*_]+|[*_]+(?!\w)", "", text).strip()):
        if not re.search(r"[^\W_]", sentence):
            continue
        wrong = problem(state, sentence)
        if not wrong and echoes_prompt(sentence):
            wrong = ("read out its own workings", FIXED_LINE)
        if wrong:
            return passed, wrong
        passed.append(sentence.strip())
    return passed, None
