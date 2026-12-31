"""What a caller says about foreign money, and what may only sound like it: "yuros", "sheckles", "a hundred bounds".

A line is first put into one plain form, in which every currency is a mark such as xEUR and every amount stands in figures right before it. "Dollars" and "pesos"
alone stay open (xDOLLARS, xPESOS), because each may be one of several. Then it's read: what goes out, what comes in, and which of the two an amount belongs to.

It says what was heard and decides nothing. What isn't clear stays open, and he asks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from app import coins, hearing
from app.currencies.money import AUD, CAD, CHF, COP, DOLLARS, EUR, GBP, ILS, INR, MXN, PESOS, USD
from app.metals.ears import _AGREES, _ALL_RIGHT, _CAN_YOU, _NUMBER, _SHARES, _figure

_I = re.IGNORECASE
CHANGE, BUY, SELL, SEND = "change", "buy", "sell", "send"
OPEN = {DOLLARS: "DOLLARS", PESOS: "PESOS"}
OTHER = "other"  # One that he doesn't hold.

# ---- What it may have been ----

_POLITE = r"(?:i|i'd|i'll|we|want|need|like|would|to|please|can|could|you|and|then|let's|me|now|okay|ok|yes|no|wait|actually|so|well|hi|hello|just)"
_ANY_WORD = r"(?:euros?|yuros?|pounds?|quid|shekels?|sheckles?|francs?|pesos?|rupees?|dollars?|bucks)"
_MISHEARD = tuple((re.compile(said, _I), meant) for said, meant in (
    (r"\b(?:yuros?|yoo?ros?|uros|uro|euroes|euro's|euros'|eurose?s|heuros?|juros?|eur[ao]z|you rose|your rose|urose|yearos?)\b", "euros"),
    (r"(?<=\d )(?:heroes|hero's|yours|you rows?|eros|neuros?)\b|(?<=\binto )(?:yours|heroes|eros)\b(?=\W*(?:$|please|now|then))", "euros"),
    (r"\b(?:sheck[ae]?ls?|sheck?les?|shek[ae]ls?|shekles?|shekkels?|she[qc]k?els?|sheqalim|shekalim|chekels?|shackels?)\b|(?<=\d )(?:shackles?|checkles?|freckles)\b|(?<=\binto )shackles\b", "shekels"),
    (r"\b(?:swiss|sweet|swift|swish) (?:francs?|franks?|frank's|fr[ae]ncks?|branks|friends|francis)\b", "Swiss francs"),
    (r"(?<=\d )(?:franks?|frank's|francks?)\b|(?<=\binto )(?:franks|francks)\b|\b(my|some|buy|sell) franks\b", r"\1 francs"),
    (r"\b(mexican|c[oa]l[ou]mbian) (?:pieces|paces|besos?|pay ?sos?|paso'?s?|pesoes|peso's|pay sews|paisas?)\b", r"\1 pesos"), (r"\bcolumbian\b", "Colombian"),
    (r"\b(?:pesoes|peso's|paysos?|peysos?|paesos?|pay sos|pay sews|pezos?)\b|(?<=\d )(?:besos|pasos|paces)\b", "pesos"),
    (r"\b(?:rupies?|roopees?|ruppees?|rupee's|rupes|roupees?|rooppees?|ru pees)\b|(?<=\d )(?:rubies|ruby's)\b|(?<=\binto )rubies\b", "rupees"),
    (r"(?<=\d )(?:pounce|bounds|pound's|pownds|pounts?|rounds)\b", "pounds"), (r"\bpounds? starling\b", "pounds sterling"), (r"(?<=\d )(?:quids|quit|squid|kwid|quid's)\b", "quid"),
    (r"\b(?:canadien|canadia|canada) (?=dollars?\b|bucks\b)", "Canadian "), (r"\b(?:ozzie|ozzy|ossie|aussy|australia|australien|austrian) (?=dollars?\b|bucks\b)", "Australian "),
    (r"\b(\d[\d,.]*|dollars|bucks) (?:two|too|2) (?=(?:swiss |mexican |colombian |canadian |australian |indian )?" + _ANY_WORD + r"\b)", r"\1 to "),  # "300 dollars two euros".
    (r"\b(?:ex ?change|exchanged|x change) (?=\d|my\b|some\b)", "exchange "),
))
_WRONG_VERB = tuple((re.compile(said, _I), meant) for said, meant in (  # Only with a currency in the line, where nothing else would make sense.
    (r"\bcash(?:ing)? in(?= (?:my |the |all |half |some )*(?:\d|x[A-Z]))", "sell"),
    (r"\b(?:everything|all)(?: that)? (?:i have|i've got|i own|i hold|there is)(?: left)? in (?=x[A-Z])", "all my "),
    (rf"^(\W*(?:{_POLITE}\W+)*)cell(?= (?:(?:my|all|half|some|the|it|them|that|\$?\d[\d,.]*|{_NUMBER})\b|x[A-Z]))", r"\1sell"),
    (rf"^(\W*(?:{_POLITE}\W+)*)(?:by|bye)(?= (?:me )?(?:some |more |another |half |\d|{_NUMBER}\b|x[A-Z]))", r"\1buy"),
    (r"\b(yes|yeah|yep|sure|ok|okay|please|and|ahead)(\W+)(?:by|bye) (?=(?:it|that|them)\b)", r"\1\2buy "),
))

_CARD = r"(?! (?:sign|store|shop|menu|bill|coins?|cake|tree|general|zone|cup|trip|vision|star|wise)s?\b)"
_NOT_HELD = (
    r"(?:(?:argentin\w+|philipp?ine|filipino|chilean|uruguayan|dominican|cuban) pesos?|(?:pakistani|sri lankan|nepal\w+|mauriti\w+|seychell\w+) rupees?|(?:rwandan|cfa|west african|central african|congolese|guinean|burundi\w+|djibouti\w*|comorian|french|belgian) francs?|"
    r"(?:singapore\w*|hong kong|new zealand|kiwi|jamaican|taiwan\w*|fiji\w*|barbad\w+|bahami\w+|namibian|liberian|trinidad\w*) dollars?|(?:egyptian|lebanese|syrian|sudanese|turkish|irish|cypriot) pounds?|yen|yuan|renminbi|rmb|(?:(?<=\d )|(?<=my )|(?<=into )|(?<=korean ))won|z[lł]oty\w*|lira|liras|kron[ae]r?|"
    r"krone|koruna|kronor|r[ou]+bles?|naira|reais|baht|dirhams?|dinars?|riyals?|rials?|ringgit|rupiah|dong(?= |\W*$)|forints?|hryvnias?|cedis?|shillings?|ngultrum|quetzal(?:es)?|lempiras?|soles|colones|bol[ií]vares?|balboas?|taka|(?:south african )?rands?|(?:romanian )?lei|lari|"
    r"(?-i:JPY|CNY|KRW|PLN|TRY|SEK|NOK|DKK|CZK|HUF|RUB|ZAR|NGN|BRL|THB|AED|SGD|HKD|NZD|ARS|PHP|PKR|IDR|VND|UAH|EGP))"
)
_WORDS = (  # The first that fits. The ones with a country in front come before those that stand alone.
    (OTHER, _NOT_HELD),
    (USD, r"(?:(?:u\.? ?s\.?|american|united states|us american)[ -]?(?:dollars?|bucks|money)|dollars? american|american ones?|(?-i:USD|US\$)|usd|greenbacks?)"),
    (CAD, r"(?:canadian[ -]?(?:dollars?|bucks|money|ones)|(?-i:CAD|CA?\$)|loonies)"),
    (AUD, r"(?:(?:australian|aussie)[ -]?(?:dollars?|bucks|money|ones)|(?-i:AUD|AU?\$))"),
    (MXN, r"(?:mexican (?:pesos?|money|ones)|(?-i:MXN|MX\$)|mxn)"),
    (COP, r"(?:colombian (?:pesos?|money|ones)|(?-i:COP))"),
    (CHF, r"(?:swiss (?:francs?|money|ones)|francs?|chf)"),
    (ILS, r"(?:(?:(?:new )?israeli (?:new )?)?shekels?|israeli money|(?-i:ILS|NIS)|₪)"),
    (GBP, r"(?:(?:british |english |uk |u\.k\. )?pounds?(?: sterling)?|sterling|quid|british money|gbp|£)"),
    (EUR, rf"(?:euros?{_CARD}|eur|€)"),
    (INR, r"(?:(?:indian )?rupees?|indian money|inr|₹|(?-i:Rs\.?)(?= ?\d))"),
    (PESOS, r"(?:pesos?)"),
    (DOLLARS, r"(?:dollars?|bucks?|\$)"),
)
_MENTION = re.compile("|".join(rf"(?P<c{at}>(?<![\w$€£₪₹]){said}(?!\w))" for at, (_, said) in enumerate(_WORDS)), _I)
_SIGN_FIRST = re.compile(  # "€200", "C$ 50", "EUR 200".
    r"(?<![\w$€£₪₹])((?-i:US\$|CA?\$|AU?\$|MX\$)|[$€£₪₹]|(?-i:EUR|GBP|USD|CAD|AUD|CHF|ILS|NIS|INR|MXN|COP|Rs\.?))\s?(\d[\d,.]*\d|\d)((?:\s?k|\s(?:thousand|million|hundred|grand))\b)?(?!\s?(?:%|percent))", _I
)
_TAIL = re.compile(r"(?:,?(?: and)? (?:\d\d?|[a-z]+(?:[ -][a-z]+)?) (?:cents?|pence|p|centimes?|rappen|agorot|centavos?|paise)\b| (?:\d\d|(?:ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?)(?=\W*(?:$|\b(?:into|in|to|for|from|back|please)\b)))", _I)
_SMALL_COINS = re.compile(r"\b(?:pence|p|centimes?|rappen|agorot|centavos?|paise)\b", _I)
_ONLY_WHICH = re.compile(r"\b(?P<USD>american|u\.?s\.?(?= |\W*$)|united states)|\b(?P<CAD>canadian)|\b(?P<AUD>australian|aussie)|\b(?P<MXN>mexican)|\b(?P<COP>c[oa]l[ou]mbian)", _I)

MARK = r"x(?:EUR|GBP|ILS|CHF|MXN|COP|INR|CAD|AUD|USD|DOLLARS|PESOS|OTHER)\b"
_METAL = re.compile(r"\b(?:gold|silver|troy|ounces?)\b", _I)


def _code(found: re.Match[str]) -> str:
    return next(code for at, (code, _) in enumerate(_WORDS) if found[f"c{at}"])


def _mark(code: str) -> str:
    return f"x{OPEN.get(code, code.upper())}"


def _from_mark(mark: str) -> str:
    return {"xDOLLARS": DOLLARS, "xPESOS": PESOS, "xOTHER": OTHER}.get(mark, mark[1:])


def plain(text: str, which: bool = False) -> str:
    """"Change a hundred fifty yuros two pounds" as "Change 150 xEUR to xGBP". `which`: he has asked which dollars or pesos, so "Canadian" is an answer."""
    text = " ".join((text or "").replace("\u2019", "'").split())
    for said, meant in _MISHEARD:
        text = said.sub(meant, text)
    text = re.sub(r"\b(into|to|for|in) (american|canadian|australian|aussie)\b(?=\W*(?:$|please\b|now\b|then\b))", r"\1 \2 dollars", text, flags=_I)
    if which:
        text = _ONLY_WHICH.sub(lambda m: f"{m[0]} {'pesos' if m.lastgroup in (MXN, COP) else 'dollars'}" if not re.match(r"\s*(?:dollars?|bucks|pesos?|money|ones?)\b", text[m.end() :], _I) else m[0], text)
    if _METAL.search(text):
        text = re.sub(r"\bpounds?\b", "lbs", text, flags=_I)  # A weight, beside gold.
    text = _SIGN_FIRST.sub(lambda m: f"{m[2]}{m[3] or ''} {m[1]}", text)
    found, at = [], 0
    for one in _MENTION.finditer(text):
        if one.start() < at:
            continue
        tail = _TAIL.match(text, one.end())
        end = tail.end() if tail else one.end()
        found += [_in_figures(text[at : one.start()], _SMALL_COINS.sub("cents", tail[0]) if tail else "", _code(one)), " "]
        at = end
    rest = text[at:]
    text = " ".join("".join([*found, hearing.clean(rest)]).split())
    text = re.sub(r"(?<=\d )dollars\b", _mark(DOLLARS), text) if at else text  # "Two grand into euros."
    text = re.sub(rf"({MARK}) (?=[,.;:!?])", r"\1", text)
    text = re.sub(rf"({MARK}) (?:2|two|too) (?={MARK})", r"\1 to ", text)  # "150 euros two pounds".
    if at:
        for said, meant in _WRONG_VERB:
            text = said.sub(meant, text)
    text = re.sub(rf"\bones? (?={MARK})", lambda m: "1 " if m[0].lower().startswith("one ") else m[0], text)
    text = re.sub(rf"(?<!\bthan )\b(?:an?|a single|another) (?={MARK})(?!{MARK} (?:account|balance|note|bill|amount))", lambda m: "another 1 " if m[0].lower().startswith("another") else "1 ", text, flags=_I)
    return re.sub(rf"(?<![\w.,])({_NUMBER})(?=(?: more| extra| additional)?(?: of)?(?: my| the| those| these)? {MARK})", lambda m: _written(m[1]), text, flags=_I)


def _in_figures(before: str, tail: str, code: str) -> str:
    """The part of a line that ends with a currency. The desk knows how people say an amount in dollars, so this one takes their place for a moment."""
    ends = re.search(r"grands?(?: of| in)? (?:my |the )?$", before, _I)
    before = re.sub(r"\bgrand\b(?=(?: of| in)? (?:my |the )?$)", "thousand", before, flags=_I) if ends else before
    lead, body = before[: len(before) - len(before.lstrip())], before.strip()
    said = hearing.clean(f"{body} dollars{tail}".strip())
    if re.search(r"(?:\b(?:couple|few|several|some)(?: of)? (?:\d|hundreds?|thousands?)|\b(?:hundreds|thousands) of\b|\bor so\b)[^.?!]*$", body, _I) or hearing.ROUGHLY.search(f"{body[-40:]} dollars"):
        return f"{lead}{re.sub(r'(?:' + _NUMBER + r'|couple|few|several|some|hundreds|thousands|a|of|between|and|to|or|so|[$,. -])+$', '', body, flags=_I)} some {_mark(code)}"
    head, there, after = said.rpartition("dollars")
    if (pair := hearing.IN_PAIRS.search(said)) and not re.search(r"\d", said[pair.end() :]):
        return f"{lead}{said[: pair.start()]}some {_mark(code)}"  # "Twelve fifty euros" is 12.50, or 1,250. He asks.
    if not there:
        head, there, after = said.rpartition("dollar")
    if not there or after.strip():
        head = f"{hearing.clean(body)} " if body else ""
    return f"{lead}{head.rstrip()} {_mark(code)}"


def _written(said: str) -> str:
    number = _figure(said)
    return said if number is None else f"{number:f}"


# ---- Parts of a line ----


@dataclass(frozen=True)
class Mention:
    code: str
    start: int
    end: int
    how: str = ""  # "into", "from", "of", or nothing.
    number: Decimal | None = None
    more: bool = False


_SMALL = r"(?:(?:my|the|your|some|about|around|exactly|only|just|all|half|of|back|good|old|those|these|more|another|worth|worth's|amount|value|a|an|third|quarter|rest|maybe|say|like|part|balance)\s+)*"
_HOW = re.compile(rf"\b(?P<how>into|onto|to|for|in|from|out of|with|using|against|of|off|as|and|or)\s+{_SMALL}$", _I)
_FIGURE = re.compile(r"(?P<less>-\s?|\b(?:minus|negative) )?(?<![\w.,])(?P<number>\d[\d,]*(?:\.\d+)?)\s*(?P<more>more |extra |additional )?(?:of )?(?:my |the |those |these )?$", _I)
_WAYS = {"into": "into", "onto": "into", "to": "into", "in": "in", "as": "in", "for": "for", "against": "for", "from": "from", "out of": "from", "off": "from", "with": "with", "using": "with", "of": "of", "and": "", "or": "or"}


def mentions(text: str) -> list[Mention]:
    """Every currency in a plain line, with the amount in front of it and the word that says which way."""
    found = []
    for one in re.finditer(MARK, text):
        before, number, more, start = text[: one.start()], None, False, one.start()
        if said := _FIGURE.search(before):
            number, more, start = Decimal(said["number"].replace(",", "")), bool(said["more"]), said.start()
            number = -number if said["less"] else number
            before = before[: said.start()]
            more = more or bool(re.search(r"\b(?:another|an extra|add|plus)\s+(?:about )?$", before, _I))
        how = _HOW.search(before)
        found.append(Mention(_from_mark(one[0]), start, one.end(), _WAYS[how["how"].lower()] if how else "", number, more))
    return found


_DONT = re.compile(r"\b(?:don't|do not|never|won't|wouldn't)(?: want to| you| wanna)? (?:buy|sell|change|exchange|send|swap|convert)\b", _I)
_BUYS = re.compile(r"\b(?:buy(?:ing)?|purchas\w+|pick up|stock up|bought)\b", _I)
_SELLS = re.compile(r"\b(?:sell(?:ing)?|sold|get(?:ting)? rid of|off-?load(?:ing)?|unload|dump(?:ing)?|cash(?:ing)? (?:in|out)|liquidat\w+)\b", _I)
_CHANGES = re.compile(r"\b(?:chang(?:e|ed|ing)|convert\w*|exchang\w*|swap\w*|switch\w*|turn(?:ed|ing)?|trad(?:e|ed|ing)|put|move|moving|transfer|place|stick|throw|make)\b", _I)
_SENDS = re.compile(r"\b(?:send\w*|transfer\w*|wire|wiring|pay|give(?! (?:me|us)\b)|move|get(?= (?!me\b|us\b|rid\b|some\b|the\b)\w+ (?:\w+ )?(?:-?\d|x[A-Z])))\b", _I)
_WANTS = re.compile(r"\b(?:get(?: me)?|grab(?: me)?|give (?:me|us)|i(?:'d| would) (?:like|love)|i(?:'ll| will) (?:take|have)|(?:i|we) (?:want|need)|can i (?:get|have)|may i have|i'm after|have)\b", _I)
_BACK = re.compile(r"\bback\b(?! (?:to (?:me|you)|in a|later|soon|home)\b)|\b(?:reverse|undo) (?:it|that)\b|\bother way (?:round|around)\b", _I)
_ROUND = re.compile(r"\b(?:the )?other way (?:round|around)\b|\bvice versa\b|\breverse(?: (?:it|that))?\b(?! charges)", _I)
IT = re.compile(r"\b(?:it|that|this|them|those|these|the (?:same|money|amount|whole (?:lot|thing|amount)))\b", _I)
_TO_SOMEBODY = re.compile(r"\b(?:to|for) (?:my (?!account\b|balance\b|self\b|x[A-Z])\w+|(?-i:(?!x[A-Z]{3})[A-Z][a-z]+)\b)", _I)

CORRECTS = re.compile(  # What comes after one of these is in the place of what came before.
    r"[\s,.;:-]*\b(?:no(?! (?:fees?|charge|exchange|problem|rush|hurry|worries|more|idea|need|matter|one|cents?))|nope|wait|actually|sorry|hold on|i mean|i meant|or rather|rather(?! than)|make (?:it|that|this)(?! (?:back|quick|fast|snappy))|scratch that|correction|change (?:it|that|this) to(?= -?\d)|on second thought)\b[\s,.;:!-]*", _I
)
_NOT_THIS = re.compile(rf"\b(?:not|instead of|rather than|and not|didn't (?:say|mean)|don't (?:want|mean)|forget (?:about )?)(?: to| in| into| the| my| any| for)*(?: (?:\d[\d,.]*(?: {MARK})?|{MARK}|(?:buy|sell|change|send)(?:ing)?))\b", _I)
_ALL = re.compile(rf"\b(?:all|every (?:last |single )?(?:bit|cent|penny|x[A-Z]+)|the whole (?:lot|thing|amount|balance)|the (?:lot|rest|entire (?:balance|amount)))(?: (?:of|that))?(?: (?:my|the|it|them|that|this|those))?\b|\beverything\b(?! (?:is|looks|sounds|else|okay|ok|all)\b)|\bmy (?:whole|entire|full) (?={MARK}|balance)", _I)
_HALF = re.compile(r"\bhalf(?: (?:of|my|the|it|that|them|this|those|back))*(?! (?:an? )?(?:hour|minute|second|past|as|again))\b", _I)
_PART = re.compile(r"\b(?:(?:a |one )?(third|quarter|fifth|tenth)|two (thirds)|three (quarters)) of (?:my|the|it|that|all my|them|those)\b", _I)
_PERCENT = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?|" + _NUMBER + r") ?(?:%|percent) of (?:my|the|it|that|all my|them|those)\b", _I)
_ROUGH = re.compile(rf"\b(?:some|a few|few|a couple(?: of)?(?: hundred| thousand)?|a little|a bit(?: of)?|several|many|a lot of|lots of|a handful of|a bunch of)(?: of)? (?:my |the )?(?={MARK})|\bbetween \d[\d,.]*(?: {MARK})? and \d|\d[\d,.]*(?: {MARK})? (?:or|to|or maybe) \d[\d,.]* {MARK}|(?:\d|{MARK}) or so\b|\babout half\b", _I)
_SAY = re.compile(rf"(?P<what>{MARK})(?: to (?-i:[A-Z])\w+)?,? (?:(?:let's say|say|like|maybe|just|about|so)\W+)*(?P<number>\d[\d,]*(?:\.\d+)?)(?: of them)?(?:,? please)?\W*$", _I)
_ONLY_A_NUMBER = re.compile(rf"\W*(?:(?:just|only|about|well|ok|okay|yes|yeah|no|let's (?:do|say)|make (?:it|that)|say|i'd say|i said|i want|please|the|more like|it's|then|now|change|send|buy|sell|another)\W+)*(?P<number>{_NUMBER})(?:\W+(?:please|then|now|instead|more|extra|less|thanks?|thank you|back|is (?:fine|enough|okay)))*\W*", _I)


@dataclass
class Part:
    """One thing they said, up to where they corrected themselves."""

    verb: str = ""
    gives: str = ""
    gets: str = ""
    loose: str = ""  # A currency, and not a word on which way.
    number: Decimal | None = None
    of: str = ""  # Which side the number belongs to: "gives" or "gets". Without one he may have to ask.
    of_code: str = ""  # And the currency it was said with.
    share: Fraction | None = None
    times: float = 0.0
    more: bool = False
    rough: bool = False
    back: bool = False
    turn: bool = False  # The other way round.
    it: bool = False
    sends: bool = False
    from_dollars: bool = False  # "Send Priya 200 euros from my dollars."
    other: bool = False  # It names a currency that he doesn't hold.
    named: tuple[str, ...] = ()

    @property
    def amount(self) -> bool:
        return self.number is not None or self.share is not None or bool(self.times) or self.rough

    @property
    def something(self) -> bool:
        return bool(self.verb or self.sends or self.gives or self.gets or self.loose or self.amount or self.turn or self.back)


@dataclass
class Heard:
    text: str = ""  # In its plain form.
    parts: list[Part] = field(default_factory=list)
    later: str = ""  # The second wish of two in one breath, in their words.
    also: bool = False  # And that is all there is in it, beside a yes.
    asks: str = ""  # "rate", "held", "advice", "fee", "which", "source", "cash", "coin", "how".
    question: bool = False
    of_money: bool = False  # There's foreign money in it.
    convert: tuple[Decimal | None, str, str] | None = None  # "How much is 300 dollars in euros?" The amount, of what, into what.

    @property
    def wish(self) -> bool:
        return any(part.something for part in self.parts)


def verb_of(text: str) -> str:
    """The last one counts, and one that says which way counts more than one that only wants something."""
    text = _DONT.sub(" ", text)
    found = [(one.start(), kind) for kind, words in ((BUY, _BUYS), (SELL, _SELLS), (CHANGE, _CHANGES)) for one in words.finditer(text)]
    return max(found)[1] if found else BUY if _WANTS.search(text) else ""


def sends_it(text: str, named: list[Mention]) -> bool:
    """"Send Priya 200 euros", and not "transfer 300 dollars into euros"."""
    if not _SENDS.search(_DONT.sub(" ", text)):
        return False
    into = any(one.how == "into" for one in named)
    strict = re.search(r"\b(?:send\w*|wire|wiring|pay|give)\b", text, _I)
    return bool(strict) and not (into and not _TO_SOMEBODY.search(text) and re.search(r"\binto\b", text, _I)) or bool(_TO_SOMEBODY.search(text)) and not into


def _share(text: str) -> Fraction | None:
    text = _ALL_RIGHT.sub(" ", text)
    if part := _PART.search(text):
        return _SHARES[next(one for one in part.groups() if one).lower()]
    if percent := _PERCENT.search(text):
        many = _figure(percent[1])
        return Fraction(many) / 100 if many and 0 < many <= 100 else None
    if _HALF.search(text):
        return Fraction(1, 2)
    return Fraction(1) if _ALL.search(text) else None


def _read(text: str, at_work: bool, asked: bool, theirs: frozenset[str], known: bool) -> Part:
    said = _NOT_THIS.sub(" ", text)
    named = mentions(said)
    part = Part(named=tuple(one.code for one in named), other=any(one.code == OTHER for one in named))
    named = [one for one in named if one.code != OTHER]
    part.sends = sends_it(said, named) or bool(re.search(r"\b(?:send|wire|pay|give)\b (?:it|them|that|those|half|all)\b", said, _I))
    part.verb = "" if part.sends else verb_of(said)
    part.turn, part.back, part.it = bool(_ROUND.search(said)), bool(_BACK.search(said)), bool(IT.search(said) or re.search(r"\b(?:half|all|some|\d) (?:of )?(?:it|them|that) ?back\b|\b(?:change|turn|switch|swap) back\b", said, _I))
    part.rough = bool(_ROUGH.search(said))
    _sides(part, named, said)
    if part.rough and (say := _SAY.search(said)):  # "Some of my euros, say 100."
        code = _from_mark(say["what"])
        part.rough, part.number, part.of_code = False, Decimal(say["number"].replace(",", "")), code
        part.of = next((side for side in ("gives", "gets") if getattr(part, side) == code), "")
    if part.number is None and not part.rough:
        rest = re.sub(MARK, " ", said)
        part.share = _share(said) if (at_work or named or part.verb or part.sends or part.it) else None
        if part.share is None and (times := hearing.by_what(rest)) and at_work:
            part.times = times
        elif part.share is not None and at_work and re.search(r"\bhalf (?:of )?(?:that|as much)\b", said, _I):
            part.share, part.times = None, 0.5
        elif part.share is None:
            _bare(part, rest, at_work, asked, theirs, known)
    return part


def _sides(part: Part, named: list[Mention], text: str) -> None:
    """Which currency goes out and which comes in, by the verb and the small word in front of each."""
    if not named:
        return
    if part.sends:
        with_number = next((one for one in named if one.number is not None), None)
        out_of = next((one for one in named if one.how in ("from", "with")), None)
        if out_of and with_number and out_of.code in (USD, DOLLARS) and with_number.code not in (USD, DOLLARS):
            part.from_dollars, out_of = True, None
        measured = next((one for one in named if one.how in ("of", "in") and one.number is None and one.code not in (USD, DOLLARS)), None)  # "300 dollars' worth of my euros."
        main = out_of or (with_number if part.from_dollars else measured) or next((one for one in named if one.how != "into"), named[0])
        part.gives = main.code
        if with_number:
            part.number, part.of, part.of_code, part.more = with_number.number, "gives" if with_number.code == main.code else "worth", with_number.code, with_number.more
        return
    whose = {"gives": None, "gets": None}  # type: dict[str, Mention | None]
    buys = next((one.start() for one in _BUYS.finditer(text)), -1) if part.verb == BUY else -1
    changes = part.verb == CHANGE or part.verb != SELL and any(one.how == "into" for one in named) and part.verb != BUY or not part.verb
    loose: list[Mention] = []
    for one in named:
        if one.how == "or":
            part.rough = True
            continue
        if one.how == "of" and len(named) > 1 and one is not named[0]:
            side = "gives" if part.verb == SELL or changes and any(other.how in ("into", "in", "for", "with") for other in named if other is not one) else "gets"  # "300 dollars' worth of euros."
        elif one.how == "from" or one.start < buys and len(named) > 1:  # "Use 300 dollars to buy euros."
            side = "gives"
        elif part.verb == SELL:
            side = "gets" if one.how in ("into", "for", "in", "with") else "gives"
        elif changes:
            side = "gets" if one.how in ("into", "for", "in", "with") else "gives" if len(named) > 1 or part.verb else ""
        else:  # "Buy", or "I want".
            side = "gives" if one.how in ("for", "with") else "gets"
        if not side:
            loose.append(one)
        elif whose[side] is None or whose[side].code == one.code or one.how and not whose[side].how:  # type: ignore[union-attr]
            before, whose[side] = whose[side], one
            if before and before.code != one.code:
                other = "gets" if side == "gives" else "gives"
                whose[other] = whose[other] or before  # "Get 300 dollars in euros": the dollars are what it may cost.
        else:
            other = "gets" if side == "gives" else "gives"
            whose[other] = whose[other] or one
    part.gives, part.gets = (whose[side].code if whose[side] else "" for side in ("gives", "gets"))  # type: ignore[union-attr]
    if loose:
        part.loose = loose[-1].code
    numbers = [one for one in named if one.number is not None and one.how != "or"]
    if len({(one.number, one.code) for one in numbers}) > 1:  # "Change 300 dollars into 250 euros." It can't be both.
        part.rough, numbers = True, []
    if numbers:
        one = numbers[-1]
        part.number, part.of_code, part.more = one.number, one.code, one.more
        part.of = next((side for side in ("gives", "gets") if whose[side] is one), "")


_ANOTHER_NUMBER = re.compile(r"\b(?:make|change|instead|actually|rather|no|wait|sorry|only|just|want|say|said|meant|let's|how about|what about|buy|sell|send|convert|exchange|put|swap)\b", _I)
_ONES = re.compile(r"\b(?:no|that|this|another|the|which|yes|first|other|last|any|some)[ -]?ones?\b|\bone (?:of|more|moment|second|minute|sec|thing|question)\b", _I)


def _bare(part: Part, rest: str, at_work: bool, asked: bool, theirs: frozenset[str], known: bool) -> None:
    """A number without a currency. It's only an amount when he has asked for one, or when they speak of a trade."""
    if by := hearing.by_how_much(rest) if at_work else 0.0:
        part.number, part.more = Decimal(str(by)), True
        return
    if of_them := re.search(rf"(?<![\w.,$])({_NUMBER}) of (?:them|it|those|that|these)\b", rest, _I) if at_work or part.verb or part.sends else None:
        part.number = _figure(of_them[1])
        if part.verb in (CHANGE, SELL) and not part.gives:
            part.of = "gives"  # "Put 300 of it into euros."
        elif one := next((each for each in ("gives", "gets") if getattr(part, each) and getattr(part, each) not in (USD, DOLLARS)), ""):
            part.of, part.of_code = one, getattr(part, one)  # "Buy euros, 200 of them."
        return
    rest = _ONES.sub(" ", hearing.without_references(hearing.without_asides(rest)))
    if only := _ONLY_A_NUMBER.fullmatch(rest):
        numbers = [only["number"]]
    else:
        numbers = [one[0] for one in re.finditer(rf"(?<![\w.,$]){_NUMBER}(?!\w)", rest, _I)]
    found = [number for one in numbers if (number := _figure(one)) is not None and f"{number:f}" not in theirs]
    if re.search(r"(?<![\w-])-\s?\d|\b(?:minus|negative) ", rest, _I):
        found = [-abs(one) for one in found]
    if not found:
        return
    about = at_work or part.gives or part.gets or part.verb and (part.back or part.it) or part.sends
    if about and (asked and len(found) == 1 or known and (only or _ANOTHER_NUMBER.search(rest))):
        part.number = found[-1]


