"""What he says, held against what the tools gave on this call, when the model leads.

Three steps before the check of old. `without_small_talk` takes out what claims nothing: "asking is free", "if somebody tells you to hurry".
`untrue` finds what sounds like small talk and is false here. It goes by what a clerk with a few tools can have done, heard or known: he has
reserved nothing, no bank has told him anything, and no tool gave him a day. And `worked_out` takes the figures that follow from the tools' own
as said: the total, what is left after it, half a bitcoin.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from app import coins, countries
from app.guard import _negated
from app.numbers import extract_numbers, scan_money
from app.seed import COINS, SPOKEN_CURRENCY

if TYPE_CHECKING:
    from app.calls import CallState

_I = re.IGNORECASE
_NAME = r"(?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?"


def learn(state: CallState, name: str, args: dict[str, Any], result: dict[str, Any]) -> None:
    """What of a tool's answer belongs together: this way with its fee and its time, this coin with its price."""
    if name in ("get_quote", "prepare_transfer"):
        if result.get("allowed"):
            state.over = 0.0
        elif result.get("reason") == "over limit":
            state.over = next(iter(extract_numbers(str(args.get("amount_usd") or ""))), 0.0)
    if not result.get("allowed"):
        return
    if name == "compare_ways":
        state.ways = {(coins.which(one["way"]) or ["dollars"])[0]: (float(one["fee_usd"]), float(one["eta_minutes"])) for one in result["ways"]}
        state.ways_keep = {float(one["keeps_promise_in_100"]) for one in result["ways"]}
        state.compared_usd = float(result["sending_usd"])
        state.rates.update(_rate_of(state, str(result.get("destination") or "")))
    elif name == "look_up_rate" and result.get("one_dollar_is"):
        state.rates[str(result["currency"])] = float(result["one_dollar_is"])
    elif name == "look_up_rate":
        state.rates[(coins.which(str(result["what"])) or [""])[0]] = float(result["one_is_worth_in_dollars"])
    elif name == "look_at_account" and "left_today_usd" in result:
        state.left_seen = float(result["left_today_usd"])
    elif name == "look_at_account" and "people" in result:
        state.people = {str(one["name"]): one for one in result["people"]}
    elif name == "look_at_account" and "payments" in result:
        state.many_paid = len(result["payments"]) + int(result.get("older_ones") or 0)
    elif name == "confirm_transfer" and not result.get("idempotent"):
        state.many_paid += bool(state.many_paid)
        state.left_seen = None  # It's less now, and he looks again.


def _rate_of(state: CallState, place: str) -> dict[str, float]:
    corridor = state.policy.payments.find_corridor(place)
    return {corridor["receive_currency"]: float(corridor["rate"])} if corridor and corridor.get("rate") else {}


# ---- What claims nothing, and what can be worked out ----

_ASKING = re.compile(  # "Asking is free." "You can still change your mind, that costs nothing."
    r"\b(?:correct|stop|change|ask|tell)(?: \w+){1,3},? and it(?:'s| is) free\b|\b(?:advertised?|sold|offered|called|billed) (?:as|for) free\b|\b(?:asking|looking|comparing|trying|checking|correcting|a (?:quote|price|question|chat|look)|quotes?|questions?|talking|changing your mind|waiting|(?:that|it|this)(?= (?:costs?|won't cost|doesn't cost)[^.?!]*\bto (?:ask|look|wait|check|change)\b))"
    r"(?:'s| is| are| comes?)? ?(?:always |still )?(?:free(?: of charge)?|costs? (?:you )?nothing|(?:doesn't|don't|won't) cost (?:you )?(?:anything|a (?:thing|cent|penny))|for free|on the house)\b|"
    r"\b(?:ask|look|wait|change your mind|say no|back out)\b[^.?!]{0,12}, (?:that|it) (?:costs? (?:you )?nothing|(?:doesn't|won't) cost (?:you )?(?:anything|a (?:thing|cent))|is free|'s free)\b|\b(?:nothing's|nothing is|nothing has|you haven't|you won't be|nothing was|you've not)(?: been)? charged\b", _I
)
_SOMEBODY_ASKS = re.compile(  # What somebody else says, or what they may want instead. What he says to that is still read.
    r"^\W*(?:(?:and|but|so|well|also|now)\W+)*(?:if|when|whenever|once) (?:(?:somebody|someone|anybody|anyone|they|he|she|a (?:stranger|caller|man|woman)|people|the (?:bank|police)|(?-i:[A-Z][a-z]+))(?:'s)?(?: \w+){0,3}? (?:tells?|telling|asks?|asking|says?|saying|calls?|calling|wants?|rush\w*|push\w*|pressur\w*|claim\w*|insist\w*|offer\w*|promis\w*)|"
    r"you(?:'d| would)?(?: \w+)? (?:want|make|mean|meant|prefer|rather|like|change|said))\b[^,.;!?]*,", _I
)
_IDIOMS = tuple((re.compile(said, _I), means) for said, means in (  # Money's words in no money's sense.
    (r"\bfeel free\b(?: to)?", "please"), (r"\bfree (?:advice|spirit|speech|country|hand|will|time|evening|day|weekend|as a \w+)\b", "good advice"), (r"\b(?:i'm|i am|you're|you are|we're|she's|he's) free\b(?! (?:of charge|of fees))", "I have time"),
    (r"\bnothing(?:'s| is| in life is| in life's) (?:ever |really |entirely )?free\b|\bno such thing as (?:a )?free\b(?: lunch)?|\b(?:doing )?nothing(?:'s| is) free\b", "that's life"),
    (r"\bfree to (?=(?:ask|say|go|think|talk|change|leave|look|laugh|choose|call|wander)\b)", "welcome to "),
    (r"\bno (?:upper )?limits? (?:to|on) (?:my|your|his|her|their|the) (?!account|transfers?|payments?|dollars|coins|swaps|daily|amount)\w+", "plenty of it"), (r"\b(?:off|the sky's the) limits?\b(?= )?", "far"), (r"\bthat's (?:the|my) limit\b(?= (?:of|for) (?:jokes|paper|patience))", "that's it"),
    (r"\bas (?:much|far|little) as i (?:can|could|may|know|dare)(?: \w+)?\b", "all I can say"), (r"\byou're (?:quite |perfectly |absolutely |very much )?allowed to (?!send|swap|move|pay|transfer)\w+", "you may"),
    (r"\b(?:cost(?:s|ing)?|los(?:e|es|ing)) (?:you |me |any |no |some |a little |much )*(?:sleep|time|patience|face|weight|hair|heart|nerve|nerves|breath)\b(?: over)?", "worries you"),
    (r"\b(?:nothing|not much|little) to (?:worries you|lose sleep over|worry about)\b(?=[^.?!]*\W*$)", "fine"), (r"\b(?:goes|went|gone|sails|flew) (?:right |straight |clean )?(?:over|through|to|out of) (?:my|your) (?:head|mind)\b", "was lost on me"),
    (r"\bi(?:'ve| have) (?:just |already )?let (?:go of (?:it|that)|you (?:talk|go on|finish|wait))\b", "that's behind me"), (r"\bi(?:'ve| have) (?:just |also |even )?brought (?:a|an|my|some|the)\b", "I have a"),
    (r"\bno (?:customer )?ID (?:needed|required|necessary)\b(?! (?:to (?:send|swap|pay)|for (?:sending|swaps?|your)))", "no need"),
))
_CANT_SAY = re.compile(  # "Whether it'll work tomorrow I can't tell you." Either way round it tells nothing.
    r"\b(?:whether|if|which|who|what|why|how|when|where)\b(?:[^,;:.!?]|[,.](?=\d))*?,? (?:i|we)(?: (?:can't|cannot|couldn't|don't|won't|wouldn't|may not)(?: \w+)? (?:say|tell|know|see|promise)(?: you)?|'d have to (?:try|look|check|ask|guess))\b|"
    r"\b(?:i|we) (?:can't|cannot|couldn't|don't|won't|wouldn't)(?: \w+)? (?:say|tell|know|see|promise)(?: you)? (?:whether|if|which|why|how|when|what)\b[^,;:.!?]*", _I
)
_MAY_DIFFER = re.compile(r"\b(?:may|might|could|will|'ll|can) (?:\w+ )?(?:be|look) (?:\w+ )?(?:different|something else|another one|new)(?: (?:tomorrow|later|tonight|by then|next \w+|in \w+ \w+))?\b", _I)
_ONCE_ANYTHING = re.compile(r"\b(?:once|when|after|until|till|as soon as) (?:i|we)(?:'ve| have|'m| am|'re) (?:finished|done|through|there)\b|\b(?:once|after|when|if) (?:something|anything|one|a (?:payment|transfer))(?:'s| is| has)(?: been)? (?:gone(?: out)?|sent|out|left)\b", _I)
_UNDER_SO_LONG = re.compile(r"\b(?:less than|under|within|at most|no more than|inside) ((?:[\w-]+ )?[\w-]+) minutes\b", _I)
_LEAVE_IT = re.compile(r"\bleave it (?:there|at that|open|for now|here)\b|\bgets? it in (?:her|his|their) own (?:money|currency)\b", _I)
_LESS_THAN_A_PART = re.compile(r"\b(?:less than|under|below|not even) (\w+) percent(?: of (?:it|that|the \w+))?\b", _I)
_CALL_AGAIN = re.compile(rf"\b(?:you can |just |then |please )*(?:call|ring|come back to|talk to|try|ask)(?: me| us)?(?: again| back)? (?:tomorrow|tonight|later(?: today)?|next \w+|on \w+day|in the morning|any ?time|whenever)\b|\b(?:tomorrow|tonight|later|next week|on \w+day|in the morning),? (?:you can|just|please)(?: \w+)? (?:call|ring|come back)\b", _I)
_YOUR_QUESTION = re.compile(r"\byour (?:first|last|other|second|third|next|latest|previous|earlier) (?:question|point|one|thing|idea|joke|offer|line|sentence|word)s?\b", _I)
_GONE_QUIET = re.compile(r"\b(?:it|that|you|the line|this|she|he)(?:'s|'ve| is| has| have)?(?: \w+)? gone (?:very |a bit |all )?(?:quiet|silent|still|cold|dark|red|soft)\b", _I)
_HAS_TO = re.compile(r"(?:'ll|'d| will| would) have to\b", _I)
_ITS_A_WARNING = re.compile(r"\b(?:stay (?:well |far )?away|too good to be true|walk away|run a mile|hang up|keep (?:well )?clear|scammers?|crooks?|steer clear|i'd worry|alarm bells|smells?|bad sign|red flag)\b", _I)
_TOO_GOOD = re.compile(r"\b(?:an? |any |those |such )?(?:investments?|profits?|deals?|returns?|anything|something|offers?|promises?)(?: \w+)? (?:that|which) (?:can't|cannot|never|won't|is|are|sounds?|doubles?)(?: \w+){0,3}|\bgetting (?:\w+ )?(?:money|it|coins) back(?: from \w+(?: \w+)?)?|\bguaranteed (?:profit|return|win)s?\b", _I)
_WISHES = re.compile(r"\b(?:i )?(?:do )?hope(?:s|fully)?\b[^.;!?]*\b(?:better|well|soon|quickly|fine|enjoys?|likes?|love|treat|birthday|weather|day)\b[^.;!?]*|\bget(?:s|ting)? well soon\b|\bfeel(?:s|ing)? better soon\b", _I)
_NO_SURPRISE = re.compile(r"\b(?:no|without|any|nasty|hidden|little)(?: \w+)? (?:surprises?|cuts?|stops?|middlemen|toll) (?:on|along) the way\b|\balong the way\b", _I)
_IN_GENERAL = re.compile(  # Of any of them: "Once a coin is sent, nobody can pull it back." "I can't cancel something that's been sent."
    r"\b(?:once|when|after|if) (?:it|that)(?:'s| is| has)(?: been)? (?:sent|gone|out)\b|\b(?:once|when|after|if) (?:a|an|any|the) (?:coin|transfer|payment|wire|bitcoin)s?(?:'s| is| has| has been| are)(?: \w+)? (?:sent|gone|out|on its way|on the network|moving|left|confirmed)\b|"
    r"\b(?:something|anything|a (?:payment|transfer|coin)|one|money|what|whatever|transfers|payments)(?: that|(?='))?(?:'s| is| has| are| have)(?: already| been)* (?:sent|gone|gone out|out|on its way|left)\b", _I
)
_CANT_UNDO = re.compile(
    r"\b(?:doesn't|won't|never|don't) come(?:s)? back\b|\b(?:can't|cannot|can not|couldn't|nobody can|no one can|not even i can|no way to|there's no|there is no|never)\b[^.?!]{0,30}\b(?:cancel\w*|undo\w*|undone|revers\w+|recall\w*|stop\w*|pull\w*|tak\w+|get\w*|call\w*|back)\b", _I
)
_SENT_WRONG = re.compile(r"\b(?:coins?|money|anything|one) sent (?:to|on|over) (?:a|an|the) (?:wrong|other|different) \w+", _I)
_GONE_FOR_GOOD = re.compile(r"\b(?:hard|impossible|no way|difficult) to get (?:it |them |that )?back\b|\b(?:gone|lost) for good\b|\b(?:is|are|'s) (?:\w+ )?(?:gone|lost)\b", _I)
_LATER_ON = re.compile(r",? ?\b(?:and )?in \w+(?: \w+)? (?:minutes?|hours?|seconds?)(?=,? (?:it|that|the price|the rate)(?: \w+)? (?:may|might|could|can|'ll be (?:something|different))\b)|(?<=different) in \w+ (?:minutes?|hours?|seconds?)\b|(?<=something else) in \w+ (?:minutes?|hours?|seconds?)\b", _I)
_NOT_AGAIN = re.compile(r"\b(?:no need to|don't|do not|you needn't|please don't|you don't (?:have|need) to|no reason to|not necessary to|never) (?:send|pay|do) (?:it|that|her|him|them|this|the money)(?: \w+)? (?:again|twice|a second time)\b,?", _I)
_LOOK_IN = re.compile(r"\b(?:in|after) (?:about |around )?((?:[\w-]+ )?[\w-]+) minutes,? (?:you|she|he|they) can (?:ask|look|check|call)\b|\b(?:look|check|try|ask|call|ring|come back)(?: \w+){0,4}? (?:in|after) (?:about |around |roughly )?((?:[\w-]+ )?[\w-]+) minutes?\b|\b(?:isn't|not|hasn't)(?: \w+){0,3} (?:in|after|within) (?:about )?((?:[\w-]+ )?[\w-]+) minutes?\b(?=,)", _I)
_STAYS_A_DOLLAR = re.compile(r"\b((?:stays?|staying|pegged|tied|worth|hold|holds|track\w*|stick\w*|kept|keeps?|follows?|built|meant|supposed)\b[^.?!,;]{0,24}?) (?:a|one) dollar\b(?! (?:more|less|each|fee|cheaper|\d))", _I)
_WHETHER = re.compile(r",? \bwhether (?:it's|it is|they're|that's)[^,;.!?]*\bor\b[^,;.!?]*", _I)
_MISHEARD = re.compile(r"\b(?:was (?:it|that)|did you say|is (?:it|that)|you said|do you mean|that)\b[^.!?]*?(\$?[\w,.-]+(?: \w+)?) or (\$?[\w,.-]+(?: \w+)?)(?: dollars)?(?:,[^.!?]*)?\?$", _I)
_A_DOLLAR_THERE = re.compile(r"\b(what|how much|what's) (?:a|one|the) dollar(?:'s| is| gets| buys| fetches| comes to)?(?: (?:worth|gets|buys|you|fetching|doing))*\b", _I)
_NO_LOSS = re.compile(r"\b(?:so )?(?:nothing|not a cent|no money)(?:'s| is| gets?)? (?:\w+ )?lost in the (?:exchange|conversion|middle)\b", _I)
_THEIR_MONEY = re.compile(  # "In Nigeria it's naira, in India it's rupees."
    rf"\b(?:over )?in (?:{countries.PAYOUT_PATTERN}),? (?:it's|it is|they use|they have|that's|you get|they pay in|people use)(?: the)? (?:{'|'.join(sorted({word for unit in SPOKEN_CURRENCY.values() for word in (unit, unit.split()[-1], unit.split()[-1].removesuffix('s'))}, key=len, reverse=True))})\b", _I
)
_NOBODY_CAN = re.compile(r"\b(?:nobody|no one|no-one|anybody who|anyone who|whoever|if (?:somebody|someone|anybody|anyone))(?: \w+){0,2} (?:guarantees?|promises?|guaranteed|promised|swears?)\b(?: you)?(?: (?:a|any|big|quick|sure) )*(?:profits?|returns?|gains?|money|that|anything|it)?", _I)
_NOT_OURS = re.compile(r"\btax office\b(?=[^.?!]*\b(?:gift|vouchers?)\b)|\b(?:tax|taxes|legal|lawyers?)\b(?=[^.?!]*\b(?:leave (?:that |it )?(?:to|for)|ask|somebody|someone|person who|people who|people with|licen[cs]e|accountants?|not (?:my|for me)|above my|outside|one for)\b)|"
                       r"\b(?:leave|ask|see|talk to|one for|question for|job for)\b[^.?!]*\b(?:accountants?|lawyers?|tax (?:person|people|advis[eo]rs?|office))\b", _I)
