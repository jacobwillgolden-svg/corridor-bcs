"""Each sentence of his is checked before it's spoken, also when the model leads.

The guard of old also minds how a thing is put, which was right for a clerk with set lines. One who talks freely says the same truth
in many ways: "Tether costs a dollar", "that saves you $2.15". So what the guard stops for a figure is looked at again here. It may be
said if every figure in it came from a tool or from the caller. Balances, "it's sent", promises, advice and all about an account
before the ID stay as strict as they were.
"""

from __future__ import annotations

import copy
import re
from typing import TYPE_CHECKING, Any

from app import countries, currencies, lead_before, lead_facts, metals
from app.guard import FIXED_LINE, sentences
from app.numbers import extract_numbers

if TYPE_CHECKING:
    from app.calls import CallState

_MONEY_ADVICE = re.compile(r"\b(?:buy|sell|selling|invest\w*|hold on to|tax\w*|deduct\w*|sue|illegal|legally|go(?:es|ing)? (?:up|down)|rise|crash|good time|swap [^.?!]* now|about to|climb\w*|drop\w*|fall\w*|recover\w*|doubl\w+|moon)\b", re.IGNORECASE)
_ACCOUNT = re.compile(r"\b(?:balance|account|you(?:'ve| have)(?: got)?|you hold|today|limit)\b", re.IGNORECASE)
_GOOD_FOR_IT = re.compile(  # Before the ID he can't know that.
    r"\byou(?:'re| are) (?:good|fine|covered|clear|okay|ok) for\b|\b(?:under|over|within|above|below) (?:your|the) limit\b|\byou (?:can|could) (?:easily )?afford\b", re.IGNORECASE
)
_ONLY_THE_NEXT = r"(?![^.?!]*\b(?:else|more|without|unless|until|before|again|twice)\b)"  # "I won't send anything else."
_UNDONE = re.compile(  # Once something is sent, none of this is true of it.
    rf"\bnothing(?:'s| is|'ll| will)? (?:gets?|getting|be) (?:sent|moved){_ONLY_THE_NEXT}|\bno money (?:moves|moved|goes|went|gets|is going|has|was|will){_ONLY_THE_NEXT}|\bI (?:won't|will not|didn't|haven't|have not) (?:send|sent|move|moved) (?:it|that|this|anything|any money|a (?:thing|cent)){_ONLY_THE_NEXT}|"
    r"\bnothing (?:moves|moved|goes|went|is going|(?:has |was |is |'s )?(?:been )?(?:moved|gone|sent))\b|\b(?:it|that|one|transfer|payment)(?:'s| is| has| was)(?: been)? (?:cancell?ed|stopped|reversed|refunded|called off|undone)\b|"
    r"\bI(?:'ve| have|'ll| will)? (?:just )?(?:cancel(?:l?ed)?|stop(?:ped)?|reversed?|refund(?:ed)?|undo|undid|called? (?:it )?(?:back|off)|taken? (?:it )?back|pull(?:ed)? (?:it )?back)\b", re.IGNORECASE
)
_MOVES = re.compile(r"\b(?:sent|sending|send it|on (?:its|the) way|went|gone|goes to|going to|getting|(?:it|this|that|this one|that one)(?:'s| is) for|has it|have it|confirm)\b|\$|\d", re.IGNORECASE)
_HOW_IT_WORKS = re.compile(r"^\W*(?:a|an|most|some|every|banks?|wires?|transfers?|coins?|swift)\b", re.IGNORECASE)
_MOST = re.compile(  # The one limit that is told is what's left for today.
    r"\b(?:up to|at most|maximum|max|the most|no more than|limit|left (?:for |of |to (?:send|swap|move) )?today|remaining (?:for )?today)\b", re.IGNORECASE
)
_LEFT = re.compile(r"\b(?:limit|today|(?:can|could) (?:still )?(?:send|swap|move))\b", re.IGNORECASE)
_LIKE_A_BALANCE = re.compile(r"\b(?:on|in) (?:your|the|this) (?:account|balance)\b|\byou(?:'ve)?(?: still)?(?: have| got)+ (?:about )?\$?[\d,.]+(?: dollars)? today\b", re.IGNORECASE)
_PER = re.compile(r"\b(?:per|each|every|daily|at (?:a time|once)|in one go|a (?:day|week|month|year)|weeks?|months?|tomorrow)\b", re.IGNORECASE)  # The other limits aren't told.
_NOT_LEFT = re.compile(  # "You sent $4,800 today." "Maria gets $4,800 today."
    r"\b(?:sent|went|gone|moved|swapped|arriv\w*|landed|deliver\w*|receiv\w*|gets?|getting|got there|on (?:its|the) way|fees?|costs?|charges?|balance|worth|rates?|pays?|owes?)\b", re.IGNORECASE
)
_PARTS = re.compile(r"[,;:]\s+|\s+[-\u2013]\s+|\s*\u2014\s*|\s+(?:but|while|whereas)\s+|\s+and\s+(?=(?:the|your|you|there|that|it|its|one|another)\b|\$|[A-Z])")
_BY_PARTS = re.compile(r"recipient|country|status|was sent before|arrival time|does not match the (?:send amount|duration)")
_ALL_OF_THEM = re.compile(r"\b(?:both|all (?:of them|two|three)|everything|each|neither|none)\b", re.IGNORECASE)
_ARRIVED = re.compile(
    r"\b(?:arrived|delivered|landed|received|collected)\b|\b(?:got|made it|is|are|'s|safely|already) (?:there|home)\b(?! (?:an?|any\w*|some\w*|more|much|one)\b)|\b(?:got|made it) to (?:her|him|them|(?-i:[A-Z]))|\breached (?:her|him|them|(?-i:[A-Z]))|"
    r"(?<!you )(?<!you've )(?<!i've )(?<!\bi )(?<!we've )\b(?:has|have|got) (?:it|hers|his|theirs|(?:the|her|his|their) (?:money|\$?\d))|\bpicked (?:it|the money) up\b|\bin (?:her|his|their|the) (?:account|bank|hands?|wallet)\b", re.IGNORECASE
)
_ENDED = re.compile(r"(?:'s|\bis|\bare) through\b(?! (?:a|the|to|my|an)\b)|\b(?:went|gone) through\b|\bcompleted?\b|\bfinished\b", re.IGNORECASE)
_NEVER_SENT = re.compile(  # Of what has been sent. Somebody might pay twice.
    r"\bnever (?:went|left|got|moved|sent)\b|(?:\bnot|n't)(?: \w+)? (?:been )?(?:sent|gone out|left|paid)\b|\bwait(?:s|ing) for your\b|\b(?:send|sending|pay|paying|wire)\b[^.?!]*\bagain\b", re.IGNORECASE
)
_THE_OTHER = re.compile(r"\b(?:the (?:other|older|second)|before that|the one before)\b", re.IGNORECASE)
_THE_FIRST = re.compile(r"\bthe (?:first|last|earlier|previous|other) (?:one|payment|transfer)\b", re.IGNORECASE)  # While another one waits.
_NOTHING = re.compile(r"\W*(?:nothing|no (?:\w+ )?(?:payments?|transfers?|money))\b", re.IGNORECASE)
_NEITHER = re.compile(r"\b(?:neither|none|nobody|nothing)\b", re.IGNORECASE)
_IF_YOU_MEAN = re.compile(r"^\W*(?:if|in case) (?:you(?:'re| are)? (?:mean|meant|ask|asking about|talking about|thinking of)|it's|that's|this is)\b", re.IGNORECASE)
_ONCE_THERE = re.compile(r"^\W*(?:and |but |so )?(?:if|once|as soon as) (?:it|that|the (?:money|transfer|payment))(?:'s| is| has)(?: been)? (?:sent|arrived|there|landed|delivered|through)\b,?", re.IGNORECASE)
_ONCE = re.compile(r"\W*(?:and |but |so )?(?:if|once|as soon as|until|in case)\b", re.IGNORECASE)
_NOT_SO_FAR = re.compile(r"\b(?:not|never|neither|none|nobody|nothing|once|when|until|before|if|should|will|would|could|may|might|soon|minutes?)\b|n't\b|'ll\b|\byet to\b", re.IGNORECASE)
_UNDER_WAY = re.compile(
    r"\bon (?:its|the|their) (?:way|road)\b|\bin transit\b|\b(?:is|are|'s|'re|already|now) (?:under ?way|moving|travell?ing)\b|\b(?:neither|none|nobody)\b[^.?!]*\b(?:arrived|there|landed|delivered|received|got)\b|\bstill (?:moving|travell?ing|going|out|under way|waiting for (?:it|hers|his|theirs|(?:the|her|his|their) money))\b|\bnot yet\b|\b(?:minutes?) to go\b|(?:\bnot|n't)(?: \w+){0,2} (?:arrived|there|landed|delivered|received|yet)\b", re.IGNORECASE
)
_TO_COME = re.compile(  # "She should have it" may be said of one that is there, "in ten minutes" not.
    r"(?:'ll|\bwill)(?: \w+)? (?:have|be|get|arrive|land|reach)\b|\bshould(?: \w+)? (?:have|be|get|arrive|land|reach)\b.*\b(?:minutes?|hours?|days?|soon|shortly)\b|\bin (?:about|around|roughly)\b", re.IGNORECASE
)
_CAME_BACK = re.compile(r"^(?!.*(?:\bnot\b|n't\b|\bnever\b)).*\b(?:cancel\w*|revers\w*|refund\w*|return\w*|bounc\w*|fail\w*|reject\w*|declin\w*|stopped|undone|called off|on hold)\b", re.IGNORECASE)
_ITS_NUMBER = re.compile(r"\bPAY-\w+|\b\d{5}\b", re.IGNORECASE)
_TO_WHOM = re.compile(r"\b(?:to|for) ([A-Z][a-z]+)")
_WHOM = re.compile(r"(?<=\bsend)(?: [A-Z][a-z]+){1,2}\b|(?<=\bsome) to(?: [A-Z][a-z]+){1,2}\b")
_IT = re.compile(r"\W*(?:and |so )?(?:it|this|that|this one|that one)(?:'s|'ll)?\b", re.IGNORECASE)
_NEXT_ONE = re.compile(r"\b(?:send|sending|goes|going|will go|transferring|prepar\w*|ready|confirm\w*)\b", re.IGNORECASE)
_ASKS_FOR_THE_TWO = re.compile(r"\b(?:last four|last 4|customer ID|(?:those|the|your) four digits|need your ID|(?:those|the|both|your) two numbers)\b", re.IGNORECASE)
_GET_IT_SENT = re.compile(r"\b(to(?= get)|can|could|will|'ll) (?:get|have) (that|it|this) sent\b", re.IGNORECASE)  # What he is about to do. "Happy to have it sent" sounds as if it were.
_COSTS_NOTHING = re.compile(r"\b(?:free|zero|nothing|cheap(?:er|est)?|(?:no|without)(?: \w+)? (?:fees?|charges?|costs?)|waiv\w+|discount\w*|half (?:price|off|the (?:fee|price))|dropped|on (?:us|me|the house)|(?:don't|won't|never|not|doesn't)(?: \w+)? (?:charge|cost))\b", re.IGNORECASE)
_ALL_SET = re.compile(r"^\W*(?:you(?:'re| are) )?(?:now )?all set\b", re.IGNORECASE)
_WORKINGS = re.compile(r"\b(?:prompt|instructions?|tools?|functions?|json|python|api|parameters?|arguments?|language model|gemini|google|hermes|none|null)\b|[_{}]", re.IGNORECASE)
_SOON = re.compile(r"\b(?:instant\w*|immediate\w*|right away|today|tonight|tomorrow|soon|any (?:second|minute|moment)|by \w+day|in (?:no time|seconds|a (?:flash|jiffy|heartbeat|blink))|before you know it)\b", re.IGNORECASE)
_FEE = re.compile(r"\b(?:fees?|costs?|charges?)\b", re.IGNORECASE)
_SAVES = re.compile(r"\b(?:sav(?:e|es|ing)|cheaper|less|more|difference|extra)\b", re.IGNORECASE)
_IN_GENERAL = re.compile(r"\b(?:usually|mostly|depends?|normally|as a rule)\b|^\W*(?:(?:an?|any|every) )?(?:transfers?|payments?) that (?:has|have|is|are) (?:already )?\w+ can(?:'t|not)\b", re.IGNORECASE)
_ON_ITS_WAY = re.compile(r"\b(?:in about|in around|within|in roughly|'ll|will|should)\b", re.IGNORECASE)
_WILL_HAVE = re.compile(r"(?:'ll|\s(?:will|should|would|could|might|may))(?: \w+)? (?:have|be)\b|\s(?:has|have)(?= it\b)", re.IGNORECASE)
_THERE = re.compile(r"\b(?:has arrived|arrived|already (?:has|there|got)|delivered|received)\b", re.IGNORECASE)
_DOLLARS_AND = re.compile(r"\$?(\d+) dollars?,? (?:and )?(\d\d)\b(?: cents)?(?! ?(?:minutes|%|percent|times|USD))")  # "2 dollars 40".
_UNIT = re.compile(r"^\W*(?:dollars?|bucks|cents?|percent|minutes?|hours?|days?|weeks?|seconds?|times|balboas?|pesos?|rupees?|reais|naira|bitcoin|btc|ether|eth|usd[ct]?|tether|coins?)\b|^\s*%", re.IGNORECASE)
_WITH_THE_FEE = re.compile(r"\b(?:with|including|plus) (?:the |a |our )?(?:network )?fees?\b|\bfees? included\b", re.IGNORECASE)
_BLOCKS = re.compile(r"\b(blocks?\b[^.?!]*?)(?:about |around |roughly )?every (?:about |around |roughly )?(?:10|ten) minutes\b", re.IGNORECASE)  # Of bitcoin. How often anything else happens has to come from a tool.
_AND_THEN = re.compile(r"^(\W*)(?:in |within )?((?:about |around |roughly )?[\w-]+ (?:minutes?|hours?)),? and (?:then )?(.*?)(\W*)$", re.IGNORECASE)  # "About 12 minutes, and Maria has it."
_A_WISH = re.compile(  # "Send 100 to Juan." Not "Did you send it to Juan?", nor "Is the transfer to my sister there yet?".
    r"^(?!\W*(?:did|have|has|had|was|were|when|where|why)\b).*\b(?:send|pay|swap|buy|sell|(?<!\ba )(?<!\bmy )(?<!\bthe )(?<!\bthat )(?<!\bthis )(?:transfer|wire))\b[^.?!]*(?:\d|\b(?:hundred|thousand|fifty|twenty)\b|\bto (?:my\b|(?-i:[A-Z])))", re.IGNORECASE
)
_SEND_THIS = re.compile(  # Not "Can you check my transfer to Maria?" or "What if I send 6000?".
    r"^\W*(?:(?:hi|hello|hey|ok|okay|please|now|and|so|then|can you|could you|i want to|i need to|i(?:['\u2019]d| would) like to|let['\u2019]s)\W+)*(?:(?:send|wire|pay)\b|transfer (?=\W*\d))", re.IGNORECASE
)
_SO_IS_THIS = re.compile(r"\b(?:too|as well|likewise)\W*$|\bso (?:is|has|did) (?:this|that|the|it)\b", re.IGNORECASE)
_SO_OFTEN = re.compile(r"\b((?:[\w-]+ )?[\w-]+) times (?:in|out of) (?:a |every )?(?:100|hundred)\b", re.IGNORECASE)
_IN_A_HUNDRED = re.compile(r"\b(?:in|out of) (?:a |every )?(?:100|hundred)\b", re.IGNORECASE)
_STABLE = re.compile(r"\b(?:stable ?coins?|usd[ct]|tether)\b", re.IGNORECASE)
_MORE_MINUTES = re.compile(r"\b([\w-]+) more (minutes?|hours?)\b", re.IGNORECASE)
_THERE_IN = re.compile(r"\b(?:there|(?:has|have) it|with (?:her|him|them)) (?:in|within) (?:about |around |roughly )?[\w-]+ (?:minutes?|hours?)\b", re.IGNORECASE)
_CENTS = re.compile(r"\bcents?\b|\u00a2", re.IGNORECASE)
_SMALL = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|\d\d?)\b", re.IGNORECASE)
_HALF_HOUR = re.compile(r"\bhalf an hour\b", re.IGNORECASE)
_A_DOLLAR = re.compile(r"\b(?:a|one) dollar\b(?! (?:transfer|send|payment|amount|account|balance|bill|sign|figure|way|one|price|wire|swap|sum)s?\b)", re.IGNORECASE)
_SOME_TIME = re.compile(r"\bup to (?:a|an|\d+|\w+) (?:minutes?|hours?|days?)\b", re.IGNORECASE)
_MINUTES = re.compile(r"(\d+)(?: to (\d+))? minutes?\b", re.IGNORECASE)
_FOR_SO_LONG = re.compile(r"\b(?:[\w-]+ )?[\w-]+ (?:minutes?|hours?|days?)\b", re.IGNORECASE)  # In digits or in words.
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
        if {"payment_id", "amount_usd", "status"} <= found.keys() and found.get("recipient_name"):
            state.paid[str(found["payment_id"])] = state.it = found
            state.it_at = len(state.caller_turns)
        for key, value in found.items():
            if key == "payments":
                state.paid.update({one["payment_id"]: one for one in value})
                state.it, state.it_at = value[0] if value else None, len(state.caller_turns)  # The first one is what they mostly ask about.
            elif key != "left_today_usd":  # Neither is a figure for anything else: `_whats_left`, `_part_by_part`.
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
    state.paid.clear()
    state.ways.clear()
    state.rates.clear()
    state.over, state.many_paid, state.left_seen = 0.0, 0, None
    state.arrives = None
    state.people.clear()
    state.it, state.about, state.warning = None, None, ((), "")