# ---- What they ask ----

_ADVICE = re.compile(
    r"\b(?:will|would|could|is|are|does|do you think|think|gonna) (?:it|they|(?:the |my )?x[A-Z]+|the (?:exchange )?(?:rate|price)|rates|prices)(?:'ll| will| is| are)?(?: \w+){0,2} (?:go(?:ing|es)? (?:up|down)|ris(?:e|ing)|fall(?:ing)?|drop(?:ping)?|climb(?:ing)?|crash(?:ing)?|recover\w*|get (?:cheaper|better|worse|stronger|weaker|more expensive)|improve|keep (?:going|rising|falling)|strengthen|weaken)\b|"
    r"\b(?:should (?:i|we)(?! (?:say|call|spell|wait on the line))|would you(?= (?:buy|sell|change|hold|keep|wait|do\b))|what would you do|do you (?:recommend|advise|suggest)|(?:any|your) advice|your opinion|forecasts?|predict\w*|better off|is it (?:better|smart|wise)|(?:good|bad|right|best|wrong|great|better) (?:time|moment|investment|idea|bet|deal)|worth (?:buying|selling|holding|waiting|changing)|safest?(?= x[A-Z]| currency| to hold))\b|"
    r"\bwhich (?:one |currency )?(?:is|would be|will be|should) (?:the )?(?:better|best|strongest|stronger|safest|safer|i\b)|\bwhere(?:'s| is| are) (?:it|(?:the )?(?:x[A-Z]+|rates?|exchange rate)) (?:going|headed|heading)\b|\bhow (?:high|low|far) (?:will|can|could)\b|\b(?:is|are) (?:the )?x[A-Z]+ (?:\w+ )?(?:safe\w*|better|stronger|strong|weak|a good \w+|worth it)\b|\bwhat will (?:it|the x[A-Z]+|x[A-Z]+|the rate) (?:do|be)\b", re.IGNORECASE
)
_CASH = re.compile(r"\b(?:withdraw\w*|atm|cash ?(?:machine|point)|cash (?:it|them|my x[A-Z]+) out|(?:in|as|for|get|have|pick up) (?:\w+ )?(?:cash|notes|banknotes|coins and notes)|(?:pick|collect) (?:it|them|my x[A-Z]+|the x[A-Z]+)(?: up)?|deliver\w*|by (?:mail|post)|(?:on|to) (?:my|a) (?:travel )?card|bring (?:it|them) (?:to|over|home))\b", _I)
_WHICH = re.compile(
    r"\b(?:which|what)(?: other| foreign| kinds? of| sorts? of)* (?:currenc(?:y|ies)|monies|money)\b(?=[^.?!]*\b(?:do|can|have|hold|got|there|you|offer|possible)\b)|\b(?:can|could|do) (?:you|i|we)\b(?:(?! \d)[^.?!])*\b(?:change|exchange|hold|keep|have|do|handle|deal in|deal with|offer|take|buy|sell)\b (?:any )?(?:foreign |other )?(?:money|currenc(?:y|ies))\b|"
    r"\bforeign (?:money|currenc(?:y|ies)|exchange)\b", _I
)
_DO_YOU = re.compile(rf"\b(?:do you (?:have|do|take|handle|hold|sell|offer|deal in|deal with|change)|can i (?:hold|have|keep|get|buy)|can you (?:do|change|get)|have you got|is there|are there)\b[^.?!\d]*{MARK}", _I)
_HOLD = re.compile(
    rf"\bhow (?:many|much)\b[^.?!]*(?:\b(?:do i|have i|i've|i) (?:\w+ )?(?:have|got|hold|own)\b(?! to\b)|\b(?:are|is) (?:there|left|on (?:my|the) account|in (?:my|the) (?:account|balance))\b)|\bdo i (?:still |even )?(?:have|hold|own) (?:any |some )?(?:{MARK}|foreign money)|\bhave i got (?:any )?(?:{MARK}|foreign)|\bmy {MARK} (?:balance|account)\b|\bwhat(?:'s| is) (?:my|the) {MARK} balance\b|\b(?:what|which)(?: foreign)? (?:currencies|money) do i (?:have|hold)\b|\bwhat (?:do|have) i (?:have|got|hold)(?: left)? in {MARK}|\bwhat(?:'s| is) (?:on|in) my {MARK} (?:account|balance)|\bwhat(?:'s| is) (?:on|in) my account\b", _I
)
_FEE = re.compile(r"\b(?:fees?|commission|charges?|spread|what does it cost|(?:what|how much) (?:will|would|does|is) (?:it|that|this)(?: going to)?(?: all)? cost|costs? (?:extra|me anything|anything|to change|to exchange)|(?:anything|something|how much) (?:comes? |goes? |is )?on top)\b", _I)
_FEE_OF_IT = re.compile(r"\b(?:costs?|charges?|fees?|commission)\b[^.?!]*\b(?:to|for|when i|if i) (?:chang|exchang|convert|swap)\w*|\b(?:chang|exchang|convert|swap)ing\b[^.?!]*\b(?:cost|charge|fee)|\b(?:fees?|commission)\b", _I)
_SOURCE = re.compile(r"\b(?:where|who)\b[^.?!]*\b(?:rate|price|figure)s?\b[^.?!]*\b(?:from|sets?|makes?|decides?)\b|\bwhere (?:do|did|does|is|are) (?:you|it|that|they|these|those)\b[^.?!]*\b(?:get|got|come|coming|from)\b[^.?!]*\b(?:rate|from)\b|\b(?:is|are) (?:that|this|it|the|these|those) (?:the |a )?(?:(?:real|live|actual|market|official|today's|current)\b(?: (?:exchange )?rates?)?|rates? (?:real|live|made up|simulated))|\bhow (?:old|fresh|recent) is (?:that|the) rate\b", _I)
_RATE = re.compile(
    rf"\bhow (?:many|much)\b(?! (?:do|did|does|will) (?:i|you|we|it) (?:have to|need to) )|\bwhat(?:'s| is| are| does| do| would|'d)\b[^.?!]*(?:{MARK}|\bworth\b|\brate\b)|\b(?:exchange )?rates?\b|\bworth\b|\bwhat (?:do|would|will|can) i get\b|\b(?:trading|going) (?:at|for)\b|\bhow(?:'s| is) the {MARK}", _I
)
_AND_IN = re.compile(rf"\W*(?:(?:and|so|ok|okay|what|how|about|or)\W+)*in {MARK}\s*\?\W*", _I)  # "And in shekels?"
_HOW_LONG = re.compile(r"\bhow (?:long|soon|fast|quick\w*)\b|\bwhen (?:will|is|does|do|can)\b", _I)
_QUESTION = re.compile(r"\?\W*$|^\W*(?:(?:so|and|but|oh|ok|okay|well|then|hi|hello|yes|no|sorry|wait|please|tell me)\W+)*(?:what|how|which|who|where|when|why|is|are|does|do i|do you|did|will|would|should|am i|have i|have you)\b", _I)
_IF = re.compile(r"\b(?:if|suppose|say|imagine|when) (?:i|we)\b", _I)


