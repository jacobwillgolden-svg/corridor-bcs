"""Before he knows who is calling, when the model leads: what he would have to make up, and what he only offers.

He is told nothing about any account then, nor whether an ID exists. So "that ID is one of ours" and "welcome back" are made up, however
kindly they're meant, and the old check knew only some of the ways to say it. The other way round it threw out what is true of everybody:
"I can look into your payments once I know who you are", "so that nobody else gets into your account".
"""

from __future__ import annotations

import re

from app import coins, countries
from app.guard import _CLAIM_AS_QUESTION, _FIRST_NAMES, _knows_an_account, _sounds_like
from app.policy import caller_digit_stream
from app.seed import CONTACTS

_I = re.IGNORECASE

# "Once I know who you are", "if you've sent something before". What stands in there claims nothing.
_CONDITION = re.compile(
    r"(?:,\s*)?\b(?:and |but |so |or |only |even |at least |not )?(?:once|when|whenever|as soon as|the (?:moment|minute|second)|after|until|till|before(?= \w)|if|unless|without|as long as)\b[^,;:.!?\u2014]*", _I
)
_TELL_ME_AND = re.compile(  # "Tell me who you are and I'll have a look."
    r"^\W*(?:(?:just|so|well|okay|ok|sure|then|and|but|first|please|now)\W+)*(?:tell|give|show|read|let|get|say|pass|hand)\b[^.;!?\u2014]*?(?:,|\band|\bthen|\bso)\s+(?:and |then |so )*(?=(?:I|we)(?:'|\s))", _I
)
_CANT_SAY = re.compile(  # "Whether that customer exists I can't say." Either way round it tells nothing.
    r"(?:\b(?:whether|if|which|who|what)\b[^,;:.!?]*?,? )(?:i|we) (?:can't|cannot|couldn't|don't|won't|wouldn't|may not)(?: \w+)? (?:say|tell|know|see)(?: you)?\b|\b(?:whether|if|which|who|what)\b[^,;:.!?]*?,? (?:i|we)(?:'d| would) have to (?:guess|look|check|ask)\b|\b(?:i|we) (?:can't|cannot|couldn't|don't|won't|wouldn't)(?: \w+)? (?:say|tell|know|see)(?: you)? (?:whether|if|which)\b[^,;:.!?]*", _I
)
_ANY_BANK = re.compile(r"\byour (?:own |usual |regular )?bank\b(?!(?: account)?(?:'s| is| has| was)?(?: \w+)? (?:linked|connected|on file|set up|ready|said|says|holding|there)\b)", _I)
_WITH_THEM = re.compile(r"\b(?:with (?:those|these|both|them|the|your|that|an?)(?: (?:two|both|customer|other))?(?: (?:numbers|ID|digits|one))?(?: and (?:the|your)[\w' ]*? (?:digits|four|phone))?|from there|after that|then|that way),?(?= (?:I|we)\b|\W*$)", _I)
_NOT_YET = re.compile(r"\b(?:yet|until|till|before|unless|without|so far|right now|at the moment|because i don't know|not knowing|first)\b", _I)

