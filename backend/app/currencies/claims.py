"""What he says about foreign money in his own words, held against what code knows: sums, rates, what they hold, and whether it's done.

What is right is taken out of the sentence, and the guard of the desk reads the rest as it always did. What a transfer in dollars pays out is that guard's business.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from app.currencies import SENDS, ears, is_money, rates, words
from app.currencies.ears import MARK, OTHER, Mention
from app.currencies.money import ALL, DOLLARS, FAMILIES, PESOS, USD, one
from app.metals.claims import _ABOUT, _ADVISES, _BEFORE_IT, _FEE, _HALF_PERCENT, _IS_DONE, _KEEPING, _NOT_SO, _ONLY_THAT, _PRICE_MOVED, _THEIR_WISH
from app.numbers import scan_money

if TYPE_CHECKING:
    from app.calls import CallState

_I = re.IGNORECASE
_DID = re.compile(
    rf"\b(?:i|you|we)(?:'ve| have)?(?: just| now| already)? (?P<did>exchanged|changed|converted|swapped|bought|sold|sent|wired|paid|transferred|turned)\b|\b(?:exchanged|converted|swapped|changed)(?: over)?(?: for you| it| that)?\W*(?:$|,)|"
    rf"\b(?:it|that|this|they|{MARK})(?:'s| is| are|'re| has been| have been)(?: now| all| already)* (?:exchanged|changed|converted|swapped|sent|bought|sold|yours|on your account|in your (?:account|balance)|on (?:its|their) way|done|settled|through)\b|"
    rf"\b(?:exchange|trade|change|swap)(?:'s| is| has)(?: been)? (?:done|made|through|complete\w*|settled)\b|\bthe {MARK} are in\b|^\W*(?:(?:okay|ok|and|there|right)\W+)*(?:all )?done\b(?! (?:deal|with))", _I
)
_GOT = re.compile(r"\b(?:you|i)(?: just| now| already)? (?:got|received|picked up)\b", _I)
_HOLDS = re.compile(rf"\byou(?:'ve| have| own| hold| still have| also have|'ve got| have got)\b|\byour (?:\d[\d,.]* )?{MARK}|\bleft\b|\b(?:on|in) (?:your|the) (?:account|balance)\b", _I)
_CAME_IN = re.compile(r"\b(?:more|new|extra|fresh|now yours|got|for (?:that|it|your|those))\b", _I)  # "You have 258 euros" isn't so with 640 there before, and "you've got 258 euros more" is.
_NOT_YET = re.compile(r"\b(?:if|once|when|after|then|would|'ll|will|could|can)\b", _I)
_ADVICE = re.compile(
    rf"\b(?:strong|weak|cheap|expensive|high|low|good|great) (?:right now|now|at the moment|today|these days|lately|this (?:week|month|year))\b|\b(?:good|great|right|perfect|best|bad) (?:time|moment|day|rate|deal|bet)\b|\bi(?:'d| would) (?:\w+ )?(?:buy|sell|hold|wait|keep|change|exchange|go for|pick)\b|"
    rf"\byou (?:should|ought to|might want to|had better|want to) (?:\w+ )?(?:buy|sell|hold|wait|keep|change|exchange)\b|\b{MARK} (?:is|are|'s) (?:\w+ )?(?:strong|weak|safe|stable|cheap|expensive|undervalued|overvalued|the safest|a safe \w+)\b|\bsaf(?:e|est) (?:haven|currency|place)\b|"
    rf"\b(?:always|never|probably|likely|sure to|bound to|going to|will) (?:\w+ )?(?:go up|go down|rise|fall|strengthen|weaken|hold|recover|drop|climb)\b", _I
)
_CASH = re.compile(r"\b(?:cash|banknotes?|notes|atm|withdraw\w*|deliver\w*|pick(?:ed)? (?:it|them) up|by (?:mail|post)|(?:your|a|the) card)\b", _I)
_INTEREST = re.compile(r"\b(?:earns?|interest|yield|insured|guaranteed|fdic|vault)\b", _I)
_NO_FEE = re.compile(r"\b(?:no|without(?: a| any)?|zero|free of|waiv\w+) (?:\w+ )?(?:fees?|charges?|commission)\b|\bfee[- ]free\b|\b(?:costs? (?:you )?nothing|(?:is|'s) free|doesn't cost (?:you )?(?:anything|a (?:thing|cent)))\b", _I)
_EXCHANGE_FEE = re.compile(r"\b(?:no|without(?: an?| any)?|zero) exchange(?: fees?| charge| cost)?(?: and no (?:exchange )?fees?)?\b|\bnothing (?:to|gets|is) exchanged?\b", _I)
_AND_NO_OTHER = r"(?:(?!\band\b)[^.?!,;])"  # Within one deed: "you've sold the gold and bought euros" are two.
_METAL_FOR_IT = re.compile(  # "I've changed your gold into euros." From the one to the other it always goes by way of dollars, so nobody has ever done that here.
    rf"\b(?:exchanged|changed|converted|swapped|turned|sold|traded)\b{_AND_NO_OTHER}{{0,40}}\b(?:gold|silver)\b{_AND_NO_OTHER}{{0,16}}\b(?:into|for|to)\b{_AND_NO_OTHER}{{0,24}}{MARK}|"
    rf"\b(?:exchanged|changed|converted|swapped|turned|sold|traded)\b{_AND_NO_OTHER}{{0,40}}{MARK}{_AND_NO_OTHER}{{0,16}}\b(?:into|for|to)\b{_AND_NO_OTHER}{{0,24}}\b(?:gold|silver)\b|"
    rf"\b(?:bought|purchased|got)\b{_AND_NO_OTHER}{{0,40}}\b(?:gold|silver)\b{_AND_NO_OTHER}{{0,16}}\b(?:with|for|from|out of)\b{_AND_NO_OTHER}{{0,16}}{MARK}", _I
)
_FOREIGN = "said a sum or a rate of foreign money that no tool gave"
_BALANCE = "said a balance that does not match this account"
_SENT = "said a transfer was sent before the state machine confirmed it"


def from_one_to_the_other(sentence: str) -> str:
    """Why it can't be said that gold has become euros, or euros gold."""
    text = ears.plain(sentence)
    return _SENT if not text.endswith("?") and _METAL_FOR_IT.search(text) and not _NOT_SO.search(text) else ""


