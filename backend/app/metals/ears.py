"""What a caller says about gold and silver, and what may only sound like it: "cold", "several", "cell", "ten grand".

It says what was heard and decides nothing. What isn't clear stays open, and he asks: a number without a unit is never taken for grams.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Any

from app import coins, hearing
from app.metals import BUY, GOLD, SELL, SILVER, weights
from app.numbers import extract_money, extract_numbers

_I = re.IGNORECASE
_WORD = (
    r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)"
)
_NUMBER = rf"(?:\d[\d,]*(?:\.\d+)?|{_WORD}(?:(?:[\s-]+(?:and[\s-]+)?|[\s-]+point[\s-]+){_WORD})*)"
_G, _KG, _OZ = r"gram(?:me)?s?|grahams?|gr", r"kilogram(?:me)?s?|kilos?|kgs?", r"ounces?|ozs?|ozt"
_UNIT = rf"(?:(?:troy|fine)[\s-]+)?(?:{_KG}|{_G}|{_OZ})\b(?: troy\b)?"
_METAL = r"(?:gold|silver)"

# ---- What it may have been ----

_AFTER_COLD = r"(?=\W*(?:$|\b(?:please|now|today|for|at|worth|instead|and|or|then|is|price|again|too|as well|thanks?|right)\b))"
_MISHEARD = tuple((re.compile(said, _I), meant) for said, meant in (
    (r"\bannounces? (?=of\b)|\bonce (?=of (?:gold|silver|cold)\b)", "ounce "),
    (rf"(?<=\d )announces\b|(?<=\btroy )announces\b|\b(?<={_WORD[3:7]} )announces\b", "ounces"),
    (r"\bhalf (?:an? )?announce\b", "half an ounce"),
    (r"\bof (?:cold|goaled)\b(?! (?:hard|weather|water|air|feet|calls?|one|beer|drinks?|hands|coffee|turkey))", "of gold"),
    (rf"\b(buy|sell|cell|trade|into|my|in|some|more|the|on|about|much is|what's|what is|not|no|wait|actually|or) cold\b{_AFTER_COLD}", r"\1 gold"),
    (r"\bcold (?=prices?\b)", "gold "),
    (r"\b(of|my|into|much is|what's|what is|not|wait|actually|gold or|gold and|gold,|instead of) several\b(?=\W*(?:$|\b(?:please|now|today|for|at|worth|instead|and|or|then|is|price|thanks?)\b))", r"\1 silver"),
    (r"\b(buy|sell|cell|some|more|the|no) several\b(?=\W*(?:$|\b(?:please|now|today|for|at|instead|price)\b))", r"\1 silver"),
    (r"\b(yes|yeah|yep|sure|ok|okay|please|and|ahead)(\W+)(?:by|bye) (?=(?:it|that|them)\b)", r"\1\2buy "),
    (rf"^(\W*(?:(?:i|i'd|i'll|want|need|like|would|to|please|can|could|you|and|then|let's|me|now|okay|ok|yes|no|wait|actually|so|well|hi|hello)\W+)*)cell(?= (?:(?:my|all|half|some|the|it|that|\$?\d[\d,.]*|{_WORD}|gold|silver|everything)\b|an? ))", r"\1sell"),
    (rf"^(\W*(?:(?:i|i'd|i'll|want|need|like|would|to|please|can|could|you|and|then|let's|me|now|okay|ok|yes|no|wait|actually|so|well|hi|hello)\W+)*)(?:by|bye)(?= (?:me )?(?:some |more |half |an? |\d|{_WORD}\b|gold\b|silver\b)(?:[^.?!]|\.(?=\d))*\b(?:{_METAL}|{_G}|{_OZ}|{_KG})\b)", r"\1buy"),
))
# No metal: "Send 100 dollars to Mark Silver", "my gold card", "Silver Spring".
_NO_METAL = re.compile(
    rf"\b(?i:gold|silver)(?i: (?:cards?|members?|medals?|lining|wedding|rush|standard|plan|status|coast|spring|lake|street|road|smith|fish|jewell?ery|rings?|watch|screen|spoon)\b)|\b(?i:(?:heart|good) (?:of|as) gold)\b|"
    r"\b(?!(?:Buy|Sell|My|All|Of|The|Some|Is|And|Or|No|Not|How|Actually|Wait|What|Into|Then|Yes|For|In)\b)[A-Z][a-z]+ (?:Gold|Silver)\b|\b(?:Gold|Silver) (?!(?:I|Please|Is|And|For|At|Or|Now|Then|What|How|Yes|No|Buy|Sell)\b)[A-Z][a-z]+\b"
)
_NAME_OF_ONE = re.compile(rf"\b(?:send|transfer|wire|pay|give)\b(?:[^.?!]|\.(?=\d))*\b(?:to|for) (?!me\b|my\b|our\b|the\b|some\b|{_METAL})([a-z]+) (?:{_METAL})\b", _I)  # "send 100 to mark silver".


def mended(text: str) -> str:
    """With what it most likely was in the place of what was written down. Only where nothing else would make sense."""
    text = " ".join((text or "").replace("\u2019", "'").split())
    for said, meant in _MISHEARD:
        text = said.sub(meant, text)
    text = _NO_METAL.sub(" ", text)
    return _NAME_OF_ONE.sub(lambda found: re.sub(rf"\b(?:{_METAL})$", "", found[0], flags=_I), text)


# ---- Parts of a unit, as figures ----

_SIGNS = {"½": "1/2", "¼": "1/4", "¾": "3/4"}
_OF_A = rf"(?:of )?(?:an? |one )?(?={_UNIT})"
_FRACTIONS = tuple((re.compile(said, _I), means) for said, means in (
    (rf"(?<![\d/])(\d+)[ -]+(1/2|1/4|3/4) (?={_UNIT})", lambda m: f"{_plus(m[1], m[2])} "),
    (rf"(?<![\d/])(1/2|1/4|3/4|1/10) {_OF_A}", lambda m: f"{_plus('0', m[1])} "),
    (rf"\b({_NUMBER}) and (?:a |an? )?(half|quarter|three[ -]quarters) (?:of )?(?:an? )?(?={_UNIT})", lambda m: f"{_plus(m[1], m[2])} "),
    (rf"\b(an?|{_NUMBER}) ((?:troy |fine )?(?:{_KG}|{_G}|{_OZ})) and (?:a )?(half|quarter|three quarters)\b(?! (?:of )?(?:an? )?{_UNIT})", lambda m: f"{_plus('1' if m[1].lower() in ('a', 'an') else m[1], m[3])} {m[2]}"),
    (rf"\bthree[ -]quarters? {_OF_A}", "0.75 "),
    (rf"\b(?:a |one )?half {_OF_A}", "0.5 "),
    (rf"\b(?:a |one )?quarter[ -]?{_OF_A}", "0.25 "),
    (rf"\b(?:a |one )?tenth {_OF_A}", "0.1 "),
    (rf"\ban? (?:(?:single|whole|full|one) )?(?={_UNIT})", "1 "),
))
_PART = {"1/2": "0.5", "1/4": "0.25", "3/4": "0.75", "1/10": "0.1", "half": "0.5", "quarter": "0.25", "three quarters": "0.75", "three-quarters": "0.75"}


def _figure(said: str) -> Decimal | None:
    said = said.strip()
    if re.fullmatch(r"\d[\d,]*(?:\.\d+)?", said):
        number = weights.number(said)
        return None if number is None else weights.capped(number)
    found = extract_numbers(said.replace("-", " "))
    return weights.capped(Decimal(f"{min(found[-1], 1e12):.6f}".rstrip("0").rstrip("."))) if found else None


def _plus(whole: str, part: str) -> str:
    return f"{(_figure(whole) or Decimal(0)) + Decimal(_PART[part.lower()]):f}"


def plain(text: str) -> str:
    """"An ounce and a half" and "half an ounce", with the number in front in figures."""
    for sign, written in _SIGNS.items():
        text = re.sub(rf"(\d)?\s*{sign}", lambda m, written=written: f"{m[1] or ''} {written}", text)
    for said, means in _FRACTIONS:
        text = said.sub(means, text)
    return text


_WEIGHT = re.compile(rf"(?P<less>(?<![\w.])-\s?|\b(?:minus|negative) )?(?<![\w.,$])(?P<number>{_NUMBER})[\s-]*(?P<more>more |extra |additional )?(?:of )?(?P<unit>{_UNIT}|(?<=\d)g\b|(?<=\d )g\b)", _I)
_UNIT_ALONE = re.compile(rf"\b{_UNIT}", _I)


def unit_of(said: str) -> str:
    bare = re.sub(r"\b(?:troy|fine)\b", " ", said, flags=_I).strip()
    return "kg" if re.fullmatch(_KG, bare, _I) else "oz" if re.fullmatch(_OZ, bare, _I) else "g"


@dataclass(frozen=True)
class Weighed:
    number: Decimal
    unit: str
    start: int
    end: int
    more: bool = False


def weighed(text: str) -> list[Weighed]:
    """Every weight in a text that is `plain` already."""
    found = []
    for match in _WEIGHT.finditer(text):
        number = _figure(match["number"])
        if number is not None:
            found.append(Weighed(-number if match["less"] else number, unit_of(match["unit"]), match.start(), match.end(), bool(match["more"])))
    return found


# ---- What they want ----

_NOT_THIS = re.compile(
    rf"\b(?:not|instead of|rather than|and not|don't want|didn't say|didn't mean)(?: to)? (?:the |my |any |an? |in )?(?:{_NUMBER}(?: (?:{_UNIT}|dollars?|bucks))?(?: (?:of )?(?:{_METAL}))?|{_UNIT}|{_METAL}|dollars?|buy(?:ing)?|sell(?:ing)?)\b", _I
)
_DONT = re.compile(r"\b(?:don't|do not|never|won't|wouldn't)(?: want to| wanna| you)? (?:buy|sell|trade)\b", _I)
_CORRECTS = re.compile(r"\b(?:no|wait|actually|sorry|hold on|i mean|i meant|or rather|make (?:it|that)|change (?:it |that )?to|rather|instead|scratch that|correction)\b", _I)
_BUYS = re.compile(
    rf"\b(?:buy(?:ing)?|purchas\w+|invest(?:ing)?|get me|grab(?: me)?|pick up (?=some|an?\b|\d|{_WORD})|stock up)\b|\b(?:put|spend|place|stick|throw|move|turn|swap|change|convert|exchange)\b(?:[^.?!]|\.(?=\d))*\b(?:in|into|on|for|to) (?:some |more )?(?:{_METAL})\b|"
    rf"\b(?:i want|i need|i'd like|i would like|i'll take|i'll have|give me|we want|can i (?:get|have))\b (?!to\b)(?:[^.?!]|\.(?=\d))*\b(?:{_METAL})\b", _I
)
_SELLS = re.compile(
    rf"\b(?:sell(?:ing)?|sold|cash(?:ing)? (?:in|out)|get(?:ting)? rid of|liquidat\w+|off-?load(?:ing)?|unload|dump(?:ing)?)\b|"
    rf"\b(?:turn|swap|change|convert|exchange|trade|make)\b(?:[^.?!]|\.(?=\d))*\b(?:{_METAL})\b(?:[^.?!]|\.(?=\d))*\b(?:in|into|for|to|back to) (?:us )?(?:dollars|cash|money)\b", _I
)
_ALL = re.compile(
    rf"\b(?:all|every (?:last |single )?(?:bit|gram|ounce)|the whole lot|the lot|the rest)(?: (?:of|that))?(?: (?:my|the|it|them|that|this))?(?: (?:{_METAL}))?\b(?! (?:right|good|set|the (?:same|best|time)|i (?:want|need|know|care))\b)|\beverything\b(?! (?:is|looks|sounds|else)\b)", _I
)
_ALL_RIGHT = re.compile(r"\ball (?:right|good|set|in all|the (?:best|time|same)|day|i (?:want|need|ask|know|care|said))\b|\bat all\b|\bthat's all\b|\bafter all\b|\bin all\b|\bfirst of all\b", _I)
_HALF = re.compile(rf"\bhalf(?: (?:of|my|the|it|that|them|this))*(?: (?:{_METAL}))?\b(?! (?:hour|a (?:minute|second)|an hour|past))", _I)
_PART_OF = re.compile(rf"\b(?:(?:a |one )?(third|quarter|fifth|tenth)|two (thirds)|three (quarters)) of (?:my|the|it|that|all my)\b", _I)
_PERCENT = re.compile(rf"\b({_NUMBER}) ?(?:%|percent) of (?:my|the|it|that|all my)\b", _I)
_SHARES = {"third": Fraction(1, 3), "quarter": Fraction(1, 4), "fifth": Fraction(1, 5), "tenth": Fraction(1, 10), "thirds": Fraction(2, 3), "quarters": Fraction(3, 4)}
_ROUGH = re.compile(rf"\b(?:some|a few|few|a couple(?: of)?|a little|a bit(?: of)?|several|many|a lot of|lots of|a handful of|more|third of an?) (?={_UNIT})|\b(?:some|a little|a bit of|a lot of) (?:{_METAL})\b|\bbetween\b(?:[^.?!]|\.(?=\d))*\band\b", _I)
_EITHER = re.compile(rf"\bbetween {_NUMBER}(?:[^.?!]|\.(?=\d))*?\band {_NUMBER}|{_NUMBER}(?: {_UNIT})? (?:or|to|maybe) (?:maybe )?{_NUMBER} {_UNIT}", _I)  # "10 or 20 grams."
_YES_AND = re.compile(r"\W*(?:(?:yes|yeah|yep|yup|sure|ok|okay|go ahead|do it|buy it|sell it|please)\W+)+(?:and(?: then| also)?|also|plus|then)\b(?! (?:that|it|make|change)\b)\W*", _I)
_GRAND = re.compile(rf"\b({_NUMBER}|a) grands?\b(?! (?:total|piano|mother|father|son|daughter))", _I)
_OF_METAL = re.compile(rf"(?<![\w.,$-])({_NUMBER})(?: (?:worth )?of)?(?: (?:my|the))? (?:{_METAL})\b", _I)
_ONLY_A_NUMBER = re.compile(rf"\W*(?:(?:just|only|about|um+|uh+|well|ok|okay|yes|yeah|no|let's (?:do|say)|make it|say|i'd say|i said|i want|please|the|more like|it's|then|now)\W+)*(?:{_NUMBER})(?:\W+(?:please|then|now|instead|thanks?|thank you))*\W*", _I)
_ANOTHER_NUMBER = re.compile(r"\b(?:make|change|instead|actually|rather|no|wait|sorry|only|just|want|say|said|meant|let's|how about|what about|buy|sell)\b", _I)
_AND = re.compile(r"(?:,|\.|;)?\s*\b(?:and then|and also|and|then|plus|also|as well as|after that|so (?:that )?i can|to(?= (?:buy|sell)\b))\b\s*|[.;]\s+", _I)
_POUNDS = re.compile(rf"\b{_NUMBER} (?:pounds?|lbs?|stones?|carats?|karats?|tons?|tonnes?|bars?|ingots?|coins?)\b(?: (?:of )?(?:{_METAL}))?|\b(?:pounds?|lbs?|carats?|bars?|ingots?) of (?:{_METAL})\b", _I)
_OTHERS = re.compile(r"\b(?:platinum|palladium|copper|rhodium|diamonds?|bronze|nickel)\b", _I)

# ---- What they ask ----

_ADVICE = re.compile(
    rf"\b(?:will|would|could|is|are|does|do you think|think) (?:it|they|{_METAL}|the price|prices)(?:'ll| will| is| are)?(?: \w+){{0,2}} (?:go(?:ing|es)? (?:up|down)|ris(?:e|ing)|fall(?:ing)?|drop(?:ping)?|climb(?:ing)?|crash(?:ing)?|doubl\w+|recover\w*|get (?:cheaper|better|worse|more expensive)|keep (?:going|rising|falling))\b|"
    r"\b(?:should (?:i|we)|would you|what would you|do you (?:recommend|advise)|(?:any|your) advice|your opinion|forecast|predict\w*|prediction|better off|is it (?:better|smart|wise|worth)|(?:good|bad|right|best|wrong|great) (?:time|moment|investment|idea|buy|bet|deal)|"
    rf"safe (?:investment|bet|haven)|which (?:one )?(?:is|would be) (?:better|best)|worth (?:buying|selling|holding|it))\b|\bwhere(?:'s| is| are) (?:it|(?:the )?(?:{_METAL} )?prices?|{_METAL}) (?:going|headed|heading)\b|\bhow (?:high|low|far) (?:will|can|could)\b|\bis (?:{_METAL}) (?:safe|a safe)\b", _I
)
_SENDS_IT = re.compile(
    rf"\b(?:send|transfer|give|gift|pay|wire|mail|post|donate)\b(?! (?:me|us) (?:a|an|the|your|some|\d|{_WORD})\b)(?:[^.?!]|\.(?=\d))*\b(?:{_METAL}|{_UNIT})(?:[^.?!]|\.(?=\d))*\b(?:to|for)\b(?! (?:dollars|cash|money|me the price)\b)|\b(?:send|transfer|give|gift|pay)\b (?:\w+ ){{0,3}}(?:some |my |the )?(?:{_METAL})\b|"
    rf"\b(?:{_METAL})\b(?:[^.?!]|\.(?=\d))*\b(?:to|for) (?:my (?:wife|husband|son|daughter|mother|father|mom|mum|dad|sister|brother|friend|cousin|uncle|aunt|grand\w+)|(?-i:[A-Z][a-z]+))\b(?=(?:[^.?!]|\.(?=\d))*$)", _I
)
_DELIVERS = re.compile(
    rf"\b(?:deliver\w*|ship(?:ped|ping|ment)?|courier|physical(?:ly)?|by (?:mail|post)|take (?:it|them|the {_METAL}|my {_METAL}) (?:home|out|with me)|(?:pick|collect|come and get) (?:it|them|my {_METAL}|the {_METAL})(?: up)?|pick up my|hold (?:it|them) in my hands?|in my hands?|(?:gold|silver) (?:coins?|bars?|ingots?)|krugerrands?|bullion bars?|"
    rf"(?:bring|send|mail) (?:it|them|the {_METAL}|my {_METAL}) (?:to|home|here|over)|to my (?:house|home|door|address|place))\b", _I
)
_TRADES = re.compile(r"\b(?:swap|trade|convert|exchange|change|turn|for|into|with|using|against)\b", _I)
_STORAGE = re.compile(rf"\b(?:storage|store|storing|keep(?:ing)?|custody)\b(?:[^.?!]|\.(?=\d))*\b(?:cost|charge|fee|pay|price|free)s?\b|\b(?:cost|charge|fee|pay|price)s?\b(?:[^.?!]|\.(?=\d))*\b(?:keep(?:ing)?|stor(?:e|ing|age)|custody)\b", _I)
_IS_IT_REAL = re.compile(rf"\b(?:insur\w+|vaults?|safe ?box|real {_METAL}|backed)\b|\bwhere (?:is|are|do you keep) (?:it|they|my {_METAL}|the {_METAL}|{_METAL})(?: kept| stored| being kept)?\b(?=\W*$)|\b(?:is|are) (?:it|the {_METAL}|my {_METAL}|this) (?:real|safe)\b", _I)
_PRICE = re.compile(
    rf"\bhow much (?:is|are|for|does|would|do|did)\b|\bprices?\b|\bwhat(?:'s| is| are| does| do| would)\b(?:[^.?!]|\.(?=\d))*\b(?:worth|cost|at|going for|trading|today|now|rate)\b|\bwhat(?:'s| is) (?:an? |one |the )?(?:price|rate|spot|{_METAL}|{_UNIT})\b|\brate\b|\b(?:trading|going) (?:at|for)\b|\bworth\b(?=[^.!]*\?)|"
    rf"\bhow(?:'s| is) (?:{_METAL})\b|\bhow (?:much|many) (?:{_METAL}|{_UNIT})\b(?:[^.?!]|\.(?=\d))*\b(?:can|could|would|do) (?:i|\$?\d[\d,]*|{_NUMBER})\b(?:[^.?!]|\.(?=\d))*\b(?:get|buy|for)\b|\bhow (?:much|many) (?:{_METAL}|{_UNIT})\b(?:[^.?!]|\.(?=\d))*\bfor\b", _I
)
_FEE = re.compile(r"\b(?:fees?|commission|charges?|spread|what does it cost|costs? extra|(?:anything|something|what|how much) (?:comes? |goes? |is )?on top)\b", _I)
_QUESTION = re.compile(r"\?\W*$|^\W*(?:(?:so|and|but|oh|ok|okay|well|then|hi|hello|yes|no|sorry|wait)\W+)*(?:what|how|which|who|where|when|why|is|are|does|do i|do you|did|will|would|should|am i)\b", _I)
_CAN_YOU = re.compile(r"\b(?:can|could|would|will|may) (?:you|we|i)\b", _I)


@dataclass
class Heard:
    """What one thing they said tells about gold and silver."""

    text: str = ""
    metal: str = ""
    kind: str = ""
    number: Decimal | None = None  # With `unit`, a weight. Without one he has to ask.
    unit: str = ""
    cents: int | None = None
    share: Fraction | None = None  # Of what they hold, or of their dollars.
    grand: Decimal | None = None  # "Ten grand of gold": ten grams, or ten thousand dollars.
    more: bool = False  # So much on top of what it was.
    times: float = 0.0  # "Double it."
    bad: bool = False  # Nothing, or less than nothing.
    rough: bool = False  # "A few grams", or two weights and no word on which.
    later: str = ""  # The second wish of two in one breath.
    also: bool = False  # And that is all there is in it, beside a yes.
    asks: str = ""  # "advice", "not that", "storage", "real", "held", "price", "fee", "other metal", "other unit".
    question: bool = False
    named: tuple[str, ...] = ()  # Every metal in it, in order.
    of_metal: bool = False  # Gold, silver or a weight is in it.

    @property
    def wish(self) -> bool:
        """It says something about what to buy or sell."""
        return bool(self.metal or self.kind or self.amount or self.unit)

    @property
    def amount(self) -> bool:
        return any(one is not None for one in (self.number, self.cents, self.share, self.grand)) or self.rough or self.bad or bool(self.times)

    def weight(self) -> int | None:
        """In our whole numbers, to a thousandth of the unit. None: no weight, or more than any scale takes."""
        if self.number is None or not self.unit or self.number <= 0:
            return None
        return weights.weigh(weights.to_a_thousandth(self.number), self.unit)


def metals_in(text: str) -> list[str]:
    return [GOLD if found[0].lower() == "gold" else SILVER for found in re.finditer(rf"\b(?:{_METAL})\b", text, _I)]


def of_metal(text: str) -> bool:
    """Whether it's about gold and silver, or a weight, at all."""
    text = mended(text)
    return bool(re.search(rf"\b(?:{_METAL})\b", text, _I) or _WEIGHT.search(plain(text)))