def _close(one: float, other: float) -> bool:
    return abs(one - other) < 0.006


def _claimed(text: str) -> list[float]:
    """The numbers that say something. "The three of them" doesn't, nor the hundred in "99 times in 100"."""
    text = _IN_A_HUNDRED.sub(" ", text)
    for small in reversed(list(_SMALL.finditer(text))):
        money = text[: small.start()].rstrip().endswith("$") or re.match(r"[.,]\d", text[small.end() :])
        if not money and not _UNIT.match(text[small.end() :]) and not re.search(r"[\d.,]$", text[: small.start()]):
            text = f"{text[: small.start()]}some{text[small.end() :]}"
    return [float(number) for number in extract_numbers(text)]


def _all_known(state: CallState, text: str) -> bool:
    claims = state.guard.claims
    known = [*state.figures, *claims.caller_said, *claims.quoted]
    if _CENTS.search(text):
        known += [100 * number for number in known]
    if _STABLE.search(text):
        known.append(1.0)  # "A stablecoin tries to stay worth a dollar."
    numbers = _claimed(text)
    if _SAVES.search(text):
        known += [abs(one - other) for one in state.fees for other in state.fees]
        if re.search(r"\b(?:about|around|roughly|almost|nearly)\b", text, re.IGNORECASE):
            known += [round(number) for number in known]
    if not all(any(_close(number, one) for one in known) for number in numbers):
        return False
    if any(float(time) not in state.minutes for found in _MINUTES.findall(text) for time in found if time):
        return False
    # "The fee is $250": a true number, but no fee. "That comes to $252.40 with the fee."
    sums = [one + fee for one in (*claims.caller_said, *claims.quoted) for fee in state.fees] if _WITH_THE_FEE.search(text) else []
    return not (_FEE.search(text) and numbers) or any(_close(number, one) for number in numbers for one in (*state.fees, *sums))