def check(state: CallState, sentence: str) -> tuple[str, str]:
    """Why it can't be said, or nothing, and what is left of it for the other rules. An empty rest: it's code's own sentence, and so."""
    from app.currencies.policy import MoneyRules
    from app.guard import sentences

    policy = state.policy
    if not isinstance(policy, MoneyRules):
        return "", sentence
    if sentence.strip() in policy.money.ours:
        return "", ""
    if policy.prepared and sentence.strip() in sentences(policy.prepared.readback):
        return "", sentence
    if _reads_out_the_notes(sentence):
        return "read out its own workings", sentence
    text = ears.plain(sentence)
    trade = policy.prepared if policy.prepared and is_money(policy.prepared) else None
    done = policy.confirmed_transfer if is_money(policy.confirmed_transfer or {}) and not policy.prepared else None
    named = ears.mentions(text)
    foreign = [each for each in named if each.code not in (DOLLARS, USD, OTHER)]
    asks, all_done = text.endswith("?"), _done_here(state)
    if done and not asks and _only_says_its_done(policy, text, done, named):
        return "", ""
    if asks and _offers_a_choice(policy, named):
        return "", ""  # "300 dollars, or 300 euros?" "Mexican or Colombian pesos?"
    if not (foreign or (trade or done) and _DID.search(text)):
        return "", sentence
    if not asks and not done and foreign and _GOT.search(text) and any(each.number is not None for each in foreign) and not _NOT_SO.search(text):
        return _SENT, sentence
    if why := from_one_to_the_other(text):
        return why, sentence
    if not asks and (did := _DID.search(text)) and not _NOT_SO.search(text) and not (_has_been_done(state, did[0], foreign, text) or _of_a_transfer(state, foreign)):
        return _SENT, sentence
    if not asks and (advice := _ADVICE.search(text) or _ADVISES.search(text)) and not _BEFORE_IT.search(text[: advice.start()]):
        return "gave tax, legal, or investment advice", sentence
    if not asks and foreign and _PRICE_MOVED.search(text) and not re.search(r"\b(?:whether|if|when|no idea|can't|don't know)\b", text, _I):
        return "said how a price has moved, and no tool gave that", sentence
    if not asks and foreign and (_CASH.search(text) or _INTEREST.search(text)) and not re.search(r"n't\b|\b(?:no|not|never|nobody|can't|cannot|without|neither)\b", text, _I):
        return "promised what this desk doesn't do", sentence
    if _NO_FEE.search(text) and not _KEEPING.search(text) and not _is_free(trade or done, text):
        return "said a fee that does not match the fee on this call", sentence
    if (_of_a_transfer(state, foreign, not (trade or done)) or _SOMEBODY_GETS.search(text) and not _sends_it(trade or done)) and not _HOLDS.search(text):
        return "", sentence  # What somebody receives. The other guard knows that sum.
    if wrong := _sums_wrong(policy, text, named, trade, all_done):
        return wrong, sentence
    if wrong := _dollars_wrong(state, sentence, trade, all_done):
        return wrong, sentence
    if foreign and (wrong := _alone_wrong(state, text, named, trade, all_done)):
        return wrong, sentence
    return "", _without(text)