def kind_of(text: str) -> str:
    """Buy or sell. The last word counts: "sell, no, buy"."""
    text = _DONT.sub(" ", text)
    found = [(one.end() if len(one[0].split()) < 3 else one.start(), kind) for kind, words in ((BUY, _BUYS), (SELL, _SELLS)) for one in words.finditer(text)]
    return max(found)[1] if found else ""


def _two(text: str) -> tuple[str, str]:
    """"Buy 10 grams of gold and sell 5 ounces of silver": the first, and the second. A word that corrects makes one of them."""
    for cut in _AND.finditer(text):
        first, second = text[: cut.start()], text[cut.end() :]
        if _CORRECTS.search(text[cut.start() :]) or _CORRECTS.search(first) and not weighed(plain(first)):
            continue
        one, other = _parts(first), _parts(second)
        if (one[0] and other[0] and one[0] != other[0] or one[1] and other[1] and one[1] != other[1]) and (one[2] or one[0]) and (other[2] or other[1]) and not _QUESTION.search(text):
            return first, second if other[1] else f"{'sell' if one[1] == SELL else 'buy'} {second}"
        if one[2] and other[2] and (other[0] or other[1]) and re.search(r"\b(?:another|also|then)\b", cut[0] + second[:12], _I):
            return first, second
    return text, ""