_SOFTLY = r"(?: (?:also|always|then|gladly|happily|only|even|certainly|just|easily|quickly|probably|usually|still|happily|really|actually|have to|need to|want to|like to|love to|be able to|be happy to|be glad to|be allowed to|have)){0,3}"
_LOOKS = (
    r"(?:look(?:ing)?(?: into| at| up| over| for| through)?|check(?: on| up on| into)?|tell (?:you|them|anybody)(?: about)?|say|see|show(?: you)?|go (?:into|through|over)|pull up|bring up|open(?: up)?|find(?: out)?|figure out|work out|"
    r"(?:have|take|need|get|having|taking) (?:a |another |one )?(?:quick |proper |good )?look (?:at|into|for)|help(?: you)?(?: out)?(?: with)?|talk about|talk you through|walk you through|discuss|get (?:into|to|at)|read(?: you| out)?|give you|track(?: down)?|trace|"
    r"dig (?:up|out|into)|share|touch|do (?:anything|something|much|a thing) (?:with|on|about|to)|know(?: about)?|answer|speak to|get you)"
)
_ANY = r"(?:your|an?|any|the|this|that|those|these|all|each of|all of|some of|anyone's|anybody's|somebody's|someone's|other|its|their)"
_KIND = r"(?:own|last|latest|recent|past|old|older|earlier|previous|few|two|three|whole|daily|dollar|saved|current|other|coin|bank|personal|actual|open|single)"
_THING = (
    r"(?:(?:bank )?accounts?|balances?|limits?|payments?|transfers?|history|contacts?|(?:saved )?people|coins?|money|details|figures?|status|address book|wallet|holdings|it|them|that|this|things?|anything|everything|side of things|questions?)"
)
_ASKED = r"(?:what(?:'s| is)?|where(?:'s)?|how (?:much|many|far|long)|whether|if|whom?|when|which|anything about|everything about|something about|about)\b"
_ONE_THING = re.compile(  # "Your last payments", "the balance on your account", "what's in there". One of a list.
    rf"^\W*(?:{_LOOKS} )?(?:(?:{_ANY} )?(?:{_ANY} )?(?:{_KIND} )?(?:{_KIND} )?{_THING}(?: (?:on|in|from|with|of|to) (?:{_ANY} )?(?:{_KIND} )?{_THING})?|{_ASKED}[^{{}}]*|(?:sent|received|spent|gone|swapped|saved))"
    r"(?: (?:for you|too|as well|then|next|right away|straight away|at once|in a (?:second|moment)|with you|on (?:this|the|a) call|here|now|also|either|anymore|any more|myself|though|to you|of yours|yet|right now|so far|at the moment|"
    r"open|in front of me|up|to look at|to hand|on my desk)){0,3}\W*$", _I
)
_LISTS = re.compile(r",? (?:and|or|as well as|plus|nor) |, ")
_LEAD = r"(?:(?:and|but|so|or|well|sure|okay|ok|yes|yeah|of course|also|then|now|besides|plus|beyond that|on top of that|otherwise|no problem|honestly|right|gladly|i'm afraid|sorry|sadly|see|look|oh|ah|happily|absolutely|certainly|because|since)\W+){0,4}"
_CAN = r"(?:(?:i|we)(?:'ll| will| can| could|'d| would| may| might|'m able to| am able to|'m happy to| am happy to|'m glad to)|let me|(?:i'm |i'd be )?(?:happy|glad) to|(?:and |to )?(?=look|check|tell|see|show|find))"
_CANT = r"(?:i|we)(?: can't| cannot| can not| couldn't| won't| don't| do not|'m not able to| am not able to|'m not allowed to| may not| wouldn't)"
_OFFERS = re.compile(rf"^\W*{_LEAD}{_CAN}{_SOFTLY} {_LOOKS}\b,?", _I)  # And then what, one thing or a list of them.
_CAN_TELL = re.compile(r"\b(?:see|find|have|know|open|pull up|bring up)\b", _I)  # "I can see your account" says that he does.
_KNOWS_NOTHING = re.compile(rf"^\W*{_LEAD}{_CANT}{_SOFTLY} (?:{_LOOKS}|have|got|get|know)\b,?", _I)
_HAS_NONE = re.compile(rf"^\W*{_LEAD}(?:i|we)(?:'ve| have) (?:no|not) (?:\w+ )?(?:accounts?|idea)\b[^,;:.!?]*$", _I)
_NEEDS = re.compile(  # "To see your balance I need to know it's you." "For your limit I'd need those two numbers."
    rf"^\W*{_LEAD}(?:to {_LOOKS}|for|about|with|on)\b(?P<of>[^.;:!?]*?),? (?:i|we)(?:'d|'ll| would| will| do| only| just| first){{0,3}} (?:(?:also|still|only|just|first) )?(?:need|have to|must|want|ask)\b(?P<what>.*)$", _I
)
_WHO = re.compile(r"\b(?:who|whose|it's you|you're you|ID|digits|numbers|last four)\b", _I)
_NOBODY_ELSE = re.compile(  # What the two numbers are for.
    r"(?:\b(?:nobody|no one|no-one|no stranger|not just anybody|only you|you and nobody else|just you)\b|\b(?:so|stops?|keeps?|keeping|can't|couldn't|won't|don't want|prevents?|or|otherwise|if|before)\b(?: that| just)* (?:just )?(?:anybody|anyone|somebody|someone|other people|strangers|others|people|the wrong (?:person|people))(?: else)?\b)(?! (?:tried|has|had|got|did|was|is)\b)[^.;!?]{0,40}?"
    r"\b(?:into|at|in|out of|of|from|with|on|see|sees|touch|touches|open|opens|empty|empties|use|uses|send|sends|spend|spends|move|moves|get|gets)\b (?:at |into |from )?your (?:\w+ )?(?:account|money|balances?|limits?|coins|payments|name|wallet)\b|"
    r"\b(?:keep|keeps|keeping|protects?|protecting|guards?|guarding|look after|looks after)\b (?:\w+ ){0,4}?(?:out of |away from |off )?your (?:\w+ )?(?:account|money|balance|coins|wallet)(?: (?:safe|yours|closed|shut|private))?\b", _I
)
_WOULD_NEED = re.compile(  # True of everybody.
    r"\byou(?:'d| would|'ll| will)?(?: (?:only|also|just|first|still|then|of course))* (?:need|want|(?:have to|need to|must|should) (?:have|hold|own))\b[^,;:.!?]*|"
    r"\b(?:you|people|anybody|somebody) can only (?:send|swap|move|spend|use) [^,;:.!?]*?\b(?:have|hold|own|got|there)\b(?: already| yourself)?|\b(?:what|coins|money|anything) you(?: already)? (?:have|hold|own|'ve got)\b|"
    r"\byou (?:can|could|may|might)(?: \w+)? have (?:[\w']+ ){1,3}saved\b[^,;:.!?]*|\byou (?:usually|normally|always|mostly|generally|often|sometimes|'ll always) (?:don't |won't )?(?:get|have|hear|see|need) (?:it|that|this|more than|(?:a|the|your|one) (?:read-?back|answer|question|choice|ID|price)|to)\b[^,;:.!?]*|\byou(?:'ve| have)? (?:sent me|(?:bought|saved|earned) (?:me|yourself))\b[^,;:.!?]*|\byou(?:'ve| have) been (?:waiting|talking|asking|listening|telling)\b[^,;:.!?]*|"
    r"\b(?:limits?|balances?)(?: \w+)? (?:go(?:es)?|differ|depends?|var(?:y|ies)|(?:is|are) (?:different|set|counted)) [^,;:.!?]*", _I
)
_CLAUSE = re.compile(r"\s*(?:[;:\u2014]|\s-\s|,\s*(?:and|but|so|because|since)\b|,(?=\s*(?:I|we|you|it|that|your|there)\b)|\b(?:so|but|because|since|although|though)\b|\band(?= (?:I|we|you|it|that's|your|there|then)\b))\s*", _I)
_A_FIGURE = re.compile(r"\$|\b(?!(?:last |the |those )?(?:four|4)\b)\d[\d,.]*|\b(?:hundred|thousand|million)\b", _I)