def _is_wish(text: str, named: list[Mention]) -> bool:
    """"Can you change 300 dollars into euros?" wants it done. "How many euros is 300 dollars?" only asks."""
    if _IF.search(text) or re.match(r"\W*(?:(?:so|and|but|oh|ok|okay|well|hi|hello)\W+)*(?:how|what|when|why|which|who|is|are|does|do (?:i|you|they)|did|should)\b", text, _I):
        return False
    return bool((_CAN_YOU.search(text) or re.match(r"\W*(?:how|what) about\b", text, _I)) and (verb_of(text) or sends_it(text, named)) and (named or IT.search(text)) and (any(one.number is not None for one in named) or _share(text) is not None or IT.search(text) or len(named) > 1))


def _asks(text: str, named: list[Mention], at_work: bool, recent: bool) -> str:
    foreign = [one for one in named if one.code not in (DOLLARS, USD)]
    about = bool(foreign or at_work or recent)
    if about and (_ADVICE.search(text) or coins.ADVICE.search(text)):
        return "advice"
    if foreign and (coins.which(text) or coins._OTHERS.search(text) or coins._GENERIC.search(text) or _METAL.search(text)) and not re.search(r"\b(?:what do i have|balance)\b", text, _I) and (verb_of(text) or re.search(r"\b(?:with|into|for)\b", text, _I)) and not sends_it(text, named):
        return "coin"
    if about and (foreign or recent or at_work) and _CASH.search(text):
        return "cash"
    if not (question := bool(_QUESTION.search(text))) and not _WHICH.search(text):
        return ""
    if _WHICH.search(text) and not foreign and not any(one.number is not None for one in named):
        return "which"
    if _HOLD.search(text) and (named or re.search(r"\b(?:foreign|currenc\w+)\b", text, _I)):
        return "held"
    if about and _SOURCE.search(text):
        return "source"
    if about and _FEE_OF_IT.search(text):
        return "fee"
    if _DO_YOU.search(text) and foreign and not any(one.number is not None for one in named):
        return "which"
    if foreign and _AND_IN.fullmatch(text) or foreign and _RATE.search(text) or (at_work or recent) and re.search(r"\brates?\b", text, _I) and _RATE.search(text) and not coins.talk(text):
        return "fee" if _FEE.search(text) and not foreign else "rate"
    if (at_work or recent or foreign) and _FEE.search(text) and question:
        return "fee"
    return "how" if at_work and _HOW_LONG.search(text) else ""