def _parts(text: str) -> tuple[str, str, bool]:
    named = metals_in(text)
    return named[-1] if named else "", kind_of(text), bool(weighed(plain(text)) or extract_money(text) or _share(text))


def _share(text: str) -> Fraction | None:
    text = _ALL_RIGHT.sub(" ", text)
    if part := _PART_OF.search(text):
        return _SHARES[next(one for one in part.groups() if one).lower()]
    if percent := _PERCENT.search(text):
        many = _figure(percent[1])
        return Fraction(many) / 100 if many and 0 < many <= 100 else None
    if _HALF.search(text):
        return Fraction(1, 2)
    return Fraction(1) if _ALL.search(text) else None


def hear(text: str, overheard: str = "", at_work: bool = False, asked: bool = False, theirs: frozenset[str] = frozenset(), known: bool = True, recent: bool = False) -> Heard:
    """`overheard`: the same words before they were tidied up. `at_work`: a trade is being talked about. `asked`: he asked how much, so a number
    alone is an answer. `theirs`: their ID and the digits of their phone, which are no amount. `known`: he knows who they are, so a number that he hasn't
    asked for isn't one of those. `recent`: metal is what they spoke of last, so "will it go up?" asks about that."""
    whole = mended(text)
    if at_work and (also := _YES_AND.match(whole)) and any(_parts(whole[also.end() :])):  # "Yes, and 5 ounces of silver." That's another one.
        return Heard(text=whole, later=whole[also.end() :], also=True, named=tuple(metals_in(whole)), of_metal=True)
    text, later = _two(whole)
    heard = Heard(text=text, later=later, named=tuple(metals_in(whole)), question=bool(_QUESTION.search(whole)) and not (_CAN_YOU.search(whole) and (kind_of(whole) or _SENDS_IT.search(whole) or _WEIGHT.search(plain(whole)))))
    heard.asks = _asks(whole, at_work) or (_asks_of_it(whole) if recent else "")
    said = _NOT_THIS.sub(" ", text)
    if not (metals_in(said) or weighed(plain(said)) or kind_of(said) or extract_numbers(said)) and _NOT_THIS.search(text):
        other = metals_in(text)
        heard.metal = (SILVER if other[-1] == GOLD else GOLD) if other and at_work else ""  # "Not gold." There are only two.
    named = metals_in(said)
    heard.metal = named[-1] if named else heard.metal
    heard.kind = kind_of(said)
    said = plain(said)
    found = weighed(said)
    heard.of_metal = bool(heard.named or found)
    rest = said
    for one in reversed(found):
        rest = f"{rest[: one.start]}{' ' * (one.end - one.start)}{rest[one.end :]}"
    _how_much(heard, said, rest, found, overheard or whole, at_work, asked, theirs, known)
    return heard


