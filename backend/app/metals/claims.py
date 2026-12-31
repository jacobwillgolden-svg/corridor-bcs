"""What he says about gold and silver in his own words, held against what code knows: weights, prices, what they hold, and whether it's done.

What is right is taken out of the sentence, and the guard of the desk reads the rest as it always did.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from app.metals import BUY, METALS, NAMES, SELL, ears, is_metal, prices, vault, weights
from app.numbers import scan_money

if TYPE_CHECKING:
    from app.calls import CallState

_I = re.IGNORECASE
_ABOUT = re.compile(r"\b(?:about|around|roughly|almost|nearly|just (?:under|over)|a little (?:under|over|more|less)|some|close to)\b", _I)
_NOT_SO = re.compile(r"\b(?:not|never|nobody|no one|can't|cannot|couldn't|won't|don't|doesn't|isn't|aren't|hasn't|haven't|wouldn't|whether|if|once|when|until|before|as soon as|after|yet|unless|will|would|i'd|you'd|'ll|to (?:buy|sell|have))\b|n't\b|'ll\b", _I)
_BEFORE_IT = re.compile(r"\b(?:can't|cannot|couldn't|don't|won't|not|never|whether|nobody|no one|if|wouldn't)\b|n't\b", _I)
_DID = re.compile(
    r"\b(?:i|you|we)(?:'ve| have)?(?: just| now| already)? (?P<did>bought|sold|purchased)\b|\b(?P<done>bought|sold)(?: for you| it| that)?\W*(?:$|,)|\b(?:it|that|this|they|gold|silver|grams?|ounces?|kilograms?)(?:'s| is| are|'re| has been| have been)(?: now| all| already)* (?:(?P<past>bought|sold)|yours|"
    r"on your account|in your (?:account|balance)|done|settled|through)\b|\b(?:is|are) (?:now )?yours\b|\b(?:trade|purchase|sale)(?:'s| is| has)(?: been)? (?:done|made|through|complete\w*|settled)\b|\bthe dollars are in\b|^\W*(?:(?:okay|ok|and|there|right)\W+)*(?:all )?done\b(?! (?:deal|with))", _I
)
_GOT = re.compile(r"\b(?:you|i)(?: just| now| already)? (?:got|received|picked up|took)\b", _I)  # Not "you've got", which is what they have.
_ADVISES = re.compile(
    r"\b(?:good|great|right|perfect|ideal|bad|wrong|smart|wise|excellent|safe) (?:time|moment|choice|buy|move|investment|bet|day|idea|price|decision)\b|\bsafe[- ]haven\b|\bhold(?:s|ing)? (?:its|their) value\b|\b(?:hedge|protect\w*) against\b|\b(?:bargain|undervalued|overvalued|overpriced)\b|\b(?:cheap|expensive|low|high) (?:right )?now\b|"
    r"\b(?:will|going to|likely to|expected to|bound to|set to|about to|tends? to|always|probably) (?:\w+ )?(?:go(?:es)? (?:up|down)|ris\w+|rises?|falls?|climbs?|drops?|recovers?|doubles?|keeps? (?:rising|falling|going))\b|\byou (?:should|ought to|might want to|could do worse than to|had better|want to) (?:\w+ )?(?:buy|sell|hold|wait|keep|diversif\w+)\b|"
    r"\bi(?:'d| would) (?:\w+ )?(?:buy|sell|hold|wait|keep|get)\b|\b(?:last chance|don't miss|before it's too late|act now|while (?:it|the price) (?:lasts|is low))\b|\b(?:never|can't|won't) (?:lose|go wrong)\b|"
    r"\b(?:cheap|expensive|low|high|strong|weak) (?:at the moment|today|these days|lately|this (?:week|month|year))\b|\bsafest\b|\bfor what you paid\b|\bbeats? (?:bitcoin|cash|the dollar|stocks|any)\b|\b(?:most|many|lots of|smart) (?:people|callers|customers) (?:buy|sell|hold)\b|\bin times like (?:this|these)\b|"
    rf"^\W*(?:(?:trust me|just|really|honestly|go on|please|come on)\W+)*(?:buy|sell|hold on to|keep) (?:the |some |more |your )?{ears._METAL}\b", _I
)
_PRICE_MOVED = re.compile(  # No tool tells him how a price has moved.
    r"(?:'s| is| are| was| were| has| have|'ve)(?: been)?(?: \w+)? (?:up|down|higher|lower|climbing|rising|falling|dropping|going (?:up|down))\b(?! to\b)|\bwent (?:up|down)\b|\b(?:rose|fell|jumped|climbed|dropped|gained|surged|slipped|doubled|tripled)\b", _I
)
_WITH_SOMEBODY = re.compile(rf"\b(?:(?-i:[A-Z][a-z]+)|she|he|they)(?:'s| has| have|'ve)(?: got)? (?:your|the|her|his|their) {ears._METAL}\b|\b(?:your|the) {ears._METAL}\b(?:[^.?!]|\.(?=\d))*\b(?:arriv\w+|on its way|lands?)\b", _I)
_MOVES_IT = re.compile(rf"\b(?:sent|gave|given|brought|(?:send|deliver|ship|mail|post|courier|bring|hand|transfer|swap|trade|wire)\w*)\b(?:[^.?!]|\.(?=\d))*\b(?:gold|silver|metal|bars?|ounces?|grams?)\b|\b(?:gold|silver|metal|bars?)\b(?:[^.?!]|\.(?=\d))*\b(?:delivered|shipped|mailed|sent|picked up|collected)\b", _I)
_KEEPS_IT = re.compile(r"\b(?:vaults?|insured|allocated|segregated|audited|fort knox|zurich|london|refiner\w*|assay\w*|certificate|serial number|physical(?:ly)?|bars? (?:with|in|at)|9{3,4}|carats?|karats?)\b", _I)
_HOLDS = re.compile(r"\byou(?:'ve| have| own| hold| still have| also have|'ve got| have got)\b|\byour (?:gold|silver|metal)\b|\bleft\b|\b(?:on|in) (?:your|the) account\b", _I)
_THEIR_WISH = re.compile(r"\byou(?:'d| would)? (?:want|like|said|asked|mean|meant|need)\b", _I)
_FEE = re.compile(r"\b(?:fees?|charges?|commission)\b", _I)
_NO_FEE = re.compile(r"\b(?:no|without(?: a| any)?|zero|free of|waiv\w+) (?:\w+ )?(?:fees?|charges?|commission)\b|\bfee[- ]free\b", _I)
_COSTS_NOTHING = re.compile(r"\b(?:costs? (?:you )?nothing|(?:is|'s) free|doesn't cost (?:you )?(?:anything|a (?:thing|cent)))\b", _I)
_KEEPING = re.compile(r"\b(?:keep\w*|stor\w+|hold\w*|leav\w+|stay\w*)\b", _I)
_HALF_PERCENT = re.compile(r"\b(?:0\.5|half a|half of one) ?(?:%|percent)", _I)
_A = re.compile(r"\W*(?:dollars? )?(?:a|an|per|each|for (?:a|an|one)|the) (?:troy )?(gram|ounce|oz|kilo|kilogram)\b", _I)
_FOREIGN = "said a weight or a price of metal that no tool gave"


def check(state: CallState, sentence: str) -> tuple[str, str]:
    """Why it can't be said, or nothing, and what is left of it for the other rules. An empty rest: it's code's own sentence, and so."""
    from app.metals.policy import MetalPolicy

    policy = state.policy
    if not isinstance(policy, MetalPolicy):
        return "", sentence
    if sentence.strip() in policy.metal.ours:
        return "", ""
    if _reads_out_the_notes(sentence):
        return "read out its own workings", sentence
    text = ears.plain(" ".join(sentence.replace("\u2019", "'").split()))
    trade = policy.prepared if policy.prepared and is_metal(policy.prepared) else None
    done = policy.confirmed_transfer if policy.confirmed_transfer and is_metal(policy.confirmed_transfer) and not policy.prepared else None
    named, found = ears.metals_in(text), ears.weighed(text)
    asks = text.endswith("?")
    if done and not asks and _only_says_its_done(policy, text, done):
        return "", ""
    if asks and policy.metal.bare is not None and (found or named) and _offers_the_units(policy, text):
        return "", ""  # "Ten grams, ten ounces, or ten dollars' worth?"
    if policy.metal.spoken_of and _KEEPING.search(text) and _COSTS_NOTHING.search(text) and not re.search(r"\bfees?\b", text, _I):
        return "", _COSTS_NOTHING.sub("is fine", text)
    if not (named or found or (trade or done) and _DID.search(text)):
        return "", sentence
    if not asks and not done and found and _GOT.search(text) and not _NOT_SO.search(text):
        return "said a transfer was sent before the state machine confirmed it", sentence
    if not asks and (did := _DID.search(text)) and not _NOT_SO.search(text):
        way = _way(did)
        if not done or way and way != done["kind"] or named and done["metal"] not in named:  # "Your silver is sold", when it was gold.
            return "said a transfer was sent before the state machine confirmed it", sentence
    if not asks and (advice := _ADVISES.search(text)) and not _BEFORE_IT.search(text[: advice.start()]):
        return "gave tax, legal, or investment advice", sentence
    if not asks and named and _PRICE_MOVED.search(text) and not re.search(r"\b(?:whether|if|when|no idea|can't|don't know)\b", text, _I):
        return "said how a price has moved, and no tool gave that", sentence
    if not asks and _WITH_SOMEBODY.search(sentence) and not re.search(r"n't\b|\b(?:not|never|nobody)\b", text, _I):
        return "promised what this desk doesn't do", sentence
    if not asks and (_MOVES_IT.search(text) or _KEEPS_IT.search(text)) and not _NOT_SO.search(text) and not re.search(r"\b(?:stay|only for dollars|for dollars)\b", text, _I):
        return "promised what this desk doesn't do", sentence
    if _NO_FEE.search(text) and not _KEEPING.search(text):
        return "said a fee that does not match the fee on this call", sentence
    if wrong := _weights_wrong(policy, text, found, named):
        return wrong, sentence
    if wrong := _prices_wrong(state, " ".join(sentence.replace("\u2019", "'").split()), named, trade, done):
        return wrong, sentence
    return "", _without(text)