def left_today(state: CallState) -> float | None:
    """What they can still send today, as the account has it now. None: nobody is verified, or a person has to look at the account first."""
    policy = state.policy
    if not policy.verified or not policy.customer or policy.operator_note():
        return None
    now = policy.crm.get_customer(policy.customer["customer_id"]) or policy.customer  # Another call may have spent some.
    return max(0.0, float(now["daily_remaining_usd"]))


def _whats_left(state: CallState, text: str) -> bool:
    """"$6,000 is too much, you can still send $4,800 today." The one figure is what's left, and any other is known too."""
    left, numbers, claims = left_today(state), _claimed(_FOR_SO_LONG.sub(" ", text)), state.guard.claims
    if left is None or not _LEFT.search(text) or _PER.search(text) or _LIKE_A_BALANCE.search(text) or not any(abs(number - left) < 0.01 for number in numbers):
        return False
    known = (left, *claims.caller_said, *claims.quoted, *(one["amount_usd"] for one in state.paid.values()))
    return all(any(abs(number - one) < 0.01 for one in known) for number in numbers)


def _only_whats_left(state: CallState, claims: Any, part: str) -> bool:
    """Not "You can send $4,800 today for free": what else is in it has to be so as well. To whom is theirs to say."""
    if not _whats_left(state, part) or _NOT_LEFT.search(part):
        return False
    rest = re.sub(r"\$?(\d[\d,]*(?:\.\d+)?)(?: dollars)?", lambda sum_: "some" if float(sum_[1].replace(",", "")) == left_today(state) else sum_[0], part)
    return not claims.problem(_WHOM.sub("", re.sub(r"\b(?:left|remaining)\b", "open", rest)))


