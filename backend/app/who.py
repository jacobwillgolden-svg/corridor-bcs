"""Who the caller says they are. The money rules and the script both read it here, so they can't disagree.

Once a caller is verified, the account stays open for them and for nobody else. When they turn out to be another customer, by the
numbers they say here or by the words in `handover`, the rules forget the first one, and he asks again.
"""

from __future__ import annotations

import re

from app import hearing
from app.policy import caller_digit_stream, digits_misheard

CUST = re.compile(r"(?:\bcust(?:omer)?\b[^\d$]{0,30}?|\bc[\s-]*)(\d{4})(?!\d)", re.IGNORECASE)
ID = re.compile(r"(?:\bcust(?:omer)?\b|\bc(?=[\s-]*\d)|\bid\b|\baccount\b)[^\d$]{0,30}?(\d{4})(?!\d)", re.IGNORECASE)
PHONE = re.compile(r"(?:\blastfour\b|\b(?:tele)?phone\b|\bmobile\b|\bending\b|\bdigits\b)[^\d$]{0,30}?(\d{4})(?!\d)", re.IGNORECASE)
PAYMENT = re.compile(  # "PAY-24018", and "my reference number is 24018".
    r"\b(?:pay(?:ment)?(?: number)?|(?:payment|transfer|reference|tracking|confirmation)(?: (?:number|no\.?|reference|code|id)){1,2}(?:'s| is)?)[-\s#:]*(\d{5})\b(?!\s*(?:dollars?|bucks|usd)\b)", re.IGNORECASE
)
# "My phone is 917 555 4412", with all of its digits, and "4412 is my phone".
_WHOLE_PHONE = re.compile(r"(?<![\d$.,-])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?(\d{4})(?![\d.,]*\d)(?!\s*(?:dollars?|bucks|usd)\b)")
_LONG_PHONE = re.compile(r"(?<![\d$.,+-])(?:\+\d{1,3}|0\d{1,4})(?:[\s.-]?\(?\d{2,5}\)?){1,4}(?![\d.,]*\d)")  # "020 7946 4412", "+507 6123 4412".
_NO_NUMBER_AFTER = r"(?![^.?!]{0,20}\d)"  # In "1004 phone 1188" the word goes with the second.
_PHONE_FIRST = re.compile(rf"(?<![\d$.,])(\d{{4}})(?=(?:'s| is| are|,)? (?:for )?(?:my |the )?(?:phone|lastfour|digits|cell|mobile)\b{_NO_NUMBER_AFTER})", re.IGNORECASE)
_ID_FIRST = re.compile(rf"(?<![\d$.,])(1\d{{3}})(?=(?:'s| is|,)? (?:for )?(?:my |the )?(?:customer|cust|id)\b{_NO_NUMBER_AFTER})", re.IGNORECASE)
LIKE_AN_ID = re.compile(r"(?<![\d$.,])10\d\d(?![\d.,]*\d)")  # As on the page: CUST-1001. It tells two unnamed numbers apart, and no more.
IN_PAIRS = re.compile(r"(?<![\d$.,:-])(\d{2})[\s:](\d{2})(?![\d.,:]\d|\d)(?!\s*(?:dollars?|bucks|usd|cents?|minutes|hundred)\b)", re.IGNORECASE)
ONLY_ID = re.compile(r"(?:\W|\d|\b(?:and|then|my|the|phone|lastfour|digits|number|is|it|it's|its|that|ends?|ending|in|with|no|uh|um|pin|code|of|last|four|are|cell|mobile|love|dear|honey|darling|mate|sir|madam|ma'am|please|thanks|sorry|oh|here|you|go|so|there|okay|ok|yes)\b)*", re.I)