def _how_much(heard: Heard, said: str, rest: str, found: list[Weighed], overheard: str, at_work: bool, asked: bool, theirs: frozenset[str], known: bool) -> None:
    about = heard.of_metal or at_work
    if about and not found and (grand := _GRAND.search(overheard)):
        heard.grand = Decimal(1) if grand[1].lower() == "a" else _figure(grand[1])
        return
    money = extract_money(hearing.without_other_money(rest))
    if found:
        last = found[-1]
        apart = {(one.number, one.unit) for one in found}
        between = said[found[-2].end : last.start] if len(found) > 1 else ""
        if _EITHER.search(said) or len(apart) > 1 and not (_CORRECTS.search(between) or _CORRECTS.search(said[last.end :])):
            heard.rough = True  # "10 or 20 grams."
            return
        heard.number, heard.unit, heard.more = last.number, last.unit, last.more
        tail = rest[last.end :]
        if (after := _CORRECTS.search(tail)) and (numbers := _numbers(tail[after.end() :], theirs)) and not extract_money(tail):
            heard.number = numbers[-1]  # "10 grams, no, 20."
        elif after and (dollars := extract_money(tail)):
            heard.number, heard.unit, heard.cents = None, "", _in_cents(dollars[-1])
        by = hearing.by_how_much(re.sub(_UNIT, " ", said, flags=_I)) if at_work else 0.0
        if by and abs(by) == float(abs(last.number)):  # "Add 5 grams." "5 grams less."
            heard.more, heard.number = True, Decimal(str(by))
        heard.bad = heard.number is not None and heard.number <= 0 and not heard.more
        return
    if money and about:
        heard.cents = _in_cents(money[-1])
        heard.bad = heard.cents <= 0 or bool(re.search(r"(?<![\w-])-\s?\$?\d|\b(?:minus|negative) ", rest, _I))
        return
    if about and _ROUGH.search(said):
        heard.rough = True
        return
    if about and (times := hearing.by_what(rest)) and not re.search(rf"\bhalf (?:of )?(?:my|the) (?:{_METAL})\b", rest, _I):
        heard.times = times
        heard.share = Fraction(1, 2) if times == 0.5 else None  # Of what they hold, if no weight is on the table yet.
        return
    if about and (share := _share(rest)) is not None and (heard.kind or heard.metal or asked or at_work and not heard.question):
        heard.share = share
        return
    beside = _OF_METAL.search(said)
    numbers = _numbers(rest, theirs)
    if beside:
        heard.number = _figure(beside[1])
    elif numbers and about and (asked and len(numbers) == 1 or known and (_ONLY_A_NUMBER.fullmatch(rest) or at_work and _ANOTHER_NUMBER.search(rest))) and not heard.question:
        heard.number = numbers[-1]
    heard.bad = heard.number is not None and (heard.number <= 0 or bool(re.search(r"(?<![\w-])-\s?\d|\b(?:minus|negative) ", rest, _I)))
    if heard.number is None and (alone := [unit_of(one[0]) for one in _UNIT_ALONE.finditer(rest)]) and (at_work or heard.metal):
        heard.unit = alone[-1]  # "Ounces, I meant."
        heard.of_metal = True