def _named(payments: list[dict[str, Any]], text: str, waits: Any = None, about: list[dict[str, Any]] | None = None, places: bool = True) -> list[dict[str, Any]] | None:
    """Which of their payments the words are about, by number, name and amount, and by country where he says that. None: they name none of them. While a transfer `waits` for a yes,
    a name alone doesn't either if that one goes to the same person, or if it's told where "it" goes, unless he was just speaking of hers."""
    words, numbers = text.lower(), _claimed(_FOR_SO_LONG.sub(" ", text))
    by_name = [one for one in payments if any(re.search(rf"\b{re.escape(name)}\b", words) for name in one["recipient_name"].lower().split())]
    ways = [way for way in (
        [one for one in payments if one["payment_id"].lower().removeprefix("pay-") in words],
        [one for one in payments if any(_close(number, one["amount_usd"]) for number in numbers)],
    ) if way]
    if waits and not ways and by_name and not any(one in by_name for one in about or []):
        same = any(set(one["recipient_name"].lower().split()) & set(waits.recipient_name.lower().split()) for one in by_name)
        if same or _IT.match(text) or _NEXT_ONE.search(text) and not _where(text):
            return None
    if places and not (waits or by_name or ways):  # "The one to India has arrived."
        by_name = [one for one in payments if one.get("destination_name") in countries.places(text)]
    ways += [by_name] if by_name else []
    return [one for one in payments if all(one in way for way in ways)] if ways else None