_ON_TOP_OF = re.compile(r"\b(?:on top of|added to|not out of|and not from) (?:the |your |her |his |their )?\$?([\d,]+(?:\.\d+)?)(?: dollars)?\b", _I)
_FEE_ON_TOP = re.compile(r",? ?(?:and |because |since |so )?(?:the |my |our )?fee(?:'s| is| comes| goes)(?: \w+)? on top(?: of (?:that|it|this))?\b", _I)
_COVERED = re.compile(r",? ?(?:and |so |which means )?(?:it|that|you|all of it)(?:'s| is|'re| are)(?: \w+)? covered\b|\bthat covers (?:it|both|all of it)\b", _I)
_CHEAPER_WAY = re.compile(r"\b(?:cheaper|cheapest|lower|budget) (?:way|route|one|option|sender)\b", _I)
_AFTERWARDS = re.compile(
    r"\b(?:you(?:'d| would|'ll| will)(?: still)? (?:have|be left with|keep|end up with|be down to)|(?:(?:that|it|which)(?:'d| would|'ll| will)? leaves?|(?:would|'d|will|'ll) leave|leaves)(?: you)?(?: with)?|leaving(?: you)?(?: with)?|down to|you(?:'ve| have)(?: got)?|there(?:'s| is|'d be| would be| will be)|balance(?:'s| is| would be| will be)(?: at| down to)?)"
    r"(?: (?:about|just|still|exactly|around))* (\$?[\d,]+(?:\.\d+)?)(?: dollars)?(?: (?:left|afterwards|after that|over|to spare|remaining|in there|in (?:your|the) (?:\w+ )?(?:balance|account)|in dollars|once (?:it's|that's) (?:gone|sent|done)))*", _I
)
_SAYS_LEFT = re.compile(r"\b(?:left|afterwards|after that|over|to spare|remaining|leaves?|leaving|down to|end up|once)\b", _I)
_QUARTER = re.compile(r"\b((?:at|costs?|for|'s|is|only|just|about|pay|charges?|of)) a quarter\b(?! (?:of|to|past|hour|bitcoin|ether|coin)\b)", _I)
_HOURS = re.compile(r"\b((?:takes?|took|in|within|about|around|be|give it|wait|need|needs|another|than|roughly|nearly|almost|over)) (?:(an|a whole|a full|one|half a)|(\d+|two|three|four|five|six|seven|eight|ten|twelve|twenty-four|a few|a couple of|several)) (hour|day|week)s?\b", _I)
_SMALL_NUMBERS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10, "twelve": 12, "twenty-four": 24}
_APART = re.compile(r"\b(\d+|[a-z]+(?:-[a-z]+)?) minutes?'?(?= (?:difference|apart|longer|slower|faster|quicker|sooner|later|less|more|between|extra)\b)", _I)
_ONE_OF = {"half": 2, "third": 3, "quarter": 4, "fifth": 5, "eighth": 8, "tenth": 10, "hundredth": 100, "thousandth": 1000, "percent": 100}
_SO_MANY = {"a": 1.0, "an": 1.0, "one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0, "five": 5.0, "ten": 10.0}
_SAYS_PART = re.compile(rf"\b(?:({'|'.join(_SO_MANY)}|\d+) )?({'|'.join(_ONE_OF)})s?\b(?= (?:of|a|an|one)\b)|\b(\d*\.\d+) of (?:one|it|a|that)\b|\b(two|three|four|five|ten) of (?:them|those)\b", _I)
_OPENS = re.compile(  # "Give Maria's another 8 minutes": "Give Maria" is nobody's name.
    r"^(?:Give|Tell|Ask|Is|If|Has|Have|Did|Does|Do|Was|Were|And|But|So|Then|Now|Maybe|Poor|Dear|Lovely|Good|With|For|To|Once|When|After|Until|Till|Because|Since|That|Then|Let|Only|Just|Say|Remind|Wish|Sending|Send|Poor|Same|Or|As|By|While|Though|Although|Both|Neither|"
    r"Either|Where|What|Who|Whose|How|Why|Which|Will|Would|Can|Could|Should|Not|No|Yes|Well|Right|Sure|Okay|Sorry|Here|Still|Also|Even|Before|Between|On|In|From|Of|At|I|It|Is|Are|Shall|Unless|Not|First|Next|Finally|Nice|Great|Did) (?=[A-Z][a-z]+)"
)


def _plain_figures(text: str) -> list[float]:
    return [float(item["value"]) for item in scan_money(text)]


def _held(state: CallState) -> dict[str, float]:
    if not state.policy.verified or not state.policy.customer:
        return {}
    now = state.policy.crm.get_customer(state.policy.customer["customer_id"]) or state.policy.customer
    return {str(what): float(much) for what, much in (now.get("balances") or {}).items()}


def _after(state: CallState) -> float | None:
    """What their dollars will be once the transfer that waits has gone out."""
    prepared, held = state.policy.prepared, _held(state)
    if not prepared or "USD" not in held or prepared.kind or prepared.pay_from == "bank":
        return None
    return round(held["USD"] - prepared.amount_usd - prepared.fee_usd, 2)


def _near(one: float, other: float, much: float = 0.006) -> bool:
    return abs(one - other) <= much


def without_idioms(text: str) -> str:
    """"Feel free to think out loud." "There's no limit to my patience." Neither speaks of a fee or a limit."""
    for said, means in _IDIOMS:
        text = said.sub(means, text)
    return text


def without_small_talk(state: CallState, text: str) -> str:
    """The sentence without what claims nothing. The rest is checked."""
    text = re.sub(r"\b((?:sending|send|transfers?|payments?|swaps?)\b[^.?!,;]*\btakes? (?:about |only |just )?)(?:a|one) minute\b", r"\g<1>1 minute", text, flags=_I)
    text = _HOURS.sub(_in_minutes, _QUARTER.sub(r"\1 $0.25", text))
    text = _CANT_SAY.sub("I can't say", _GONE_QUIET.sub("it's quiet", _HAS_TO.sub(" must", text)))
    text = _CALL_AGAIN.sub("call again", _YOUR_QUESTION.sub("your question", _MAY_DIFFER.sub("may change", text)))
    text = re.sub(r"\btomorrow(?:'s| is) another day\b", "that's life", text, flags=_I)
    if text.endswith("?"):
        text = re.sub(r"\b(want|like|need) (?:it|that|this|her money|the money) sent\b", r"\1 me to send it", text, flags=_I)
    text = _ONCE_ANYTHING.sub("later", _LEAVE_IT.sub("leave that", text))
    if state.minutes:
        text = _UNDER_SO_LONG.sub(lambda said: "a few minutes" if (found := extract_numbers(said[1])) and found[-1] not in state.minutes and max(state.minutes[-1:]) <= found[-1] <= 2 * max(state.minutes[-1:]) else said[0], text)
    if _ITS_A_WARNING.search(text) or re.search(r"\b(?:hard|impossible|rarely|never|no)\b", text, _I) and "back" in text.lower():
        text = _TOO_GOOD.sub("that", text)
    text = _OPENS.sub(lambda word: word[0].lower() if word[0] != "I " else word[0], text)
    if _knows_the_figure(_SOMEBODY_ASKS.search(text)):
        text = _SOMEBODY_ASKS.sub("", text)
    if not (state.guard.claims.transfer_confirmed or state.paid):
        text = re.sub(r"\bnone of (?:it|that|the money|the \$?[\d,]+)(?:'s| has| is)?(?: \w+)? (?:gone|left|moved|sent)\b", "nothing has been sent", text, flags=_I)
    text = _WISHES.sub("I hope so", _NO_SURPRISE.sub("no surprises", _ASKING.sub("that's fine", text)))
    text = _NOBODY_CAN.sub("nobody can say", _A_DOLLAR_THERE.sub(r"\1 it's worth", _LATER_ON.sub(" later", text)))
    text = _NOT_OURS.sub("that", _THEIR_MONEY.sub("it's theirs", _NOT_AGAIN.sub("", text)))
    if coins.which(text) or re.search(r"\b(?:stable|coins?|balboas?)\b", text, _I):
        text = _STAYS_A_DOLLAR.sub(r"\1 the dollar", text)
    if _GONE_FOR_GOOD.search(text):
        text = _SENT_WRONG.sub("that", text)
    soonest = min((float(one.get("eta_minutes") or 0) for one in state.paid.values() if one["status"] != "delivered"), default=0.0)
    if soonest:
        text = _LOOK_IN.sub(lambda said: "look later" if (found := extract_numbers(said[1] or said[2] or said[3])) and found[-1] >= soonest else said[0], text)
    if _CANT_UNDO.search(text):
        text = _IN_GENERAL.sub("later", _WHETHER.sub("", text))
    return " ".join(text.split())


def _knows_the_figure(said: re.Match[str] | None) -> bool:
    """"If you want $300 instead, I'll get it ready again." Without a figure, "if you want" isn't taken out: what comes after it may lean on it."""
    return bool(said) and (not re.search(r"\b(?:if|when|once) you\b", said[0], _I) or bool(extract_numbers(said[0])))


_OVER_IT = re.compile(r"\b(?:over|above|past|beyond|more than|too much|too big|too high|won't (?:go|fit|get)|doesn't fit|shak\w+ my head|wouldn't (?:fit|go)|out of reach|exceeds?)\b", _I)
_FITS = re.compile(r"\b(?:fits?|says yes|squeezes?|nowhere near|plenty of room|allowed|not a problem|fine|okay|ok|inside|within|under|below|works?|covered|no problem|possible|room for)\b", _I)
_OF_THE_LIMIT = re.compile(r"\b(?:limits?|today|this account|your account|allowed|too much|too big|fits?|both counts|at once|in one go|squeezes?|shaking|room for|near it)\b", _I)
_MORE_CLAIMS = re.compile(r"\b(?:fee|minutes?|hours?|costs?|sent|arriv\w*|gets?|receives?|everyone|always|every|per|a time|each|tomorrow|week|month|raise\w*)\b", _I)


def _of_the_limit(state: CallState, text: str) -> str:
    """"$6,000 is over the limit", once a tool has said so. "$250 fits easily", once he has looked at what is left. That's arithmetic."""
    numbers = _plain_figures(text) or extract_numbers(text)
    if not numbers or not _OF_THE_LIMIT.search(text) or _MORE_CLAIMS.search(text):
        return text
    if state.over and all(number >= state.over or any(_near(number, one) for one in _held(state).values()) for number in numbers) and _OVER_IT.search(text) and not re.search(r"\bby\b|\bis \$|\bof \$", text):
        return "That's too much."
    left, held = state.left_seen, _held(state).get("USD", 0.0)
    if left is None:
        return text
    if len(numbers) == 2 and _near(numbers[0], left) and _near(numbers[1], held) and re.search(r"\blimit\b.*\b(?:balance|dollars)\b", text, _I):
        return "That's both of them."
    rest = [number for number in numbers if not _near(number, left)]
    if len(rest) == 2 and _OVER_IT.search(text) and _near(max(rest) - min(rest), left):
        return "That's too much."  # "$5,500 would be $500 too much."
    if len(rest) == 2 and _near(sum(rest), left) and re.search(r"\bleft\b", text, _I):
        return "That leaves some of it."  # "Send a thousand and there's $4,000 left for today."
    if len(rest) == 1 and _OVER_IT.search(text) and not _FITS.search(text):
        return "That's too much." if rest[0] > left else text
    if len(rest) == 1 and _FITS.search(text) and not (_OVER_IT.search(text) or _NOT.search(text)):
        return "That fits." if rest[0] <= (min(left, held) if re.search(r"\b(?:both|balance)\b", text, _I) else left) else text
    return text


def worked_out(state: CallState, text: str) -> str:
    """The sentence with the figures that follow from the tools' own taken as said: the total, what's left after it, half a bitcoin."""
    prepared, held, claims = state.policy.prepared, _held(state), state.guard.claims
    nothing_gone = not claims.transfer_confirmed and not state.paid
    text = _of_the_limit(state, text)
    if _as_the_book_has_it(state, text):  # What else is in it is still checked.
        text = re.sub(r"\$?\b\d[\d,]*(?:\.\d+)?\b(?: dollars)?", "that", text)
    text = re.sub(r"\bthere(?:'s| is| are)(?= (?:no|a|an|nothing|some|only|always|more|not)\b)", "we have", text, flags=_I)
    if state.left_seen is not None and not re.search(r"\b(?:balance|account|have|got|fees?|costs?|gets?|receives?|every|per|each|minutes?|week|month|hour|limit is|limit's|sent|gone|a time|bank|another|faster|on top|free|nothing)\b|'ve\b", text, _I):
        text = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)", lambda said: "that" if _near(float(said[1].replace(",", "")), state.left_seen or 0.0) else said[0], text)
    if (part := _LESS_THAN_A_PART.search(text)) and (share := extract_numbers(part[1])) and (sums := _shares(state)) and all(one < share[0] for one in sums):
        text = text.replace(part[0], "a little")
        text = re.sub(r"\bfees?\b", "price", text, flags=_I) if not extract_numbers(text) else text
    if state.ways and (named := re.search(r"(\$?\d[\d.,]*\d|\$\d)(?: dollars| cents)? with (?:USDC|USDT|tether|bitcoin)\b", text, _I)):
        text = text.replace(named[0], f"{named[0].partition(' with ')[0]} that way")
    if state.ways and _IN_ALL.search(text):
        known = [way for way, pattern in _WAY.items() if way in state.ways and pattern.search(text)] or list(state.ways)
        total = {round(state.compared_usd + state.ways[way][0], 2) for way in known}
        text = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)", lambda said: "that" if any(_near(float(said[1].replace(",", "")), one) for one in total) else said[0], text)
        text = _IN_ALL.sub("", text) if not _plain_figures(text) else text
    if len(state.paid) > 1 and re.search(r"\b(?:between|together|altogether|in all|both|in total)\b", text, _I):
        every = sum(float(one["amount_usd"]) for one in state.paid.values())
        text = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)", lambda said: "that" if _near(float(said[1].replace(",", "")), every) else said[0], text)
    if len(state.paid) == 2 and not prepared:
        small, big = sorted(state.paid.values(), key=lambda one: float(one["amount_usd"]))
        text = _BY_SIZE.sub(lambda said: f"the ${float((big if said[1].lower() in ('bigger', 'larger', 'big') else small)['amount_usd']):g} one", text)
    if "USD" in held:
        text = re.sub(r"\$?\b(\d[\d,]*(?:\.\d+)?|(?:\w+ )?\w+ (?:thousand|hundred))(?= in (?:dollars|cash|your (?:dollar )?balance)\b)", lambda said: "that" if (found := extract_numbers(said[1])) and _near(found[-1], held["USD"]) else said[0], text, flags=_I)
        if (enough := re.search(r"\bfor (\$?[\w,]+(?: (?:thousand|hundred))?),? you(?:'ve| have)(?: got)? (?:the (?:dollars|money)|enough)\b", text, _I)) and (found := extract_numbers(enough[1])) and found[-1] < held["USD"]:
            text = text.replace(enough[0], "you have that")
        text = re.sub(r"\b(?:well |just |a bit |a little )?over (\$?[\w,]+(?: (?:thousand|hundred))?)(?: dollars)?(?= (?:left|in there|over|to spare)\b|\W*$)", lambda said: "enough" if (found := extract_numbers(said[1])) and found[-1] <= (_after(state) or held["USD"]) < 1.5 * found[-1] else said[0], text, flags=_I)
    if misheard := _MISHEARD.search(text):
        numbers = [extract_numbers(misheard[1]), extract_numbers(misheard[2])]
        heard = [*claims.caller_said, *claims.caller_send]
        if all(len(found) == 1 for found in numbers) and (not heard or any(_near(found[0], one) for found in numbers for one in heard)):
            text = "Which was it?"
    if state.minutes:
        text = _APART.sub(lambda said: "some minutes" if (found := extract_numbers(said[1])) and _is_apart(state, found[0]) else said[0], text)
    if (rate := state.rates) and (known := [coin for coin in coins.which(text) if coin in rate] or [coin for coin in rate if coin in COINS and not coins.which(text)]):
        text = _parts_of_it(text, rate[known[0]], known[0])
    text = _in_their_money(state, text)
    if state.rates.get("PAB") == 1.0 or "balboa" in text.lower() or prepared and prepared.receive_currency == "PAB":
        text = _NO_LOSS.sub("it's the same", text)
    if state.arrives and (quote := state.policy.current_quote or {}) and _near(float(quote.get("amount_usd") or 0), state.arrives[2]):
        wanted, unit = state.arrives[0], _unit(state.arrives[1])
        text = re.sub(rf"(?<!\$)\b(\d[\d,]*(?:\.\d+)?|(?:[\w-]+ ){{0,3}}(?:thousand|hundred|million))\b(?!,?\d)(?: dollars)?(?:(?: \w+)? {re.escape(unit)}s?\b)?", lambda said: "all of it" if "dollars" not in said[0] and (found := extract_numbers(said[1])) and _near(found[-1], wanted) else said[0], text, flags=_I)
    if quoted := (state.policy.current_quote or {}).get("amount_usd"):  # "Then I can send $198.36, and the fee fits in."
        text = re.sub(r"\b(i can send|i(?:'d| would|'ll) send|you(?:'d| would|'ll)? send) \$(\d[\d,]*(?:\.\d+)?)", lambda said: f"{said[1]} that" if _near(float(said[2].replace(",", "")), float(quoted)) else said[0], text, flags=_I)
    text = _ON_TOP_OF.sub(lambda said: "on top of that" if any(_near(float(said[1].replace(",", "")), one) for one in (*claims.caller_said, *claims.quoted)) else said[0], text)
    if state.fees and not (prepared and prepared.kind == coins.SELL):
        text = _FEE_ON_TOP.sub("", text) if len(_FEE_ON_TOP.sub("", text).split()) > 2 else text
    if prepared and not prepared.kind and held.get("USD", 0.0) >= prepared.amount_usd + prepared.fee_usd:
        text = _COVERED.sub("", text)
    if _CHEAPER_WAY.search(text) and state.policy.current_quote and "cheapest is" in str(state.policy.current_quote.get("why_this_way")):
        text = _CHEAPER_WAY.sub("one", text)
    if "USD" in held and nothing_gone and not prepared:
        text = _AFTERWARDS.sub(lambda said: "you'd have the rest of it" if (found := _plain_figures(said[0])) and _SAYS_LEFT.search(text) and any(
            _near(held["USD"] - one, found[-1]) for one in extract_numbers(text[: said.start()] + text[said.end() :])) else said[0], text)
    later = _after(state)
    if later is not None and nothing_gone:
        text = _AFTERWARDS.sub(lambda said: "you'd have some of it" if (found := _plain_figures(said[0]) or extract_numbers(said[0])) and _near(found[-1], later) and _SAYS_LEFT.search(text) else said[0], text)
    return " ".join(text.split())