_IS_DONE = re.compile(
    r"\b(?:bought|sold|purchased|done|yours|settled|through|all set|landed|went|gone|paid|added|came|comes?|on (?:your|the) account|in(?:to)? your (?:account|balance))\b", _I
)
_ONLY_THAT = re.compile(
    r"\W*(?:(?:okay|ok|there|there you go|great|good|lovely|right|and|so|then|well|congratulations|with that|that's it|now|already|just|safely|all|it|it's|its|is|are|has|have|been|that|that's|that'll|they|they're|the|your|you|you've|you're|i've|i|we've|we|of|for|to|in|into|on|at|a|an|my|"
    r"metal|dollars?|money|cash|cents|balance|account|bought|sold|purchased|done|yours|settled|through|set|landed|went|gone|paid|added|came|come|comes|out|back|own|now own|own|trade|sale|purchase|every|gram|ounce|troy|worth|after|less|minus|with|fee|plus|total|sits?|sitting|down|up|"
    r"that much)\b\W*)+", _I
)


def _way(did: re.Match[str]) -> str:
    return {"bought": BUY, "purchased": BUY, "sold": SELL}.get((did["did"] or did["done"] or did["past"] or "").lower(), "")


def _only_says_its_done(policy: Any, text: str, done: dict[str, Any]) -> bool:
    """"Sold. $208.95 landed in your balance." In his own words, and with no figure but those of the trade."""
    did = _DID.search(text)
    way = _way(did) if did else ""
    if not _IS_DONE.search(text) or way and way != done["kind"] or any(one != done["metal"] for one in ears.metals_in(text)):
        return False
    if re.search(r"\b(?:balance|dollars|cash|money)\b", text, _I) and done["kind"] == BUY or re.search(r"\byours\b|\bown\b", text, _I) and done["kind"] == SELL:
        return False
    if any(not _alike(one, done["weight"], False) for one in ears.weighed(text)):
        return False
    sums = [done["total_usd"]] if done["kind"] == SELL else [done["total_usd"], done["amount_usd"]]
    figures = [done["fee_usd"]] if _FEE.search(text) else []
    if any(not any(_near(item["value"], one, False) for one in [*sums, *figures]) for item in scan_money(text)):
        return False
    return bool(_ONLY_THAT.fullmatch(_without(text)))


