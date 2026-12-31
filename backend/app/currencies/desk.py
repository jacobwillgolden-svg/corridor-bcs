"""The clerk without a model, for foreign money: what they want so far, and what he says next.

`Desk` hears every line of theirs on every call, whoever leads it. So the script can take over in the middle, the page knows at once what lies on the
counter, and the tool can tell what the caller has said from what the model says they said.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from app import coins
from app.currencies import EXCHANGE, SENDS, TOOL, ears, is_money, rates, words
from app.currencies.ears import CHANGE, OTHER, SELL, SEND, Heard, Part
from app.currencies.money import AUD, CAD, DOLLARS, FAMILIES, HELD, USD, name, one, said, units
from app.metals.desk import _AGAIN, _LAST_QUESTION, _NO, _NOT_A_NO, _RUSH, _SAID_YES, _THE_SAME, _UNDO, _WHY, _YES_WORD

if TYPE_CHECKING:
    from app.calls import CallState
    from app.currencies.policy import MoneyRules
    from app.session import CallSession

_I = re.IGNORECASE
_ASKED_MUCH = re.compile(r"\bhow (?:much|many)\b|\bwhat amount\b|\bexact amount\b|\bdo less\b|\b(?:send|swap) less\b|\bdollars?, or\b|\bor [\d,.]+ \w+", _I)
_OFF = re.compile(r"\b(?:cancel|never ?mind|nvm|forget (?:about )?(?:it|that|the whole thing)|leave it|changed my mind|scratch that|(?:don't|do not) (?:change|exchange|send|do) (?:it|that|anything|any)|not interested|nothing(?=\W*$))\b", _I)
_ELSEWHERE = re.compile(  # What the script, or the model, has an answer to.
    r"\b(?:pay-?\d|payment|contacts?|person|human|manager|supervisor|agent|bye|goodbye|hang up|that's (?:all|it)|who are you|are you (?:a|an|real|human)|limits?|scam)\b", _I
)
_IS_IT_DONE = re.compile(r"\b(?:is|was|has) (?:it|that|this)(?: been)?(?: all)? (?:done|exchanged|changed|sent|through|gone(?: through)?|settled)\b|\b(?:did|have) you (?:already |just )?(?:change|changed|exchange|exchanged|send|sent|do|done) (?:it|that)\b", _I)
_WHAT_WAS_IT = re.compile(r"\b(?:how much|what) (?:did|have) i (?:just )?(?:pay|paid|spend|spent|get|got|change|changed|send|sent)\b|\b(?:how much|what) (?:did|was) (?:it|that)(?: all)?(?: cost)?\b(?=\W*(?:$|in|all|altogether|with))", _I)
_TO_THEM = re.compile(r"\b(?:her|him|them|again|another|the same|more)\b", _I)
_ONLY_A_SUM = re.compile(rf"\W*(?:(?:just|about|yes|no|ok|okay|um+|uh+|hi|hello|please)\W+)*(?:\d[\d,]*(?:\.\d+)?) {ears.MARK}(?:\W+(?:please|then|now|thanks?))*\W*", _I)
_ONLY_A_CURRENCY = re.compile(rf"\W*({ears.MARK})\W*", _I)
_COINS_OR_METAL = re.compile(r"\b(?:gold|silver|troy|ounces?|grams?)\b", _I)
_NAMES_WHOM = re.compile(r"(?:first and last name|last name|who is it going to|which country|say your .* name)", _I)


@dataclass(frozen=True)
class Done:
    """The last thing done here, for "change half of it back", and "send them to Priya"."""

    kind: str
    gives: str
    gives_units: int
    gets: str
    gets_units: int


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
    rough: bool = False
    bad: bool = False
    strange: bool = False  # They want a currency that he doesn't have.
    which_side: str = ""  # "Pounds", with euros and francs on the table: into them, or out of them?
    later: str = ""  # Said along with this one, and done after it.
    offered: str = ""  # What he has offered to do first, in words that he can hear himself.
    at_hand: bool = False
    asked_about: tuple[int, str] | None = None  # "How much is 100 euros?" "Okay, change that."
    asks_what: bool = False  # "200 euros, please." And what about them?
    sum_now: bool = False
    spoken_of: tuple[int, str] | None = None  # The last sum they or he spoke of, for "How many shekels is that?"
    last_done: Done | None = None
    recent: bool = False  # Foreign money is what they spoke of last.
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
    # What they have said themselves, on this trade: nothing the model says can add to it.
    said_sums: set[tuple[Decimal, str]] = field(default_factory=set)
    said_shares: set[Fraction] = field(default_factory=set)
    said_codes: set[str] = field(default_factory=set)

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
        self.said_last = tuple(each.code for each in ears.mentions(heard.text) if each.code not in (*FAMILIES, OTHER))
        self.other = "asks" if weighing and not heard.asks and not any(part.verb or part.sends or part.gives and part.gets for part in heard.parts) else self._something_else(heard, held)
        if self.other:
            self.heard = Heard(text=heard.text)
            self.let_go = self.at_hand and self.other == "wants"
            self.recent, self.asks_what = self.recent and self.other != "wants", False
            return
        if self.last_done and self.last_done.kind == EXCHANGE and not (self.at_hand or elsewhere or heard.wish or heard.asks) and _THE_SAME.search(heard.text):
            done = self.last_done
            heard.parts = [Part(verb=CHANGE, gives=done.gives, gets=done.gets, number=Decimal(done.gives_units) / one(done.gives), of="gives", of_code=done.gives)]
        if heard.asks == "rate" and heard.convert and heard.convert[0] and (many := units(heard.convert[0], heard.convert[1] if heard.convert[1] not in FAMILIES else USD)):
            self.asked_about = (many, USD if heard.convert[1] == DOLLARS else heard.convert[1]) if heard.convert[1] in (*HELD, USD, DOLLARS) else None
        if not heard.also:
            if held is not None and self.offered and self._agrees_to_the_offer(heard.text):
                heard.parts = ears.hear(self.offered).parts
            for part in heard.parts:
                self._take(part, held, elsewhere)
            if heard.parts:
                self.offered = ""
        self.later = heard.later or self.later
        self.asks_what = self.sum_now
        self.settle(held)
        self.changed = self._what() != before
        self.recent = self.recent and not elsewhere or heard.of_money or self.at_hand
        self.let_go = self.at_hand and not self.changed and bool(_OFF.search(heard.text))

    def _agrees_to_the_offer(self, text: str) -> bool:
        return bool(_YES_WORD.search(text) or re.search(r"\bplease do\b|\bset (?:it|that) up\b", text, _I)) and "?" not in text and not _NO.search(text)

    def _something_else(self, heard: Heard, held: dict[str, int] | None) -> str:
        """It's about coins, metal or a transfer in dollars, and there's no foreign money in it."""
        text = heard.text
        foreign = [each for each in ears.mentions(text) if each.code not in (DOLLARS, USD)]
        if foreign and (heard.asks == "coin" or heard.wish or not _COINS_OR_METAL.search(text)):
            return ""
        if _COINS_OR_METAL.search(text):
            return "wants" if ears.verb_of(text) else "asks"
        if coins.talk(text) and not self.offered:
            return "wants" if coins.asked_for(text) else "asks"
        if any(part.sends for part in heard.parts) and not any(part.it and not part.gives and (self.last_done or self.at_hand or self.asks_what) for part in heard.parts) and not self._may_be_either(held) and not (self.recent and self._once_more(heard)):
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
        self.said_codes |= set(part.named)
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
            self.said_codes.add(self.gives)
            self.said_sums.add((self.number, self.gives))
            return
        if part.share is not None:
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
        fresh = not self.at_hand or self.kind == SENDS
        both = bool(part.gives and part.gets)
        begins = fresh or both and (part.amount or not self._same_sides(part)) or part.verb in (ears.BUY, SELL) and bool(part.gives or part.gets) and part.number is not None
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
        self.said_codes |= {self.gives, self.gets}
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

    def _how_much(self, part: Part) -> None:
        if part.rough:
            self._no_amount()
            self.rough = True
        elif part.times and self.number is not None:
            self.number *= Decimal(str(part.times))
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
        if held is None:
            return ""  # The account may still settle it, once he knows whose it is.
        picks = {code for code in (by_account, by_words) if code}
        return picks.pop() if len(picks) == 1 else ""

    def could_be(self, side: str, held: dict[str, int] | None) -> tuple[str, ...]:
        open_, other = getattr(self, side), self.gets if side == "gives" else self.gives
        pool = tuple(code for code in FAMILIES[open_] if code != other)
        there = tuple(code for code in pool if code == USD or (held or {}).get(code))
        return there if len(there) > 1 else pool

    # ---- Housekeeping ----

    def _what(self) -> tuple[Any, ...]:
        whom = self.recipient() if self.kind == SENDS and self.at_hand else ()
        return self.kind, self.gives, self.gets, self.number, self.of, self.share, self.worth, self.rough, self.bad, self.which_side, whom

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
        self.kind = self.gives = self.gets = self.verb = self.later = self.which_side = self.offered = ""
        self.at_hand = False

    def _note(self, part: Part) -> None:
        if part.number is not None and part.of_code and not part.more:
            self.said_sums.add((part.number, part.of_code))
        if part.share is not None:
            self.said_shares.add(part.share)
        self._note_own()

    def _note_own(self) -> None:
        if self.number is not None and self.of:
            self.said_sums.add((self.number, self.gives if self.of == "gives" else self.gets))
            self.said_codes |= {self.gives, self.gets} - {""}

    def forget_said(self) -> None:
        self.said_sums, self.said_shares, self.said_codes = set(), set(), set()

    def done(self, kind: str, gives: str, gives_units: int, gets: str, gets_units: int) -> None:
        later = self.later
        self.last_done = Done(kind, gives, gives_units, gets, gets_units)
        self.spoken_of = (gets_units, gets) if gets else (gives_units, gives)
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


# ---- What he says ----


def purse(policy: MoneyRules) -> dict[str, int] | None:
    """What they hold, in smallest units, and None as long as nobody knows whose account it is."""
    return policy.in_the_purse() if policy.verified else None


def _use(state: CallState, name_: str, **args: Any) -> dict[str, Any]:
    from app.calls import run_payment_tool

    desk = state.policy.money  # type: ignore[attr-defined]
    state.ending, state.leading, desk.sure = None, False, True
    try:
        return run_payment_tool(state.agent_id, name_, args)
    finally:
        desk.sure = False


def _say(*lines: str) -> str:
    return " ".join(line for line in lines if line)


def reply(state: CallState, text: str) -> str | None:
    """His answer to what they have just said, or None when it's about something else."""
    from app.config import AFTER_NO, CLEAR_YES, GOODBYE, RUSHED
    from app.script import ANYTHING_ELSE, NOTHING_MOVES, TAKE_YOUR_TIME, WHAT_NEXT, WHY_READ_BACK, signs_off

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    desk, heard = policy.money, policy.money.heard
    waiting = bool(policy.prepared) and is_money(policy.prepared)
    if waiting and policy._clear_yes(text):
        return _yes(state, desk)
    if desk.other:
        if desk.other == "wants":
            desk.clear()
            policy.discard_quotes() if waiting or is_money(policy.current_quote or {}) else None
        return None
    if desk.strange:
        desk.strange = False
        return _say(words.NOT_HELD, _ready(state, desk)[1] if waiting else "")
    ours = heard.of_money or heard.asks or heard.also or desk.changed
    done = policy.confirmed_transfer if is_money(policy.confirmed_transfer or {}) else None
    if desk.asks_what and not waiting:
        return words.ASK_WAY
    if not (ours or waiting or desk.at_hand):
        if done and _WHAT_WAS_IT.search(text):
            return words.paid_line(done)
        if policy.line.endswith(ANYTHING_ELSE) and desk.spoke_last:  # The script hasn't heard his question, because it was asked in here.
            if signs_off(text, policy.line):
                return GOODBYE
            if re.fullmatch(r"\W*(?:yes|yeah|yep|sure|ok|okay)\b(?: please| there is)?\W*", text, _I):
                return WHAT_NEXT
        if done and done["kind"] == EXCHANGE and _UNDO.search(text) and not policy.current_quote:
            return words.IS_DONE
        return None
    if policy.objection == "change" and desk.at_hand and not desk.changed:
        return AFTER_NO  # "That's not what I said."
    told = _tells(state, desk, text)
    if told and not (waiting or desk.at_hand):
        return _say(told, _their_transfer(state))
    if waiting and heard.also:
        return _say("One at a time.", _ready(state, desk)[1])
    if not desk.changed and not told and (_OFF.search(text) or _NO.search(text) and not _NOT_A_NO.search(text)):
        off = bool(_OFF.search(text)) or desk.offered
        policy.discard_quotes() if waiting or policy.current_quote else None
        if off or not waiting:
            desk.clear()
            return _say(NOTHING_MOVES, ANYTHING_ELSE)
        return AFTER_NO
    if waiting and not desk.changed and not told:
        if _RUSH.search(text):
            return RUSHED
        if _WHY.search(text) and re.search(r"\b(?:read|yes|confirm|again|ask)\b", text, _I):
            return _say(WHY_READ_BACK, _ready(state, desk)[1])
        if _SAID_YES.search(text) or _YES_WORD.search(text) and "?" not in text:
            return _say(CLEAR_YES, _ready(state, desk)[1])
        if _AGAIN.search(text):
            return _ready(state, desk)[1]
        if re.search(r"\b(?:let me think|one (?:moment|second|minute)|give me a (?:moment|second|minute)|hold on)\b", text, _I):
            return TAKE_YOUR_TIME
        return None if "?" in text or _ELSEWHERE.search(text) or not ours else _say(CLEAR_YES, _ready(state, desk)[1])
    if not (ours or told) and (_ELSEWHERE.search(text) or "?" in text and not _NAMES_WHOM.search(policy.line)):
        return None
    return _next(state, desk, told)