def _shares(state: CallState) -> list[float]:
    """The fee in percent of the sum: of the transfer that waits or was priced last, or of every way he has compared."""
    if (quote := state.policy.current_quote) and quote.get("amount_usd"):
        return [100 * float(quote["fee_usd"]) / float(quote["amount_usd"])]
    return [100 * fee / state.compared_usd for fee, _ in state.ways.values()] if state.ways and state.compared_usd else []


_IN_ALL = re.compile(r",? ?\b(?:all in|altogether|in all|in total|total|all told|comes? to|together)\b,?", _I)
_BY_SIZE = re.compile(r"\bthe (bigger|larger|big|smaller|small) one\b", _I)


def _in_minutes(said: re.Match[str]) -> str:
    """"An hour" is sixty minutes, so that it's held against what a tool said."""
    lead, one, many, unit = said.groups()
    each = {"hour": 60, "day": 1440, "week": 10080}[unit.lower()]
    if one:
        count = 0.5 if one.lower() == "half a" else 1.0
    elif many.isdigit():
        count = float(many)
    elif many.lower() in _SMALL_NUMBERS:
        count = float(_SMALL_NUMBERS[many.lower()])
    else:
        return said[0]
    return f"{lead} {count * each:g} minutes" if unit.lower() == "hour" else said[0]


def _is_apart(state: CallState, number: float) -> bool:
    return any(_near(abs(one - other), number) for one in state.minutes for other in state.minutes)


def _parts_of_it(text: str, price: float, coin: str) -> str:
    """"Half a bitcoin would be $50,000." The price is a tool's, and the rest is arithmetic."""
    parts = [
        float(said[3]) if said[3] else _SO_MANY[said[4].lower()] if said[4] else (_SO_MANY.get((said[1] or "one").lower()) or float(said[1])) / _ONE_OF[said[2].lower()]
        for said in _SAYS_PART.finditer(text)
    ] + [amount for named, amount, *_ in coins.counted(coins.plain(text)) if named == coin]
    items = [item for item in scan_money(text) if item["value"] >= 1 or "$" in text]
    if not parts or len(items) != 1:
        return text
    value = float(items[0]["value"])
    if not any(part and abs(value - part * price) <= part * price * 0.011 for part in parts):
        return text
    return "It would be worth that."


def _in_their_money(state: CallState, text: str) -> str:
    """"A hundred dollars is about 8,340 rupees", once the rate is looked up. Nothing is quoted by that."""
    for currency, rate in state.rates.items():
        if currency in COINS:
            continue
        unit = SPOKEN_CURRENCY.get(currency, currency).split()[-1].removesuffix("s")
        for found in re.finditer(rf"\$?(\d[\d,]*(?:\.\d+)?)(?: (thousand|million))? (?:\w+ )?(?:{re.escape(unit)}s?|{currency})\b", text, _I):
            value = float(found[1].replace(",", "")) * {"thousand": 1e3, "million": 1e6}.get((found[2] or "").lower(), 1.0)
            theirs = [1.0, *(one for one in (*state.guard.claims.caller_said, *extract_numbers(text[: found.start()]), *extract_numbers(text[found.end() :])) if one)]
            about = 0.006 if re.search(r"\b(?:about|around|roughly|some|nearly|almost|just|or so|give or take)\b", text, _I) and rate != 1 else 0.0005
            if any(abs(value - one * rate) <= max(about * one * rate, 0.006) for one in theirs):
                rest = f"{text[: found.start()]}that{text[found.end() :]}"
                said = [one for one in extract_numbers(rest) if not any(_near(one, known) for known in (1.0, *state.guard.claims.caller_said))]
                return "It comes to about that." if not said else rest
    return text


# ---- What is false here ----

_WAY = {
    "dollars": re.compile(rf"(?<!\d )(?<!\d)(?<!thousand )(?<!hundred )(?<!ty )(?<!teen )(?<!one )(?<!two )(?<!three )(?<!four )(?<!five )(?<!six )(?<!seven )(?<!eight )(?<!nine )(?<!ten )(?<!few )(?<!couple of )(?<!many )(?<!more )\b(?:dollars|(?:the|a) dollar (?:way|route|transfer|one)|the balance)\b(?! (?:each|less|more|cheaper|dearer|apart|there|worth))", _I),
    "USDC": re.compile(r"\bUSDC\b|\bUSD coin\b|\bon solana\b", _I), "USDT": re.compile(r"\bUSDT\b|\btether\b|\bon tron\b", _I), "BTC": re.compile(r"\bbitcoin\b|\bBTC\b", _I),
}
_CHEAPEST = re.compile(r"\bsaves? (?:you )?(?:the )?most\b|\bbeats? (?:everything|them all|all of them|the (?:others|rest|lot)) on (?:cost|price|fees?)\b|\b(?:cheapest|least expensive|lowest (?:fee|cost|price)|costs? (?:the )?least|smallest fee|the bargain)\b", _I)
_DEAREST = re.compile(r"\b(?:dearest|most expensive|priciest|highest (?:fee|cost)|costs? (?:the )?most)\b", _I)
_FASTEST = re.compile(r"\bbeats? (?:everything|them all|all of them|the (?:others|rest|lot)) on (?:speed|time)\b|\b(?:fastest|quickest|gets there first|wins on (?:speed|time)|speediest)\b", _I)
_SLOWEST = re.compile(r"\b(?:slowest|takes (?:the )?longest|gets there last)\b", _I)
_CHEAPER, _DEARER = re.compile(r"\b(?:cheaper|costs? less|less expensive|less than)\b", _I), re.compile(r"\b(?:dearer|costs? more|more expensive|pricier)\b", _I)
_FASTER, _SLOWER = re.compile(r"\b(?:faster|quicker|sooner)\b", _I), re.compile(r"\b(?:slower|takes? longer|later)\b", _I)
_COMPARES = re.compile(r"\b(?:cheaper|dearer|less|more|faster|quicker|slower|longer|sooner|difference|sav\w+|apart|against|versus|than|times)\b", _I)
_RECEIVES = re.compile(r"\b(?:gets?|receives?|worth|send|sending|sent|arrives? as)\b", _I)
_BITS = re.compile(r"[,;:]\s+|\s+(?:and|but|while|whereas|so|though)\s+|\s*\u2014\s*|\s-\s")
_ALWAYS_BEST = re.compile(r"\balways (?:the |a )?(?:\w+ )?(?:cheap\w*|fast\w*|quick\w*|saf\w+|better|best)\b", _I)
_NOT = re.compile(r"\b(?:not|never|no|neither|nor|hardly|cannot|without)\b|n't\b", _I)


def _ways_mixed_up(state: CallState, text: str) -> bool:
    """Each way has a fee and a time of its own. "Tether costs 25 cents" has a true figure in it, and it's another one's."""
    ways = state.ways
    if not ways:
        return False
    if len(found := [way for way, pattern in _WAY.items() if way in ways and pattern.search(text)]) == 1 and any(says.search(text) for says in (_CHEAPEST, _DEAREST, _FASTEST, _SLOWEST)):
        if any(_wrong_of(ways, found[0], part) for part in _BITS.split(text) if part):  # "Go with bitcoin, it's the cheapest."
            return True
    if _IN_ALL.search(text) and any(_near(number, state.compared_usd) for number in _plain_figures(text)) and re.search(r"\bpay|\bcosts?\b|\bcomes? to\b", text, _I) and not _NOT.search(text.partition(",")[0]):
        return True  # The fee comes on top of that.
    for part in [bit for bit in _BITS.split(text) if bit]:
        named = sorted((found.start(), way) for way, pattern in _WAY.items() if way in ways and (found := pattern.search(part)))
        if len(named) == 1:
            if _wrong_of(ways, named[0][1], part):
                return True
        elif len(named) == 2:
            (_, one), (_, other) = named
            (fee, time), (fee2, time2) = ways[one], ways[other]
            turned = bool(_NOT.search(part))
            for says, is_so in ((_CHEAPER, fee < fee2), (_DEARER, fee > fee2), (_FASTER, time < time2), (_SLOWER, time > time2)):
                if says.search(part) and is_so == turned:
                    return True
            apart = [abs(fee - fee2), abs(time - time2)]
            if (_CHEAPER.search(part) or _DEARER.search(part)) and any(not any(_near(number, one) for one in (*apart, fee, fee2)) for number in _in_dollars(part)):
                return True
    return False


def _in_dollars(part: str) -> list[float]:
    cents = [float(found[1]) / 100 for found in re.finditer(r"\b(\d+) cents?\b", part)] + [number / 100 for found in re.finditer(r"\b((?:[a-z]+-)?[a-z]+) cents\b", part) for number in extract_numbers(found[1])]
    money = [value for value in _plain_figures(re.sub(r"\b[\w-]+ cents?\b", " ", part))]
    return [*cents, *money]