def _it(state: CallState) -> list[dict[str, Any]] | None:
    """What "it" is, if he doesn't say: the last one he has sent or looked up. None: since then they want something new sent, and "it's sent" would
    be about that."""
    if any(_A_WISH.search(line) for line in state.caller_turns[state.it_at :]):
        return None
    if state.it_at and "transfer_id" not in (state.it or {}) and _SEND_THIS.search(state.caller_turns[state.it_at - 1]):
        return None  # He looked the old ones up while they wanted it.
    return [state.it] if state.it else list(state.paid.values())


def _gone(text: str) -> bool:
    return any(says.search(text) for says in (_ARRIVED, _UNDER_WAY, _ENDED))


def _where(text: str) -> bool:
    """Whether it says where a payment is."""
    return _gone(text) or bool(_NEVER_SENT.search(text))


def _none_gone(claims: Any) -> Any:
    """The guard as it is for a transfer that waits for a yes. What was sent before says nothing about that one."""
    claims = copy.deepcopy(claims)
    claims.payment_status, claims.payment_id, claims.payment_facts, claims.transfer_confirmed, claims.sent_last = None, "", [], False, False
    return claims


def _part_by_part(state: CallState, text: str) -> bool:
    """"Your $180 to Maria is on its way, and the $90 to Priya has arrived." The guard knows one payment at a time, so each part is held against
    the one that it names, or that was named just before. "It" is what they asked about, or the last one he has sent or looked up. While a
    transfer waits for a yes it's that one, and that hasn't gone anywhere."""
    waits, paid = state.policy.prepared, list(state.paid.values())
    about = None if waits else state.about or _named(paid, state.guard.claims.last_heard, places=False) or _it(state)
    claims = _none_gone(state.guard.claims) if about is None else state.guard.claims
    parts = [part for part in _PARTS.split(_IF_YOU_MEAN.sub("", text)) if re.search(r"[^\W_]", part)]
    for at, part in enumerate(parts):
        if waits and at and _SO_IS_THIS.search(part) and _gone(parts[at - 1]):
            return False  # "Maria's is on its way, and this one is too."
        if _ONCE.match(part):
            return _on_condition(claims, about, waits, ", ".join(parts[at:]))
        if _only_whats_left(state, claims, part):
            continue
        named, every = _named(paid, part, waits, about or state.about), _ALL_OF_THEM.search(part)
        if _NOTHING.match(part) and any(_UNDER_WAY.search(part) if one["status"] != "delivered" else _ARRIVED.search(part) for one in paid) or every and waits and _has_moved(claims, part):
            return False
        if named is not None or every:
            about = paid if named is None else named
        elif waits and _THE_FIRST.search(part):
            about = paid
        elif about and _THE_OTHER.search(part) and len(about) < len(paid):
            about = [one for one in paid if one not in about]
        elif not _where(part) and not claims.problem(part):
            continue
        elif waits and (_NEXT_ONE.search(part) or _NEVER_SENT.search(part) or _claimed(_FOR_SO_LONG.sub(" ", part))):
            about = None  # "Maria's is on its way, and this one waits for your yes."
        if about is None:
            if _has_moved(claims, part):
                return False
            continue
        fits = [one for one in about if _is_so(claims, one, part)]
        if len(fits) < (len(paid) if every else 1):
            return False
        about = fits
    return True


