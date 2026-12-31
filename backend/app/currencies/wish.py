"""What they want done with foreign money, as far as they have said.

`Desk` hears every line of theirs on every call, whoever leads it. So the script can take over in the middle, the page knows at once what lies on the
counter, and the tool can tell what the caller has said from what the model says they said.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import Any

from app import coins, metals
from app.currencies import EXCHANGE, SENDS, ears, words
from app.currencies.ears import CHANGE, OTHER, SELL, Heard, Part
from app.currencies.money import AUD, CAD, COP, DOLLARS, FAMILIES, GBP, HELD, PESOS, USD, name, one, units
from app.metals.desk import _LAST_QUESTION, _NO, _THE_SAME, _YES_WORD

_I = re.IGNORECASE
_ASKED_MUCH = re.compile(r"\bhow (?:much|many)\b|\bwhat amount\b|\bexact amount\b|\bdo less\b|\b(?:send|swap) less\b|\bdollars?, or\b|\bor [\d,.]+ \w+", _I)
_OFF = re.compile(r"\b(?:cancel|never ?mind|nvm|forget (?:about )?(?:it|that|the whole thing)|leave it|changed my mind|scratch that|(?:don't|do not) (?:change|exchange|send|do) (?:it|that|anything|any)|not interested|nothing(?=\W*$))\b", _I)
_TO_THEM = re.compile(r"\b(?:her|him|them|again|another|the same|more)\b", _I)
_ONLY_A_SUM = re.compile(rf"\W*(?:(?:just|about|yes|no|ok|okay|um+|uh+|hi|hello|please|actually|rather|sorry|make it)\W+)*(?:\d[\d,]*(?:\.\d+)?) {ears.MARK}(?:\W+(?:please|then|now|thanks?))*\W*", _I)
_DO_THAT = re.compile(r"\W*(?:(?:ok|okay|yes|yeah|great|good|alright|sure|then|please|fine|perfect)\W+)*(?:do (?:that|it)|let's (?:do|go for) (?:that|it)|go (?:for it|ahead)|i'll (?:take|do) (?:that|it))(?:\W+(?:please|then|now))*\W*", _I)
_ANOTHER = re.compile(rf"\W*(?:(?:and|yes|yeah|ok|okay|now|then|give me|i want|i'd like)\W+)*(?:another ({ears._NUMBER})|({ears._NUMBER}) more)(?:\W+(?:please|then|now|too))*\W*", _I)
_WHAT_THEY_GET = re.compile(r"\b(?:does|do|will|would|is|are) (?:she|he|they|it|(?-i:[A-Z][a-z]+)|my \w+) (?:get|receive|have|end up with|paid|getting)\b|\b(?:she|he|they)(?:'ll|'d| will| would) (?:get|receive|have)\b|\b(?:arrives?|comes? out)\b", _I)
_WHAT_IS_LEFT = re.compile(r"\b(?:rest|remainder|remaining|other half|what's left)\b", _I)
_COINS_OR_METAL = re.compile(r"\b(?:gold|silver|troy|ounces?|grams?)\b", _I)


@dataclass(frozen=True)
class Done:
    """The last thing done here, for "change half of it back", and "send them to Priya"."""

    kind: str
    gives: str
    gives_units: int
    gets: str
    gets_units: int
    of: str = "gives"  # The side they had named an amount of, for "another 100".


@dataclass
class Desk:
    """What they want done with foreign money, as far as they have said."""

    heard: Heard = field(default_factory=Heard)
    kind: str = ""  # EXCHANGE or SENDS.
    gives: str = ""  # A currency, or "dollars" or "pesos" when it isn't clear yet which.
    gets: str = ""
    verb: str = ""  # The last word that said which way.
    number: Decimal | None = None
    of: str = ""  # Which side the number belongs to. Nothing: nobody knows, and he asks.
    side: str = ""  # The side of the last amount, when that one wouldn't do. "How much, in euros?" Then a number alone is euros.
    share: Fraction | None = None
    worth: bool = False  # A send for so many dollars out of what they hold.
    from_dollars: bool = False  # A send of foreign money that their dollars are to pay for.
    rough: bool = False
    bad: bool = False
    strange: bool = False  # They want a currency that he doesn't have.
    which_side: str = ""  # "Pounds", with euros and francs on the table: into them, or out of them?
    later: str = ""  # Said along with this one, and done after it.
    offered: str = ""  # What he has offered to do first, in words that he can hear himself.
    at_hand: bool = False
    asked_about: tuple[int, str] | None = None  # "How much is 100 euros?" "Okay, change that."
    asked_into: str = ""  # "How much is 500 dollars in francs?" "Do that."
    asks_what: bool = False  # "200 euros, please." And what about them?
    sum_now: bool = False
    spoken_of: tuple[int, str] | None = None  # The last sum they or he spoke of, for "How many shekels is that?"
    last_done: Done | None = None
    recent: bool = False  # Foreign money is what they spoke of last.
    that_one: bool = False  # "Sell half." Only the sentence before says of what, and it was foreign money.
    named: tuple[str, ...] = ()  # The currencies named outright in the sentence before.
    said_last: tuple[str, ...] = ()
    last_whom: str = ""  # Of the last send, for "send her another 50".
    talk: list[dict[str, Any]] = field(default_factory=list)  # Since the last transfer, with every currency as dollars. The script's own ear reads the name and the country from it.
    contacts: list[dict[str, Any]] = field(default_factory=list)  # Whom they have saved, once he knows who they are.
    other: str = ""  # This line is about something else: they "want" it, or only "ask".
    changed: bool = False
    let_go: bool = False
    answered: bool = False
    spoke_last: bool = False
    silent: bool = False
    sure: bool = False  # The tool is used by code, with what it has heard itself.
    ours: set[str] = field(default_factory=set)
    shown: dict[str, Any] | None = None  # What the page has on its counter.
    told: set[tuple[int, str]] = field(default_factory=set)  # Sums that a tool or he himself has reckoned with.
    said_sums: set[tuple[Decimal, str]] = field(default_factory=set)  # And those that they have named, on this trade.

    # ---- Hearing ----

    def hear(self, raw: str, line: str, theirs: set[str], held: dict[str, int] | None, waiting: bool = False, elsewhere: str = "", known: bool = True, weighing: bool = False) -> None:
        """`held`: what's on their account, and None while nobody knows whose it is. `elsewhere`: what else is being talked about,
        "dollars", "coins" or "metal". `weighing`: a trade in gold or silver is on the table, so a hundred pounds are a weight."""
        if self.let_go:
            self.clear()
            self.forget_said()
        self.changed = self.answered = self.let_go = False
        self.sum_now = False
        before, elsewhere = self._what(), elsewhere if elsewhere in ("dollars", "coins", "metal") else ""
        his = ears.plain(line or "")
        told = " ".join(part for part in ears.sentences(his) if not (part.endswith("?") and re.search(r"\bor\b", part)))  # "US or Canadian dollars?" settles nothing.
        self.named = tuple(dict.fromkeys([*self.said_last, *(each.code for each in ears.mentions(told) if each.code not in (*FAMILIES, OTHER))]))
        question = (_LAST_QUESTION.findall(line or "") or [""])[-1]
        at_work = self.at_hand or waiting
        asked = at_work and bool(_ASKED_MUCH.search(question)) or self.at_hand and self.number is not None and not self.of
        self.talk.append({"role": "assistant", "content": _as_dollars(his)})
        which = any(side in FAMILIES for side in (self.gives, self.gets)) and self.at_hand
        heard = self.heard = ears.hear(raw, at_work, asked, frozenset(theirs), known, recent=self.recent and not elsewhere, which=which)
        self.talk.append({"role": "user", "content": _as_dollars(heard.text)})
        spoke_of, self.said_last = self.said_last, tuple(each.code for each in ears.mentions(heard.text) if each.code not in (*FAMILIES, OTHER))
        self.that_one = self.recent and not (at_work or elsewhere or weighing or heard.asks or heard.also) and self._of_that_one(heard, spoke_of)
        self.other = "" if self.that_one else "asks" if weighing and not heard.asks and all(each.code in (GBP, USD, *FAMILIES) for each in ears.mentions(heard.text)) and not any(part.verb or part.sends or part.gives and part.gets for part in heard.parts) else self._something_else(heard, held, elsewhere, weighing)
        if self.other:
            self.heard = Heard(text=heard.text)
            self.let_go = self.at_hand and self.other == "wants"
            self.recent, self.asks_what = self.recent and self.other != "wants", False
            return
        if self.last_done and self.last_done.kind == EXCHANGE and not (self.at_hand or elsewhere or heard.wish or heard.asks) and _THE_SAME.search(heard.text):
            done = self.last_done
            heard.parts = [Part(verb=CHANGE, gives=done.gives, gets=done.gets, number=Decimal(done.gives_units) / one(done.gives), of="gives", of_code=done.gives)]
        if heard.asks == "rate" and heard.convert and heard.convert[0] and (many := units(heard.convert[0], heard.convert[1] if heard.convert[1] not in FAMILIES else USD)):
            self.asked_into = heard.convert[2]
            self.asked_about = (many, USD if heard.convert[1] == DOLLARS else heard.convert[1]) if heard.convert[1] in (*HELD, USD, DOLLARS) else None
        if heard.asks == "held":
            self.asked_about = None
        if not heard.also:
            agreed, offered = held is not None and self.offered and self._agrees_to_the_offer(heard.text), self.offered
            if agreed:
                heard.parts = ears.hear(self.offered).parts
            for part in heard.parts:
                self._take(part, held, elsewhere)
            if heard.parts:
                self.offered = ""
            if offered and not agreed and self.kind == SENDS and self.changed_since(before):
                self.later = ""  # "Then send 80." What he'd have bought the rest for isn't wanted any more.
        self.later = heard.later or self.later
        self.asks_what = self.sum_now
        self.settle(held)
        if self.kind == SENDS and self.at_hand and self.gives == USD and not self._may_be_either(held):
            self.clear()  # "Send 100 dollars to Juan in Colombia. How many pesos is that?" That's a transfer as always.
            self.other, self.heard = "wants", Heard(text=heard.text)
            return
        self.changed = self._what() != before
        self.recent = self.recent and not elsewhere or heard.of_money or self.at_hand
        self.let_go = self.at_hand and not self.changed and bool(_OFF.search(heard.text))

    def _of_that_one(self, heard: Heard, spoke_of: tuple[str, ...]) -> bool:
        """"How many pounds do I have?" "Sell half." With one foreign currency in their sentence before, or one just bought, that's the one they mean."""
        foreign, done = {code for code in spoke_of if code != USD}, self.last_done
        if not heard.parts and (more := _ANOTHER.fullmatch(heard.text)):
            heard.parts = [Part(number=Decimal((more[1] or more[2]).replace(",", "")), more=True)]
        if not heard.parts and self.asked_about and _DO_THAT.fullmatch(heard.text):
            many, code = self.asked_about
            into = self.asked_into or (USD if code != USD else "")
            heard.parts = [Part(verb=CHANGE, gives=code, gets=into if into != code else "", number=Decimal(many) / one(code), of="gives", of_code=code)]
            self.asked_about = None
            return True
        part = heard.parts[0] if len(heard.parts) == 1 else Part()
        if part.more and part.number is not None and not (part.verb or part.sends or part.gives or part.gets) and done and done.kind == EXCHANGE:  # "Another 100."
            side = done.of if not part.loose else next((side for side in ("gives", "gets") if (code := getattr(done, side)) == part.loose or part.loose in FAMILIES and code in FAMILIES[part.loose]), "")
            if side:
                part.verb, part.gives, part.gets, part.of, part.loose, part.more = CHANGE, done.gives, done.gets, side, "", False
                part.of_code = getattr(done, side)
            return bool(side)
        if self.asked_about and part.it and part.share is None or part.verb not in (SELL, CHANGE) or part.gives or part.loose or part.back or part.turn or part.number is not None or _COINS_OR_METAL.search(heard.text) or coins.talk(heard.text):
            return False
        if len(foreign) == 1 and part.gets not in foreign and (part.share is not None or part.it):
            part.gives = foreign.pop()
            if part.share is None and re.search(r"\bthem\b", heard.text, _I):
                part.share = Fraction(1)
            return True
        if foreign or part.share is None or not done or done.kind != EXCHANGE:
            return False
        if _WHAT_IS_LEFT.search(heard.text) and done.gives != USD:  # Half of the pounds are gone, and now the rest.
            part.share, part.gives, part.gets = Fraction(1), done.gives, part.gets or (done.gets if part.verb == CHANGE else "")
            return True
        if done.gets != USD:
            part.it = True
            return True
        return False

    def _agrees_to_the_offer(self, text: str) -> bool:
        return bool(_YES_WORD.search(text) or re.search(r"\bplease do\b|\bset (?:it|that) up\b", text, _I)) and "?" not in text and not _NO.search(text)

    def _something_else(self, heard: Heard, held: dict[str, int] | None, elsewhere: str, weighing: bool = False) -> str:
        """It's about coins, metal or a transfer in dollars, and there's no foreign money in it."""
        text = heard.text
        if elsewhere == "dollars" and heard.asks == "rate" and _WHAT_THEY_GET.search(text) and not re.search(r"\d", text):
            return "asks"  # "How much does she get in pesos?" That's the transfer they are talking about.
        foreign = [each for each in ears.mentions(text) if each.code not in (DOLLARS, USD)]
        if weighing and not foreign and heard.parts and all(part.it and not (part.back or part.gives or part.gets) for part in heard.parts):
            return "asks"  # "Yes, sell it." "Send it to Maria." With gold on the table "it" is the gold, and not what they changed before.
        if foreign and (heard.asks == "coin" or heard.wish or not _COINS_OR_METAL.search(text)):
            return ""
        if _COINS_OR_METAL.search(text) or metals.about(text):
            return "wants" if ears.verb_of(text) else "asks"
        if coins.talk(text) and not self.offered:
            return "wants" if coins.asked_for(text) else "asks"
        if self.at_hand and self.kind == SENDS and heard.parts and not any(part.gives or part.gets or part.loose for part in heard.parts):
            return ""  # "Send 100 then", with 200 euros to Priya on the table.
        which_dollars = self._may_be_either(held) and any(each.code == DOLLARS for each in ears.mentions(text))
        if any(part.sends for part in heard.parts) and not any(part.it and not part.gives and (self.last_done or self.at_hand or self.asks_what) for part in heard.parts) and not which_dollars and not (self.recent and self._once_more(heard)):
            return "wants"
        if heard.wish and not self.at_hand and not self._begins(heard):
            return "asks"  # "Make it 300", of a transfer.
        return ""

    def _once_more(self, heard: Heard) -> bool:
        """"Send her another 50", right after 50 euros."""
        return bool(self.last_done and self.last_done.kind == SENDS and _TO_THEM.search(heard.text)) and all(not part.gives for part in heard.parts)

    def _may_be_either(self, held: dict[str, int] | None) -> bool:
        """With Canadian dollars on the account, "send 100 dollars" doesn't say which."""
        return bool(held and (held.get(CAD) or held.get(AUD)))

    def _begins(self, heard: Heard) -> bool:
        """Without a foreign currency in it: "Change 300 dollars." "Change it back." "Send 100 dollars", of two kinds."""
        for part in heard.parts:
            if part.sends:
                return True
            if self.last_done and (part.back or part.turn or part.it and part.verb):
                return True
            if self.asked_about and (part.it or self.asks_what) and part.verb:
                return True
            if re.search(r"\b(?:change|exchange|convert)\w*\s+(?:my |some |about )?(?:\d[\d,.]* )?x(?:DOLLARS|USD)", heard.text, _I) and part.gives:
                return True
        return False

    def _take(self, part: Part, held: dict[str, int] | None, elsewhere: str) -> None:
        if part.other:
            self.strange = True
            return
        if part.sends and part.it and not part.gives and self.at_hand and self.kind == EXCHANGE:
            self.later, self.heard.also = self.heard.text, True  # "Send it to Priya", before it's changed. That comes after it.
            return
        if part.sends or self.kind == SENDS and self.at_hand and not self._is_an_exchange(part):
            self._take_send(part)
        elif not self.at_hand and not part.verb and part.loose:
            if part.number is None or elsewhere != "dollars":
                self._only_a_sum(part)  # "He owes me 200 euros." "200 euros, please."
                return
            self._take_send(Part(sends=True, gives=part.loose, number=part.number, of="gives", of_code=part.of_code))  # "How much would you like to send?" "200 euros."
        else:
            self._take_exchange(part)
        if self.number is not None:
            self.number = max(Decimal(-(10**12)), min(Decimal(10**12), self.number))
            self.bad = self.number <= 0
        self._note(part)

    @staticmethod
    def _is_an_exchange(part: Part) -> bool:
        """Said while a send is on the table: "No, change 200 euros into dollars", and not "make it pounds"."""
        return bool(part.gives and part.gets) or bool(part.verb and part.number is not None and (part.gives or part.gets))

    def _only_a_sum(self, part: Part) -> None:
        """Nothing but a sum is something to ask about. Inside a story it's nothing."""
        if part.number is not None and part.loose in (*HELD, USD) and _ONLY_A_SUM.fullmatch(self.heard.text) and (many := units(part.number, part.loose)):
            self.asked_about, self.sum_now = (many, part.loose), True

    def _take_send(self, part: Part) -> None:
        from app.script import read_call

        fresh = not self.at_hand or self.kind != SENDS
        if fresh:
            waits = self.later
            self.clear()
            self.later = waits
            again = part.sends and self.last_whom and _TO_THEM.search(self.heard.text)
            if read_call(self.talk[-1:]).name:
                self.talk = self.talk[-1:]  # Whom and where they spoke of before is about something else.
            elif again:
                self.talk = [{"role": "user", "content": self.last_whom}, *self.talk[-1:]]
            if again and not part.gives and not part.it and part.number is not None and self.last_done:
                self.gives = self.last_done.gives
        self.kind, self.at_hand, self.gets = SENDS, True, ""
        self.from_dollars = part.from_dollars or self.from_dollars and not part.gives
        done = self.last_done
        code = part.gives or part.loose or part.gets
        if code and not (code in FAMILIES and self.gives in FAMILIES[code]):
            self.gives = code
        if fresh and part.it and not part.gives and self.asked_about and self.asked_about[1] != USD and not (done and self.spoken_of == (done.gets_units, done.gets)):
            self.gives, self.number, self.of = self.asked_about[1], Decimal(self.asked_about[0]) / one(self.asked_about[1]), "gives"
            self.asked_about = None
            self._note_own()
            return
        if fresh and part.it and not part.gives and done:
            self.gives, self.number, self.of = done.gets or done.gives, Decimal(done.gets_units or done.gives_units) / one(done.gets or done.gives), "gives"
            if part.share is not None and part.share < 1:
                self.number = _part_of(self.number, part.share, self.gives)
            self.said_sums.add((self.number, self.gives))
            return
        if self._less_of_it(part):
            pass
        elif part.share is not None:
            self._no_amount()
            self.share = part.share
        elif part.rough:
            self._no_amount()
            self.rough = True
        elif part.times and self.number is not None:
            self.number *= Decimal(str(part.times))
        elif part.number is not None:
            more = part.more and self.number is not None and part.of_code in ("", self.gives)
            self.worth = part.of == "worth"
            self.number = self.number + part.number if more else part.number  # type: ignore[operator]
            self.share, self.of = None, "gives"

    def _take_exchange(self, part: Part) -> None:
        done = self.last_done
        fresh = not self.at_hand or self.kind == SENDS or bool(part.back and done and part.gives and part.gives == done.gets and not part.gets)  # "Change the euros back", with pounds on the table.
        both = bool(part.gives and part.gets)
        begins = fresh or both and (part.amount or not self._same_sides(part)) or part.verb in (ears.BUY, SELL) and bool(part.gives or part.gets) and (part.number is not None or part.share is not None)
        done, asked = self.last_done, self.asked_about
        if begins:
            waits = self.later
            self.clear()
            self.later = waits
        was_on, self.kind, self.at_hand, self.verb = not fresh, EXCHANGE, True, part.verb or self.verb
        if fresh and done and not both and (part.back or part.turn or part.it and part.verb and not (asked and not part.back)):
            return self._from_the_last(part, done)
        if fresh and asked and (part.it or self.asks_what) and part.verb and not (part.gives or part.number):
            self.gives, self.gets = (asked[1], part.gets or (USD if asked[1] != USD else "")) if part.verb != ears.BUY else (part.gives or USD, asked[1])
            self.number, self.of = Decimal(asked[0]) / one(asked[1]), "gives" if part.verb != ears.BUY else "gets"
            self._note_own()
            return None
        if part.turn and self.gives and self.gets:
            self._turn()
        elif part.verb and not (part.gives or part.gets or part.loose) and was_on and (part.verb == SELL and _is_us(self.gives) or part.verb == ears.BUY and _is_us(self.gets)) and self.gives and self.gets:
            self._turn()  # "No, sell."
        self.gives, self.gets = part.gives or self.gives, part.gets or self.gets
        if self.gives == self.gets and self.gives and not (part.gives and part.gets) and was_on:  # "Into euros", when euros went out: the dollars go out now.
            if part.gets:
                self.gives = "" if not self.gives else USD if self.gets != USD else ""
            elif part.gives:
                self.gets = USD if self.gives != USD else ""
        if part.loose:
            self._loose(part)
        if not self.gives and self.gets and self.gets not in (USD, DOLLARS):
            self.gives = USD  # It's what the account is kept in. He names it in his next question or in the read-back.
        if part.verb == SELL and not self.gets and self.gives and self.gives not in (USD, DOLLARS):
            self.gets = USD
        self._how_much(part)
        return None

    def _same_sides(self, part: Part) -> bool:
        return all(mine == theirs or theirs in FAMILIES and mine in FAMILIES[theirs] for mine, theirs in ((self.gives, part.gives), (self.gets, part.gets)))

    def _turn(self) -> None:
        self.gives, self.gets = self.gets, self.gives
        self.of = {"gives": "gets", "gets": "gives"}.get(self.of, "")
        if self.share is not None:
            self._no_amount()

    def _from_the_last(self, part: Part, done: Done) -> None:
        """"Change half of it back." "Turn them into pounds." What came in last goes out again."""
        if done.kind == SENDS:
            self.gives, self.gets = part.gives or done.gives, part.gets
            return self._how_much(part)
        came, went = done.gets, done.gives
        self.gives = part.gives or came
        self.gets = part.gets or part.loose or (went if part.back or part.turn else "" if came == USD else USD)
        if part.verb == ears.BUY and part.back:  # "Buy it back."
            self.gives, self.gets = (came, went)
        if self.gets == DOLLARS and went in FAMILIES[DOLLARS]:
            self.gets = went
        if part.number is not None or part.rough:
            return self._how_much(part)
        whole = Decimal(done.gets_units) / one(came)
        if self.gives == came and (part.it or part.back or part.turn):
            self.number, self.of = _part_of(whole, part.share, came) if part.share is not None and part.share < 1 else whole, "gives"
            self._note_own()
        else:
            self._how_much(part)
        return None

    def _loose(self, part: Part) -> None:
        """A currency with no word on which way: "200 euros", "pounds, I mean"."""
        code = part.loose
        for side in ("gives", "gets"):
            now = getattr(self, side)
            if now == code or now in FAMILIES and code in FAMILIES[now] or code in FAMILIES and now in FAMILIES[code]:
                if now in FAMILIES:
                    setattr(self, side, code)
                if part.number is not None:
                    part.of = side
                elif self.number is not None and not self.of:
                    self.of = side  # "300 dollars, or 300 euros?" "Euros."
                return
        if not self.gives and not self.gets:  # "Buy fifty, no, fifteen euros."
            side = "gets" if self.verb == ears.BUY or self.verb != SELL and part.number is None and part.share is None else "gives"
            setattr(self, side, code)
            if self.verb == SELL:
                self.gets = USD if code not in (USD, DOLLARS) else ""
            part.of = side if part.number is not None else ""
        elif not self.gets:
            self.gets = code
            part.of = part.of or "gets"
        elif not self.gives:
            self.gives = code
            part.of = part.of or "gives"
        elif _is_us(self.gives) or _is_us(self.gets):
            side = "gets" if _is_us(self.gives) else "gives"
            setattr(self, side, code)
            part.of = side if part.number is not None else ""
        else:
            self.which_side = code

    def _less_of_it(self, part: Part) -> bool:
        """"Yes, but only half." That's half of the sum on the table, and not of what they hold."""
        if part.gives or part.gets or part.loose or part.share is None and part.times != 0.5:
            return False
        share = part.share if part.share is not None else Fraction(1, 2)
        if self.number is not None and share < 1:
            code = USD if self.worth else self.gives if self.of != "gets" else self.gets
            self.number = _part_of(self.number, share, code if code in (*HELD, USD) else USD)
            return True
        if self.share is not None and part.share is None:  # "Half my pounds." "Half of that."
            self.share *= share
            return True
        return False

    def _how_much(self, part: Part) -> None:
        if part.rough:
            self._no_amount()
            self.rough = True
        elif part.times and self.number is not None:
            self.number *= Decimal(str(part.times))
            self._note_own()
        elif self._less_of_it(part):
            self._note_own()
        elif part.share is not None or part.times == 0.5:
            self._no_amount()
            self.share = part.share if part.share is not None else Fraction(1, 2)
        elif part.number is not None and part.more and self.number is not None and (not part.of or part.of == self.of):
            self.number += part.number
            self._note_own()
        elif part.number is not None:
            keeps = "" if part.of_code else self.of if self.number is not None else self.side  # "Make it 500", of 300 dollars.
            of = part.of or keeps
            self._no_amount()
            self.number, self.of = part.number, of
            if part.of_code and not of:  # Euros and pounds on the table, and "300 dollars" of it: that's neither.
                self._no_amount()
                self.rough = True
            self._note_own()

    # ---- Which dollars, and which pesos ----

    def settle(self, held: dict[str, int] | None) -> None:
        """The account settles it, or the sentence before. When the two don't agree, or neither knows, it stays open and he asks."""
        for side, other in (("gives", self.gets), ("gets", self.gives)):
            if (open_ := getattr(self, side)) in FAMILIES:
                setattr(self, side, self.which(open_, side, other, held) or open_)

    def which(self, open_: str, side: str, other: str, held: dict[str, int] | None) -> str:
        pool = [code for code in FAMILIES[open_] if code != other]
        there = [code for code in pool if code == USD or (held or {}).get(code)] if held is not None else []
        if side == "gives" and there:
            pool = there  # Nobody can give what they haven't got.
        by_account = there[0] if len(there) == 1 else ""
        before = [code for code in pool if code in self.named]
        by_words = before[0] if len(before) == 1 else ""
        by_place = COP if open_ == PESOS and self.kind == SENDS and self.whom().country == "Colombia" else ""
        if held is None:
            return ""  # The account may still settle it, once he knows whose it is.
        picks = {code for code in (by_account, by_words, by_place) if code}
        return picks.pop() if len(picks) == 1 else ""

    def could_be(self, side: str, held: dict[str, int] | None) -> tuple[str, ...]:
        open_, other = getattr(self, side), self.gets if side == "gives" else self.gives
        pool = tuple(code for code in FAMILIES[open_] if code != other)
        there = tuple(code for code in pool if code == USD or (held or {}).get(code))
        return there if len(there) > 1 else pool

    # ---- Housekeeping ----

    def changed_since(self, before: tuple[Any, ...]) -> bool:
        return self._what() != before

    def _what(self) -> tuple[Any, ...]:
        whom = self.recipient() if self.kind == SENDS and self.at_hand else ()
        return self.kind, self.gives, self.gets, self.number, self.of, self.share, self.worth, self.from_dollars, self.rough, self.bad, self.which_side, whom

    def ask_again(self) -> None:
        """That amount won't do, and he asks for another one in the same currency."""
        side = "gives" if self.share is not None else self.of
        self._no_amount()
        self.side = side

    def _no_amount(self) -> None:
        self.side = ""
        self.number, self.of, self.share = None, "", None
        self.rough = self.bad = self.worth = False

    def clear(self) -> None:
        self._no_amount()
        self.from_dollars = False
        self.kind = self.gives = self.gets = self.verb = self.later = self.which_side = self.offered = ""
        self.at_hand = False

    def _note(self, part: Part) -> None:
        if part.number is not None and part.of_code and not part.more:
            self.said_sums.add((part.number, part.of_code))
        self._note_own()

    def _note_own(self) -> None:
        if self.number is not None and self.of:
            self.said_sums.add((self.number, self.gives if self.of == "gives" else self.gets))

    def forget_said(self) -> None:
        self.said_sums = set()

    def done(self, kind: str, gives: str, gives_units: int, gets: str, gets_units: int, of: str = "gives") -> None:
        later = self.later
        self.last_done = Done(kind, gives, gives_units, gets, gets_units, of)
        self.spoken_of = (gets_units, gets) if gets else (gives_units, gives)
        self.asked_about = None
        self.told |= {(gives_units, gives), (gets_units, gets)}
        self.clear()
        self.forget_said()
        self.later, self.recent = later, True
        if kind == SENDS:
            self.talk = []

    def first_buy(self, code: str, many: int) -> None:
        """There isn't enough of it to send. He offers to buy the rest, and what they wanted comes after that."""
        whom, where = self.recipient()
        self.later = f"send {self.much()} to {whom} in {where}"
        self.offered = f"buy {Decimal(many) / one(code):f} {name(code)}"
        self.told.add((many, code))

    def take_up_what_is_left(self, held: dict[str, int]) -> None:
        """"Change 100 dollars into euros and send them to Priya." The first is done, so the second is on the table now."""
        later, done = self.later, self.last_done
        if not later or not done:
            return
        self.later = ""
        if not (ears.verb_of(later) or ears._SENDS.search(later)):
            later = f"{'send' if done.kind == SENDS else 'buy' if done.gives == USD else 'sell'} {later}"
        self.hear(later, "", set(), held)

    # ---- What it comes to ----

    def many(self) -> int | None:
        """In smallest units of the side it belongs to. None: there's no such amount."""
        if self.number is None or not self.of:
            return None
        code = USD if self.worth else self.gives if self.of == "gives" else self.gets
        return units(self.number, code) if code not in FAMILIES else units(self.number, USD if code == DOLLARS else "MXN")

    def whom(self) -> Any:
        """The name and the country, as the script reads them. It has a year of slips in its ears, so nobody writes that twice."""
        from app.script import read_call

        return read_call(self.talk)

    def wish(self) -> str:
        """"changing 300 dollars into euros", for before he knows who they are."""
        if self.kind == SENDS:
            much = self.much()
            whom = self.whom()
            return f"sending {much}{f' to {whom.name}' if whom.name else ''}" if much else ""
        if not (self.gives and self.gets):
            return ""
        us = any(side in (CAD, AUD) for side in (self.gives, self.gets))
        much, gives, gets = self.much(), name(self.gives, us), name(self.gets, us)
        if self.number is not None and self.of == "gets":
            return f"changing {gives} into {much}"
        return f"changing {much or gives} into {gets}"

    def much(self) -> str:
        us = any(side in (CAD, AUD) for side in (self.gives, self.gets))
        side = USD if self.worth else self.gives if self.of != "gets" else self.gets
        if self.number is not None and side:
            text = f"{self.number:,f}"
            return f"{text.rstrip('0').rstrip('.') if '.' in text and text.endswith('0') else text} {name(side, us)}"
        if self.share is not None:
            return f"{ {Fraction(1): 'all your', Fraction(1, 2): 'half your'}.get(self.share, 'part of your')} {name(self.gives, us)}"
        return ""

    def missing(self, held: dict[str, int] | None) -> str:
        """The one thing he still has to ask. The name and the country of a send are asked for as every transfer's are."""
        if self.which_side:
            return f"Change into {name(self.which_side)}, or out of them?"
        if held is not None:
            for side in ("gives", "gets"):
                if getattr(self, side) in FAMILIES:
                    return words.ask_which(getattr(self, side), self.could_be(side, held))
        if self.kind == SENDS:
            if not self.gives:
                return words.ASK_FROM
            if self.number is None and self.share is None:
                return f"How much, in {name(self.gives, True)}?"
            return self._missing_whom(held)
        if not self.gets:
            return words.ASK_INTO
        if not self.gives:
            return words.ASK_FROM
        if self.number is not None and not self.of:
            return words.ask_unit(self.number, self.gives, self.gets)
        if self.number is None and self.share is None:
            return words.ask_much(getattr(self, self.side)) if self.side else words.ask_much(self.gives, self.gets)
        return ""

    def _missing_whom(self, held: dict[str, int] | None) -> str:
        from app.config import WHICH_COUNTRY
        from app.script import ASK_LAST_NAME, ASK_NAME

        whom = self.whom()
        if not whom.name:
            return ASK_NAME
        if held is None:
            return ""
        person = coins.contact(whom.name, self.contacts)
        if not person and len(whom.name.split()) < 2 and not whom.one_name:
            return ASK_LAST_NAME
        if not (whom.country or whom.elsewhere or whom.domestic or person and person.get("place")):
            return WHICH_COUNTRY
        return ""

    def recipient(self) -> tuple[str, str]:
        whom = self.whom()
        person = coins.contact(whom.name, self.contacts)
        country = whom.country or whom.elsewhere or ("the United States" if whom.domestic else "")
        return person["name"] if person else whom.name, country or str((person or {}).get("place") or "")

    def arguments(self) -> dict[str, Any]:
        """For the tool, as the model would give them."""
        args: dict[str, Any] = {"do": "send" if self.kind == SENDS else "change", "from": self.gives}
        if self.kind == SENDS:
            args["recipient_name"], args["destination"] = self.recipient()
        else:
            args["to"] = self.gets
        if self.share is not None:
            return {**args, "amount": str(self.share), "amount_in": "share"}
        return {**args, "amount": f"{self.number or 0:f}", "amount_in": USD if self.worth else self.gives if self.of == "gives" else self.gets}


def _is_us(code: str) -> bool:
    return code in (USD, DOLLARS)


def _part_of(number: Decimal, share: Fraction, code: str) -> Decimal:
    """Down to the smallest unit."""
    exact = Fraction(number) * share * one(code)
    return Decimal(exact.numerator // exact.denominator) / one(code)


def _as_dollars(text: str) -> str:
    return re.sub(ears.MARK, "dollars", text)