def _their_transfer(state: CallState) -> str:
    """A transfer in dollars waits for a yes. After an answer to something else he reads it out again, because a yes is for what they heard last."""
    from app import metals
    from app.lead import _read_again

    waits = state.policy.prepared
    return _read_again(state) if waits and not metals.is_metal(waits) and state.policy.readback_played else ""


def _that(policy: MoneyRules, desk: Desk) -> tuple[int, str] | None:
    """The sum that "How many shekels is that?" asks about."""
    if desk.at_hand and (many := desk.many()):
        code = USD if desk.worth else desk.gives if desk.of == "gives" else desk.gets
        return many, USD if code == DOLLARS else code
    trade = policy.current_quote or (vars(policy.prepared) if policy.prepared else None)
    if trade and is_money(trade):
        return trade["gives_units"], trade["gives"]
    if trade:
        return round(float(trade["amount_usd"]) * 100), USD
    if desk.spoken_of and desk.spoken_of[0]:
        return desk.spoken_of
    if done := policy.confirmed_transfer:
        return round(float(done["amount_usd"]) * 100), USD
    return None


def _tells(state: CallState, desk: Desk, text: str) -> str:
    """The answer to a question, or to what can't be done here."""
    from app.coin_script import NOT_UNTIL

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    heard = desk.heard
    named = [each.code for each in ears.mentions(heard.text) if each.code != OTHER]
    foreign = next((code for code in [*named, desk.gets, desk.gives, *(code for code in desk.named)] if code in HELD), "")
    if heard.asks == "advice":
        return _say(words.NO_PICKS, words.rate_line(foreign) if foreign else "")
    if heard.asks == "coin":
        return words.NO_COINS
    if heard.asks == "cash":
        return words.NO_CASH
    if heard.asks == "which":
        if any(each.code == OTHER for each in ears.mentions(heard.text)):
            return words.NOT_HELD
        return _say("Yes.", words.rate_line(foreign)) if named and foreign else words.WHICH_ONES
    if heard.asks == "source":
        return words.source_line(foreign or "EUR")
    if heard.asks == "held":
        held = purse(policy)
        return NOT_UNTIL if held is None else words.held_line(held, named[0] if named else "")
    if heard.asks == "fee":
        trade = policy.prepared
        return f"The fee is {words.dollars(words.in_cents(trade.fee_usd))}." if trade and is_money(trade) else words.HALF_A_PERCENT
    if heard.asks == "rate":
        return _rate(policy, desk, foreign)
    if heard.asks == "how":
        eta = (policy.current_quote or {}).get("eta_minutes") if desk.kind == SENDS else 0
        return f"It takes about {eta} minutes." if eta else "It's done as soon as you say yes." if desk.kind == EXCHANGE else ""
    if _IS_IT_DONE.search(text) and (desk.at_hand or policy.prepared):
        return "Nothing has moved yet."
    return ""