def _offers_the_units(policy: Any, text: str) -> bool:
    """Of the number that they gave without one."""
    many = policy.metal.bare
    likely = {many, many * 1000} if policy.metal.grand else {many}
    return all(one.number in likely for one in ears.weighed(text)) and all(any(abs(item["value"] - float(one)) < 0.006 for one in likely) for item in scan_money(text))


def says_done(state: CallState, said: list[str]) -> bool:
    """He has told them already that it's bought or sold, and code needn't say it once more."""
    done = state.policy.confirmed_transfer
    return bool(done) and is_metal(done) and any(_IS_DONE.search(part) and not _NOT_SO.search(part) for part in said)


def _held(policy: Any) -> dict[str, int]:
    return policy.in_the_vault()


def _weights_wrong(policy: Any, text: str, found: list[ears.Weighed], named: list[str]) -> str:
    held = _held(policy)
    claims_to_have = _HOLDS.search(text) and not _THEIR_WISH.search(text) and not re.search(r"\b(?:if|once|when|after|then|would|'ll|will)\b", text, _I)
    if claims_to_have and not policy.verified and (found or named) and not text.endswith("?"):
        return "spoke of an account before he knew whose it is"
    if claims_to_have and not found and named and not text.endswith("?") and re.search(r"\b(?:no|don't have (?:any|a)|haven't (?:any|got any))\b", text, _I) and any(held.get(one) for one in named):
        return "said a balance that does not match this account"
    for at, one in enumerate(found):
        rest = text[one.end : found[at + 1].start if at + 1 < len(found) else len(text)]
        whose = (ears.metals_in(rest) or named[-1:] or [""])[0]
        if one.number == 1 and not claims_to_have:
            continue  # "A gram is $115." "One troy ounce is 31.1 grams."
        about = bool(_ABOUT.search(text[: one.start][-24:]))
        if claims_to_have:
            likely = [held[whose]] if whose else list(held.values())
            likely += _around(policy, held, whose)
            if not any(_alike(one, weight, about) for weight in likely):
                return "said a balance that does not match this account"
        elif not any(_alike(one, weight, about) for weight in _known(policy, held, whose)):
            return _FOREIGN
    return ""