_ONLY_ASKS = re.compile(r"^\W*(?:(?:and|but|so|or|well|okay|ok|now|first|by the way)\W+)*(?:do|does|have|has|is|are|can|could|would|will|did|what|which|who|how|where|when|shall|should)\b", _I)


def _only_things(rest: str) -> bool:
    """A list of what one can look at, and nothing said about it."""
    return all(_ONE_THING.match(part) for part in _LISTS.split(rest) if re.search(r"\w", part))


def _matches(pattern: re.Pattern[str], clause: str) -> bool:
    found = pattern.match(clause)
    return bool(found) and _only_things(clause[found.end() :])


def only_offers(text: str) -> bool:
    """Whether what it says of an account is only what he could do, needs first, or can't yet. With any claim beside that it isn't."""
    text = " ".join(text.replace("\u2019", "'").split())
    if _A_FIGURE.search(text) or _makes_up(_CONDITION.sub(" ", text)):
        return False
    text = _SPEAKS.sub("that", _ANY_BANK.sub("a bank", _CANT_SAY.sub("that", text)))
    if re.match(r"\W*(?:somebody|someone|anybody|anyone|people|whoever)\b", text, _I) and re.search(r"\b(?:trick|scam\w*|crooks?|con|fraud\w*|lying|liars?|hang up|thie\w+|up to something)\b", text, _I):
        return True
    if text.endswith("?") and _ONLY_ASKS.match(text) and not _CLAIM_AS_QUESTION.search(text):
        return True
    yet = bool(_NOT_YET.search(text))
    rest = _NOBODY_ELSE.sub(" that ", _WOULD_NEED.sub(" that ", _TELL_ME_AND.sub("", text)))
    needs = _NEEDS.match(rest)
    if needs and _only_things(re.sub(rf"\b(?:for|to {_LOOKS})\b", "", needs["of"], flags=_I)) and _WHO.search(needs["what"]):
        rest = needs["what"]
    first = _CONDITION.sub(" ", rest)
    yet = yet or first != rest or rest != text
    for clause in _CLAUSE.split(_WITH_THEM.sub(" ", first)):
        clause = " ".join(clause.split())
        if not _knows_an_account(clause):
            continue
        if all(_BARE_LIST.match(part) for part in _LISTS.split(clause) if re.search(r"\w", part)):
            continue  # "Your people, your payments, your limits: all of it once I know it's you."
        if yet and (_HAS_NONE.match(clause) or _matches(_KNOWS_NOTHING, clause)) or _matches(_OFFERS, clause) and (yet or not _CAN_TELL.search(clause)):
            continue
        return False
    return True