def _in_cents(dollars: float) -> int:
    return round(min(dollars, 1e12) * 100)


def _numbers(text: str, theirs: frozenset[str]) -> list[Decimal]:
    """The numbers that may be an amount. An ID, the time and somebody's age aren't."""
    text = re.sub(r"\b(?:no|that|this|another|the|which|yes|first|other|last|any|some)[ -]?one\b|\bone (?:of|more|moment|second|minute|sec)\b", " ", hearing.without_references(hearing.without_asides(text)), flags=_I)
    found = []
    for match in re.finditer(rf"(?<![\w.,$]){_NUMBER}(?![\w])", text, _I):
        number = _figure(match[0])
        if number is not None and f"{number:f}" not in theirs:
            found.append(number)
    return found


def _asks(text: str, at_work: bool) -> str:
    """What they want to know, or want done that he can't do. The first that fits."""
    named = re.search(rf"\b(?:{_METAL})\b", text, _I)
    about = bool(named or _UNIT_ALONE.search(text) and _WEIGHT.search(plain(text)))
    if not (about or at_work or _OTHERS.search(text)):
        return ""
    if _ADVICE.search(text) or coins.ADVICE.search(text):
        return "advice"
    if about and (_SENDS_IT.search(text) or coins.COIN.search(text) and _TRADES.search(text) and not re.search(r"\b(?:send|what do i have|balance)\b", text, _I) or len(set(metals_in(text))) == 2 and re.search(r"\b(?:swap|trade|convert|exchange|turn)\b", text, _I)):
        return "not that"
    if _DELIVERS.search(text) and (about or at_work):
        return "not that"
    if _STORAGE.search(text):
        return "storage"
    if _IS_IT_REAL.search(text):
        return "real"
    if coins.BALANCE.search(text) and (named or not at_work or re.search(r"\b(?:what|how much) (?:do i have|have i got)\b", text, _I)):
        return "held"
    if _OTHERS.search(text) and not named:
        return "other metal"
    if _POUNDS.search(text) and not _WEIGHT.search(plain(text)) and (named or at_work) and not re.search(r"\$", text):
        return "other unit"
    if _PRICE.search(text) and _QUESTION.search(text) or named and re.search(r"\bprices?\b", text, _I) and not kind_of(text):
        return "fee" if at_work and _FEE.search(text) and not named else "price"
    if _FEE.search(text) and _QUESTION.search(text) and (at_work or named):
        return "fee"
    return ""