def _rate(policy: MoneyRules, desk: Desk, foreign: str) -> str:
    number, code, into = desk.heard.convert or (None, "", "")
    if not (code or into):
        pair = (desk.gives, desk.gets) if desk.gives in (*HELD, USD) and desk.gets in (*HELD, USD) and desk.gives != desk.gets else (USD, foreign) if foreign else None
        return words.rate_line(pair[1], pair[0]) if pair else words.ASK_FOR
    if number is None:
        that = _that(policy, desk)
        if not that:
            return " ".join(words.rate_line(one_) for one_ in _members(desk, into) if one_ != USD) or words.ASK_FOR
        lines = [words.worth_line(that[0], that[1], one_) for one_ in _members(desk, into) if one_ != that[1]]
        desk.told |= {that}
        return " ".join(lines) or words.rate_line(that[1] if that[1] != USD else foreign or "EUR")
    lines = []
    for one_ in _members(desk, code):
        for other in _members(desk, into) if into else (USD,) if one_ != USD else (foreign,) if foreign else ():
            if other == one_:
                continue
            many = units(number, one_)
            lines.append(words.rate_line(one_, other) if number == 1 or not many else words.worth_line(many, one_, other))
            if many:
                desk.told.add((many, one_))
                desk.spoken_of = (many, one_)
    return " ".join(lines) or words.ASK_FOR