_DIGIT = (
    r"(?:zero|oh|o|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
    r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|double|\d)"
)
_SPOKEN_DIGITS = re.compile(  # Never cut between "ninety" and "nine".
    rf"\b{_DIGIT}(?:[\s,-]+{_DIGIT}){{2,}}\b(?![\s-]*(?:hundred|thousand|dollars?|bucks|cents?))(?!(?<=ty)[\s-]+(?:one|two|three|four|five|six|seven|eight|nine)\b)", re.IGNORECASE
)
# "Take it from my account, 2500 dollars" names no customer.
_CUSTOMER = re.compile(
    r"(?:(?:\bcust(?:omer)?\b|\bid\b)[^\d$]{0,30}?|\bc[\s-]*(?=\d))(?<!\bsince )(\d{4})(?!\d)(?!\s*(?:dollars?|bucks|usd[ct]?)\b)|"
    r"\baccount (?:number |id )?(?:is )?(\d{4})(?!\d)(?!\s*(?:dollars?|bucks|usd[ct]?|to|in|for)\b)",
    re.IGNORECASE,
)
_ABOUT_THEM = re.compile(  # A question about another customer, or money for one, and not "I'm customer 1004".
    r"\b(?:check|look(?:ing)? (?:up|at|into)|see|tell me|show me|about|does|did|has|how much (?:does|is in)|whose|who is|who's|is there|do you (?:have|know)|info\w*|details|send|sending|transfer|pay|wire|give|"
    r"move)\b[^.?!]{0,50}$", re.IGNORECASE
)
_I_AM_ONE = re.compile(r"\b(?:i'm|im|i am|i meant|i mean|this is|it's|mine|my|use|wrong|switch|open|log|sorry|actually|not)\b[^.?!]{0,30}$", re.IGNORECASE)
_I_AM_CUSTOMER = re.compile(r"\b(?:i'm|i am|im|this is|new|next|now) customer (?:number |id |no\.? )?([\w-]+)", re.IGNORECASE)
_BOTH_NUMBERS = re.compile(r"(?:(?<=(?i:cust)-)|(?<![\d$.,-]))(1\d{3})\W{1,4}(?:and\W+|phone\W+|lastfour\W+)?(\d{4})(?![\d,.]*\d)(?!\s*(?:dollars?|bucks|usd))")
_MINE_ENDS_IN = re.compile(r"\bmy (?:\w+ )?(?:number|phone|mobile|cell)\b[^.?!\d]{0,14}\bend(?:s|ing)(?: (?:in|with))? (\d{4})(?!\d)", re.IGNORECASE)
_BARE = re.compile(r"(?:\W|\b(?:sorry|oops|no|not|wait|now|and|so|ok|okay|please|it's|its|i'm|im|i am|mine|is|my|number|wrong|one|customer|cust|id|instead|here|the|for|use|actually|then|rather|than|do|we|let's|on|account|switch|to|open|change|try|log|in|as|me|make)\b)*", re.IGNORECASE)


def write_digits(text: str, phone: str = "") -> str:
    """'one oh oh one' as 1001, and 'last four' out of the way of the four digits that follow it. `phone` is written for a whole phone number, or else its last four."""
    text = digits_misheard(re.sub(r"\blast[\s-]+(?:four|4)\b", "lastfour", text, flags=re.IGNORECASE))

    def digits(match: re.Match[str]) -> str:
        found = caller_digit_stream([match.group(0)])
        if len(found) in {10, 11}:
            return found  # A whole phone number.
        return " ".join(re.findall(r"\d{4}", found) if len(found) != 5 else [found]) if len(found) in {4, 5, 8} else match.group(0)

    text = re.sub(r"\bone thousand(?: and)? (?:one|two|three|four)\b(?!\s+(?:dollars?|bucks|hundred))", digits, text, flags=re.IGNORECASE)
    text = re.sub(r"\b(10\d\d)(\d{4})\b", r"\1 \2", _SPOKEN_DIGITS.sub(digits, text))  # Not the account number 12345678.
    text = _LONG_PHONE.sub(lambda match: phone or _last_four(match) if _last_four(match) != match[0] else match[0], text)
    text = _WHOLE_PHONE.sub(phone or r"lastfour \1", text)
    return _ID_FIRST.sub(r"customer \1", _PHONE_FIRST.sub(r"lastfour \1", text))


def _last_four(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match[0])
    return f"lastfour {digits[-4:]}" if len(digits) > 8 else match[0]


_A_PHONE = "wholephone"
_THEIR_PHONE = re.compile(  # "Her number is 917 555 1188." "It's my sister's number, 917 555 1188, if that helps." "You can text her on 917 555 1188."
    r"(?:\b(?:and|also|oh|ok|okay|so|well|by the way|here's|here is|this is|it's|it is|that's|that is|let me give you|you can|please)\b[\s,.:]*)*"
    r"(?:\b(?:her|his|their|(?:(?:my|our|the) (?:\w+ )?)?(?!(?:it|that|what|here|there|let|who|how|he|she)'s)\w+'s) (?:(?:new|old|other|own|work|home|cell|mobile|phone|telephone) )*(?:number|phone|cell|mobile|telephone)(?: is| would be)?|\b(?:call|text|reach|ring|message) (?:her|him|them) (?:on|at))"
    rf"[\s,:]*{_A_PHONE}\b(?:[\s,]*\b(?:if that helps|if you need it|by the way|just in case|please|thanks|thank you)\b)*", re.IGNORECASE
)
_OF_THE_PAYMENT = re.compile(  # What may stand beside it, for the account to stay as it is.
    r"\b(?:send|sending|pay|paying|wire|wiring|transfer|transferring) (?:it|that|this|some|money|cash|the|her|him|them|to|an?|\$?\d)\b|\b(?:it's|it is|this is|that's) for (?:my|our) \w+|\b(?:goes|going) to (?:my|our) \w+|\b(?:her|his|their) name is \w+|"
    r"\$ ?\d|\b\d[\d,.]* ?(?:dollars|bucks)\b|\bwhat (?:it|that) costs\b", re.IGNORECASE
)
_OF_AN_ACCOUNT = re.compile(  # Or somebody has the phone, or they want to see somebody's.
    r"\b(?:accounts?|balance|hers|mine|yours|theirs|she|he|they|who|whose|did|does|has|have|had|got|last|sent|history|payments|limits?|now|next|turn|instead|wrong|switch|show|check|see|look|open|do|try|use|log|sign|verify|identify|help|from|behalf|person|phone|call|line|yourself|"
    r"customer|client|caller|ids?|me now|myself|i'm (?!sending|paying|wiring|transferring)\w+|i am (?!sending|paying|wiring|transferring)\w+|here|speaking|"
    r"(?:and|about|with|for) (?:her|him|them)(?! \w)|now (?:her|him|them)|this is (?:my|his|her|our) \w+)\b|\b(?:let|take|serve) (?:me|us|him|her|them)\b|\b(?:her|him|them) (?:in|on|over|through|first|too|also)\b", re.IGNORECASE
)