def _asks_of_it(text: str) -> str:
    """"Can I get it delivered?" "Is there a fee?" Right after a trade."""
    found = _asks(text, True)
    return found if found in ("advice", "not that", "storage", "real") or found == "fee" and _QUESTION.search(text) else ""


# ---- Held against what he has read out ----

_ONCE_BOUGHT = re.compile(r"\b(?:go ahead and |please )?(?:buy|sell) (?:it|that|them|this)(?: all)?\b|\b(?:do|make|confirm) the (?:trade|purchase|sale|deal)\b", _I)


_AGREES = re.compile(
    r"\b(?:y(?:es+|eah|ep|up)|sure|absolutely|definitely|of course|go ahead|go for it|correct|right|agreed?|(?:i )?confirm(?:ed)?|proceed|please do|(?:do|buy|sell|send) (?:it|that|them)|(?:make|do) the (?:trade|purchase|sale|deal))\b", _I
)


def _same_weight(one: Weighed, trade: Any) -> bool:
    if one.number <= 0:
        return False
    exact = one.number * weights.UNITS[one.unit]
    return exact == trade.weight or one.unit == trade.unit and weights.in_unit(trade.weight, one.unit) == one.number


def _figures(trade: Any) -> list[float]:
    """The dollars of it: what it's worth, the fee, all in all, and the price of one."""
    return [trade.amount_usd, trade.fee_usd, trade.total_usd, trade.price_usd]