def _members(desk: Desk, code: str) -> tuple[str, ...]:
    """Which one it is doesn't matter for a price, so nobody has to be asked: of pesos he gives both, and "dollars" are the American ones."""
    if code == DOLLARS:
        return (USD,)
    if code not in FAMILIES:
        return (code,) if code else ()
    named = [one_ for one_ in FAMILIES[code] if one_ in desk.named]
    return tuple(named) if len(named) == 1 else FAMILIES[code]


def _yes(state: CallState, desk: Desk) -> str:
    """They said yes to what he read out. The rules decide whether it counts."""
    from app.config import CLEAR_YES
    from app.script import NOT_HEARD, RAN_OUT

    policy, prepared = state.policy, state.policy.prepared
    result = _use(state, "confirm_transfer", transfer_id=prepared.transfer_id if prepared else "")
    if result.get("allowed"):
        done = words.done_line(result)
        if desk.at_hand and not result.get("idempotent"):
            return _say(done.removesuffix(" Anything else?"), "Now the other one.", _next(state, desk, "") or "")
        return done
    reason = str(result.get("reason"))
    if reason == "expired quote":
        return _say(RAN_OUT, _ready(state, desk)[1])
    if "limit" in reason or "enough" in reason:
        return _refused(policy, desk, result)
    return _say(NOT_HEARD if "played" in reason else CLEAR_YES, _ready(state, desk)[1])