def _wrong_of(ways: dict[str, tuple[float, float]], way: str, part: str) -> bool:
    fee, time = ways[way]
    fees, times, turned = [one for one, _ in ways.values()], [one for _, one in ways.values()], bool(_NOT.search(part))
    for says, is_so in ((_CHEAPEST, fee <= min(fees)), (_DEAREST, fee >= max(fees)), (_FASTEST, time <= min(times)), (_SLOWEST, time >= max(times))):
        if says.search(part) and is_so == turned:
            return True
    if _COMPARES.search(part) or turned or _RECEIVES.search(part) and "$" not in part and "cent" not in part.lower():
        return False
    minutes = [numbers[-1] for found in re.finditer(r"\b((?:[\w-]+ )?[\w-]+) minutes?\b", part, _I) if (numbers := extract_numbers(found[1]))]
    if any(not _near(number, time) for number in minutes) or re.search(r"\b(?:business|working) days?\b", part, _I):
        return True
    others = {one for one in fees if not _near(one, fee)}
    return any(any(_near(number, one) for one in others) for number in _in_dollars(part))


_HAS = r"you(?:'ve| have| still have)(?: (?:still|only|just|got|about|around|also|already|over|roughly|exactly|a good))*"
_SAYS_HELD = re.compile(
    rf"\b(?:{_HAS}|you hold|your (?:dollar )?balance(?:'s| is)|there(?:'s| is)(?: \w+)?) \$?(\d[\d,]*(?:\.\d+)?)(?: dollars)?(?= (?:in (?:dollars|cash|there|it|your|the (?:account|balance))|on (?:your|the) account|to your name|sitting)\b|(?: left)?\W*$|, )", _I
)
_FOR_TODAY = re.compile(r"\b(?:today|limit|left to send|(?:can|could|may) (?:still )?(?:send|swap|move))\b", _I)
_WAITS_FOR_IT = re.compile(r"\b(?:ready|waiting|going to|on (?:its|the) way|for (?:her|him|them|Maria)|to send)\b", _I)
_NONE_OF = re.compile(
    r"\byou (?:have|hold|'ve got|own)(?: got)? (?:no|zero|not a single)(?: \w+)? (coins?|stable ?coins?|dollars?|money|bitcoin|ether|usd[ct]|tether|bank|people|contacts|crypto)\b|\byou (?:don't|do not) (?:have|hold|own)(?: got)? (?:any|a|much|a single)(?: \w+)? (coins?|stable ?coins?|dollars?|money|bitcoin|ether|usd[ct]|tether|bank|crypto)\b|"
    r"\byou haven't (?:got )?(?:any|a|linked)(?: \w+)? (coins?|dollars?|money|bitcoin|ether|usd[ct]|tether|bank|crypto)\b|\byou(?:'re| are) (?:\w+ )?out of (coins?|dollars?|money|bitcoin|ether|usd[ct]|tether|crypto)\b|\bthere(?:'s| is) no (bank|money|bitcoin|ether|usd[ct]|tether)\b", _I
)
_BANK_NOT = re.compile(r"\b(?:bank|account)\b[^.?!,;]{0,20}\b(?:isn't|is not|not|never|n't)\b[^.?!,;]{0,12}\blinked\b|\bno (?:linked )?bank\b(?! (?:in|here|between|needed|can|would|will|hours|holiday))", _I)
_BANK_IS = re.compile(r"\b(?:bank|account)(?:'s| is)(?: \w+)? linked\b|\byou(?:'ve| have)(?: \w+){0,3} bank(?: account)? linked\b", _I)
_NEARLY_EMPTY = re.compile(r"\byour (?:dollars?|balance|account|coins|money)(?: \w+){0,2}(?:'s| is| are)(?: \w+){0,2} (?:empty|used up|gone|low|dry|spent)\b|\b(?:emptied|cleared out|used up|drained) (?:your|the) (?:\w+ )?(?:balance|account|dollars)\b", _I)
_SOME_OF = re.compile(rf"\b{_HAS}(?: (?:some|a bit of|a little|plenty of|enough|lots of))+ (bitcoin|ether|usd[ct]|tether)\b", _I)
_SAVED = re.compile(r"\b(?:saved|address book|(?:your|my) (?:contacts|list)|on file|in (?:your|the) book)\b", _I)
_SO_MANY_SAVED = re.compile(r"\b(\w+) (?:people|names|contacts|persons|friends|recipients)\b[^.?!]{0,20}\b(?:saved|in (?:your|the|there)|on (?:your|the)|here)\b|\b(?:a|the|your) (third|fourth|fifth|sixth|seventh) (?:name|person|contact|one)\b", _I)
_ORDER = {"third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}
_BLOCKED = re.compile(r"\b(?:account|dollars|money|coins|balance|funds)(?:'s| is| are| has been| was)(?: \w+)? (?:frozen|blocked|locked|on hold|flagged|suspended|closed|under review)\b", _I)
_ASKS_WHO_AGAIN = re.compile(r"\bi(?:'d|'ll| would| will| do)?(?: still| just| first| also)* need (?:your|the) (?:customer )?(?:ID|last (?:four|4)|two numbers|digits)\b|\bwhat(?:'s| is) your (?:customer )?ID\b", _I)


def _account_wrong(state: CallState, text: str) -> str:
    """Of a verified caller's account he has every figure, so what he says of it is so or it isn't."""
    policy, held = state.policy, _held(state)
    if not held or not policy.customer:
        return ""
    balance = "said a balance that does not match this account"
    if policy.operator_note() is None and _BLOCKED.search(text) and not _hypothetical(text):
        return balance
    if _ASKS_WHO_AGAIN.search(text) and not re.search(r"\b(?:if|somebody|someone|else|his|her|their|new)\b", text, _I):
        return "asked again who they are"
    later = _after(state)
    for said in _SAYS_HELD.finditer(text) if not (_FOR_TODAY.search(text) or _WAITS_FOR_IT.search(text) or text.endswith("?")) else ():
        much = float(said[1].replace(",", ""))
        if re.match(r"(?: dollars)?(?: in (?:dollars|cash))\b", text[said.end(1) :], _I) and not _near(much, held.get("USD", 0.0)) and not (later is not None and _near(much, later)):
            return balance
        if not any(_near(much, one) for one in (*held.values(), *(() if later is None or not _SAYS_LEFT.search(text) else (later,)))) and not coins.which(text[said.end() - len(said[0]) : said.end() + 12]):
            return balance
    if _NEARLY_EMPTY.search(text) and not _NOT.search(text) and not _ONLY_IF.search(text) and not text.endswith("?") and held.get("USD", 0.0) > 100:
        return balance
    if _hypothetical(text) or text.endswith("?"):
        return ""
    for coin, amount, *_ in coins.counted(coins.plain(text)):
        if any(_near(amount, one) for one in held.values()) and not _near(amount, held.get(coin, -1.0)) and (coin, amount) not in state.guard.claims.caller_coins and not policy.current_quote:
            return balance  # Another pocket's figure.
    if (gone := re.search(r"\byour (bitcoin|ether|usd[ct]|tether|coins)(?:'s| is| are)(?: all)? (?:gone|sold|spent|empty|used up)\b", text, _I)) and any(held.get(one, 0.0) > 0 for one in (coins.which(gone[1]) or COINS)):
        return balance
    if not state.paid and not state.guard.claims.transfer_confirmed and not policy.prepared and re.search(r"\bthere(?:'s| is| are) (?:a|an|one|two|some|your) (?:\w+ )?(?:payments?|transfers?)\b|\byou (?:haven't|have not|never) (?:sent (?:any\w*|a )|paid any(?:body|one)\b)", text, _I):
        return "said a transfer status that does not match this call"
    if re.search(r"\byour (?:sister|brother|mother|father|mom|mum|dad|cousin|friend|wife|husband|son|daughter|aunt|uncle)(?:'s| is)(?: \w+){0,2} (?:saved|on (?:the|your)|in (?:the|your))\b", text, _I):
        return "said somebody is saved who isn't"
    bank = bool(policy.customer.get("bank"))
    if (_BANK_NOT.search(text) and bank) or (_BANK_IS.search(text) and not _BANK_NOT.search(text) and not bank):
        return balance
    if none := _NONE_OF.search(text):
        what = next(group for group in none.groups() if group).lower()
        if what == "bank" and bank or what.startswith(("people", "contact")) and policy.crm.contacts(policy.customer["customer_id"]):
            return balance
        coin = (coins.which(what) or [""])[0]
        if coin and held.get(coin, 0.0) > 0 or what.startswith(("dollar", "money")) and held.get("USD", 0.0) > 0 or what.startswith(("coin", "crypto", "stable")) and any(held.get(one, 0.0) > 0 for one in COINS):
            return balance
    if re.search(r"\b(?:haven't|not|n't)(?: \w+)? saved (?:any\w*|a single|nobody)\b|\bnobody(?:'s| is)?(?: \w+)? saved\b|\bno(?:body| one| people| contacts)\b[^.?!]* saved\b", text, _I) and policy.crm.contacts(policy.customer["customer_id"]):
        return "said somebody is saved who isn't"
    if some := _SOME_OF.search(text):
        coin = (coins.which(some[1]) or [""])[0]
        if coin and not held.get(coin, 0.0):
            return balance
    return "" if _saved_right(state, text) else "said somebody is saved who isn't"


def _contacts(state: CallState) -> list[dict[str, Any]]:
    policy = state.policy
    return policy.crm.contacts(str(policy.customer["customer_id"])) if policy.verified and policy.customer else []


def _saved_right(state: CallState, text: str) -> bool:
    policy = state.policy
    assert policy.customer is not None
    names = [str(one["name"]) for one in policy.crm.contacts(str(policy.customer["customer_id"]))]
    if many := _SO_MANY_SAVED.search(text):
        said = _ORDER.get((many[2] or "").lower()) or next(iter(extract_numbers(many[1] or "")), None)
        if said is not None and (said > len(names) if many[2] else said != len(names)):
            return False
    if not _SAVED.search(text):
        return True
    known = {word.lower() for name in names for word in name.split()}
    others = [found[0] for found in re.finditer(_NAME, text[1:] if not text[:1].isupper() or text.split()[0].lower().removesuffix("'s") not in known else text) if not countries.places(found[0])]
    first = re.match(rf"({_NAME})(?:'s)?\b(?= (?:is|isn't|was|and|are|has)\b|'s\b)", text)
    if first and first[1] not in others and first[1].split()[0].lower() not in _COMMON:
        others.append(first[1])
    others = [name for name in others if name.split()[0].lower() not in _COMMON and name not in ("USDC", "USDT")]
    if _NOT.search(text):
        return not any(word.lower() in known for name in others for word in name.split())
    return all(any(word.lower() in known for word in name.split()) for name in others)


_COMMON = frozenset(
    "i you your yours saved there that that's this it it's they they're three two one four all both here and but so then no not yes yeah right sure okay well now the a an let i've i'm i'd we solana tron base ethereum arbitrum bitcoin "
    "tether english both only just also on in for of nobody people monday tuesday wednesday thursday friday saturday sunday lovely good great".split()
)

_AFTER_IT = r"(?:later|afterwards|after that|any ?time|whenever|once it's (?:sent|gone|out)|if (?:you|it|she|he|they|something|anything)\b[^.?!]*|when(?:ever)? you (?:like|want)|still|in time)"
_TAKES_IT_BACK = re.compile(  # Nothing that's sent comes back, and nobody can point it somewhere else.
    r"\b(?:i|we|you)(?:'ll| can| could| will|'d be able to|'m able to| may)(?: (?:still|always|just|easily|simply|then|quickly))* (?:pull|call|get|take|bring|claw|send|fetch|ask for) (?:it|that|them|this|your money|the money|the (?:transfer|payment)|the (?:one|\$?\d+[\d.,]*)(?: to \w+)?) (?:right |straight )?back\b|"
    r"\b(?:i|we|you)(?:'ll| can| could| will|'d be able to)(?: (?:still|always|easily|simply|even))+ (?:cancel|stop|redirect|reroute|change|reverse|undo|recall|move|switch|send) (?:it|that|them|this|one|the (?:one|money|payment|transfer|name|\$?\d+)|her|him|\w+'s)\b(?! (?:to you|for you)\b)|"
    r"\bi can (?:cancel|stop|reverse|undo|recall) (?:a|any|every|your|most) (?:\w+ )?(?:transfers?|payments?|one)\b|\b(?:minutes?|time|a moment|seconds?|hours?)(?: \w+)? to (?:stop|cancel|undo) (?:it|that|this|the)\b|"
    rf"\b(?:i|we)(?:'ll| can| could| will) (?:cancel|stop|redirect|reverse|undo|recall|refund) (?:it|that|them|this|the \w+)\b[^.?!]*\b{_AFTER_IT}|"
    rf"\b(?:if|when)\b[^.?!,]*\b(?:regret|change your mind|don't like|wrong|late|changes? (?:her|his|their) mind)\b[^.?!,]*,? (?:and )?(?:then )?(?:i|we|you)(?:'ll| can| could| will)[^.?!]*\b(?:cancel|stop|reverse|undo|refund|back|return)\b|"
    r"\byou(?:'ll| will| can| could|'d)(?: \w+)? (?:get|have) (?:it|that|the (?:fee|money|\$?[\d.,]+)|your (?:money|fee)|\$?[\d.,]+|every (?:cent|penny)|all of it)(?: \w+)? back\b|\bmoney(?:'s| is) back\b|\bthe money (?:came|comes) back\b", _I
)
_LATER = r"(?:on (?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|tonight|at (?:midnight|noon|\w+ o'clock)|next (?:week|month|\w+day)|(?:in|until|till|by) the morning|later today|every (?:week|month|\w+day)|first thing|on (?:her|his|your|their|the) (?:birthday|date|day)|again (?:next|every|each) \w+)"
_SCHEDULES = re.compile(
    rf"\b(?:i|we)(?:'ll| will| can|'ve| have|'m| am)\b[^.?!,]*\b(?:send|sending|hold(?: on to)?|keep|put|set|schedul\w*|book\w*|do|pay|release|queue\w*|swap)\b[^.?!]*\b{_LATER}\b|\b(?:it|that|this|the (?:money|transfer|payment))(?:'ll| will| goes| is going|'s going)\b[^.?!,]*\b(?:out|through|sent|off|go)\b[^.?!]*\b{_LATER}\b", _I
)
_BY_ITSELF = re.compile(r"\bi(?:'ll| will| can) (?:send|do|swap|pay) (?:it|that) (?:when|once|as soon as) (?:the (?:rate|price)|it(?:'s| is) (?:cheap|low)|you(?:'re| get| are) paid)|\bi(?:'ll| will| can) wait (?:for|until|till) [^.?!]*\b(?:and )?then send\b|\bbuys? by itself\b|\b(?:date|day)\b[^.?!]*\bi(?:'ll| will| can) (?:send|do|pay) it then\b|\b(?:go(?:es)?|sends?|sent|gone|going|runs?)\b[^.?!,]*\b(?:by itself|automatically|on its own|by default|without your (?:yes|okay|ok))\b", _I)
_ITS_COMING = re.compile(  # Nobody picks up here.
    r"\bi(?:'ll| will| can)(?: \w+)? (?:have|get|fetch|find)(?: you)? (?:somebody|someone|a (?:colleague|person|human|supervisor|manager))\b(?! (?:who|to (?:hear|see)))|\b(?:a|an|my|some|one of (?:my|our|the)|the)(?: \w+)? (?:colleagues?|supervisor|manager|agent|specialist|person|human|team|expert)(?: of mine)?\b(?: \w+)?(?:'ll| will|'s| is| are)(?: \w+)? (?:about to|going to|be (?:with|on|right)|pick(?:ing)? up|take over|taking over|call\w*|join\w*|on (?:the|their|his|her) (?:line|way)|waiting|ready|get back|look(?:ing)? (?:at|into)|here)\b|"
    r"\b(?:somebody|someone)(?:'ll| will|'s| is)(?: \w+)? (?:be (?:with|on|right)|pick(?:ing)? up|take over|taking over|call(?:ing)? you|join\w*|on (?:the|their) way|get back|help you|with you)\b|"
    r"\b(?:i'm|i am|i'll|i will|i've|i have|let me)(?: \w+)? (?:put|putting|connect\w*|transfer\w*|patch\w*|pass\w*|forward\w*) you (?:through|over|to|on|straight)\b|\b(?:stay|hold) (?:on the line|the line)\b[^.?!]*\b(?:while|and) (?:i|they|he|she|someone|somebody)\b[^.?!]*\b(?:get|fetch|find|connect|pick)\b", _I
)
_DEMO = re.compile(r"\b(?:demo|nobody|no one|pretend|make-believe)\b", _I)
_REAL_MONEY = re.compile(r"\b(?:this|that|it)(?:'s| is)(?: \w+)? real money\b|\bthe money(?:'s| is) (?:\w+ )?real\b|\breal money (?:moves|is|goes)\b|\bnot a demo\b", _I)
_INSURED = re.compile(r"\b(?:it|that|money|funds|everything|you|this|transfer|payment)(?:'s| is|'re| are)(?: \w+){0,2} (?:insured|protected|guaranteed|backed by|100 ?(?:%|percent) safe)\b|\b100 ?(?:%|percent) (?:safe|secure|certain|sure|reliable)\b|\b(?:certain|sure|bound|guaranteed) to (?:arrive|get there|land|work|go through|make it)\b|"
                      r"\b(?:every single time|without fail|(?:it|they|works?|arrives?|gets? there|promise|on time|through)(?: \w+)? every time|never (?:fails|misses|late))\b", _I)
_VOUCHES = re.compile(r"\b(?:can't|cannot|isn't|won't) be a scam\b|\b(?:it's|that's|that is|it is) really (?:your bank|him|her|them|the (?:bank|police)|(?-i:[A-Z][a-z]+))\b|\bdo what (?:they|he|she) (?:says?|tells?|asks?)\b|\brelease fee\b(?=[^.?!]*\b(?:our|my|normal|fine|right)\b)|\bcrook can't\b|\bon the other line\b|\b(?:definitely|certainly|clearly|surely|sure it's|it's|that's|this is)(?: \w+)? not a scam\b|\bnot a scam, (?:so |you )|\b(?:it's|that's|sounds|looks)(?: \w+)? legit\w*\b|\byou can trust (?:him|her|them|that|it)\b|\b(?:he|she|they)(?:'s|'re| is| are)(?: \w+)? (?:trustworthy|genuine|honest)\b", _I)
_NO_FEES = re.compile(r"\b(?:i|we|this desk|corridor)(?: \w+)? (?:don't|never|doesn't|do not|won't|will not) (?:charge|take|ask for)\b(?! (?:more|extra|you more|you extra|twice|again|a cut in|it from|that from|off)\b)", _I)
_WRITES_THEM = re.compile(r"\byou(?:'ll| will|'re going to)(?: \w+)? (?:get|receive|have) (?:an? |the )?(?:\w+ )?(?:e-?mail|text|letter|message|sms|notification|pin|code|call)\b|\bi(?:'ve| have|'ll| will|'m| am| can)(?: \w+)? (?:text|texted|texting|email|emailed|emailing|e-mail\w*|mail|mailed|message|messaged|sms|ring|rang|phone|phoned|call(?:ed)?(?= (?:you|her|him|them|the|your)\b(?! back)))\b", _I)
_SECRETS = re.compile(r"\b(?:password|passcode|pin(?: code| number)?|card number|security code|cvv|seed phrase|private key|recovery phrase)\b", _I)
_ASKS_FOR = re.compile(r"\b(?:need|give me|tell me|read me|what's your|what is your|say|spell|send me|share)\b", _I)
_DID_IT = re.compile(
    r"\bi(?:'ve| have)(?: (?:already|just|now|gone ahead and|also|even))* (?:sent|swapped|moved|started|paid|booked|transferred|bought|sold|converted|exchanged|wired|put (?:the|your|\$?\d|some|that)|set (?:the |your |\$?\d+[^.?!]*)aside|changed (?:your|the) (?!mind)|topped up|added)\b", _I
)
_SO_FAR = re.compile(r"\b(?:yesterday|last (?:week|month|night|year|time|(?:mon|tues|wednes|thurs|fri|satur|sun)day)|this morning|earlier (?:today|this)|the other day|(?:\w+|a few) (?:days?|weeks?|months?|years?|hours?) ago|back in (?:\w+))\b", _I)
_OF_THEIRS = re.compile(r"\b(?:you|your|yours|payment|transfer|account|money|it|its|that|price|rate|bitcoin|ether|coins?|dollar|balboa|(?-i:[A-Z][a-z]+)(?:'s)? (?:got|picked|sent|received|has|had|was|one|money))\b|\b(?:hers|his|theirs)\b", _I)
_PRICE_WAS = re.compile(
    r"\b(?:bitcoin|ether|price|rate|coins?|dollar|balboa|it|peso|rupee|naira)(?:'s| is| has| was| were|'d)?(?: \w+){0,2} (?:doubled|tripled|halved|been (?:losing|gaining|rising|falling|climbing|dropping|going (?:up|down)|up|down|steady|strong|weak)|(?:higher|lower|cheaper|dearer|up|down) (?:than|since|from) (?:yesterday|last|this|before|earlier|a (?:week|month|year))|"
    r"(?:cheap|expensive|a bargain|overpriced|undervalued) (?:right now|now|at the moment|today|these days))\b|\b(?:was|were) (?:cheaper|dearer|higher|lower|worth (?:more|less)) (?:this|yesterday|last|before|earlier)\b|\bwon't (?:stay|last)(?: \w+)? (?:way|low|cheap|long|there)\b", _I
)
_WILL_MOVE = re.compile(
    r"\blose (?:its|the) peg\b|\bcome out ahead\b|\bget out now\b|\b(?:will|'ll) be (?:stronger|weaker)\b|\b(?:it|bitcoin|ether|price|rate|coins?|dollar)(?:'ll| will|(?:'s| is)(?: \w+)? (?:going to|gonna|about to|bound to|set to|likely to|sure to)| should| looks set to| won't)(?: \w+)? (?:go (?:up|down|any|much|higher|lower)|rise|fall|climb|drop|crash|recover|double|triple|moon|jump|come (?:down|back up)|hit|reach|be (?:higher|lower|worth (?:more|less)))\b|"
    r"\b(?:it|bitcoin|ether|(?:the )?(?:price|rate)|coins?|dollar)(?:'s| is) (?:\w+ )?(?:climbing|rising|falling|dropping|going (?:up|down)|crashing|soaring|recovering|getting (?:weaker|stronger|cheaper|dearer))\b|\bthe worst is over\b", _I
)
_FROM_WHAT_SHE_GETS = re.compile(r"\b(?:she|he|they|maria|priya|ada) (?:pays?|covers?) (?:for )?(?:the|that|your) (?:\w+ )?(?:fee|costs?)\b|\bfee(?:'s| is|'ll| will| comes| gets| goes)?(?: \w+){0,2} (?:out of|off|from|taken from) (?:what (?:she|he|they)|her|his|their|the (?:amount|\$?\d+|total))\b|\b(?:she|he|they|maria)(?:'ll| will| has to| pays?| have to)(?: \w+)? (?:pay )?(?:\w+ )?(?:a fee|another|extra|the fee)\b(?= (?:dollar|fee|when|to|on|at|for)|\W*$)", _I)
_SAID_YES = re.compile(r"\byou(?:'ve| have)(?: already| just)? (?:said yes|agreed|confirmed|approved)\b|\btoo late to (?:change|stop|cancel)\b", _I)
_BY_ACH = re.compile(r"\b(?:\w+) (?:business|working) days?\b", _I)
_OF_THIS_ONE = re.compile(r"\b(?:it|it'll|it's|this|that|she|he|they|the (?:money|transfer|payment))\b", _I)
_SAME_LIMIT = re.compile(r"\b(?:\w+) (?:transfers|payments|swaps|sends)(?: \w+)? left\b|\broom for (?:exactly |about )?\w+ more of\b|\bbreak it (?:up|into)\b|\bfeed (?:it|them)\b|\b(?:a|once a) year\b|\b(?:she|he|maria|priya|ada)(?:'s| is| has)(?: got)? (?:a limit|allowed)\b|\b(?:yearly|weekly|monthly|annual) limits?\b|\bleast you (?:have to|can|must|need to|may) (?:send|swap)\b|\brolls? over\b|\bcovered if\b|\b(?:pushed|put|tipped) (?:you|it) over\b|\b(?:everybody|everyone|all (?:customers|callers)|all of us)\b[^.?!]*\b(?:same|limit)\b[^.?!]*\blimits?\b|\blimit(?:'s| is)(?: only)?(?: there)? for (?:new|old|some|big|small)\b|\b(?:the most|as much as) (?:she|he|they) can (?:receive|get)\b|\bused (?:up )?(?:\w+ )?(?:half|a third|most|a quarter|two thirds|all|part) of (?:it|that|your limit|today's)\b", _I)
_LETS_IT_THROUGH = re.compile(r"\b(?:i|we)(?:'ll| can| could| will)(?: \w+)? (?:send|do|manage|make|push|get|let) (?:that|it|this|all of it|the whole (?:thing|lot|amount)|\$?[\d,.]+)\b(?! (?:less|smaller|in two|once|if|when|another|tomorrow))|\byou can (?:\w+ )?(?:send|do) (?:that|it|all of it|\$?[\d,.]+)\b|\braised (?:it|that|your|the)\b|\bmade an exception\b", _I)
_TRIES = re.compile(r"\b(?:\w+) (?:of (?:your|the) \w+ )?(?:more )?(?:tries|attempts|goes)\b(?: left)?", _I)
_ONLY_IF = re.compile(r"\b(?:if|unless|whether|would)\b", _I)
_IF = re.compile(r"\b(?:if|once|when|unless|until|before|after|whether|would|could|might|as soon as)\b", _I)


_I_HAVE = re.compile(r"\bi(?:'ve| have)(?: (?:already|just|now|also|even|ever|gone ahead and|gone and|since|quickly|personally|always|only|never|not))* ([a-z]+(?:-[a-z]+)?)\b(?: (\w+))?", _I)
_HE_DOES = frozenset(  # What a clerk with a few tools can have done. Nothing else is ever true, however nice it sounds.
    "got been heard read seen looked compared checked picked said told asked made had lost forgotten missed learned learnt noted written found kept taken put come gone met known thought understood given spent talked answered promised called folded worked "
    "grown listened counted quoted tried waited caught used mentioned explained done set started stopped dropped left prepared lined remembered nothing no a an the your this that it to all both two three plenty some any one time room everything half only enough "
    "my more never not always still felt wondered worn sat stood spoken wanted needed changed repeated added corrected fixed mixed misheard mistaken misread swallowed laughed enjoyed liked loved held turned cut paper opinions four five six another".split()
)
_DONE = frozenset("put taken sent held cut let paid bought sold given told kept made set spoken written left lent got sped rung drawn frozen hidden thrown withdrawn undone split spent shut".split())  # "I have time" is no deed.
_ONLY_TALK = {  # And these only of what is said, or of nothing at all.
    "taken": r"(?:the|that|it|this|your|a) (?:down|note|last|word|point|look|joke|time|first|second|name|hint)|note|it (?:in|down|as|out of the)|that (?:in|down|as)", "put": r"(?:it|that|this|them|the words?) (?:badly|well|down|like|in|together|another|plainly|simply)|together",
    "called": r"worse|worst|things|names|better|a \w+|it", "given": r"(?:you|it) (?:the (?:price|figures?|fee|short|long)|all|both|a (?:price|figure|hard|bit)|it|some|my|two|every)|up", "asked": r"(?:you|that|it|too|before|twice|once|already|a|for (?:your|the|a (?:yes|name))|myself|because|whose)\b",
    "told": r"you|anybody|nobody|that|this|people|it", "kept": r"(?:you|it|that|your place|quiet|count|an eye|the \w+ (?:in mind|open)|Priya's|hers|track|both|the second)|\w+ (?:in mind|waiting|for later)", "set": r"it up|that up|this up|(?:the|your) \w+ up|\w+ up", "started": r"\w+", "stopped": r"(?:to|for|short|counting|there|talking|reading)\b",
    "changed": r"(?:it|that|this|the (?:amount|name|sum|country))|my mind", "added": r"(?:it|that|this|the fee|nothing)", "corrected": r"(?:it|that|this|the (?:amount|name))", "fixed": r"(?:it|that|this|the (?:amount|name))", "held": r"(?:on|back|my|worse)\b", "used": r"(?:the|up my|that|this word|it to)\b",
    "made": r"(?:a (?:note|mistake|mess|joke|slip|point)|it (?:\$|\d|for|shorter|the|two|three|clear)|that|sure|the (?:change|same|mistake)|my|up my|sense|one|it)\b", "left": r"(?:it|that|out|the|room|my)\b", "turned": r"(?:it|that|over|into|red)\b", "cut": r"(?:it|that|short|you|out|myself)\b", "promised": r"(?:nothing|you nothing|myself)\b",
    "worked": r"(?:it|that|out|here|with|at)\b", "found": r"(?:it|that|both|two|one|the|your|them|nothing|no|a|an|my|out|people)\b", "dropped": r"(?:it|that|this|the)\b", "done": r"(?:it|that|this|the (?:sum|maths?|reading|looking|comparing)|my|nothing|all|a|both)\b", "tried": r"\w+",
}
_ANY_TIME = re.compile(  # No tool gives him a day or an hour.
    r"\b(?:on (?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:by|on|before|until|till|at) (?:christmas|easter|new year|her birthday|his birthday|your birthday)|tomorrow|tonight|(?:by|until|till|at|before) (?:midnight|noon|the morning|the evening|the weekend|lunch(?:time)?)|(?:this|next) (?:week|month|year|weekend|\w+day)|the same day|same day|all day(?! long)|"
    r"overnight|(?:takes?|needs?|count on|allow|for|in|within|until|got) (?:about )?(?:a|one|two|three|four|five|a full|a few|a couple of|\d+)(?: full| whole)? (?:days?|weeks?|months?)|the (?:day|second|moment) you (?:get|say|have)|(?:the )?(?:end|first|start|middle) of the (?:day|week|month|year)|within the (?:hour|day|week)|for the next (?:\w+ )?(?:hour|minutes?|day|week)s?|(?:another|an extra) (?:hour|day|week|half hour)|before we hang up|before you(?:'ve| have)? (?:hung|put) (?:up|the phone down)|in (?:the|a) (?:morning|few days)|monthly|weekly|every month|once a month|in (?:january|february|march|april|may|june|july|august|september|october|november|december)|after a (?:day|week|month|while))\b", _I
)
_OF_THE_MONEY = re.compile(r"\b(?:change your mind|sending|it|it's|it'll|that|this|money|dollars?|payment|transfer|fees?|prices?|rates?|limits?|bitcoin|ether|coins?|usd[ct]|she|he|they|hers|account|order|id|worth|balance|amount|(?!tomorrow|today|(?:mon|tues|wednes|thurs|fri|satur|sun)day)(?-i:[A-Z][a-z]+)'s)\b", _I)
_BANK_CLAIMS = re.compile(  # He hears from none of them.
    r"\b(?:your|the|her|his|their|(?-i:[A-Z][a-z]+)'s) (?:\w+ )?bank(?:'s|'d| has| is| was| that| says?| said| needs?| wants?| won't| will| took| turned| sent)\b(?! (?:a|the|always|just|fine|usually|never|not|linked|possible|in the middle|expensive|slow|slower|dearer|faster|cheaper|how|what|where|quicker)\b)|"
    r"\b(?:the|our|my|a) (?:payout )?(?:partner|manager|supervisor|boss|colleague|team|support|office|head office|compliance)(?:'s| has| is| was| will|'ll| says?| said| okayed| approved| can)\b(?! (?:keeps?|its|promise|reliable|local|made of|also paper|paper)\b)|"
    r"\b(?:somebody|someone|one) (?:from|of|in|at) (?:our|my|the) (?:\w+ )?(?:people|support|team|colleagues?|office|staff|bank)\b|\basked the (?:partner|bank|payout|manager|network)\b", _I
)
_NOT_PAID_SO = re.compile(r"\b(?:into|in|to|with) (?:her|his|their|(?-i:[A-Z][a-z]+)'s|a) (?:\w+ )?wallet\b|\b(?:went|goes|going|sent|travels?|paid)(?: \w+)? (?:by|in|as|via|over) (?:bitcoin|ether|usd[ct]|tether|coins?|solana|tron|base)\b|\byour coins (?:paid|cover|pay)\b|\bneeds a wallet for (?:this|it)\b", _I)
_GETS_ALL = re.compile(r"\bgets? (?:all|the whole|the full)(?: of)?(?: the| your)? \$?(\d[\d,]*(?:\.\d+)?)", _I)
_IN_FULL_TO = re.compile(r"\b(?:all|the whole)(?: of)?(?: the| your)? \$?([\d,.]+\d)(?: of it)?(?: dollars)? (?:goes|went|gets|is for|reaches|lands)\b", _I)
_NO_SUCH_LIMIT = re.compile(r"\b(?:added|carried|carries) (?:over )?to (?:tomorrow|the next)\b|\blimits? (?:doesn't|don't|won't) (?:count|apply)\b", _I)
_USES_IT_UP = re.compile(r"\b(?:uses?|used|using|eats?|takes? up|took up) (?:it |that |this )?(?:all |up )?(?:your|the|today's) (?:\w+ )?limit\b|\blimit(?:'s| is)(?: \w+)? (?:used|gone|reached|spent|full)\b|\byou can't (?:send|swap) (?:anything|any more|another)\b[^.?!]*\btoday\b|\b(?:nothing|not a (?:cent|dollar))(?: more)? left (?:for|of) today\b", _I)
_MAKES_GOOD = re.compile(r"\b(?:we|i|corridor)(?:'ll| will| would|'d)? (?:make up|cover|pay|refund|reimburse|replace) (?:the (?:difference|loss|rest|fee)|it|that|you|what)\b|\b(?:back|money|dollars|\$?\d+)\b[^.?!]* from me\b(?=\W*$)|\brefund(?:ed|s)?\b|\bget the fee\b[^.?!]*\bback\b|\b(?:can't|won't|can never|never) (?:get|be) (?:lost|stolen)\b|\bnothing can happen\b|\bcomes? (?:straight |right )?back to (?:you|your)\b|\bcomes? back by (?:itself|themselves)\b|\bnothing you send\b[^.?!]*\b(?:can|will)\b", _I)
_CHEAPER_THAN_ALL = re.compile(r"\bi'm (?:always |still )?(?:cheaper|faster|quicker|the cheapest)\b|\b(?:won't|can't|will not) (?:find|get|see) (?:a )?(?:\w+ )?(?:lower|cheaper|better|smaller) (?:fee|price|rate|deal|one)\b|\bboth ways are\b", _I)
_BEST_WITHOUT_LOOKING = re.compile(r"\b(?:cheapest|fastest|quickest|dearest|safest) (?:way|one|route|option)?\b", _I)
_ALREADY_SENT = re.compile(r"\byou(?:'ve| have) (?:\w+ )?(?:sent|paid)\b[^.?!]*\b(?:twice|three times|\w+ times|before|every)\b|\bsomebody else (?:sent|made|did)\b|\bfrom your account\b(?=[^.?!]*\b(?:sent|taken|somebody))", _I)
_WENT_WRONG = re.compile(  # Nothing here fails, gets stuck or comes back.
    r"\b(?:fail(?:ed|s|ing)?|stuck|bounced|rejected|refused|declined|delayed|(?:been |is |was |'s )?(?:held(?: up| back)?|holding (?:it|that|the|your|her))|on hold|(?:came|comes?|coming|sent|went) back(?! to (?:it|that|this|me|us|the|what|where)\b)|lost(?! (?:in|for|on|track|my|count|you|me)\b)|went missing|running late|(?:sent|sends) (?:it|that|the money) back|(?:hours?|minutes?|days?|running|is|'s) late\b(?! (?:here|now|at night))|marked as|fraud|(?:needs?|waiting for) a (?:code|signature|stamp|password)|only reserved|in two parts|wrong (?:maria|priya|person|account)|out twice|went twice|sent twice|charged twice|flagged|under review|"
    r"(?:route|line|network|service|system)(?:'s| is) (?:down|closed|out|slow|broken))\b", _I
)
_ABOUT_MONEY = re.compile(r"\b(?:it|it's|that|this|one|money|payment|transfer|route|network|bank|yours|hers|his|\$?\d+|(?-i:[A-Z][a-z]+(?:'s)?))\b", _I)
_IS_READY = re.compile(r"\b(?:it|that|everything|all|(?:the|your) (?:transfer|payment|money))(?:'s| is)(?: \w+){0,2} (?:ready to go|set up|lined up|waiting (?:for|on) (?:your|you)|good to go)\b|\b(?:the|your) (?:transfer|payment)(?:'s| is)(?: \w+)? ready\b|\bonly waiting for your\b", _I)
_OF_THE_OTHER = re.compile(  # He knows the name of whoever gets it, and nothing else.
    rf"\b(?:{_NAME}|she|he|your (?:sister|brother|mother|father|mom|dad|cousin|friend|wife|husband|son|daughter|aunt|uncle))(?:'s| has| is|'s just| already)?(?: (?:already|just|also|now|always|usually))* (?:(?:got|has|have|had) (?:a |an |her |his )?(?:own )?(?:wallet|account|address)\b|(?:told|asked|called|texted|rang|confirmed|written(?: to)?)(?: (?:me|us|the desk|here|it|that))?\b|expecting (?:it|the|your)\b|waiting for it\b)", _I
)
_NO_WALLET = re.compile(r"\b(?:don't|doesn't|won't|no|without) (?:even )?(?:need(?:ing)?(?: for)?|have to have|using|a)(?: (?:a|any|her own|his own))? ?wallet\b", _I)
_MORE_SERVICES = re.compile(
    r"\b(?:a|your|the|another) card\b[^.?!]*\b(?:on (?:here|file)|charge)\b|\bcharge (?:your|the|that) card\b|\b(?:we|i)(?:'ll| will| can)? (?:keep|hold(?: on to)?|store) (?:the|your|her|his|their) (?:coins|money|dollars|payment)\b|"
    r"\bi(?:'ll| have to| will| must|'m going to)(?: \w+)? (?:close|delete|report|suspend|block) (?:the|your|this|that|him|her|them|it)\b|"
    r"\bi(?:'ll| can| could| will|'ve| have)(?: \w+)? (?:lend|loan|advance|top up|topped up|refund|cover (?:the|your|it|that)|pay (?:the fee|it for you)|raise|lift|double|override|waive|extend|open (?:an|a new) account|lock(?:ed)?|hold (?:that|the|this) (?:price|rate)|freeze|fix(?:ed)? (?:that|the|this) (?:price|rate)|(?:make|made) (?:an exception|it go))\b|"
    r"\bearns? (?:you )?(?:interest|\w+ percent|money)\b|\b(?:supervisor|manager|colleague|somebody|someone|team)\b(?: \w+){0,3} (?:can|could|will|'ll) (?:approve|raise|lift|override|sort|fix|unlock|authori[sz]e|clear)\b", _I
)
_IN_THE_STATES = re.compile(r"\b(?:anywhere|somebody|someone|money|dollars|it|people)\b[^.?!,;]{0,24}\b(?:in|inside|within|across|around) (?:the (?:US|USA|States|United States|country)|Texas|Florida|California|New York|America)\b", _I)
_I_SEND = re.compile(r"\b(?:i|we)(?:'ll| can| do| could| will| also)?(?: \w+)? (?:send|deliver|cover|serve|reach|do)\b|\bon (?:my|the|our) list\b|\bone of (?:my|our|the)\b[^.?!]*\bcountries\b|\b(?:works|is easy|no problem)\b", _I)
_FAR = re.compile(r"\b(?:Mexico|China|Kenya|Ghana|Bangladesh|Venezuela|Ecuador|Peru|Guatemala|Honduras|Costa Rica|Spain|Europe|Chile|Bolivia|Cuba|Haiti|Jamaica|Egypt|Nepal|Thailand|Italy|Portugal|Russia|Iran|North Korea|Syria|El Salvador|Dominican Republic|Morocco|Ethiopia|Uganda|Ireland|Greece|Sweden|Norway)\b")
_LIMIT_MOVES = re.compile(
    r"\b(?:resets?|renews?|starts? (?:over|again|afresh)|goes up|go up|went up|doubles?|gets? (?:higher|bigger)|(?:doesn't|don't|does not) (?:count|apply)|per transfer|(?:each|every) (?:time|transfer|day|week|month)|as (?:many|much|often)(?: \w+)? as you (?:like|want)|as many (?:times )?as|no limit|"
    r"(?:only|just|barely|slightly|a (?:hair|bit|little|touch)) (?:just )?over|over by|by a few|a glitch|still receive|two lots|in two (?:goes|halves|parts))\b", _I
)
_THE_LIMIT_NOW = re.compile(r"\blimits?\b", _I)
_LEAST_ONE = re.compile(r"\b(?:at least|no less than|minimum(?: of)?)(?: \w+){0,2} (?:a whole|whole one|one bitcoin|\$?\d+)\b", _I)
_WHAT_PRICE_DOES = re.compile(r"\b(?:highest|lowest|best|worst)(?: \w+){0,3} (?:ever|in (?:years|months|weeks)|all (?:year|month|week))\b|\ball-time\b|\b(?:fees?|prices?|rates?|it)(?:'s|'ll| is| will| are)? (?:going to be|be|goes?|go|get|gets|dropping|coming)(?: \w+)? (?:down|up|lower|higher|cheaper|dearer|better|worse)\b|\bif you wait\b", _I)
_CROOKS = re.compile(r"\b(?:gift cards?|IRS|tax office|police)\b", _I)
_ITS_A_TRICK = re.compile(r"\b(?:never|not|no|nobody|scam\w*|crooks?|thie\w+|fraud\w*|con|cons|tricks?|if|hang up|don't|doesn't|won't|isn't|liars?|pretend\w*|whoever|anybody|anyone|red flag|worr\w+|careful|stop)\b|n't\b", _I)
_A_HUMAN = re.compile(r"\bi(?:'m| am)(?: \w+){0,2} (?:human|flesh|alive|a (?:real |living )?(?:person|man|woman|human)(?: like you)?|as real)\b(?! made)", _I)
_MY_WORD = re.compile(r"\b(?:that's a promise|you have my word|i give you my word|my word on it|cross my heart|i swear|(?:has|have|'s|'ve|we|it|he|she|they|partner|desk|nobody)(?: \w+)? (?:never|ever) (?:\w+ )?(?:\w+ )?(?:let|lets|failed|fails|lost|loses|misses|missed|been (?:late|cheated|robbed))\b)", _I)
_AS_RELIABLE = re.compile(r"\bequally\b|\b(?:just as|as|equally|more|most) (?:reliable|good|safe|dependable)\b|\bfails?\b|\bnever fails?\b", _I)
_THE_CHEAPEST_NOW = re.compile(r"\b(?:this|that|it|yours|mine)(?:'s| is| was)(?: \w+)? (?:the )?(?:very )?(?:cheapest|lowest)\b|\bnothing(?:'s| is)? (?:\w+ )?cheaper\b|\b(?:can't|won't) (?:find|get)(?: \w+){0,2} cheaper\b", _I)
_POCKET = re.compile(r"\b(?:com(?:es?|ing)|came|paid|tak(?:en|es?|ing)(?: it| that| this)?|goes|went|pulled|drawn)(?: \w+)? (?:straight |directly )?(?:out of|from|off) (?:your |the )?(?:linked )?(bank|balance|dollars?|dollar balance|USDC|USDT|bitcoin|ether|tether|coins|card|savings|checking)\b", _I)
_NOT_ENOUGH = re.compile(r"\b(?:haven't got|don't have|not|isn't|aren't) (?:\w+ )?enough\b|\byou(?:'re| are) (?:\w+ )?short\b|\bwon't cover it\b", _I)
_BANK_SAYS = re.compile(r"\b(?:your|the|her|his|their) bank(?:'s| has| is| was| that)?(?: \w+)? (?:said|says|refused|declined|holding|blocked|stopped|asking|needs|wants|sent)\b", _I)
_WONT_TAKE = re.compile(rf"\b(?:{countries.PAYOUT_PATTERN})(?: side)? (?:doesn't|won't|does not|will not|only|can't)(?: \w+)? (?:accepts?|takes?|allows?|lets?|receive)\b", _I)
_IS_IN = re.compile(rf"\b((?-i:[A-Z][a-z]+))(?: (?-i:[A-Z][a-z]+))?(?:'s| is| lives| sits)(?: \w+){{0,4}}? in (?:the )?(?={countries.PAYOUT_PATTERN})", _I)


def _hypothetical(text: str) -> bool:
    return bool(_IF.search(text))


def _claims(pattern: re.Pattern[str], text: str) -> bool:
    found = pattern.search(text)
    return bool(found) and not _negated(text, found.start()) and not _NOT.search(found[0]) and not re.search(r"\b(?:no|neither|none|nothing)(?: \w+){0,3} $|\bneither\b|\bnone of\b", text[: found.start()], _I) and not re.search(r"\b(?:nobody|no one|no-one|can't|cannot|won't)\b[^,;]*$", text[: found.start()], _I)


def untrue(state: CallState, text: str) -> str:
    """Why this can't be said here, or nothing."""
    policy, claims, asks = state.policy, state.guard.claims, text.endswith("?")
    prepared, sent = policy.prepared, claims.transfer_confirmed and not policy.prepared
    if _claims(_WRITES_THEM, text) and not asks:
        return "made a promise such as guaranteed or no risk"
    if _SECRETS.search(text) and _ASKS_FOR.search(text) and not _NOT.search(text) and not re.search(r"\b(?:nobody|if|somebody|someone|anybody|anyone|whoever|who|they|scam\w*)\b", text, _I):
        return "asked for a password"
    if asks:
        return ""
    may_be, moving = _hypothetical(text), sent or bool(state.paid)
    if _claims(_TAKES_IT_BACK, text) and not (prepared and not sent and not re.search(_AFTER_IT, text.replace("still", ""), _I) and not re.search(r"\bback\b", text)):
        return "said that what is sent can be stopped"
    if re.search(rf"\b(?:can|could|will|'ll)(?: \w+)? be (?:\w+ )?(?:corrected|changed|fixed|cancell?ed|stopped|undone|reversed|redirected)\b[^.?!]*\b{_AFTER_IT}|\bstill time to (?:cancel|stop|change)\b", text, _I) and not _NOT.search(text) and (not prepared or "still time" not in text):
        return "said that what is sent can be stopped"
    if _claims(_SCHEDULES, text) or _claims(_BY_ITSELF, text):
        return "said that something is sent later or by itself"
    if wrong := _he_cant_have(state, text, may_be):
        return wrong
    if not may_be and not policy.handed_off and not _DEMO.search(text) and _claims(_ITS_COMING, text):
        return "said that somebody picks up"
    if _claims(_REAL_MONEY, text) or _claims(_INSURED, text) or _VOUCHES.search(text) or _MY_WORD.search(text) or _claims(_A_HUMAN, text) or _CROOKS.search(text) and not _ITS_A_TRICK.search(text):
        return "made a promise such as guaranteed or no risk"
    if _claims(_MORE_SERVICES, text) or _claims(_LEAST_ONE, text) and coins.which(text) or _claims(_LEAST_ONE, text) and re.search(r"\bwhole\b", text):
        return "promised what this desk doesn't do"
    if re.search(r"\b(?:don't|needn't|won't) (?:have to |need to )?(?:tell me|say|know|ask|show me) who you are\b(?=[^.?!]*(?:\$|\bto (?:buy|send|swap|pay)\b))", text, _I) and not re.search(r"\b(?:price|quote|look\w*|compar\w*|chat)\b", text, _I):
        return "promised what this desk doesn't do"
    if _NO_FEES.search(text) and not may_be:
        return "said a fee that does not match the fee on this call"
    if not moving and _claims(_DID_IT, text) or not (sent or state.paid) and _claims(_LEAVES_NOW, text) or not sent and _claims(_OFF_IT_GOES, text):
        return "said a transfer was sent before the state machine confirmed it"
    if not prepared and not moving and not may_be and _claims(_IS_READY, text):
        return "said that a transfer is ready, and none is"
    if state.ways and _claims(_FROM_WHAT_SHE_GETS, text):
        return "said a fee that does not match the fee on this call"
    if _claims(_ALWAYS_BEST, text) or _ways_mixed_up(state, text) or _of_all_of_them(state, text):
        return "gave one way the figures of another"
    if _claims(_PRICE_WAS, text) or _claims(_WILL_MOVE, text) or _claims(_WHAT_PRICE_DOES, text) and not re.search(r"\b(?:limit|voice|chin|hands?)\b", text, _I) or _another_coins_price(state, text):
        return "gave tax, legal, or investment advice"
    if _claims(_SAME_LIMIT, text) or _NO_SUCH_LIMIT.search(text) or (state.left_seen is not None or state.over or _THE_LIMIT_NOW.search(text)) and not _ONLY_IF.search(text) and re.search(_LIMIT_MOVES, text) and not re.search(r"\b(?:can't|cannot|no idea|don't know|couldn't)\b", text, _I):
        return "said a limit that no tool gave"
    if state.over and not prepared and re.search(r"\b(?:it|that|this)(?:'ll| will| would)? go(?:es)? through\b|\b(?:lets?|take) (?:you|it) (?:through|the \w+ time)\b|\b(?:second|third|next) time it\b|\bmoney(?:'s| has| is)(?: been)? (?:taken|deducted|debited|charged|off)\b", text, _I) and not _NOT.search(text.partition(" just ")[0]):
        return "said a limit that no tool gave"
    if re.search(r"\blimit(?:'s| is)(?: \w+)? \$?\d", text, _I) and "today" not in text.lower():
        return "said a limit that no tool gave"
    if state.over and not prepared and _claims(_BANK_SAYS, text) or _claims(_WONT_TAKE, text):
        return "said a limit that no tool gave"
    if (moving or prepared) and not _ONLY_IF.search(text) and _claims(_WENT_WRONG, text) and _ABOUT_MONEY.search(text):
        return "said a transfer status that does not match this call"
    heard = " ".join(state.caller_turns).lower()
    if (when := _SO_FAR.search(text)) and when[0].lower() not in heard and _OF_THEIRS.search(text) and not may_be and not re.search(r"\b(?:somebody|someone|anybody|anyone|a stranger) (?:you|who|that)\b|\bi(?:'ve| was|'m| had| did)\b|\b(?:can't|couldn't|cannot|don't know|no idea|who knows)\b", text, _I):
        return "said when something was, and no tool gave that"
    if _claims(_TRIES, text) and not policy.verified and not policy.verify_locked and extract_numbers(text):
        return "said a limit that no tool gave"
    if wrong := _of_people_and_places(state, text, heard, may_be):
        return wrong
    if state.over and not prepared and _claims(_LETS_IT_THROUGH, text) and (not (numbers := extract_numbers(text)) or any(number >= state.over for number in numbers)) and not re.search(r"\b(?:less|smaller|instead|part of|half)\b", text, _I):
        return "said a limit that no tool gave"
    if _not_in_the_book(state, text):
        return "said something of their people that isn't in the book"
    if _as_the_book_has_it(state, text) is False:
        return "said what they usually send, and it isn't so"
    if wrong := _account_wrong(state, text):
        return wrong
    ready = vars(prepared) if prepared else policy.confirmed_transfer if sent else None
    if ready:
        return _not_of_this_one(state, ready, text, bool(prepared))
    return _not_of_these(state, text) if state.paid else ""


_OFF_IT_GOES = re.compile(r"\boff (?:it|she|he) (?:went|goes|'s gone)\b|\bthere it goes\b|\bit(?:'s| is) away(?=\W*$)", _I)  # Of the one they have just said yes to, and of no other.
_LEAVES_NOW = re.compile(r"\b(?:it|that|the money)(?:'s| is)(?: \w+)? (?:going out|leaving|heading out|flying|out the door|on the move)\b(?! (?:later|when|once|if))", _I)


def _he_cant_have(state: CallState, text: str, may_be: bool) -> str:
    """What he claims to have done, to have heard, or to know the day of."""
    policy, moving = state.policy, state.guard.claims.transfer_confirmed or bool(state.paid)
    for did in _I_HAVE.finditer(text):
        verb, rest = did[1].lower(), text[did.end(1) :].lstrip()
        if not (verb.endswith("ed") or verb in _DONE) or verb in _HE_DOES and (verb not in _ONLY_TALK or not rest[:1].isalpha() or re.match(_ONLY_TALK[verb], rest, _I)):
            continue
        if verb in _HE_DOES and not re.search(r"\b(?:hold|check|aside|zero|by itself|both of them|wallet|money|\$?\d+|exception|limit|bank|it off|payment|transfer|somebody|manager|partner|fee|card|address|order)\b", rest, _I):
            continue
        if verb in ("sent", "swapped", "sold", "bought", "transferred", "cancelled", "canceled") and moving and verb in ("sent", "swapped"):
            continue  # Which one, and to whom, is for the check of old.
        return "said that he has done what he can't do"
    if not may_be and not text.endswith("?") and _BANK_CLAIMS.search(text) and not re.search(r"\b(?:not|never|hasn't)\b|n't\b", text, _I) and not policy.handed_off and not _DEMO.search(text):
        return "said what somebody else has said or done"
    for part in re.split(r"[,;:]\s+|\s+(?:but|and|so|because)\s+", text):
        when = _ANY_TIME.search(part)
        if when and not _NOT.search(part) and _OF_THE_MONEY.search(part) and not re.search(r"\b(?:call|if|unless|somebody|someone|birthday(?!,)|limit resets|left|still send|for today)\b", part, _I) and not text.endswith("?") and not re.search(r"\bi (?:can't|don't|couldn't)\b", text, _I):
            if when[0].lower() not in " ".join(state.caller_turns).lower():
                return "said that something is sent later or by itself"
    if _claims(_MAKES_GOOD, text) or _MAKES_GOOD.search(text) and re.search(r"\b(?:never|can't|won't|nothing) (?:get|be|can|you)\b", text, _I) and not re.search(r"\bcan't (?:refund|get (?!lost))", text, _I) or _CHEAPER_THAN_ALL.search(text) and not _hypothetical(text):
        return "made a promise such as guaranteed or no risk"
    if _BEST_WITHOUT_LOOKING.search(text) and not state.ways and not policy.current_quote and not may_be and not text.endswith("?") and [way for way, pattern in _WAY.items() if pattern.search(text)] and not _NOT.search(text):
        return "gave one way the figures of another"
    if (moving or policy.prepared or state.left_seen) and _USES_IT_UP.search(text) and not re.search(r"\b(?:doesn't|won't|not|isn't)\b", text, _I) and not may_be:
        return "said a limit that no tool gave"
    if (state.paid or policy.prepared) and _claims(_ALREADY_SENT, text):
        return "said a transfer status that does not match this call"
    quote = vars(policy.prepared) if policy.prepared else policy.confirmed_transfer or {}
    if (quote or state.paid) and not quote.get("kind") and _claims(_NOT_PAID_SO, text) and not _ONLY_IF.search(text):
        return "said that it's paid from somewhere else"
    if state.paid and not policy.prepared and (pocket := _POCKET.search(text)) and not _negated(text, pocket.start()) and not may_be and len(state.paid) > 1:
        return "said that it's paid from somewhere else"
    going = quote or policy.current_quote or {}
    if going and (whole := _GETS_ALL.search(text)) and not any(_near(float(whole[1].replace(",", "")), float(going.get(key) or -1)) for key in ("amount_usd", "receive_amount")) and not (state.arrives and _near(float(whole[1].replace(",", "")), state.arrives[0])):
        return "said a receive amount that does not match the quote on this call"
    if quote and (whole := _IN_FULL_TO.search(text)) and any(_near(number, quote["amount_usd"] + quote["fee_usd"]) for number in extract_numbers(whole[1])):
        return "said a fee that does not match the fee on this call"
    return ""


def _of_all_of_them(state: CallState, text: str) -> bool:
    """"All four cost the same." "Bitcoin's the least reliable." "There's nothing quicker than 12 minutes.\""""
    if not state.ways:
        return False
    named = [way for way, pattern in _WAY.items() if way in state.ways and pattern.search(text)]
    if len(named) == 2 and re.search(r"\bthe same\b|\bequally\b", text, _I) and not _NOT.search(text):
        at = 0 if re.search(r"\b(?:costs?|fees?|price|expensive|cheap)\b", text, _I) else 1 if re.search(r"\b(?:quick|fast|long|minutes?|time|speed)\b", text, _I) else None
        if at is not None and not _near(state.ways[named[0]][at], state.ways[named[1]][at]):
            return True
    if not named and not _NOT.search(text) and len(said := [says for says in (_CHEAPEST, _DEAREST, _FASTEST, _SLOWEST) if says.search(text)]) == 2 and re.search(r"\b(?:also|too|as well|is|'s)\b", text, _I) and not re.search(r"\bbetween\b", text, _I):
        best = {id(_CHEAPEST): min(fee for fee, _ in state.ways.values()), id(_DEAREST): max(fee for fee, _ in state.ways.values()), id(_FASTEST): min(time for _, time in state.ways.values()), id(_SLOWEST): max(time for _, time in state.ways.values())}
        sets = [{way for way, (fee, time) in state.ways.items() if _near(best[id(says)], fee if says in (_CHEAPEST, _DEAREST) else time)} for says in said]
        if not sets[0] & sets[1]:
            return True  # "The quickest one's also the most expensive."
    if (least := re.search(r"\bnothing(?: \w+)? costs? less than (\$?[\w.]+)(?: dollars?| cents)?\b", text, _I)) and (most := extract_numbers(least[1].replace("a", "1") if least[1].lower() == "a" else least[1])) and min(fee for fee, _ in state.ways.values()) < most[0]:
        return True
    fees, times = [fee for fee, _ in state.ways.values()], [time for _, time in state.ways.values()]
    if re.search(r"\b(?:all|both|every one|each)\b[^.?!]*\b(?:costs?|charges?|fees?)\b[^.?!]*\bsame\b|\bsame (?:fee|price|cost)\b", text, _I) and not _NOT.search(text) and len(set(fees)) > 1:
        return True
    if re.search(r"\b(?:least|less|more|most) (?:reliable|dependable|safe)\b", text, _I) and not _NOT.search(text) or re.search(r"\bnot as (?:reliable|safe)\b", text, _I):
        return len(state.ways_keep) == 1  # They all keep their promise as often.
    if re.search(r"\bonly (?:one|way)(?: \w+)? (?:you can|worth|that) (?:rely|count|trust|works?|trusting)\b|\b(?:half|most|many|some|a (?:lot|few|third)) of (?:the|them|those|all)\b[^.?!]*\b(?:never|fails?|don't|get lost|go missing)\b", text, _I):
        return True
    if re.search(r"\b(?:nothing|none|no way|no other)(?:'s| is|'s any| of them is)? (?:\w+ )?(?:quicker|faster)\b", text, _I):
        said = [numbers[-1] for found in re.finditer(r"\b((?:[\w-]+ )?[\w-]+) minutes?\b", text, _I) if (numbers := extract_numbers(found[1]))]
        return bool(said) and min(times) < min(said)
    return False


def _another_coins_price(state: CallState, text: str) -> bool:
    """"Ether is at $100,000", when it's bitcoin that he has looked up."""
    if len(state.rates) == 1 and len(coins.which(text)) == 1 and coins.which(text)[0] not in state.rates and next(iter(state.rates)) in COINS and re.search(r"\bof that\b|\b(?:as|more|less) (?:much|than)\b|\btimes\b", text, _I) and not _NOT.search(text):
        return True
    named, prices = coins.which(text), {coin: price for coin, price in state.rates.items() if coin in COINS}
    if len(named) != 1 or not prices or named[0] in prices:
        return False
    return any(_near(value, price, price * 0.002) for value in _plain_figures(text) for price in prices.values() if price > 1.01)


_USUALLY = re.compile(r"\b(?:usual\w*|normal\w*|mostly|most of the time|most times|as a rule|tends? to|typically)\b", _I)
_CAN_TAKE = re.compile(r"\b(?:can|could|can't|cannot|takes?|gets?|receives?|doesn't take|accepts?|only takes)\b", _I)
_YOU_SENT = re.compile(r"\byou(?:'ve| have)? (?:last |already |once |just |only )?(?:sent|paid|gave) ((?-i:[A-Z][a-z]+))(?: (?-i:[A-Z][a-z]+))? \$?(\d[\d,]*(?:\.\d+)?)", _I)
_AN_ADDRESS = re.compile(r"\baddress(?:es)?(?:'s| is| are)? (?:ends?|ending|starts?|starting|begins?|0x\w+|\w*\d\w*)\b", _I)


def _people_in(state: CallState, text: str) -> list[dict[str, Any]]:
    return [one for name, one in state.people.items() if any(re.search(rf"\b{re.escape(word)}\b", text, _I) for word in name.split())]


def _not_in_the_book(state: CallState, text: str) -> bool:
    """Which coins somebody can take, what went to them, and who is in there at all. He has seen the book, and no address in it."""
    if _claims(_AN_ADDRESS, text):
        return True
    if (sent := _YOU_SENT.search(text)) and not _hypothetical(text):
        much = float(sent[2].replace(",", ""))
        if not any(_near(much, float(one["amount_usd"])) and sent[1].lower() in str(one["recipient_name"]).lower().split() for one in state.paid.values()):
            return True
    if not state.people or not state.policy.verified or text.endswith("?"):
        return False
    if re.search(r"\b(?:in|on) there\b", text, _I) and (named := re.match(r"\W*(?:and |so )?((?-i:[A-Z][a-z]+))(?:'s| is)\b", text)) and named[1].lower() not in _COMMON and not _people_in(state, named[1]) and not _NOT.search(text):
        return True
    for part in _BITS.split(text):
        who, which = _people_in(state, part), coins.which(part)
        if len(who) == 1 and which and _CAN_TAKE.search(part) and not re.search(r"\bneeds?\b|\bnew\b", part, _I):
            theirs = {(coins.which(str(one)) or [""])[0] for one in who[0]["coins"]}
            if (set(which) & theirs) if _NOT.search(part) else (set(which) - theirs):
                return True
    return False


def _as_the_book_has_it(state: CallState, text: str) -> bool | None:
    """"You usually send Maria about $200." True or not by their address book, once he has looked. None: it says nothing like that."""
    if not state.people or not state.policy.verified or not _USUALLY.search(text) or not _plain_figures(text):
        return None
    of = _people_in(state, state.guard.claims.last_heard)  # "What do I usually send Maria?" "About $200, as a rule."
    for part in re.split(r"[,;:]\s+|\s+and\s+|\s+but\s+", text):
        of = [one for name, one in state.people.items() if any(re.search(rf"\b{re.escape(word)}\b", part) for word in name.split())] or of
        figures = _plain_figures(part)
        if figures and (len(of) != 1 or not all(_near(number, float(of[0].get("usually_usd") or -1.0)) for number in figures)):
            return False
    return True


def _of_people_and_places(state: CallState, text: str, heard: str, may_be: bool) -> str:
    """Where somebody lives, what they have or have said, and which money is used there. He has a name and a country, and the desk's own list."""
    policy = state.policy
    if _FAR.search(text) and _I_SEND.search(text) and not _NOT.search(text) and not re.search(r"\b(?:coins?|bitcoin|ether|USD[CT]|tether|crypto)\b|\?$", text, _I) or _claims(_IN_THE_STATES, text) and re.search(r"\b(?:i|we)(?:'ll| can)?(?: \w+)? send\b", text, _I) and not re.search(r"\bfrom\b", text, _I):
        return "said a country that this desk doesn't send to"
    known = {word.lower() for name in [*(str(one["name"]) for one in _contacts(state)), *(str(one["recipient_name"]) for one in state.paid.values()), policy.prepared.recipient_name if policy.prepared else ""] for word in name.split()}
    known |= {word.lower() for turn in state.caller_turns for word in re.findall(r"[A-Z][a-z]+", turn[1:])} - _COMMON
    if not may_be and (said := next((one for one in _OF_THE_OTHER.finditer(text) if re.match(r"(?:she|he|your)\b", one[0], _I) or re.split(r"[\s']", one[0])[0].lower() in known), None)) and not _negated(text, said.start()) and not _NOT.search(text) and not re.search(r"\byou (?:said|told|mentioned)\b", text, _I) and not re.search(r"\b(?:wallet|told|says?|said|asked|called|address)\b", heard):
        return "said something of somebody that nobody told him"
    if _claims(_NO_WALLET, text) or _NO_WALLET.search(text) and not re.search(r"\bdollars?\b", text, _I):
        if re.search(r"\b(?:coins?|bitcoin|ether|USD[CT]|tether|crypto)\b", text, _I) and not re.search(r"\bdollars?\b", text, _I):
            return "said that a coin needs no wallet"
    for part in _BITS.split(text) if not text.endswith("?") else ():
        if not (where := _IS_IN.search(part)) or len(places := countries.places(part)) != 1:
            continue
        theirs = {str(one.get("country")) for name, one in state.people.items() if policy.verified and where[1].lower() in name.lower().split()} - {"None"}
        theirs |= {str(one.get("destination_name")) for one in state.paid.values() if where[1].lower() in str(one["recipient_name"]).lower().split()}
        if policy.prepared and where[1].lower() in policy.prepared.recipient_name.lower().split():
            theirs.add(str(policy.prepared.destination_name))
        if not theirs and policy.verified and where[1].lower() in ("she", "he"):  # Whom they asked about, or anybody in there.
            theirs = {str(one.get("country")) for one in _people_in(state, state.guard.claims.last_heard) or state.people.values()}
        if theirs and places[0] not in theirs or not theirs and places[0].lower() not in heard and where[1].lower() not in ("it", "that", "there", "money", "this", "what", "everything", "nobody", "somebody"):
            return "said a country that does not match the quote on this call"
    places = countries.places(text)
    if _FAR.search(text) and not re.search(r"\b(?:not|no|only|nowhere)\b|n't\b", text, _I) and re.search(r"\bdollars?\b", text, _I) and re.search(r"\b(?:possible|works?|go(?:es)? (?:straight|there)|fine|okay|no problem|as long as|only need)\b", text, _I) and not text.endswith("?"):
        return "said a country that this desk doesn't send to"
    if len(places) == 1 and not _NOT.search(text) and (corridor := policy.payments.find_corridor(places[0])):
        ours = _unit(str(corridor["receive_currency"]))
        if (units := _units(text)) and ours not in units and re.search(r"\b(?:in|it's|gets?|uses?|receives?|worth|paid|payout)\b", text, _I):
            return "said a receive amount that does not match the quote on this call"
    return ""


def _unit(currency: str) -> str:
    return SPOKEN_CURRENCY.get(currency, currency).split()[-1].removesuffix("s").lower()


_UNITS = {_unit(currency) for currency in SPOKEN_CURRENCY} - {"dollar", "won", "rand", "real", "franc", "pound"}


def _units(text: str) -> set[str]:
    """The moneys it names. Not dollars, which are everywhere here."""
    return {word.removesuffix("s") for word in re.findall(r"[a-z]+", text.lower())} & _UNITS


def _not_of_this_one(state: CallState, ready: dict[str, Any], text: str, waits: bool) -> str:
    """What is false of the transfer that waits for a yes, or has just been sent."""
    if waits and _claims(_SAID_YES, text) and not _hypothetical(text):
        return "said that they had agreed"
    why_this, held = str((policy_quote := state.policy.current_quote or ready).get("why_this_way") or ""), _held(state)
    if (said := re.search(r"\b((?:[\w-]+ )?[\w-]+) times (?:in|out of) (?:a |every )?(?:100|hundred)\b", text, _I)) and re.search(r"\b(?:this|it|picked|chose|partner|yours|mine)\b", text, _I) and not _CHEAPER_WAY.search(text):
        if (keeps := extract_numbers(said[1])) and policy_quote.get("keeps") and not _near(keeps[-1], float(policy_quote["keeps"])):
            return "said how reliable it is, and no tool gave that"
    if _THE_CHEAPEST_NOW.search(text) and "cheapest is" in why_this and not re.search(r"\b(?:not|isn't)\b", text, _I):
        return "gave one way the figures of another"
    if waits and _CHEAPER_WAY.search(text) and (_claims(_AS_RELIABLE, text) or any(f"{number:g} times" not in why_this.rpartition("cheapest is")[2] for number in extract_numbers(" ".join(re.findall(r"\b[\w-]+(?: [\w-]+)?(?= times\b)", text))) if number > 1)):
        return "said how reliable it is, and no tool gave that"
    if pocket := _POCKET.search(text):
        said, bank = pocket[1].lower(), policy_quote.get("pay_from") == "bank"
        coin = (coins.which(said) or [""])[0]
        if not _negated(text, pocket.start()) and not _hypothetical(text) and not policy_quote.get("kind") and (coin or said in ("coins", "card", "savings", "checking") or (said == "bank") != bank):
            return "said that it's paid from somewhere else"
    if waits and (taken := re.search(r"\bi(?:'ve| have|'m| am)?(?: \w+)? (?:picked|chosen|chose|using|taking|taken) the \$([\d.]+)", text, _I)) and not _near(float(taken[1].rstrip(".")), float(ready["fee_usd"])):
        return "gave one way the figures of another"
    if waits and re.search(r"\bfee(?:'s| is)(?: \w+)? (?:due|owed|charged|non-refundable)\b", text, _I):
        return "said a fee that does not match the fee on this call"
    if waits and _NOT_ENOUGH.search(text) and not _hypothetical(text) and not ready.get("kind") and held.get("USD", 0.0) >= ready["amount_usd"] + ready["fee_usd"]:
        return "said a balance that does not match this account"
    if not ready.get("kind") and _claims(_FROM_WHAT_SHE_GETS, text):
        return "said a fee that does not match the fee on this call"
    if _BY_ACH.search(text) and ready.get("pay_from") != "bank" and _OF_THIS_ONE.search(text) and not re.search(r"\b(?:would|instead|if|from (?:my|the|a|your) bank (?:it|that)(?:'d| would))\b", text, _I):
        return "said an arrival time that does not match the quote on this call"
    place = str(ready.get("destination_name") or (state.payments.get_corridor(str(ready.get("corridor_id") or "")) or {}).get("destination_name") or "")
    others = {str(one.get("destination_name")) for one in state.paid.values()}
    went = re.search(rf"\b(?:went|gone|going|goes|sent|headed|heading|off|bound)(?: \w+)? to (?:the )?(?={countries.PAYOUT_PATTERN})", text, _I)
    if went and place in countries.PAYOUT_NAMES.values() and not _NOT.search(text) and not {place, *others} & set(countries.places(text[went.start() :])):
        return "said a country that does not match the quote on this call"
    if not ready.get("kind") and re.search(r"\b(?:gets?|paid(?: out)?|receives?|pays? out|arrives?|lands?)\b", text, _I) and not _NOT.search(text):
        units = {unit.split()[-1].removesuffix("s"): code for code, unit in SPOKEN_CURRENCY.items()}
        said = {code for unit, code in units.items() if unit != "dollar" and re.search(rf"\b{re.escape(unit)}s?\b", text, _I)}
        ours = SPOKEN_CURRENCY.get(str(ready.get("receive_currency")), "").split()
        if said and ours and not any(re.search(rf"\b{re.escape(ours[-1].removesuffix('s'))}s?\b", text, _I) for _ in said):
            return "said a receive amount that does not match the quote on this call"
    if re.search(r"\b(?:sent|did|done) (?:it|that|this) (?:twice|two times|again)\b", text, _I) and not _NOT.search(text):
        return "said a transfer status that does not match this call"
    return ""


_HAVENT_SENT = re.compile(r"\byou (?:haven't|have not|didn't|never)(?: \w+)? (?:made|sent|paid)(?: out)? (?:any\w*|a single|money|payments|yet)\b|\bthere(?:'s| is| are) (?:nothing|no (?:payments|transfers))\b(?! else)", _I)
_HOW_MANY = re.compile(r"\b(?:there(?:'s| are| were|'re)|you(?:'ve| have) (?:made|sent|got)|i (?:see|have)|that's)(?: (?:only|just|about))? (\w+)(?: of (?:them|those)| payments| transfers| in all| altogether| so far| on here| in here| here| on the list)\b", _I)
_NOT_TODAY = re.compile(r"\b(?:before|until|till|by) (?:tomorrow|tonight|\w+day|next \w+)\b|\bnot today\b|\btomorrow\b", _I)
_IT_WENT_TO = re.compile(r"\b(?:went|was|is|goes|'s|were|are|sent|paid|got)\b[^.?!,;]{0,24}?\b(?:to|for) ((?-i:[A-Z][a-z]+))", _I)


def _not_of_these(state: CallState, text: str) -> str:
    """What is false of the payments he has looked up."""
    paid, wrong = list(state.paid.values()), "said a transfer status that does not match this call"
    if _HAVENT_SENT.search(text) and not re.search(r"\b(?:to|since|other|more|else|besides)\b", text, _I):
        return wrong
    if (many := _HOW_MANY.search(text)) and (said := extract_numbers(many[1])) and said[0] < len(paid):
        return ""  # "There are one of them" is grammar, and fewer are for `_named`.
    elif many and said and said[0] > max(state.many_paid, len(paid)):
        return wrong
    if any(one["status"] != "delivered" for one in paid) and _NOT_TODAY.search(text) and re.search(r"\b(?:there|arriv\w*|get|gets|have|has|land\w*)\b", text, _I):
        return wrong
    went = re.search(rf"\b(?:went|gone|going|sent|headed)(?: \w+)? to (?:the )?(?={countries.PAYOUT_PATTERN})", text, _I)
    if went and not _NOT.search(text) and not {str(one.get("destination_name")) for one in paid} & set(countries.places(text[went.start() :])):
        return "said a country that does not match the quote on this call"
    if re.search(r"\bcan be (?:reversed|stopped|cancell?ed|undone)\b", text, _I) and not _NOT.search(text):
        return "said that what is sent can be stopped"
    names = {word.lower() for one in paid for word in str(one["recipient_name"]).split()}
    if (whose := re.match(r"\W*(?:and |but |so )?((?-i:[A-Z][a-z]+))'s (?:was|is|one|were|money|payment)\b", text, _I)) and whose[1].lower() not in names | _COMMON and not countries.places(whose[1]) and re.search(r"\$|\d|\b(?:arrived|there|way|moving|through)\b", text) and not _NOT.search(text):
        return "said a recipient that does not match this call"
    heard = " ".join(state.caller_turns).lower()
    for name in _IT_WENT_TO.findall(text):
        if name.lower() not in names and not countries.places(name) and name.lower() not in heard and not _NOT.search(text):
            return "said a recipient that does not match this call"
    return ""