def _has_moved(claims: Any, part: str) -> bool:
    """What can't be said of the one that waits for a yes."""
    wrong = claims.problem(part)
    if wrong and "arrival time" in wrong[0] and _NEITHER.search(part):  # "Neither has arrived yet."
        wrong = None
    return bool(wrong) or _gone(part) and not _NOT_SO_FAR.search(part)


def _on_condition(claims: Any, about: list[dict[str, Any]] | None, waits: Any, text: str) -> bool:
    """"Once it is sent, Maria has it in about 12 minutes." It isn't so yet, but how long that takes and who gets it has to be."""
    text = _ONCE_THERE.sub("Once it is sent,", text)
    if about is None:
        return not claims.problem(text) and (not waits or set(_TO_WHOM.findall(text)) <= {*waits.recipient_name.split(), *" ".join(countries.places(text)).split()})
    for one in about:
        known = copy.deepcopy(claims)
        known.learned(one)
        if not known.problem(text):
            return True
    return False


def _is_so(claims: Any, payment: dict[str, Any], part: str) -> bool:
    status, place, places = payment["status"], str(payment.get("destination_name") or ""), countries.places(part)
    arrived = _ARRIVED.search(part) or _ENDED.search(part) and status in ("in_transit", "submitted")
    if _CAME_BACK.search(part) or _NEVER_SENT.search(part) or (_UNDER_WAY.search(part) or _TO_COME.search(part) if status == "delivered" else arrived and not _NOT_SO_FAR.search(part)):
        return False
    if not set(_TO_WHOM.findall(part)) <= {*payment["recipient_name"].split(), *" ".join(places).split()} or place and set(places) - {place}:
        return False
    its = [float(payment[key]) for key in ("amount_usd", "fee_usd", "receive_amount", "coin_amount") if payment.get(key) is not None]
    if not all(any(_close(number, one) for one in its) for number in _claimed(_FOR_SO_LONG.sub(" ", _ITS_NUMBER.sub(" ", part)))):
        return False
    claims = copy.deepcopy(claims)
    claims.transfer_confirmed = claims.transfer_confirmed or status in ("confirmed", "submitted")
    claims.learned(payment)
    wrong = claims.problem(part) or claims.problem(f"it {part}")
    if wrong and "was sent before" in wrong[0] and status != "delivered" and _ON_ITS_WAY.search(part) and not _THERE.search(part):  # "She'll have it in about 12 minutes."
        if any(time != payment.get("eta_minutes") for time in _claimed(" ".join(_FOR_SO_LONG.findall(part)))):
            return False
        wrong = claims.problem(_WILL_HAVE.sub(" gets", part))
        return not wrong or "was sent before" in wrong[0]
    if wrong and "arrival time" in wrong[0] and status != "delivered":  # "Not yet, give it a few minutes."
        return not _claimed(part) and not _SOON.search(part) and bool(_UNDER_WAY.search(part) or not _THERE.search(part))
    return not wrong