def _around(policy: Any, held: dict[str, int], whose: str) -> list[int]:
    """What they have just bought is on their account too."""
    done = policy.confirmed_transfer if policy.confirmed_transfer and is_metal(policy.confirmed_transfer) else None
    return [done["weight"]] if done and done["kind"] == BUY and whose in ("", done["metal"]) and held.get(done["metal"]) else []


def _known(policy: Any, held: dict[str, int], whose: str) -> list[int]:
    desk = policy.metal
    found = [weights.OUNCE, weights.KILO, *desk.told_weights]
    found += [weight for number, unit in desk.said_weights if number > 0 and (weight := weights.weigh(weights.to_a_thousandth(number), unit))]
    trades = [policy.prepared if policy.prepared and is_metal(policy.prepared) else None, policy.current_quote if is_metal(policy.current_quote or {}) else None, policy.confirmed_transfer if is_metal(policy.confirmed_transfer or {}) else None]
    for trade in filter(None, trades):
        weight, metal = (trade["weight"], trade["metal"]) if isinstance(trade, dict) else (trade.weight, trade.metal)
        found += [weight, held.get(metal, 0) + weight, abs(held.get(metal, 0) - weight)]
    found += [weight for metal, weight in held.items() if whose in ("", metal)]
    found += [weight for metal, (weight, _) in vault.USUAL.get(str((policy.customer or {}).get("customer_id")), {}).items() if whose in ("", metal)]
    return [weight for weight in found if weight]