def _only_a_phone(text: str) -> bool:
    """"My sister's number is 555-123-4567." By itself, or beside what they say of the payment, that says nothing about who is on the line. Anything
    else does: a false alarm costs a question, and a miss costs somebody's secrets."""
    numbers = re.search(r"(?<![\d$.,])\d{4}(?![\d.,]*\d)(?!\s*(?:dollars?|bucks|usd[ct]?)\b)", text, re.IGNORECASE) or IN_PAIRS.search(text)
    beside, found = _THEIR_PHONE.subn(" ", text)
    if not found or numbers or _A_PHONE in beside or _OF_AN_ACCOUNT.search(beside):
        return False
    return all(_OF_THE_PAYMENT.search(part) for part in re.split(r"[.?!;:,]+(?!\d)", beside) if re.search(r"\w", part))


def another(text: str, customer: str, phone: str = "", line: str = "") -> str:
    """What a verified caller's numbers say about an account that isn't theirs: "claims", they are that customer now, "asks", they only
    ask about it, or nothing. `customer` and `phone` are the numbers that were checked, `line` what he had just said."""
    from app import lead  # It needs the rules, and they need this module.

    said = hearing.without_account_numbers(PAYMENT.sub(lambda said: " " * len(said[0]), (text or "").replace("\u2019", "'")))
    text = write_digits(said)
    if lead.ON and _A_PHONE in (alone := write_digits(said, _A_PHONE)):
        if _only_a_phone(alone):  # The model knows whose number that is.
            text = alone.replace(_A_PHONE, " ")
        elif phone and set(re.findall(r"\blastfour (\d{4})\b", text)) - {phone}:
            return "claims"
    if re.search(r"\b(?:id|cust(?:omer)?|phone)\b", said, re.IGNORECASE):
        text = IN_PAIRS.sub(r"\1\2", text)
    for both in _BOTH_NUMBERS.finditer(text):
        if (customer != both[1] or phone and both[2] != phone) and not _ABOUT_THEM.search(text[: both.start()]):
            return "claims"
    asks, whose = "", re.search(r"\bwho(?:'s| is)? (?:it|is it|this|for|should)\b|\bnames?\b", line, re.IGNORECASE)
    for named in _CUSTOMER.finditer(text):
        number, before = named[1] or named[2], text[: named.start()]
        if number == customer or named[2] and whose and re.search(r"[^\W\d_]{2}", before) and not LIKE_AN_ID.fullmatch(number):
            continue  # "Ravi Kumar, account 5678", when he asked who gets it.
        if _I_AM_ONE.search(before) or not _ABOUT_THEM.search(before) and "?" not in text[named.end() :][:3]:
            return "claims"  # "Customer 1004.", "customer 1004 here": that is how people say who they are.
        asks = "asks"
    if phone and (mine := _MINE_ENDS_IN.search(text)) and mine[1] != phone:
        return "claims"
    if phone and (theirs := PHONE.search(text)) and theirs[1] != phone and not re.search(r"\b(?:her|his|their|recipient's|\w+'s)\W+$", text[: theirs.start()], re.IGNORECASE):
        return "claims"
    how_much = re.search(r"\bhow much\b|\bamount\b|\bsend less\b|\bswap less\b", line, re.IGNORECASE)
    for alone in LIKE_AN_ID.finditer(text):  # "Mine is 1004." "Not 1001, 1004."
        if not how_much and alone[0] != customer and _BARE.fullmatch(f"{text[: alone.start()]} {text[alone.end() :]}".replace(customer, " ")):
            return "claims"
    if (numbered := _I_AM_CUSTOMER.search(text)) and numbered[1] != customer and re.search(r"\d", numbered[1]):
        return "claims"
    return asks


def starts_a_call(text: str) -> bool:
    """"Hello, what's my balance?", after he has said goodbye: he can't know who that is."""
    return bool(re.match(r"\W*(?:hi|hello|hey|hiya|good (?:morning|afternoon|evening|day))\b", text or "", re.IGNORECASE))


def says_an_amount(text: str) -> bool:
    """A number that isn't the ID or the phone's digits: "sorry, make it 250"."""
    from app.numbers import extract_numbers

    text = IN_PAIRS.sub(r"\1\2", write_digits(text or ""))
    if ONLY_ID.fullmatch(re.sub(r"\b(?:cust(?:omer)?|id)\b", " ", text, flags=re.IGNORECASE)):
        return False
    for number in (CUST, ID, PHONE):
        if found := number.search(text):
            text = text[: found.start(1)] + "    " + text[found.end(1) :]
    return bool(extract_numbers(text))