def _next(state: CallState, desk: Desk, told: str) -> str | None:
    """The one thing that's missing, or the read-back."""
    from app.script import ASK_ID, EXACT, ON_SCREEN

    policy: MoneyRules = state.policy  # type: ignore[assignment]
    if not desk.at_hand:
        only = _ONLY_A_CURRENCY.fullmatch(desk.heard.text)
        return told or (words.rate_line(only[1][1:]) if only and only[1][1:] in HELD else None)
    held = purse(policy)
    if desk.bad:
        desk.ask_again()
        return _say("It has to be more than zero.", desk.missing(held))
    if desk.rough:
        desk.ask_again()
        return _say(EXACT, desk.missing(held))
    if desk.gives and desk.gives == desk.gets and desk.gives not in FAMILIES:
        desk.gets = ""
        return _say(words.SAME_MONEY, words.ASK_INTO)
    if desk.number is not None and desk.of and desk.many() is None:
        desk.ask_again()
        return _say(EXACT, desk.missing(held))  # Finer than there is: a hundredth of a Colombian peso.
    if ask := desk.missing(held):
        return _say(told, ask)
    if not policy.verified:
        return _say(told or f"Got it, {desk.wish()}.", ASK_ID, ON_SCREEN)
    ready, line = _ready(state, desk)
    return _say(told if told not in line else "", line)


def _ready(state: CallState, desk: Desk) -> tuple[bool, str]:
    """Quoted, got ready and read out, or why not. One that's still good is read out again as it is."""
    policy: MoneyRules = state.policy  # type: ignore[assignment]
    waits = policy.prepared
    if waits and is_money(waits) and not desk.changed and not policy._quote_expired(policy.payments.get_quote(waits.quote_id) or {"expires_at": 0}):
        result = _use(state, "prepare_transfer", quote_id=waits.quote_id, recipient_name=waits.recipient_name)
    elif not desk.at_hand and waits and is_money(waits):
        result = _use(state, TOOL, **_as_it_was(waits))
    else:
        result = _use(state, TOOL, **desk.arguments())
    if not result.get("allowed"):
        return False, _refused(policy, desk, result)
    return True, _say(str(result.get("heads_up") or ""), str(result["readback"]))