def _alike(one: ears.Weighed, weight: int, about: bool) -> bool:
    """The same weight, in whatever unit he says it, to as many figures as he gives."""
    if one.number <= 0:
        return False
    real = Decimal(weight) / weights.UNITS[one.unit]
    places = min(9, max(0, -int(one.number.as_tuple().exponent)))
    if real.quantize(Decimal(1).scaleb(-places)) == one.number.quantize(Decimal(1).scaleb(-places)) and (places or about or real == one.number or real >= 10):
        return True
    return about and abs(real - one.number) <= real * Decimal("0.05")


def _prices_wrong(state: CallState, text: str, named: list[str], trade: Any, done: Any) -> str:
    claims = state.guard.claims
    metals = [named[0]] if len(set(named)) == 1 else list(METALS)
    now = {metal: prices.get_prices().quote(metal) for metal in metals}
    each = {unit: [prices.a_unit(metal, unit, now[metal]) / 100 for metal in metals] for unit in weights.UNITS}
    figures = [vars(one) if not isinstance(one, dict) else one for one in (trade, done, state.policy.current_quote if is_metal(state.policy.current_quote or {}) else None) if one]
    for one in figures:
        each[one["unit"]].append(one["price_usd"])
    sums = [one[key] for one in figures for key in ("amount_usd", "total_usd")]
    fees = [one["fee_usd"] for one in figures]
    heard = [*claims.caller_said, *(cents / 100 for cents in state.policy.metal.said_cents), *state.figures]  # type: ignore[attr-defined]
    held = _held(state.policy)
    worth = [prices.worth(weight, "g", prices.a_unit(metal, "g", now[metal])) / 100 for metal, weight in held.items() if metal in now]
    balance = [value for value in ((state.policy.customer or {}).get("balances") or {}, ) if value and state.policy.verified]
    dollars = [float((state.policy.crm.get_customer(state.policy.customer["customer_id"]) or {}).get("balances", {}).get("USD", 0.0))] if balance else []  # type: ignore[index]
    for item in scan_money(text):
        value, about = item["value"], bool(_ABOUT.search(text[: item["start"]][-24:]))
        unit = _A.match(text[item["end"] :])
        if unit:
            if not any(_near(value, one, about) for one in each[ears.unit_of(unit[1])]):
                return _FOREIGN
        elif re.search(rf"{_FEE.pattern}(?: is| of|'s| comes to| will be| would be)?(?: only| just)? \W*$", text[: item["start"]], _I) or re.match(r"[\s-]*(?:dollar )?(?:fee|charge)\b", text[item["end"] :], _I):
            if not any(_near(value, one, about) for one in [*fees, *state.fees]):
                return "said a fee that does not match the fee on this call"
        elif not any(_near(value, one, about) for one in [*sums, *fees, *heard, *worth, *dollars, *(one for many in each.values() for one in many)]):
            return _FOREIGN
    return ""


def _near(value: float, one: float, about: bool) -> bool:
    return abs(value - one) < 0.006 or about and abs(value - one) <= one * 0.02 or value == round(one) and value >= 100


def _without(text: str) -> str:
    """The sentence with its metal taken out: "You have that of it, and that of it." What else it claims is for the other rules."""
    for one in reversed(ears.weighed(text)):
        text = f"{text[: one.start]}that much{text[one.end :]}"
    for item in reversed(scan_money(text)):
        start = item["start"] - (text[: item["start"]].endswith("$"))
        text = f"{text[:start]}that much {text[item['end'] :].lstrip()}"
    text = _HALF_PERCENT.sub("a part", text)
    return " ".join(re.sub(rf"\b(?:{'|'.join(NAMES.values())})\b", "metal", text, flags=_I).split())


def _reads_out_the_notes(sentence: str) -> bool:
    from app.hermes_runtime import _runs
    from app.metals.lead import BRIEF

    return bool(_runs(sentence) & _runs(BRIEF))


_FIGURES = re.compile(r"\d[\d,]*(?:\.\d+)?")


def says_it_too(sentence: str, prepared: Any) -> bool:
    """"That's $1,157 for 10 grams of gold." The read-back comes right after it, and says the same."""
    figures = set(_FIGURES.findall(sentence))
    return bool(figures) and figures <= set(_FIGURES.findall(prepared.readback)) and not sentence.rstrip().endswith("?")