def yes_words(turn: str, trade: Any) -> str:
    """A yes to this trade, in the words that the rule for a transfer knows. One that names another metal, weight, unit or way round stays none:
    "instead" is no word of a yes."""
    text = mended(turn)
    no = f"{text} instead"
    if any(metal != trade.metal for metal in metals_in(text)):
        return no
    kind = kind_of(text)
    if kind and kind != trade.kind or _GRAND.search(turn):
        return no
    if not _AGREES.search(text) and (metals_in(text) or _UNIT_ALONE.search(text) or re.search(rf"{_NUMBER}|{_ALL.pattern}", text, _I)):
        return no  # "Buy 5 grams of gold", once more. That's what people say when they think they weren't heard.
    text = plain(text)
    for one in reversed(weighed(text)):
        if one.more or not _same_weight(one, trade):
            return no
        text = f"{text[: one.start]} {text[one.end :]}"
    if _UNIT_ALONE.search(text):
        return no
    if _share(text) is not None:
        if _share(text) != 1 or not trade.all_of_it:
            return no
        text = _ALL.sub(" ", text)
    text = _ONCE_BOUGHT.sub("do it", text)
    bare = [number for number in _numbers(text, frozenset()) if number == weights.in_unit(trade.weight, trade.unit)]
    if bare and not extract_money(text):  # "Yes, ten."
        text = re.sub(rf"(?<![\w.,$]){_NUMBER}(?![\w])", lambda one: " " if _figure(one[0]) in bare else one[0], text, flags=_I)
    text = re.sub(rf"\b(?:of |my |the |for |in )*(?:{_METAL})\b", " ", text, flags=_I)
    return re.sub(r"\b(?:buy|sell)\b", "send", text, flags=_I)