def _to_convert(text: str, named: list[Mention]) -> tuple[Decimal | None, str, str] | None:
    """"How many pesos do I get for 100 dollars?" The amount, of what, into what. Without an amount: "that", or one of them."""
    named = [one for one in named if one.code != OTHER]
    if not named:
        return None
    counted = next((one for one in named if one.number is not None), None)
    if counted:
        other = next((one.code for one in named if one.code != counted.code), "")
        return counted.number, counted.code, other
    wanted = re.search(rf"\bhow (?:many|much)(?: of)?(?: my| the)? ({MARK})", text, _I)
    if IT.search(text) or _AND_IN.fullmatch(text) or re.search(r"\b(?:would|will|do|can) i (?:get|have|receive)\b", text, _I):
        return None, "", _from_mark(wanted[1]) if wanted else named[-1].code
    if wanted and len(named) > 1:
        return Decimal(1), next(one.code for one in named if one.code != _from_mark(wanted[1])) if len({one.code for one in named}) > 1 else named[0].code, _from_mark(wanted[1])
    return Decimal(1), named[0].code, next((one.code for one in named[1:] if one.code != named[0].code), "")


# ---- A whole line ----

_AND = re.compile(r"(?:,|\.|;)?\s*\b(?:and then|and also|and after that|and|then|plus|also|after that)\b\s*|[.;]\s+", _I)
_YES_AND = re.compile(r"\W*(?:(?:yes|yeah|yep|yup|sure|ok|okay|go ahead|do it|please)\W+)+(?:and(?: then| also)?|also|plus|then)\b(?! (?:that|it|make|change it)\b)\W*", _I)