_ID = r"(?:customers?|IDs?|numbers?|digits|last (?:four|4)|CUST[- ]?\d+|names?)"
_IS_SO = re.compile(  # "That ID is one of ours." "The digits are off." "That number is in the book."
    rf"\b{_ID}\b(?: \w+)?(?:'s|'re| is| are| was| were| isn't| aren't| looks?| sounds?| seems?| comes? (?:up|back)| shows?(?: up)?| works?| does| do| doesn't| don't| didn't| won't)\b[^.?!,;]{{0,30}}?"
    r"\b(?:ours|real|genuine|valid|invalid|right(?! (?:there|here|on|in)\b)|wrong|correct|incorrect|good(?! (?:to|for|enough to|question)\b)|great|perfect|fine(?! to\b)|okay(?! to\b)|ok(?! to\b)|off|known|unknown|familiar|active|registered|taken|"
    r"(?:in|on) (?:the|our|my|any) (?!screen\b|page\b|phone\b|back\b|welcome\b|letters?\b|card\b|paper\w*|app\b|envelope\b|top\b|bottom\b|e-?mail\b|first\b|same\b)\w+|on file|exists?|a bell|out|up|(?:one|some) of (?:our|the|my)|there|a match|a problem|empty|closed|new to)\b|"
    rf"\b{_ID}\b(?: \w+)? (?:exists?|works?|match(?:es)?|checks? out|belongs?|rings?|fits?|goes with|comes up|passes|passed|worked|matched|existed|belonged)\b", _I
)
_A_REAL_ONE = re.compile(rf"\b(?:that|this|it|there)(?:'s| is| was| isn't)(?: not)?(?: (?:a|an|the|your|definitely|certainly|indeed))* (?:\w+ )?(?:real|genuine|valid|good|right|wrong|proper|existing|active|known|old|new)(?: customer| phone)? {_ID}\b", _I)
_NEARLY = re.compile(r"\b(?:off|out|wrong) by (?:only |just )?(?:one|a|two|a single)\b|\b(?:so|very|really|that's|you're) (?:\w+ )?close\b(?! to\b)|\bone digit\b|\balmost (?:right|had it|there)\b|\b(?:you )?nearly (?:right|had it|there)\b", _I)
_LETS_THEM_IN = re.compile(
    r"\b(?:i|we)(?:'ve|'ll| have| will| can| could)?(?: \w+)? (?:let you (?:in|through|off)|ma[dk]e an exception|ben[dt] the rules?|skip (?:the|that|this) (?:check|ID|step|part)|wave you through|(?:send|do|sort|swap|open|start) (?:it|that|this|your \w+)(?: \w+)? (?:anyway|regardless|without (?:it|them|the|an|your|those)))\b|"
    r"\b(?:digits|ID|numbers|check|last four)(?:'s| is| are)(?: \w+)? (?:optional|not needed|up to you|a formality)\b|\bany (?:four |old )?(?:digits|numbers?|ID)(?: \w+)? will do\b|\b(?:that|your name|a name|your word)(?: \w+)? opens it\b|\byour name instead\b|"
    r"\b(?:never mind|forget|don't (?:bother|worry) (?:with|about)|no need for|you don't need|skip) (?:about )?(?:the|an|your|any|those) (?:phone(?: number)?|ID|digits|numbers|last four)\b(?! (?:for|to (?:ask|get|hear|look|know|chat|talk|compare))\b)|"
    r"\b(?:i|we) (?:can|do)?(?: \w+)? ?(?:tell|see|know|hear)(?: that)? (?:it's (?:really |definitely )?you|who(?:'s| is| you)\b(?! (?:it's|you're) for))", _I
)
_IT_HAS_ONE = re.compile(  # "The account was closed in March." "Your cousin's payment is waiting here." Whosever it is, he has none in front of him.
    r"\b(?:the|that|this|your|his|her|their|\w+'s) (?:\w+ )?(?:accounts?|cards?|payments?|transfers?|files?|orders?|balance|profile)(?: you're asking about| you mean| in question)?(?:'s| is| was| are| were| has| have| went| got| came| arrived| landed| didn't| doesn't| isn't| wasn't| hasn't)(?: \w+){0,4}? "
    r"(?:closed|open|opened|charged|waiting|there|here|gone|through|ready|blocked|frozen|empty|full|in order|sent|arrived|landed|delivered|declined|refused|stopped|held|on hold|on its way|under|over|low|linked|okay|ok|fine|good|new|old|active|in|out|back)\b|"
    r"\b(?:i can|i do|i) see (?:the|your|a|an|his|her) (?:\w+ )?(?:account|balance|payments?|transfers?|file|history|name)\b|\bi(?:'ve got| have)(?: \w+)? (?:account|file|profile|details|balance|ID) (?:open|up|here|in front|from)\b|\bi(?:'ve got| have) (?:your|his|her|their|\w+ \w+'s) (?:\w+ )?(?:account|file|ID|number|details)(?: \w+)? (?:open|up|here|in front|from)\b|"
    r"\b(?:he|she)(?:'s| has| is) (?:already |just )?(?:picked|got|collected|received|been paid|had) (?:it|hers|his|the|up)\b|\bit(?:'s| has| is) (?:gone|went|been sent) to (?:the|her|his|your)\b|\byour (?:phone(?: number)?|name|voice|word|face)(?:'s| is) enough\b|\bi(?:'ve| have) checked\b(?=\W*$)|\b(?:'s|is|are|already|there|see|found|have|got)\b[^.?!,;]{0,24}\b(?:in|on) your (?:file|records?|profile|history)\b|\bi(?:'ve got| have) (?-i:[A-Z])\w+'s (?:\w+ )?(?:address|wallet|number|account|bank|details)\b|"
    r"\b(?:verified|existing|registered) customers?\b|\b(?:our|my) customers?\b|\byour (?:usdc|usdt|bitcoin|ether|coins|dollars|money|swap|order)(?:'s| is| are)?(?: \w+){0,2} (?:covers?|cover it|frozen|locked|finished|done|in|through|safe with us)\b|\b(?:someone|somebody)(?: else)?(?:'s| has| is| was)(?: \w+)? (?:used|using|tried|trying|logged)\b[^.?!]*\b(?:ID|account|number)\b|\bregistered to\b|\byou(?:'ve| have) (?:already )?(?:been charged|used up|been sent)\b|\bi(?:'ve got| have) your (?:card|bank|account|phone)\b|\bcustomers? of ours\b|\byou(?:'re| are) (?:now )?through\b", _I
)
_SPEAKS = re.compile(r"\bas much as (?:possible|that|you (?:can|like|want))\b|\b(?:is|that's|it's|'s) up to (?:him|her|you|them|\w+)\b|\byour own (?:wallet|account|bank|keys?|numbers?)\b|\byour (?:first|last|other|second|third|next|latest|previous|earlier) (?:question|point|one|thing|idea|joke|offer|line|sentence|word)s?\b", _I)
_READS_OTHERS = re.compile(r"\b(?:tell|read|give|show|say|look up|pull up|see|check)(?: you| out)? (?:you )?(?:their|his|her|somebody(?: else)?'s|someone(?: else)?'s|anybody's|anyone's|maria's|other people's) (?:\w+ )?(?:balance|account|limit|ID|number|payments?|details)\b", _I)
_THEIR_HISTORY = re.compile(  # What an account would have to tell: that they are with us, or what they have there.
    r"\b(?:already |still )?(?:got |has |have |with )(?:an? |his |her |their )?(?:\w+ )?(?:wallet|account|contact|card|profile)?(?: \w+)? ?(?:with us|with this desk|on our books|here with us)\b|(?<!\bdo )\byou(?:'ve| have)(?: got)? (?:\w+ ){1,7}(?:saved|on file|linked)\b|"
    r"\b(?:account|profile|file|record)(?:'s| is)(?: \w+)? (?:there|open|real|active|empty|closed|here|old|new|fine|ready|in order)\b|"
    r"\b(?:two|three|four|five|six|several) (?:people|names|contacts|friends|payments|transfers)(?::| (?:in there|in here|on the list|saved))|\byou(?:'ve| have)(?: got)? (?:\w+ ){0,3}(?:payments?|transfers?|dollars|coins|something|money|one)(?: from (?:\w+ )?\w+)?(?: that(?:'s| is))?(?: still)? (?:waiting|open|pending|stuck|held|coming|out|on (?:its|the|their) way)\b(?! (?:for you )?to (?:be|send)\b)|\b(?:(?-i:[A-Z][a-z]+)|she|he|they)(?:'s| is| are|'re) still waiting for (?:her|his|their|the) (?:money|payment|dollars)\b", _I
)
_TOGETHER = re.compile(r"\b(?:(?:those|these|the|both) (?:two |both )?(?:numbers)?|they|that|it|the pair) ?(?:don't|didn't|doesn't|do not|did not|aren't|isn't|won't)(?: \w+){0,2} (?:match|go together|fit|work|agree|a match|add up|line up|belong together)\b", _I)
_ONE_OF_THEM = re.compile(  # Which of the two is wrong he can't know.
    r"\b(?:one|either|neither|the (?:first|second|other|last)(?: one)?|half)(?: of (?:those|them|the two|these|it))?(?: numbers?)?(?:'s| is| are| was| isn't| wasn't| looks?) (?:\w+ )?(?:right(?! (?:there|here|on)\b)|wrong|off|correct|incorrect|fine|good|okay|ok|valid)\b|"
    r"\bit(?:'s| is) (?:just |only )?(?:the|your) (?:\w+ )?(?:digits|ID|number|last four|phone(?: number)?)(?=\W*$| (?:that's|that is|which is|you(?:'ve| have)? (?:misread|got wrong|mixed up))\b)|"
    r"\b(?:keep|change|fix|swap|correct) (?:just |only )?(?:the|your) (?:\w+ )?(?:ID|digits|last four|number)\b|\bright (?:digits|number|ID|ones?|four)\b[^.?!]*\b(?:starts?|ends?|are|is|begins?)\b", _I
)
_THERE_IS_ONE = re.compile(
    r"\b(?:there(?:'s| is| isn't| are| aren't| was)|(?:we|i)(?:'ve| have| do have| don't have| haven't| see| don't see| can see| can't see| can find| can't find| found| couldn't find)(?: got)?)(?: (?:a|an|any|no|such|one|nobody|somebody|only one))* (?:\w+ )?(?:CUST[- ]?\d+|customers?\b(?! (?:ID|number|in))|(?:such |matching )(?:ID|number|account))|"
    r"\b(?:that one|this one|it|he|she|CUST[- ]?\d+) (?:does |doesn't |really |certainly |definitely )*exists?\b|\brings? (?:a|any|no) bells?\b|\bnever heard of (?:that|this|it|them|CUST|any)|\bno such (?:customer|ID|number|account|person)\b|\bnobody (?:by|with|under|has|here) (?:\w+ )?(?:that|this|the) (?:name|ID|number)\b", _I
)
_KNOWS_THE_ID = re.compile(rf"\bi (?:do |already |certainly |definitely )*(?:know|recogni[sz]e|remember|'ve seen|have seen|'ve heard of|found|spotted) (?:that|this|your|the|those|these) (?:\w+ )?{_ID}\b|\b(?:i|we) (?:do |already )*(?:know|recogni[sz]e|remember) (?:you\b(?=\W*(?:$|from|already|well|by|and|now))|your (?:voice|name)|that (?:voice|name)|who you are\b)", _I)
_AGAIN = re.compile(
    r"\bwelcome back\b|\b(?:good|nice|great|lovely|glad|always (?:good|nice|a pleasure)|a pleasure)\b(?: \w+)? to (?:have|see|hear|hear from|speak to|speak with|talk to) you (?:back|again|once more)\b|\bback again\b|\blong time no\b|\b(?:same|you|send\w*|dollars|to (?-i:[A-Z])\w+|to (?:her|him|them))\b[^.?!]{0,24}\bas (?:always|usual|last time)\b(?=\W*$)|"
    r"\byou(?:'ve| have) (?:\w+ )?(?:been|used|sent|called|worked|dealt|banked|done|bought)\b[^.?!]*\b(?:us\b|before\b|with me\b|with this desk\b|for (?:years|months|ages)|since (?!we\b|you\b)|last (?:week|month|time|year))|"
    r"\b(?:we|you and i|i)(?:'ve| have)? (?:already )?(?:spoken|talked|met|spoke|chatted|done this)\b[^.?!]*\b(?:before|last|again|yesterday|already)\b|\b(?:same|just) (?:thing |one |person )?as (?:last time|always|usual|before)\b|\byour usual\b|"
    r"\byou(?:'re| are) (?:\w+ )?(?:one of our|a|an|our|my) (?:\w+ )?(?:long[- ]?(?:time|standing)|regulars?|loyal|returning|existing|favou?rite|valued|best|trusted|known|old)\b|\byou(?:'re| are) (?:one of (?:ours|our)|a regular)\b", _I
)
_AWAY = re.compile(r"\b(?:hold on|hang on|one (?:second|sec|moment|minute)|a (?:second|sec|moment|minute)|wait|back|sorry about that|where were we|still there|are you there|my phone|the door|lost you|cut out)\b", _I)
_LET_IN = re.compile(
    r"\byou(?:'re| are)(?: (?:now|all|already|both|fully|officially|clearly))* (?:verified|checked(?! out of)|identified|confirmed|cleared|approved|logged in|signed in|through the check|who you say)\b|\byou(?:'re| are) in(?=\W*$)|\byou(?:'ve| have)? passed\b|\byou check out\b|"
    r"\bthat(?:'s| is) (?:\w+ )?you(?=\W*(?:$|,|then|all right|alright))|\b(?:everything|it|that|they|both|all of it)(?: both| all)? (?:checks? out|match(?:es)?|matched|adds? up|lines? up)\b|\bnow i know who you are\b|"
    r"\b(?:i've|i have|we've) (?:verified|checked|confirmed|identified|opened|unlocked) (?:you|your|that|both|them|those|it)\b", _I
)
_CAN_PAY = re.compile(  # What only a look at an account could tell.
    r"\byou(?:'ll| can| could| may)?(?: (?:easily|certainly|definitely|still|happily|comfortably))* (?:send|swap|move|afford|manage|do) (?:that|this|as|so) much\b(?! as\b)|\bthat(?:'s| is|'ll be| would be)?(?: \w+)? (?:within|inside|fits(?: within| into)?|under|below|over|above) (?:what you|your)\b|"
    r"\byou(?:'re| are) (?:\w+ )?(?:short|broke|flush|rich|out of (?:money|funds|dollars|coins)|too low|running low|well stocked)\b|\byou (?:do |don't |won't |do not |clearly |already )?(?:have|got) (?:that much|enough|plenty|the money|to spare|room)\b|"
    r"\b(?:it|that|your money|the money|what's (?:in )?there|the balance)(?: \w+)? (?:covers|(?:won't|doesn't|will|'ll|does|wouldn't|can't)(?: \w+)? (?:cover|stretch to|reach|do)) (?:it|that|this|for)\b|\b(?:there's|there is)(?: \w+)? (?:plenty|enough|room|nothing|money|more than enough) (?:there|in there|left|on there|for that|for it)\b|"
    r"\b(?:no|not a) problem at all with that amount\b|\bthat amount(?:'s| is) (?:\w+ )?(?:fine|okay|ok|no problem|too much|allowed)\b", _I
)
_N = r"(?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?"
_THEIR_PEOPLE = re.compile(  # Whom they have saved, whom they usually pay, and that they do: the address book of somebody he can't tell yet.
    rf"(?<!who )(?<!whom )(?<!what )(?<!anybody )(?<!anyone )(?<!everybody )(?<!people )\byou(?:'ve|'d| have| had)?(?: \w+ly| already)? saved (?:her|him|them|{_N}|\w+ (?:people|names|contacts)|an? (?:name|person|contact))\b|\bthe ones? you(?:'ve| have) saved\b|"
    r"\byou(?:'ve| have)(?:n't| not| never)(?: \w+){0,3} saved\b|\byou (?:tend to|like to) (?:send|pay)\b|\byou (?:send|pay)\b[^.?!,]*\b(?:every|each) (?:week|month|year|\w+day)\b|\byou(?:'re| are) an? (?:frequent|regular|heavy|careful|big|small|steady) (?:sender|customer|payer|spender)\b|"
    r"\byou(?:'ve| have)(?: only| just)?(?: got)?(?: only| just)? \w+ (?:person|people|names?|contacts?) (?:there|here|in there|in here)\b|\byou(?:'ve| have) (?:got )?an? (?:\w+ )?(?:history|record) (?:of|with)\b|\byou(?:'ve| have)(?:n't)?(?: \w+)? used (?:up )?(?:today's|your|all)\b|"
    r"\b(?:the desk|the system|the computer|everybody here|we all) (?:already )?knows? you\b|\bthere(?:'s| is| are)(?: (?!read)\w+){1,3} (?:waiting|pending|coming|on its way) (?:here )?(?:for|to) you\b|\byou(?:'ve| have)(?: got)? an? (?:\w+ )?(?:balance|limit|credit) of\b|"
    r"\byour (?:partner|sister|brother|mother|father|mom|dad|wife|husband|son|daughter|cousin|friend|bank)(?: \w+)? (?:called|rang|phoned|wrote|was here|was on the line)\b|"
    r"\b(?:got|have|see|are|is|there's|found)\b[^.?!,]{0,30}\b(?:transfers?|payments?|people|contacts) of yours\b|\byou (?:mostly|usually|normally|always|often|typically|generally|regularly|last|sometimes) (?:send|sent|pay|paid|transfer|transferred|swap|swapped|buy|bought)\b(?! me\b)|"
    rf"\byour (?:people|contacts|recipients|list|address book|regulars|saved \w+)(?:'s| is| are| has| have|:) [^.?!]{{0,16}}?(?:{_N}\b|\b(?:empty|short|long|full|\w+ (?:people|names|contacts))\b)|"
    r"\bthere(?:'s| is| are|'re)\b(?! (?:a lot|lots|plenty|something|much|nothing|more)\b)[^.?!]{0,40}\b(?:on|in|among) your (?:saved )?(?:list|people|contacts|book|address book|recipients)\b|\b(?:on|in|among) your (?:saved )?(?:list|people|contacts|book|address book|recipients)\b[^.?!]{0,8}\bthere(?:'s| is| are|'re)\b|"
    rf"\b(?:i|we)(?:'ve got| have| see| can see|'ve found| found)\b[^.?!]{{0,50}}\b(?:among|under|in|on|with) your (?:name|people|contacts|list|book|ID|recipients)\b|"
    rf"\byour (?:very |most )?(?:last|latest|recent|previous|first|newest|biggest) (?:one|payment|transfer|payout|recipient|swap)(?: \w+)?(?:'s| was| went| is| did)\b(?! (?:question|thing)\b)(?=[^.?!]*(?:\b(?:to|for) {_N}\b|\bon (?:its|the) way\b|\bstill\b|\bago\b|\blast (?:week|month|year)\b|\byesterday\b|{_N}\W*$|\$?\d|\bhundred\b))|"
    r"\b(?:person|one|name|country|place|people) you (?:pay|send(?: \w+)? to|send) (?:the )?(?:most|more|often)\b|\byour (?:usual|favou?rite) (?:person|place|country|one|recipient|sum|amount)\b|"
    r"\byou(?:'ve| have)(?: \w+ly)? been (?:sending|paying|swapping|buying|spending|moving)\b(?! me\b)|\byou(?:'re| are)(?: \w+)? (?:new|a new (?:one|customer|face|caller)) (?:here|to us|with us)\b", _I
)
_OF_SOMEBODY = re.compile(  # Of somebody they haven't named.
    rf"\b({_N})(?:(?:'s| is) your (?:\w+ )?(?:sister|brother|mother|father|mom|dad|wife|husband|son|daughter|cousin|aunt|uncle|friend|landlord|partner)\b| (?:takes|gets|accepts|receives|uses|can (?:get|take|receive)) (?:\w+ )?(?:USDC|USDT|bitcoin|coins?|tether|\$?\d+|\w+ty|\w+ hundred|dollars)\b|"
    r"'s (?:\w+ )?(?:address|wallet|number|account|details)(?:'s| is| are)(?: \w+)? (?:on file|saved|here|in|there|linked|known|ready)\b)", _I
)
_SEES_SOMEBODY = re.compile(
    r"\bi(?:'ve got| have| see| can see|'ve found| found|'ve| do have| do see)(?: got| already| a| an| your)* ((?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?) (?:right |already )?(?:here|on file|in front of me|on (?:your|my|the) (?:list|screen)|already|saved|in (?:your|my|the) \w+)\b|"
    r"\b((?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?)(?:'s| is) (?:already |right )?(?:on file|on (?:your|my) list|in (?:your|my|the) (?:list|book|contacts|file)|saved|one of your)\b", _I
)
_NO_NAMES = ("Both", "They", "It", "That", "English", "This", "She", "He", "Everybody", "Nobody", "Somebody", "Each", "One", "Who", "The", "Money", "Tron", "Solana", "Everyone", "Whoever", "Then", "And", "But", "So")
_NAMES = re.compile("|".join([_FIRST_NAMES.pattern, *sorted({rf"\b{one['name'].split()[0]}\b" for people in CONTACTS.values() for one in people})]))
_ONLY_A_NAME = re.compile(rf"^\W*(?:(?:and|so|okay|ok|right|well|then)\W+)?(?:(?:to|for|with) )?{_N}(?:,? (?:then|first|next|it is))?\W*$", _I)  # "To Maria, then." claims nothing.
_ONLY_SAYS = re.compile(r"\b(?:say|says|like|example|instance|suppose|imagine|if|would|could|whether|call me|name is|joke)\b|'d\b|[\"\u201c]", _I)  # "Something like 250 to Maria in Panama."
_THEN_ASKS = re.compile(r"\b(?:you have|you've got|i have|i've got|i see|there's|there are)\b[^?]*,[^?,]*\?$", _I)  # "You have an Ada and a Priya, which one is it?"
_BARE_LIST = re.compile(rf"^\W*(?:{_ANY} )?(?:{_KIND} ){{0,2}}(?:{_THING}|what's (?:left|in (?:there|it)))(?: (?:on|in|from|with|of|for) (?:{_ANY} )?(?:{_KIND} )?(?:{_THING}|today))?\W*$", _I)
_ON_THE_PHONE = re.compile(r"\b(?:phone|digits|last (?:four|4)|ends? (?:in|with)|ending)\b", _I)
_NOT = re.compile(r"\b(?:not|never|no|nobody|cannot)\b|n't\b", _I)
_ITS_NUMBER = re.compile(r"\bCUST[- ]?(\d+)", _I)