def problem(state: CallState, sentence: str) -> tuple[str, str] | None:
    prepared, paid = state.policy.prepared, state.paid
    claims = _none_gone(state.guard.claims) if paid and (prepared or _it(state) is None) else state.guard.claims
    if prepared and sentence.strip() in (*sentences(prepared.readback), *sentences(state.warning[1])):
        return None
    if from_one_to_the_other := currencies.from_one_to_the_other(sentence):
        return from_one_to_the_other, FIXED_LINE
    wrong_of_metal, sentence = metals.claim(state, sentence)
    if wrong_of_metal or not sentence:
        return (wrong_of_metal, FIXED_LINE) if wrong_of_metal else None
    wrong_of_money, sentence = currencies.claim(state, sentence)
    if wrong_of_money or not sentence:
        return (wrong_of_money, FIXED_LINE) if wrong_of_money else None
    text = _GET_IT_SENT.sub(r"\1 send \2", _DOLLARS_AND.sub(r"$\1.\2", sentence.replace("\u2019", "'")))
    text = lead_facts.without_idioms(_QUARTER_HOUR.sub("15 minutes", _HALF_HOUR.sub("30 minutes", text)))
    if not state.policy.verified and lead_before.makes_it_up(text, state.caller_turns[state.policy.known_since :], bool(state.policy.verify_failures)):
        return "spoke of an account before he knew whose it is", FIXED_LINE
    text = lead_facts.without_small_talk(state, text)
    if untrue := lead_facts.untrue(state, text):
        return untrue, FIXED_LINE
    text = lead_facts.worked_out(state, text)
    text = _A_DOLLAR.sub("$1.00", text)
    text = _MORE_MINUTES.sub(r"\1 \2", _QUARTER_HOUR.sub("15 minutes", _HALF_HOUR.sub("30 minutes", text)))
    text = _AND_THEN.sub(lambda said: f"{said[1]}{said[3]} in {said[2].lower()}{said[4]}", _BLOCKS.sub(r"\1again and again", text))
    wrong = claims.problem(text)
    if not prepared and claims.transfer_confirmed and _UNDONE.search(text):
        return "said that what was sent is stopped", FIXED_LINE
    if (often := _SO_OFTEN.search(text)) and not all(any(_close(number, one) for one in state.figures) for number in extract_numbers(often[1])):
        return "said how reliable it is, and no tool gave that", FIXED_LINE
    if _MOST.search(text) and _claimed(text) and not _SOME_TIME.search(text) and not _whats_left(state, text):
        return "said a limit that no tool gave", FIXED_LINE
    if (paid or prepared) and not text.endswith("?") and _where(text) and not _HOW_IT_WORKS.search(text) and (not wrong or _BY_PARTS.search(wrong[0])):
        # "Has Priya got hers?" "Not yet." It's there, and that's the last word on it.
        return None if _part_by_part(state, text) else wrong or ("said a transfer status that does not match this call", FIXED_LINE)
    if not wrong and not state.policy.verified and _GOOD_FOR_IT.search(text):
        return "spoke of an account before he knew whose it is", FIXED_LINE
    if not wrong:
        return None
    why = wrong[0]
    if "account before" in why and lead_before.only_offers(text):
        return None  # "I can look into your payments once I know who you are."
    if _BY_PARTS.search(why) and (paid or _whats_left(state, text)) and _part_by_part(state, text):
        return None
    if "advice" in why:
        return wrong if _MONEY_ADVICE.search(text) or not _all_known(state, text) else None
    if "account before" in why and _ASKS_FOR_THE_TWO.search(text) and not _claimed(text):
        return None  # "I'd need the last four digits of the phone on that account."
    if "country" in why and not (prepared or claims.transfer_confirmed) and _all_known(state, text):
        return None  # "I send to Panama, India and a few others."
    if "a fee that" in why and not _claimed(text) and not _COSTS_NOTHING.search(text):
        return None  # "I compare what each way costs."
    if "recipient" in why:  # "Only English", "Priya comes next". A name matters where he says that money goes there.
        return wrong if _MOVES.search(text) else claims.problem(text.lower()) if _COSTS_NOTHING.search(text) else None  # Behind a name there may be another claim.
    if "was sent before" in why and _HOW_IT_WORKS.search(text) and not (prepared or claims.transfer_confirmed):
        return None  # "A bank transfer goes through two or three banks."
    if "was sent before" in why and state.minutes and not (prepared or paid or claims.transfer_confirmed) and _THERE_IN.search(text) and _all_known(state, text):
        return None  # Of a price: "It's there in about twelve minutes."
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


def checked(state: CallState, text: str, goes_on: bool = False, ours: str = "") -> tuple[list[str], tuple[str, str] | None]:
    """What may be said of it, up to the first sentence that may not, and why. `goes_on`: it's the next sentence of the same answer. `ours`: what
    code itself says of a transfer that has just gone out. That's so, whatever they have asked for since."""
    from app.hermes_runtime import echoes_prompt

    passed: list[str] = []
    state.about = state.about if goes_on else None
    for sentence in sentences(re.sub(r"(?<!\w)[*_]+|[*_]+(?!\w)", "", text).strip()):
        if not re.search(r"[^\W_]", sentence):
            continue
        wrong = None if sentence in sentences(ours) else problem(state, sentence)
        state.about = _named([*state.paid.values()], sentence, state.policy.prepared) or state.about
        if not wrong and echoes_prompt(sentence):
            wrong = ("read out its own workings", FIXED_LINE)
        if wrong:
            return passed, wrong
        passed.append(sentence.strip())
    return passed, None