def changes(turn: str, trade: Any, theirs: frozenset[str] = frozenset()) -> bool:
    """They have named another metal, weight, unit, sum or the other way round. A question changes nothing."""
    heard = hear(turn, at_work=True, theirs=theirs)
    if heard.question or heard.asks in ("price", "advice", "held", "storage", "real", "fee"):
        return False
    if heard.metal and heard.metal != trade.metal or heard.kind and heard.kind != trade.kind or heard.later:
        return True  # In doubt a second wish is another one, and he reads the first out again.
    if heard.rough or heard.bad or heard.more or heard.times or heard.grand is not None:
        return True
    if heard.share is not None:
        return not (heard.share == 1 and trade.all_of_it)
    if heard.cents is not None:
        return all(abs(heard.cents - round(one * 100)) > 1 for one in _figures(trade))
    if heard.number is not None:
        if heard.unit:
            return not _same_weight(Weighed(heard.number, heard.unit, 0, 0), trade)
        return heard.number != weights.in_unit(trade.weight, trade.unit) and all(abs(float(heard.number) - one) > 0.011 for one in _figures(trade))
    return bool(heard.unit) and heard.unit != trade.unit


def odd_number(turn: str, trade: Any, theirs: frozenset[str]) -> bool:
    """A number in it that he hasn't said. In doubt it's another amount, and he reads it out again."""
    text = plain(mended(turn))
    known = [weights.in_unit(trade.weight, unit) for unit in weights.UNITS]
    for one in weighed(text):
        if not _same_weight(one, trade):
            return True
    for one in reversed(weighed(text)):
        text = f"{text[: one.start]} {text[one.end :]}"
    numbers = [*(Decimal(str(value)) for value in extract_money(text)), *_numbers(text, theirs)]
    return any(number not in known and all(abs(float(number) - one) > 0.021 for one in _figures(trade)) for number in numbers if number >= 1)


def names_it(turn: str, trade: Any) -> bool:
    """They have said this very trade, or its weight or sum, and nothing against it."""
    heard = hear(turn, at_work=True)
    return bool(heard.wish) and not heard.question and not changes(turn, trade)