def _done_here(state: CallState) -> list[dict[str, Any]]:
    """What has been changed or sent on this call, for whoever has the phone now."""
    whose = (state.policy.customer or {}).get("customer_id")
    return [one_ for one_ in state.transfers() if whose and one_["customer_id"] == whose and is_money(one_)]


_WENT_OUT = re.compile(r"\b(?:sent|wired|paid|transferred|on (?:its|their) way)\b", _I)
_WAS_CHANGED = re.compile(r"\b(?:exchanged|changed|converted|swapped|bought|sold|turned)\b", _I)


_CAME = re.compile(rf"\binto (?:\w+ ){{0,2}}?x(\w+)|\bbought\b{_AND_NO_OTHER}{{0,24}}?\bx({MARK[1:]})", _I)
_WENT = re.compile(rf"\bsold\b{_AND_NO_OTHER}{{0,24}}?\bx({MARK[1:]})|\bx({MARK[1:]}) (?:is|are|'re|has been|have been)(?: now| all| already)* sold\b", _I)


def _the_other_way(done: dict[str, Any], text: str) -> bool:
    """"I've changed it into euros", when the euros were sold."""
    codes = {done["gives"], done["gets"]}
    for named, real in ((_CAME, done["gets"]), (_WENT, done["gives"])):
        for one_ in named.finditer(text):
            code = next(filter(None, one_.groups())).upper()
            if _as_one(code.lower() if code in ("DOLLARS", "PESOS") else code, codes) != real:
                return True
    return False


def _has_been_done(state: CallState, did: str, foreign: list[Mention], text: str) -> bool:
    """"I've sent the euros", when euros were only changed: that isn't so. It has to be the same thing that was done, with the same money."""
    for one_ in _done_here(state):
        sends = one_["kind"] == SENDS
        if _WENT_OUT.search(did) and not sends or _WAS_CHANGED.search(did) and sends:
            continue
        codes = {one_["gives"], one_["gets"]}
        if not sends and _the_other_way(one_, text):
            continue
        if all(_as_one(each.code, codes) in codes for each in foreign):
            return True
    return False


def _is_free(trade: Any, text: str) -> bool:
    """"There's no exchange fee", when nothing is exchanged."""
    kind = (trade.get("kind") if isinstance(trade, dict) else trade.kind) if trade else ""
    return bool(_EXCHANGE_FEE.search(text)) and kind in ("", SENDS) and not _NO_FEE.search(_EXCHANGE_FEE.sub(" ", text))


_SOMEBODY_GETS = re.compile(r"\b(?:she|he|they|(?-i:[A-Z][a-z]+))(?:'ll|'d| will| would)? (?:gets?|receives?|be paid|be getting|is paid|are paid|ha(?:s|ve))\b|\bpa(?:id|ys?|ying) (?:it )?out\b|\barriv\w+ (?:as|in)\b|\breach(?:es)? (?:her|him|them)\b", _I)


def _sends_it(trade: Any) -> bool:
    return bool(trade) and (trade.get("kind") if isinstance(trade, dict) else trade.kind) == SENDS


def _of_a_transfer(state: CallState, foreign: list[Mention], looked_up: bool = False) -> bool:
    """A transfer in dollars is about, or its ways were compared, or the rate of a country was looked up, and it's paid out in this money."""
    from app.seed import CORRIDORS

    policy = state.policy
    around = [one_ for one_ in (policy.current_quote, vars(policy.prepared) if policy.prepared else None, policy.confirmed_transfer) if one_ and not is_money(one_)]
    pays = {str(one_.get("receive_currency")) for one_ in around} | (set(state.rates) if state.ways or looked_up else set())
    pays |= {CORRIDORS[one_["corridor_id"]]["receive_currency"] for one_ in around if one_.get("corridor_id") in CORRIDORS}
    return any(each.code in pays or each.code in FAMILIES and pays & set(FAMILIES[each.code]) for each in foreign)