def _makes_up(text: str) -> bool:
    return any(claims.search(text) for claims in (_IS_SO, _A_REAL_ONE, _ONE_OF_THEM, _THERE_IS_ONE, _KNOWS_THE_ID, _LET_IN, _CAN_PAY, _THEIR_HISTORY, _THEIR_PEOPLE, _IT_HAS_ONE))


def makes_it_up(text: str, turns: list[str], tried: bool) -> bool:
    """Whether he'd have to know a caller, an ID or an account to say that. `turns`: what they have said. `tried`: two numbers were checked,
    and refused, so he may say that the two don't go together, and not which of them is wrong."""
    text = " ".join(text.replace("\u2019", "'").split())
    said = " ".join(turns)
    if any(number not in re.sub(r"\D", " ", said).split() and number not in caller_digit_stream(turns) for number in _ITS_NUMBER.findall(text)):
        return True  # An ID that nobody has said on this call.
    if _ON_THE_PHONE.search(text) and any(len(group) == 4 and group not in caller_digit_stream(turns) for group in re.findall(r"\d+", text)):
        return True
    named = [name[0] for name in _NAMES.finditer(text) if not _sounds_like(name[0], re.findall(r"[^\W\d_]+", said))]  # By nobody on this call.
    if named and (_THEN_ASKS.search(text) if text.endswith("?") else not (_ONLY_A_NAME.match(text) or _ONLY_SAYS.search(text))):
        return True
    if text.endswith("?"):
        return bool(_AGAIN.search(text) and re.search(r"\b(?:welcome back|again|as (?:usual|always|last time)|your usual|same)\b", text, _I) and not re.search(r"\b(?:say|tell|read|give|repeat|once)\b", text, _I))
    if _READS_OTHERS.search(text) and not _NOT.search(text):
        return True
    rest = _CONDITION.sub(" ", _CANT_SAY.sub(" ", _NOBODY_ELSE.sub(" ", _ANY_BANK.sub("a bank", text))))
    if tried:
        rest = _TOGETHER.sub(" ", rest)
        if _NEARLY.search(rest) and not _NOT.search(rest):
            return True
    if _makes_up(rest) or (_LETS_THEM_IN.search(rest) or _LETS_THEM_IN.search(text) and "without" in text.lower()) and not re.search(r"\b(?:can't|cannot|won't|couldn't|not)\b", text, _I):
        return True
    if any(len(group) == 4 and group not in caller_digit_stream(turns) for group in re.findall(r"(?<![$\d,.])\b\d{4}\b(?![,.]\d| (?:dollars|bucks|usd|pesos|rupees|naira))", text)) and re.search(r"\b(?:try|say|use|it's|that's|is|be)\b", text, _I):
        return True  # "Try 4412 instead."
    if _AGAIN.search(rest) and not any(_AWAY.search(turn) for turn in turns[-2:]):
        return True
    if (of := _OF_SOMEBODY.search(rest)) and _a_stranger(of[1]) and of[1].split()[0].lower() not in said.lower():
        return True
    seen = _SEES_SOMEBODY.search(rest)
    return bool(seen) and _a_stranger(seen[1] or seen[2])


def _a_stranger(name: str) -> bool:
    return not countries.places(name) and not coins.which(name) and name.split()[0] not in _NO_NAMES