_A_SUM = re.compile(rf"\W*(?:also )?{_NUMBER} {MARK}(?:\W+(?:please|too|as well))*\W*", _I)


def _two(text: str) -> tuple[str, str]:
    """"Change 100 dollars into euros and send them to Priya": the first, and the second."""
    for cut in _AND.finditer(text):
        first, second = text[: cut.start()], text[cut.end() :]
        one, other = mentions(first), mentions(second)
        does = [verb_of(first) or sends_it(first, one), verb_of(second) or sends_it(second, other) or re.search(r"\b(?:send|wire|pay|give) (?:it|them|that|half|all)\b", second, _I)]
        does[1] = does[1] or bool(one and one[-1].number is not None and _A_SUM.fullmatch(second))  # "Buy 200 euros and 100 pounds."
        if not all(does) or CORRECTS.match(second) or _QUESTION.search(first) and not _CAN_YOU.search(first):
            continue
        if (one or IT.search(first)) and (other or IT.search(second)) and (any(part.number is not None for part in one) or _share(first) is not None or len(one) > 1 or IT.search(first)):
            return first, second
    return text, ""


def sentences(text: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.?!])\s+", text) if re.search(r"\w", part)]


def hear(text: str, at_work: bool = False, asked: bool = False, theirs: frozenset[str] = frozenset(), known: bool = True, recent: bool = False, which: bool = False) -> Heard:
    """`at_work`: a trade is being talked about. `asked`: he asked how much, so a number alone is an answer. `theirs`: their ID and the digits of their phone, which are
    no amount. `known`: he knows who they are, so a number he hasn't asked for isn't one of those. `recent`: foreign money is what they spoke of last."""
    whole = plain(text, which)
    if at_work and (also := _YES_AND.match(whole)) and (verb_of(rest := whole[also.end() :]) or mentions(rest)):
        return Heard(text=whole, later=rest, also=True, of_money=True)
    heard = Heard(text=whole)
    whole, heard.later = _two(whole)
    for one in sentences(whole):
        named = mentions(one)
        foreign = any(each.code not in (DOLLARS, USD) for each in named)
        heard.of_money = heard.of_money or foreign
        if not _is_wish(one, named) and ((asks := _asks(one, named, at_work, recent)) or _QUESTION.search(one)):
            heard.question = bool(_QUESTION.search(one))
            heard.asks = heard.asks or asks
            if asks == "rate":
                heard.convert = _to_convert(one, named)
            continue
        if _WEIGHS.search(one) and not verb_of(one):
            continue
        for piece in _pieces(one):
            part = _read(piece, at_work or bool(heard.parts), asked, theirs, known)
            if part.something:
                heard.parts.append(part)
    if not heard.asks and heard.parts and any(part.other for part in heard.parts):
        heard.asks = "which"
    return heard


_WEIGHS = re.compile(r"\b(?:weigh\w*|heavy|lost|gained|baby|dog|suitcase|luggage|steps?|foot|feet|tall)\b", _I)


def _pieces(text: str) -> list[str]:
    """"Change 300 dollars into euros, no wait, pounds": what they said, and what they put in its place."""
    pieces = [piece for piece in CORRECTS.split(text) if re.search(r"\w", piece or "")]
    return pieces or [text]


# ---- Held against what he has read out ----


def agrees(text: str) -> bool:
    return bool(_AGREES.search(text) or re.search(r"\b(?:exchange|change|convert) (?:it|that|them)\b", text, _I))