_ONLY_MONEY = re.compile(r"\b(?:exchanged|changed|converted|swapped|switched|turned|over|became|makes|sent|wired|priya|goes|out|you'll|see|got|get|has|new|money|exchange|swap|fresh|hold|holding|safe|sound|to|from|both|account's)\b", _I)


def _only_says_its_done(policy: Any, text: str, done: dict[str, Any], named: list[Mention]) -> bool:
    """"All changed over: 258 euros are yours." In his own words, and with no figure but those of the trade."""
    if done["kind"] == SENDS or not _IS_DONE.search(text) and not re.search(r"\b(?:exchanged|changed|converted|swapped)\b", text, _I) or _ADVICE.search(text) or _FEE.search(text) and _NO_FEE.search(text):
        return False
    if _the_other_way(done, text):
        return False
    codes = {done["gives"], done["gets"]}
    if any(_as_one(each.code, codes) not in codes for each in named):
        return False
    sums = _sums_of(done)
    if any(each.number is not None and not any(_near(each.number, known) for known in sums.get(_as_one(each.code, codes), ())) for each in named):
        return False
    rest = _without(text)
    if re.search(r"\d", rest):
        return False
    return bool(_ONLY_THAT.fullmatch(_ONLY_MONEY.sub(" it ", rest)))


def _as_one(code: str, codes: set[str]) -> str:
    """Which of these an open name means."""
    inside = [each for each in FAMILIES.get(code, ()) if each in codes]
    return inside[0] if len(inside) == 1 else USD if code == DOLLARS else code


def _offers_a_choice(policy: Any, named: list[Mention]) -> bool:
    desk = policy.money
    likely = {desk.number} if desk.number is not None and not desk.of else set()
    if not named or not (likely or desk.at_hand):
        return False
    return all(each.number is None or each.number in likely for each in named) and not any(each.number is None and each.code == OTHER for each in named)


def says_done(state: CallState, said: list[str]) -> bool:
    """He has told them already that it's done, and code needn't say it once more."""
    done = state.policy.confirmed_transfer
    if not is_money(done or {}) or done["kind"] == SENDS:  # type: ignore[index]
        return False
    return any((_IS_DONE.search(part) or re.search(r"\b(?:exchanged|changed|converted|swapped)\b", part, _I)) and not _NOT_SO.search(part) for part in said)


# ---- Sums ----


def _sums_of(trade: Any) -> dict[str, set[Decimal]]:
    """Every sum of a trade that is read out, or done, by its currency."""
    get = trade.get if isinstance(trade, dict) else lambda key: getattr(trade, key)
    fee = Decimal(words.in_cents(get("fee_usd"))) / 100
    found: dict[str, set[Decimal]] = {USD: {fee}}
    for side in ("gives", "gets"):
        if get(side):
            found.setdefault(get(side), set()).add(Decimal(str(get(f"{side}_amount"))))
    if get("gives") == USD:
        found[USD].add(Decimal(str(get("gives_amount"))) + fee)
    elif get("gets") == USD:
        found[USD].add(Decimal(str(get("gets_amount"))) - fee)
    return found


def _known_of(policy: Any, code: str, trade: Any, done: list[Any]) -> set[Decimal]:
    """Every sum of this currency that he may name."""
    desk = policy.money
    found = {Decimal(many) / one(each) for many, each in desk.told if each == code} | {number for number, each in desk.said_sums if each == code or code in FAMILIES.get(each, ())}
    for about in (trade, *done, policy.current_quote if is_money(policy.current_quote or {}) else None):
        if about:
            found |= _sums_of(about).get(code, set())
    held = policy.in_the_purse().get(code)
    if held:
        found.add(Decimal(held) / one(code))
        for about in (trade, policy.current_quote if is_money(policy.current_quote or {}) else None):
            if about:  # "Then you'd have 758 euros."
                found |= {Decimal(held) / one(code) + way * each for each in _sums_of(about).get(code, set()) for way in (1, -1)}
    return found