def _as_it_was(waits: Any) -> dict[str, Any]:
    args = {"do": "send" if waits.kind == SENDS else "change", "from": waits.gives, "amount": f"{Decimal(waits.gives_units) / one(waits.gives):f}", "amount_in": waits.gives}
    return {**args, "recipient_name": waits.recipient_name, "destination": waits.destination_name} if waits.kind == SENDS else {**args, "to": waits.gets}


def _refused(policy: MoneyRules, desk: Desk, result: dict[str, Any]) -> str:
    from app.calls import last_word, over_limit
    from app.coin_script import SMALLEST
    from app.config import MISHEARD
    from app.script import ASK_NAME, HOLD

    reason, held = str(result.get("reason") or ""), purse(policy)
    if reason == "over limit":
        desk.ask_again()
        return over_limit(result, desk.kind != SENDS)
    if reason.startswith("under the smallest"):
        desk.ask_again()
        return _say(SMALLEST, desk.missing(held))
    if "review by a person" in reason:
        desk.clear()
        return f"{HOLD} Shall I hand you over?"
    if reason.startswith("not enough") or reason == "there is nothing of it":
        return _short(policy, desk, result, held or {})
    if reason.startswith("unsupported corridor"):
        whom = desk.recipient()[0]
        desk.talk = [{"role": "user", "content": f"Send {_as_dollars(ears.plain(desk.much()))} to {whom}."}] if whom else []
        return words.NOT_THERE
    if result.get("recipient_question"):
        return str(result["recipient_question"])
    if "name" in reason:
        return ASK_NAME
    if "scam" in reason or "told the caller" in reason:
        return last_word("prepare_transfer", result)
    return MISHEARD


def _short(policy: MoneyRules, desk: Desk, result: dict[str, Any], held: dict[str, int]) -> str:
    """There isn't that much. Of a send he offers to buy the rest first, if their dollars would do."""
    short = str(result.get("short_of") or desk.gives)
    if desk.kind == SENDS and short == desk.gives and (offer := policy.offer_for(short, policy.needs)):
        return offer[1]
    us = any(code in (CAD, AUD) for code in (desk.gives, desk.gets))
    if short in HELD and not held.get(short):
        desk.clear()
        return f"You have no {name(short, us)}."
    there = held.get(short, 0)
    desk.ask_again()
    return _say("There isn't enough for that.", f"You have {said(there, short, us and short == USD)}.", desk.missing(held))


# ---- In the call ----