def _is_rate(text: str, each: Mention, named: list[Mention]) -> bool:
    """"0.86 euros to the dollar", "a euro is $1.16", "a dollar is 0.86 euros": as many of the one for one of the other as there really are."""
    for other in named:
        if other is each:
            continue
        for mine in _which(each.code):
            for theirs in _which(other.code):
                if mine == theirs:
                    continue
                price = rates.between(theirs, mine)
                for_one = Decimal(1) / price.number if price.of == theirs else price.number  # So many of mine for one of theirs.
                many = other.number if other.number is not None else Decimal(1)
                if each.number is not None and many > 0 and _near(each.number, for_one * many, loose=True):
                    return True
                if each.number == 1:
                    return True  # The other one is weighed against it.
    return False


def _which(code: str) -> tuple[str, ...]:
    return (USD,) if code == DOLLARS else FAMILIES[PESOS] if code == PESOS else (code,) if code in ALL else ()


def _is_known(policy: Any, text: str, each: Mention, trade: Any, done: list[Any]) -> bool:
    if each.code == OTHER:
        return False
    about = bool(_ABOUT.search(text[: each.start][-24:]))
    known = set().union(*(_known_of(policy, code, trade, done) for code in _which(each.code)))
    return each.number is not None and any(_near(each.number, value, about) for value in known) or _is_rate(text, each, ears.mentions(text))


def _sums_wrong(policy: Any, text: str, named: list[Mention], trade: Any, done: list[Any]) -> str:
    held = policy.in_the_purse()
    foreign = [each for each in named if each.code not in (DOLLARS, USD, OTHER)]
    claims_to_have = _HOLDS.search(text) and not _THEIR_WISH.search(text) and not _NOT_YET.search(text) and not text.endswith("?")
    if claims_to_have and not policy.verified and foreign:
        return "spoke of an account before he knew whose it is"
    for each in foreign:
        has = [code for code in _which(each.code) if held.get(code)]
        if claims_to_have and each.number is None and has and re.search(r"\b(?:no|don't have (?:any)?|haven't (?:any|got any)|not any)\b[^.?!]{0,12}$", text[: each.start], _I):
            return _BALANCE
        if each.number is None:
            continue
        if _FOR_ONE.match(text[each.end :]) and re.search(r"\bto\s+the\b", text[each.end : each.end + 10]) and not _is_rate(text, each, named):
            return _FOREIGN
        if claims_to_have:
            there = [Decimal(held.get(code, 0)) / one(code) for code in _which(each.code)]
            just = _sums_of(done[-1]).get(each.code, set()) if done and done[-1]["gets"] == each.code and _CAME_IN.search(text) else set()
            of_the_trade = _sums_of(trade).get(each.code, set()) if trade else set()
            if not any(_near(each.number, value, bool(_ABOUT.search(text[: each.start][-24:]))) for value in (*there, *just, *of_the_trade)) and not _is_rate(text, each, named):
                return _BALANCE
        elif not _is_known(policy, text, each, trade, done):
            return _FOREIGN
    if any(each.code == OTHER and each.number is not None for each in named):
        return _FOREIGN
    return ""


_ALONE = re.compile(rf"(?<![\w$.,-])(\d[\d,]*(?:\.\d+)?)(?!\d|[.,]\d)(?!\s?(?:%|percent|minutes?|hours?|days?|times|places|seconds?|of (?:those|the|my)|{MARK}|(?:of )?(?:my |the )?{MARK}))", _I)


_FOR_ONE = re.compile(rf"\W*(?:to|for|per|against|a|an)\s+(?:(?:the|a|an|one|1|every|each)\s+)?{MARK}", _I)  # "0.95 to the dollar" is a rate, whatever else the figure has been.


_STANDS_AT = re.compile(r"(?:\bat|\brate(?: \w+)? (?:is|of)|\btrades?(?: at)?|\bis|\bare|'s|\bworth|\bto|\bfrom|\bhits?|\babout|\baround)\s+$", _I)
_AND_THAT_IS_ALL = re.compile(r"\W*(?:$|\b(?:today|now|right now|at the moment|this|and|but|or|so)\b)", _I)


def _alone_wrong(state: CallState, text: str, named: list[Mention], trade: Any, done: list[Any]) -> str:
    """"The pound's at 0.5 to the dollar." A figure with no currency of its own, in a sentence about foreign money: it's a rate, or one that has been named."""
    policy, codes = state.policy, {code for each in named for code in _which(each.code)}
    pairs = {(one_, other) for one_ in codes for other in codes | {USD} if one_ != other}
    likely = {value for one_, other in pairs for value in (rates.between(one_, other).number, 1 / rates.between(one_, other).number)}
    known = {value for code in codes | {USD} for value in _known_of(policy, code, trade, done)} | {Decimal(str(value)) for value in (*state.guard.claims.caller_said, *state.minutes, *state.fees)}
    for alone in _ALONE.finditer(text):
        if any(each.start <= alone.start() < each.end for each in named):
            continue
        number = Decimal(alone[1].replace(",", ""))
        a_rate = _FOR_ONE.match(text[alone.end() :])
        if not a_rate and not (_STANDS_AT.search(text[: alone.start()]) and _AND_THAT_IS_ALL.match(text[alone.end() :])):
            continue  # "It has been around since 1999."
        if not any(_near(number, value, loose=True) for value in likely) and (a_rate or not any(_near(number, value) for value in known)):
            return _FOREIGN
    return ""


def _dollars_wrong(state: CallState, sentence: str, trade: Any, done: list[Any]) -> str:
    """The dollars in a sentence about foreign money: of the trade, its fee, a rate, or what they hold."""
    policy, text = state.policy, ears.plain(sentence)
    named = ears.mentions(text)
    held = policy.in_the_purse()  # type: ignore[attr-defined]
    for each in named:
        if each.code not in (DOLLARS, USD) or each.number is None:
            continue
        about = bool(_ABOUT.search(text[: each.start][-24:]))
        known = _known_of(policy, USD, trade, done) | {Decimal(held.get(USD, 0)) / 100}
        fee = re.search(rf"{_FEE.pattern}(?: is| of|'s| comes to| will be| would be)?(?: only| just)? \W*$", text[: each.start], _I) or re.match(r"[\s-]*(?:fee|charge)\b", text[each.end :], _I)
        fees = [Decimal(words.in_cents(value)) / 100 for value in [*(one_["fee_usd"] if isinstance(one_, dict) else one_.fee_usd for one_ in (trade, *done) if one_), *state.fees]]
        if fee:
            if not any(_near(each.number, value) for value in fees):
                return "said a fee that does not match the fee on this call"
        elif not (any(_near(each.number, value, about) for value in (*known, *fees, *(Decimal(str(value)) for value in (*state.guard.claims.caller_said, *state.figures)))) or _is_rate(text, each, named)):
            return _FOREIGN
    return ""


def _near(value: Decimal, known: Decimal, about: bool = False, loose: bool = False) -> bool:
    """To as many figures as he gives. `about`: he says that it's roughly so. `loose`: a rate, which nobody says to the fourth place."""
    value, known = Decimal(value), Decimal(known)
    if abs(value - known) < Decimal("0.006"):
        return True
    places = max(0, -int(value.as_tuple().exponent))
    if loose and (abs(value - known) <= known * Decimal("0.006") or places and known < Decimal("0.1") and known.quantize(Decimal(1).scaleb(-places)) == value):
        return True
    return about and abs(value - known) <= known * Decimal("0.03") or value == known.quantize(Decimal(1)) and value >= 100


def _without(text: str) -> str:
    """The sentence with its foreign money taken out: "That's that much for that much." What else it claims is for the other rules."""
    for each in reversed(ears.mentions(text)):
        text = f"{text[: each.start]}{'that much' if each.number is not None else 'money'}{text[each.end :]}"
    for item in reversed(scan_money(text)):
        start = item["start"] - (text[: item["start"]].endswith("$"))
        text = f"{text[:start]}that much {text[item['end'] :].lstrip()}"
    text = _EXCHANGE_FEE.sub("as it is", _HALF_PERCENT.sub("a part", text))
    return " ".join(re.sub(r"\b(?:US|Canadian|Australian|Mexican|Colombian|Swiss|Indian)\b", " ", text).split())


def _reads_out_the_notes(sentence: str) -> bool:
    from app.currencies.lead import BRIEF
    from app.hermes_runtime import _runs

    return bool(_runs(sentence) & _runs(BRIEF))


_FIGURES = re.compile(r"\d[\d,]*(?:\.\d+)?")


def says_it_too(sentence: str, prepared: Any) -> bool:
    """"That's 258 euros for your 300 dollars." The read-back comes right after it, and says the same."""
    figures = set(_FIGURES.findall(sentence))
    return bool(figures) and figures <= set(_FIGURES.findall(prepared.readback)) and not sentence.rstrip().endswith("?")