async def turn(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    from app.currencies.policy import MoneyRules
    from app.script import HOLD

    policy = session.policy
    if not isinstance(policy, MoneyRules) or policy.money.silent:
        return None
    desk = policy.money
    if policy.operator_note() and (desk.at_hand or desk.heard.of_money and desk.heard.wish):
        desk.clear()
        return _ours(session, f"{HOLD} Shall I hand you over?")
    if policy.verify_locked or policy.operator_note():
        return None
    said_ = policy.caller_turns[-1] if policy.caller_turns else text
    if not policy.verified and (desk.at_hand or desk.heard.asks == "held") and (line := await _who_is_it(session, said_, before)) is not None:
        return _ours(session, line)
    if (dollars := _american_after_all(policy, desk)) is not None:
        desk.clear()
        desk.silent = True
        try:
            return await session._from_the_script(dollars, before)
        finally:
            desk.silent = False
    if desk.heard.asks in ("rate", "advice", "which") or desk.at_hand:
        await asyncio.to_thread(rates.refresh)
    line = await asyncio.to_thread(reply, session.state, said_)
    if policy.confirmed_transfer and is_money(policy.confirmed_transfer):
        from app.metals.desk import _script_knows

        _script_knows(session)
    if policy.prepared and not is_money(policy.prepared):
        _read_out_again(session)
    return None if line is None else _ours(session, line)


def _read_out_again(session: CallSession) -> None:
    """The script knows the transfer that waits by its number, from the talk. Read out again, it has a new one."""
    waits = session.policy.prepared
    for at in range(len(session.history) - 1, -1, -1):
        message = session.history[at]
        if message.get("role") == "tool" and '"transfer_id"' in str(message.get("content")):
            with contextlib.suppress(ValueError):
                result = json.loads(message["content"])
                if waits and result.get("quote_id") == waits.quote_id and result.get("readback") == waits.readback:
                    session.history[at] = {**message, "content": json.dumps({**result, "transfer_id": waits.transfer_id})}
            return


def _american_after_all(policy: MoneyRules, desk: Desk) -> str | None:
    """"Send 100 dollars to Maria", from somebody with Canadian ones too, and it's the American ones they meant. That's a transfer like any other."""
    if desk.kind != SENDS or not desk.at_hand or desk.gives != USD or policy.prepared:
        return None
    whom, where = desk.recipient()
    return f"Send {desk.much()}{f' to {whom}' if whom else ''}{f' in {where}' if where else ''}.".replace("  ", " ") if desk.much() else "Send US dollars."


async def _who_is_it(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    """They want to change something, and say who they are, or a part of it. The numbers are checked as they always are, and then he goes on with what they wanted."""
    from app.metals.desk import _who_is_it as checks_them

    policy, desk = session.policy, session.policy.money  # type: ignore[attr-defined]
    got_it = f"Got it, {desk.wish()}." if desk.changed and desk.wish() and not desk.missing(None) else ""

    def goes_on(state: CallState) -> str:
        desk.contacts = policy.crm.contacts(str(policy.customer["customer_id"]))  # type: ignore[index]
        desk.settle(purse(policy))
        told = _tells(state, desk, "") if desk.heard.asks else ""
        return _next(state, desk, told) or ""

    return await checks_them(session, text, before, desk, _only_who(desk.heard.text or text), got_it, goes_on)


def _only_who(text: str) -> str:
    """Their words without the trade in them: "Change 300 dollars, I'm 1001, 4412" has no 300 in it for the ID."""
    for each in reversed(ears.mentions(text)):
        text = f"{text[: each.start]} {text[each.end :]}"
    return re.sub(r"\b(?:buy|sell|send|change|exchange)\b", " ", text, flags=_I)


def _ours(session: CallSession, line: str) -> str:
    from app.guard import sentences

    desk = session.policy.money  # type: ignore[attr-defined]
    desk.answered = desk.spoke_last = True
    desk.ours = set(sentences(line))
    session.guard.claims.our_words |= desk.ours
    session._because("the script", "it's about foreign money, and code knows the way")
    return line


def and_the_money(session: CallSession, line: str) -> str:
    """Something else has been answered. If they asked what they have, the foreign money belongs to it. And a trade that waits is read out again: a yes
    counts only for what they heard last."""
    from app.config import GOODBYE, HANDED_OVER
    from app.currencies.policy import MoneyRules
    from app.guard import sentences
    from app.script import CAN_DO, NOT_FOLLOWED, NOT_FOLLOWED_AGAIN

    policy = session.policy
    if session.turn or not isinstance(policy, MoneyRules) or policy.money.answered:
        return line
    desk, added = policy.money, ""
    if CAN_DO in line and words.THIS_TOO not in line:
        line = line.replace(CAN_DO, f"{CAN_DO} {words.THIS_TOO}")
        session.guard.claims.our_words.add(words.THIS_TOO)
    if not policy.verified:
        return line
    desk.spoke_last = False
    balances = (policy.crm.get_customer(str((policy.customer or {}).get("customer_id"))) or {}).get("balances")
    if balances and not policy.operator_note() and (told := coins.balance_line(balances)) in line:
        added = words.held_line(policy.in_the_purse(), more=True)
        rest = line.partition(told)[2]
        metal = next((part.strip() for part in sentences(rest)[:1] if re.search(r"\bgold\b|\bsilver\b", part)), "")
        added = f"{metal.rstrip('.')}, and {added.removeprefix('You also have ')}" if metal and added.startswith("You also") else added  # In one sentence with the gold.
        line = line.replace(f"{told} {metal}".strip(), f"{told} {added}", 1)
    if policy.prepared and is_money(policy.prepared) and GOODBYE not in line and HANDED_OVER not in line:
        ready, again = _ready(session.state, desk)
        if ready:
            kept = [part for part in sentences(line) if not part.endswith("?") and part not in (NOT_FOLLOWED, NOT_FOLLOWED_AGAIN)]
            line, added = _say(*kept, again), _say(added, again)
    desk.ours = set(sentences(added)) if added else set()
    session.guard.claims.our_words |= desk.ours
    return line
