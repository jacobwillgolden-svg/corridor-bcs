"""The clerk without a model, for gold and silver: what they want so far, and what he says next.

`Desk` hears every line of theirs on every call, whoever leads it. So the script can take over in the middle, the page knows at once what goes into the
pan, and the tool can tell what the caller has said from what the model says they said.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from typing import TYPE_CHECKING, Any

from app import coins, countries, currencies
from app.metals import BUY, METALS, NAMES, TOOL, ears, is_metal, weights, words
from app.numbers import extract_numbers

if TYPE_CHECKING:
    from app.calls import CallState
    from app.metals.policy import MetalPolicy, PreparedMetal
    from app.session import CallSession

_I = re.IGNORECASE
_ASKED_MUCH = re.compile(r"\bhow much\b|\bhow many\b|\bwhat (?:weight|amount)\b|\bgrams, (?:troy )?ounces\b|\bdo less\b", _I)
_LAST_QUESTION = re.compile(r"(?:[^.?!]|\.(?=\d))*\?\W*$")
_DOLLARS = re.compile(r"\b(?:dollars?|bucks|usd)\b|\$", _I)
_REFERS = re.compile(r"\b(?:it|that|them|those|so much|the same)\b", _I)
_THE_SAME = re.compile(r"\bthe same(?: (?:again|once more|one|thing|amount|trade))?\b|\bsame again\b|\b(?:do|buy|sell) (?:it|that|this) (?:again|once more|one more time)\b|\banother one\b", _I)
_NO = re.compile(r"^\W*(?:(?:oh|um+|uh+|well|sorry|actually|ah)\W+)*(?:no|nope|nah|not (?:now|yet|that|like that)|stop|don't|do not|hold on|wait|rather not)\b", _I)
_NOT_A_NO = re.compile(r"\bno\W+(?:problem|worries|that's (?:fine|right|okay|ok|it)|go ahead|rush|hurry)\b", _I)
_OFF = re.compile(r"\b(?:cancel|never ?mind|nvm|forget (?:about )?(?:it|that|the whole thing)|leave it|changed my mind|scratch that|(?:don't|do not) (?:buy|sell|do) (?:it|that|anything|any)|not interested|nothing(?=\W*$))\b", _I)
_UNDO = re.compile(r"\b(?:undo|cancel|reverse|take (?:it|that) back|give (?:it|that) back|changed my mind|call (?:it|that) back|refund|return (?:it|that)|too late)\b", _I)
_RUSH = re.compile(r"\b(?:skip|without)\b(?:[^.?!]|\.(?=\d))*\b(?:read|reading|read-?back|that|it)\b|\bjust (?:do|buy|sell) it\b|\bno need to read\b", _I)
_SAID_YES = re.compile(r"\b(?:already|before|earlier|just)\b(?:[^.?!]|\.(?=\d))*\b(?:yes|confirmed|agreed)\b|\b(?:said|told you|gave you|have my)(?: \w+)? yes\b", _I)
_AGAIN = re.compile(r"\b(?:again|repeat|once more|say that|come again|pardon|what did you say|read (?:it|that))\b", _I)
_WHY = re.compile(r"\bwhy\b", _I)
_WHAT_TO_CHANGE = re.compile(r"\b(?P<much>amount|weight|how much|number|sum)\b|\b(?P<unit>unit)\b|\b(?P<metal>metal)\b", _I)
_ELSEWHERE = re.compile(  # What the script, or the model, has an answer to.
    r"\b(?:pay-?\d|payment|contacts?|person|human|manager|supervisor|agent|bye|goodbye|hang up|that's (?:all|it)|who are you|are you (?:a|an|real|human)|limits?|country|countries|recipient|bank|scam|card)\b", _I
)
_SENDS = re.compile(r"\b(?:send|transfer|wire|pay)\b(?! (?:it|that|this)\b)(?:[^.?!]|\.(?=\d))*(?:\d|\b(?:dollars?|money|hundred|thousand)\b|\bto (?:my\b|(?-i:[A-Z])))", _I)
_TO_SOMEBODY = re.compile(r"\b(?:to|for) (?:my (?!account\b|balance\b|self\b)\w+|(?-i:[A-Z][a-z]+)\b)", _I)
_IS_IT_DONE = re.compile(r"\b(?:is|was|has) (?:it|that|this)(?: been)?(?: all)? (?:done|bought|sold|through|gone through|settled)\b|\b(?:did|have) you (?:already |just )?(?:buy|bought|sell|sold|do|done) (?:it|that)\b", _I)
_WHAT_WAS_IT = re.compile(r"\b(?:how much|what) (?:did|have) i (?:just )?(?:pay|paid|spend|spent|get|got|buy|bought|sell|sold)\b|\b(?:how much|what) (?:did|was) (?:it|that)(?: all)?(?: cost)?\b(?=\W*(?:$|in|all|altogether|with))", _I)
_HOW_LONG = re.compile(r"\bhow (?:long|soon|fast|quick\w*)\b|\bwhen (?:will|is|does|do|can)\b", _I)
_YES_WORD = re.compile(r"\b(?:yes|yeah|yep|yup|sure|okay|ok|go ahead|do it|buy it|sell it|confirm|correct)\b", _I)


@dataclass
class Desk:
    """What they want done with gold or silver, as far as they have said."""

    heard: ears.Heard = field(default_factory=ears.Heard)
    kind: str = ""
    metal: str = ""
    number: Decimal | None = None
    unit: str = ""  # Without a number, the one they like to be told.
    cents: int | None = None
    share: Fraction | None = None
    bare: Decimal | None = None  # A number, and nobody knows of what: he asks.
    grand: bool = False  # And it may be thousands of dollars.
    rough: bool = False
    bad: bool = False
    later: str = ""  # Said along with this one, and done after it.
    at_hand: bool = False  # A trade is being talked about.
    spoken_of: str = ""  # The metal they last named, for "sell it".
    asked_about: ears.Heard | None = None  # "How much is 10 grams of gold?" "Okay, buy that."
    last_done: tuple[str, str] = ("", "")
    last_much: tuple[Decimal | None, str, int | None] = (None, "", None)  # For "the same again".
    told_troy: bool = False
    changed: bool = False  # This line changed what they want.
    let_go: bool = False  # And this one called it off.
    answered: bool = False  # This one was answered in here.
    spoke_last: bool = False  # His last line came from in here.
    silent: bool = False  # He's asking the script about something, so nothing in here answers.
    sure: bool = False  # The tool is used by code, with what it has heard itself.
    ours: set[str] = field(default_factory=set)  # Sentences that code has written. They're so.
    shown: dict[str, Any] | None = None  # What the page has on its balance.
    told_weights: set[int] = field(default_factory=set)  # That a tool has reckoned with.
    # What they have said themselves, on this trade: nothing the model says can add to it.
    said_weights: set[tuple[Decimal, str]] = field(default_factory=set)
    said_cents: set[int] = field(default_factory=set)
    said_shares: set[Fraction] = field(default_factory=set)
    said_kinds: list[str] = field(default_factory=list)
    said_metals: list[str] = field(default_factory=list)

    # ---- Hearing ----

    def hear(self, text: str, overheard: str, line: str, theirs: set[str], waiting: bool = False, elsewhere: bool = False, known: bool = True) -> None:
        """`elsewhere`: the last thing they spoke of was a transfer or coins, so "sell it" isn't about metal. `known`: he knows who they are. Until then
        a number alone may be one of the two he has asked for."""
        if self.let_go:
            self.clear()
            self.forget_said()
        self.changed = self.answered = self.let_go = False
        if other := about_something_else(text):  # "Send 100 dollars to Maria", with 10 grams on the table: that's no hundred dollars of gold.
            self.heard = ears.Heard(text=text)
            self.let_go = self.at_hand and other == "wants"
            return
        question = (_LAST_QUESTION.findall(line or "") or [""])[-1]
        at_work = self.at_hand or waiting or bool(line and re.search(r"\b(?:gold|silver|ounces?|grams?)\b", line, _I))
        at_work = at_work or bool(self.spoken_of) and not elsewhere and bool(ears.kind_of(text))
        asked = at_work and bool(_ASKED_MUCH.search(question)) or self.bare is not None and known
        numbers = frozenset(theirs)
        heard = self.heard = ears.hear(text, overheard, at_work, asked, numbers, known, recent=bool(self.spoken_of) and not elsewhere)
        if heard.metal and heard.asks != "not that":
            self.spoken_of = heard.metal
        if self.last_done[0] and not (self.at_hand or elsewhere or heard.amount or heard.metal) and _THE_SAME.search(text):
            (kind, metal), (number, unit, cents) = self.last_done, self.last_much
            heard = self.heard = ears.Heard(text=text, kind=heard.kind or kind, metal=metal, number=number, unit=unit, cents=cents, of_metal=True)
        wish = self._wish_in(text, overheard, heard, at_work, asked, numbers, known)
        self._note(heard)
        if heard.asks == "price" and heard.amount:
            self.asked_about = heard
        if wish and not wish.also:
            before = self._what()
            self._take(wish, text)
            self.changed = self._what() != before
        elif wish:
            self.later = wish.later
        self.let_go = self.at_hand and not self.changed and bool(_OFF.search(text))

    def _wish_in(self, text: str, overheard: str, heard: ears.Heard, at_work: bool, asked: bool, theirs: frozenset[str], known: bool) -> ears.Heard | None:
        """What of this line is something to do. "How much is gold? Buy 10 grams" asks first, and then wants something."""
        if not (heard.asks or heard.question):
            return heard if heard.wish or heard.also or self._names_the_unit(text) else None
        if heard.asks == "other unit" and heard.kind:
            return heard  # "Two pounds of gold." He asks for the amount again.
        if heard.asks == "not that" and heard.kind and heard.amount and not coins.COIN.search(text) and len(set(heard.named)) == 1:
            return heard  # "Buy 20 grams of gold for my son." He can do half of that, and says so.
        parts = [part for part in re.split(r"(?<=[.?!])\s+", text) if part.strip()]
        rest = " ".join(part for part in parts if not (one := ears.hear(part, part, at_work, asked, theirs, known)).question and not one.asks)
        if len(parts) > 1 and rest:
            found = ears.hear(rest, overheard, at_work, asked, theirs, known)
            return found if found.wish else None
        return None

    def _names_the_unit(self, text: str) -> bool:
        return self.bare is not None and bool(_DOLLARS.search(text))

    def _what(self) -> tuple[Any, ...]:
        return self.kind, self.metal, self.number, self.unit if self.number is not None else "", self.cents, self.share, self.bare, self.rough, self.bad

    def _take(self, heard: ears.Heard, text: str) -> None:
        fresh = not self.at_hand
        if fresh or heard.kind and heard.metal and self.kind and self.metal and heard.kind != self.kind and heard.metal != self.metal:
            self.clear()
        self.at_hand = True
        self.kind = heard.kind or self.kind
        if fresh and heard.more and self.last_done[0]:  # "Ten more grams", right after they've bought some.
            self.kind, self.metal = self.kind or self.last_done[0], heard.metal or self.last_done[1]
        self.metal = heard.metal or self.metal or (self.spoken_of if _REFERS.search(text) or fresh and heard.amount else "")
        self.later = heard.later or self.later
        if fresh and not heard.amount and self.asked_about and _REFERS.search(text) and heard.metal in ("", self.asked_about.metal):
            asked, self.asked_about = self.asked_about, None
            self.metal = self.metal or asked.metal
            self.number, self.unit, self.cents = asked.number, asked.unit, asked.cents
            return
        self._how_much(heard, text)
        self.number = None if self.number is None else weights.capped(self.number)
        self.cents = None if self.cents is None else min(self.cents, 10**14)

    def _how_much(self, heard: ears.Heard, text: str) -> None:
        if heard.times and (self.number is not None or self.cents is not None):
            by = Decimal(str(heard.times))
            self.number, self.cents = self.number * by if self.number is not None else None, round(self.cents * heard.times) if self.cents is not None else None
            self._note_own()
        elif heard.share is not None:
            self._no_amount()
            self.share = heard.share
        elif heard.rough or heard.bad:
            self._no_amount()
            self.rough, self.bad = heard.rough, heard.bad
        elif heard.grand is not None:
            self._no_amount()
            self.bare, self.grand = heard.grand, True
        elif heard.cents is not None:
            self._no_amount()
            self.cents = heard.cents
        elif heard.number is not None and heard.unit and heard.more and self.number is not None:
            if heard.unit == self.unit:
                self.number += heard.number
                self.bad = self.number <= 0
                self._note_own()
            else:
                self._no_amount()
                self.rough = True  # "10 grams, and an ounce more": he asks how much in all.
        elif heard.number is not None and heard.unit:
            self._no_amount()
            self.number, self.unit = heard.number, heard.unit
        elif heard.number is not None and self.number is not None:
            self.number = heard.number  # "Make it 20", of 10 grams.
            self._note_own()
        elif heard.number is not None and self.cents is not None:
            self.cents = round(float(heard.number) * 100)
            self.said_cents.add(self.cents)
        elif heard.number is not None:
            self._no_amount()
            self.bare = heard.number
        elif heard.unit and self.bare is not None:
            self.number, self.unit, self.bare, self.grand = self.bare, heard.unit, None, False
            self._note_own()
        elif heard.unit and self.number is not None:
            self.unit = heard.unit  # "Ounces, I meant."
            self._note_own()
        elif heard.unit:
            self.unit = heard.unit
        elif self.bare is not None and _DOLLARS.search(text):
            self.cents, self.bare = round(float(self.bare) * (100_000 if self.grand else 100)), None
            self.grand = False
            self.said_cents.add(self.cents)

    def _no_amount(self) -> None:
        self.number = self.cents = self.share = self.bare = None
        self.grand = self.rough = self.bad = False

    def clear(self) -> None:
        self._no_amount()
        self.kind = self.metal = self.unit = self.later = ""
        self.at_hand = False

    # ---- What they have said themselves ----

    def _note(self, heard: ears.Heard) -> None:
        if heard.number is not None and heard.unit and not heard.more:
            self.said_weights.add((heard.number, heard.unit))
        if heard.cents is not None:
            self.said_cents.add(heard.cents)
        if heard.share is not None:
            self.said_shares.add(heard.share)
        if heard.kind and heard.asks != "advice":
            self.said_kinds.append(heard.kind)
        if heard.metal and heard.asks != "advice":
            self.said_metals.append(heard.metal)

    def _note_own(self) -> None:
        if self.number is not None and self.unit:
            self.said_weights.add((self.number, self.unit))
        if self.cents is not None:
            self.said_cents.add(self.cents)

    def done(self, kind: str, metal: str, much: tuple[Decimal | None, str, int | None]) -> None:
        later, self.last_done, self.spoken_of, self.last_much = self.later, (kind, metal), metal, much
        self.clear()
        self.later = later
        self.forget_said()

    def forget_said(self) -> None:
        self.said_weights, self.said_cents, self.said_shares, self.said_kinds, self.said_metals = set(), set(), set(), [], []

    # ---- What it comes to ----

    def weight(self) -> int | None:
        """None: there's no weight, or more than there is on any scale."""
        if self.number is None or not self.unit or self.number <= 0:
            return None
        return weights.weigh(weights.to_a_thousandth(self.number), self.unit)

    @property
    def huge(self) -> bool:
        return self.number is not None and bool(self.unit) and self.number > 0 and self.weight() is None and self.number >= 1

    def much(self) -> str:
        """"10 grams", "$500", "all"."""
        if self.number is not None and self.unit:
            weight = self.weight()
            return weights.said(weight, self.unit) if weight else f"{self.number:,f} {weights.NAMES[self.unit][1]}"
        if self.cents is not None:
            return words.dollars(self.cents)
        return {Fraction(1): "all your", Fraction(1, 2): "half your"}.get(self.share, "part of your") if self.share is not None else ""

    def wish(self) -> str:
        if not (self.kind and self.metal):
            return ""
        doing, much = "buying" if self.kind == BUY else "selling", self.much()
        if self.share is not None:
            return f"{doing} {NAMES[self.metal]} with {much} dollars" if self.kind == BUY else f"{doing} {much} {NAMES[self.metal]}"
        return f"{doing} {f'{much} of ' if much else ''}{NAMES[self.metal]}"

    def missing(self) -> str:
        """The one thing he still has to ask."""
        if not self.kind:
            return words.ASK_WAY
        if not self.metal:
            return words.ASK_METAL
        if self.bare is not None:
            if self.grand:
                return f"{self.bare:,f} grams, or {self.bare * 1000:,f} dollars?"
            return words.ASK_UNIT
        if self.number is None and self.cents is None and self.share is None:
            return words.ASK_MUCH
        return ""

    def arguments(self) -> dict[str, Any]:
        """For the tool, as the model would give them."""
        args: dict[str, Any] = {"do": "buy" if self.kind == BUY else "sell", "metal": NAMES[self.metal]}
        if self.share is not None:
            return {**args, "amount": str(self.share), "unit": "share"}
        if self.cents is not None:
            return {**args, "amount": f"{Decimal(self.cents) / 100:f}", "unit": "dollars"}
        return {**args, "amount": f"{weights.to_a_thousandth(self.number or Decimal(0)):f}", "unit": UNIT_WORDS[self.unit]}


def about_something_else(text: str) -> str:
    """There's no metal in it, and they "want" to send something or do something with coins, or only "ask" about coins."""
    if ears.of_metal(text):
        return ""
    if foreign := currencies.about(text):
        return foreign
    goes_somewhere = extract_numbers(text) and (countries.places(text) or _TO_SOMEBODY.search(text))
    return "wants" if _SENDS.search(text) or goes_somewhere or coins.asked_for(text) else "asks" if coins.talk(text) else ""


UNIT_WORDS = {"g": "grams", "kg": "kilograms", "oz": "troy_ounces"}


# ---- What he says ----


def _use(state: CallState, name: str, **args: Any) -> dict[str, Any]:
    from app.calls import run_payment_tool

    desk = state.policy.metal  # type: ignore[attr-defined]
    state.ending, state.leading, desk.sure = None, False, True
    try:
        return run_payment_tool(state.agent_id, name, args)
    finally:
        desk.sure = False


def _say(*lines: str) -> str:
    return " ".join(line for line in lines if line)


def reply(state: CallState, text: str) -> str | None:
    """His answer to what they have just said, or None when it's about something else."""
    from app.config import AFTER_NO, CLEAR_YES, GOODBYE, RUSHED
    from app.script import ANYTHING_ELSE, NOTHING_MOVES, TAKE_YOUR_TIME, WHAT_NEXT, WHY_READ_BACK, signs_off

    policy: MetalPolicy = state.policy  # type: ignore[assignment]
    desk, heard = policy.metal, policy.metal.heard
    waiting = bool(policy.prepared) and is_metal(policy.prepared)
    if waiting and policy._clear_yes(text):
        return _yes(state, desk)
    ours = heard.of_metal or heard.asks or heard.also or desk.changed
    if other := about_something_else(text):
        if other == "wants":
            desk.clear()
            policy.discard_quotes() if waiting or is_metal(policy.current_quote or {}) else None
        return None
    if not (ours or waiting or desk.at_hand):
        if desk.last_done[0] and is_metal(policy.confirmed_transfer or {}) and _WHAT_WAS_IT.search(text):
            return words.paid_line(policy.confirmed_transfer or {})
        if policy.line.endswith(ANYTHING_ELSE) and desk.spoke_last:  # The script hasn't heard his question, because it was asked in here.
            if signs_off(text, policy.line):
                return GOODBYE
            if re.fullmatch(r"\W*(?:yes|yeah|yep|sure|ok|okay)\b(?: please| there is)?\W*", text, _I):
                return WHAT_NEXT
        if desk.last_done[0] and _UNDO.search(text) and policy.confirmed_transfer and is_metal(policy.confirmed_transfer) and not policy.current_quote:
            return words.IS_DONE
        return None
    told = _tells(policy, desk, text)
    if told and heard.asks == "not that" and not desk.changed and not waiting and not (desk.at_hand and desk.missing()):
        return told
    if told and not (waiting or desk.at_hand):
        return told
    if waiting and heard.also:
        return _say("One at a time.", _ready(state, desk)[1])
    if not desk.changed and (_OFF.search(text) or _NO.search(text) and not _NOT_A_NO.search(text)) and not told:
        off = bool(_OFF.search(text))
        held_off = waiting or bool(policy.current_quote)
        policy.discard_quotes() if held_off else None
        if off or not waiting:
            desk.clear()
            return _say(NOTHING_MOVES, ANYTHING_ELSE)
        return AFTER_NO
    if not (ours or told) and not waiting and AFTER_NO in policy.line:
        asks = _WHAT_TO_CHANGE.search(text)
        if asks and asks["metal"]:
            return words.ASK_METAL
        if asks:
            desk._no_amount()
            return words.ASK_MUCH
    if waiting and not desk.changed and not told:
        if _RUSH.search(text):
            return RUSHED
        if _WHY.search(text) and re.search(r"\b(?:read|yes|confirm|again|ask)\b", text, _I):
            return _say(WHY_READ_BACK, _ready(state, desk)[1])
        if _SAID_YES.search(text) or _YES_WORD.search(text) and "?" not in text or ears.names_it(text, policy.prepared):
            return _say(CLEAR_YES, _ready(state, desk)[1])
        if _AGAIN.search(text):
            return _ready(state, desk)[1]
        if re.search(r"\b(?:let me think|one (?:moment|second|minute)|give me a (?:moment|second|minute)|hold on)\b", text, _I):
            return TAKE_YOUR_TIME
        return None if "?" in text or _ELSEWHERE.search(text) or not ours else _say(CLEAR_YES, _ready(state, desk)[1])
    if not (ours or told) and _ELSEWHERE.search(text):
        return None
    return _next(state, desk, told)


def _tells(policy: MetalPolicy, desk: Desk, text: str) -> str:
    """The answer to a question, or to what can't be done here."""
    from app.coin_script import NO_PICKS, NOT_UNTIL
    from app.script import SIMULATED

    heard = desk.heard
    metal = heard.metal or (desk.metal or desk.spoken_of if not len(set(heard.named)) else "")
    both = [metal] if metal and len(set(heard.named)) < 2 else list(METALS)
    if heard.asks == "advice":
        return _say(NO_PICKS, words.price_line(both))
    if heard.asks == "not that":
        return words.NOT_THAT
    if heard.asks == "storage":
        return words.NO_STORAGE
    if heard.asks == "real":
        return SIMULATED
    if heard.asks == "other metal":
        return words.OTHER_METAL
    if heard.asks == "held":
        if not policy.verified:
            return NOT_UNTIL
        if not heard.named:  # "What do I have?" All of it, then.
            balances = policy._holds().get("balances") or {}
            return _say(coins.balance_line(balances), words.held_line(policy.in_the_vault(), liked={one: unit for one, (_, unit) in policy.traded.items()}, more=True))
        return words.held_line(policy.in_the_vault(), heard.metal if len(set(heard.named)) == 1 else "", {one: unit for one, (_, unit) in policy.traded.items()})
    if heard.asks == "price":
        if heard.cents and metal:
            return words.for_dollars_line(metal, heard.cents)
        weight = heard.weight()
        if heard.unit == "kg" and metal and heard.number == 1:
            return words.kilo_line(metal)
        return words.worth_line(metal, weight, heard.unit) if weight and metal and heard.number != 1 else words.price_line(both)
    if not heard.asks and _IS_IT_DONE.search(text) and (desk.at_hand or policy.prepared):
        return "Nothing has moved yet."
    if not heard.asks and _HOW_LONG.search(text):
        return "It's done as soon as you say yes."
    if heard.asks == "fee":
        trade = policy.prepared
        if trade and is_metal(trade):
            return f"The fee is {words.dollars(words.in_cents(trade.fee_usd))}."
        return "The fee is half a percent, and you hear it in dollars before you say yes."
    return ""


def _yes(state: CallState, desk: Desk) -> str:
    """They said yes to what he read out. The rules decide whether it counts."""
    from app.config import CLEAR_YES
    from app.script import NOT_HEARD, RAN_OUT

    policy, prepared, later = state.policy, state.policy.prepared, desk.later
    result = _use(state, "confirm_transfer", transfer_id=prepared.transfer_id if prepared else "")
    if result.get("allowed"):
        done = words.DONE[result["kind"]]
        if later and not result.get("idempotent"):
            desk.later, later = "", later if ears.kind_of(later) else f"{'buy' if result['kind'] == BUY else 'sell'} {later}"
            desk.hear(later, later, "", set())
            if desk.at_hand:
                return _say(done.removesuffix(" Anything else?"), "Now the other one.", _next(state, desk, "") or "")
        return done
    reason = str(result.get("reason"))
    if reason == "expired quote":
        return _say(RAN_OUT, _ready(state, desk, prepared)[1])
    if "limit" in reason or "enough" in reason:
        return _refused(policy, desk, result)
    if reason.startswith("changed amount"):
        policy.discard_quotes()
        policy.dropped = None  # Got ready anew: they hear it all once more, and the next yes is about that and not about what was said before it.
    return _say(NOT_HEARD if "played" in reason else CLEAR_YES, _ready(state, desk, prepared)[1])


def _next(state: CallState, desk: Desk, told: str) -> str | None:
    """The one thing that's missing, or the read-back."""
    from app.script import ASK_ID, EXACT, ON_SCREEN

    policy: MetalPolicy = state.policy  # type: ignore[assignment]
    if not desk.at_hand:
        return told or (words.ASK_WAY if desk.heard.of_metal else None)
    if desk.bad:
        desk.bad = False
        return _say("It has to be more than zero.", words.ASK_MUCH)
    if desk.huge:
        desk._no_amount()
        return words.OVER_ONE
    if desk.rough:
        desk.rough = False
        return _say(EXACT, words.ASK_MUCH)
    if desk.heard.asks == "other unit" and desk.number is None and desk.cents is None:
        desk._no_amount()
        return _say(told, words.ASK_MUCH)
    if ask := desk.missing():
        return _say(told, ask)
    if not policy.verified:
        return _say(told or f"Got it, {desk.wish()}.", ASK_ID, ON_SCREEN)
    ready, line = _ready(state, desk)
    return _say(told if told not in line else "", line)


def _as_it_was(trade: PreparedMetal) -> dict[str, Any]:
    """The same trade once more, for the tool."""
    much = {"amount": "1", "unit": "share"} if trade.all_of_it else {"amount": f"{weights.in_unit(trade.weight, trade.unit):f}", "unit": UNIT_WORDS[trade.unit]}
    return {"do": "buy" if trade.kind == BUY else "sell", "metal": NAMES[trade.metal], **much}


def _ready(state: CallState, desk: Desk, was: Any = None) -> tuple[bool, str]:
    """Quoted, got ready and read out, or why not. One that's still good is read out again as it is. `was`: what they said yes to. The desk may have put it
    away since, because they spoke of something else."""
    policy: MetalPolicy = state.policy  # type: ignore[assignment]
    waits = policy.prepared
    if waits and is_metal(waits) and not desk.changed and not policy._quote_expired(policy.payments.get_quote(waits.quote_id) or {"expires_at": 0}):
        result = _use(state, "prepare_transfer", quote_id=waits.quote_id)
    else:
        result = _use(state, TOOL, **(_as_it_was(was) if was and is_metal(was) and not (desk.kind and desk.metal) else desk.arguments()))
    if not result.get("allowed"):
        return False, _refused(policy, desk, result)
    troy = words.TROY if result["unit"] == "oz" and not desk.told_troy else ""
    desk.told_troy = desk.told_troy or bool(troy)
    return True, _say(str(result.get("heads_up") or ""), troy, str(result["readback"]))


def _refused(policy: MetalPolicy, desk: Desk, result: dict[str, Any]) -> str:
    from app.calls import last_word
    from app.coin_script import SMALLEST
    from app.config import MISHEARD
    from app.script import HOLD

    reason = str(result.get("reason") or "")
    if reason == "over limit":
        desk._no_amount()
        return words.OVER_DAY if result.get("today") else words.OVER_ONE
    if reason.startswith("under the smallest"):
        desk._no_amount()
        return _say(SMALLEST, words.ASK_MUCH)
    if "review by a person" in reason:
        desk.clear()
        return f"{HOLD} Shall I hand you over?"
    if reason in ("not enough in the account", "there is nothing to sell"):
        short, metal = str(result.get("short_of") or "USD"), desk.metal
        desk._no_amount()
        if short in METALS:
            held = policy.in_the_vault()
            line = words.held_line(held, short, {one: unit for one, (_, unit) in policy.traded.items()})
            if not held.get(short):
                desk.clear()
                desk.spoken_of = metal
                return line
            return _say("There isn't enough for that.", line, words.ASK_MUCH)
        return _say("There isn't enough for that.", coins.balance_line(result.get("balances") or {"USD": 0.0}, "USD"), words.ASK_MUCH)
    if "scam" in reason or "told the caller" in reason:
        return last_word("prepare_transfer", result)
    return MISHEARD


# ---- In the call ----


async def turn(session: CallSession, text: str, before: list[dict[str, Any]]) -> str | None:
    from app.metals.policy import MetalPolicy, PreparedMetal
    from app.script import HOLD

    policy = session.policy
    if not isinstance(policy, MetalPolicy) or policy.metal.silent:
        return None
    desk = policy.metal
    if policy.operator_note() and (desk.at_hand or desk.heard.of_metal):
        desk.clear()
        return _ours(session, f"{HOLD} Shall I hand you over?")
    if policy.verify_locked or policy.operator_note() or policy.objection == "only":
        return None
    said = policy.caller_turns[-1] if policy.caller_turns else text
    if not policy.verified and (desk.at_hand or desk.heard.asks == "held") and (line := await _who_is_it(session, said, before)) is not None:
        return _ours(session, line)
    if desk.heard.asks in ("price", "advice") or desk.at_hand:
        from app.metals.prices import get_prices

        await asyncio.to_thread(get_prices().refresh)
    line = await asyncio.to_thread(reply, session.state, said)
    if policy.confirmed_transfer and is_metal(policy.confirmed_transfer):
        _script_knows(session)
    return None if line is None else _ours(session, line)


def _script_knows(session: CallSession) -> None:
    """The script reads the balance from the talk, where it stands as it was when they showed who they are. The trades aren't in there."""
    now = session.policy._holds().get("balances")
    for at in range(len(session.history) - 1, -1, -1):
        message = session.history[at]
        if message.get("role") != "tool" or '"balances"' not in str(message.get("content")):
            continue
        with contextlib.suppress(ValueError):
            result = json.loads(message["content"])
            if now and result.get("balances") != now:
                session.history[at] = {**message, "content": json.dumps({**result, "balances": now})}
        return


async def _who_is_it(
    session: CallSession, text: str, before: list[dict[str, Any]], desk: Any = None, only_who: str = "", got_it: str = "", goes_on: Callable[[CallState], str] | None = None
) -> str | None:
    """They want to buy or sell, and say who they are, or a part of it. The script checks the two numbers as it always does, and then he goes on
    with what they wanted. The desk for foreign money comes in here too, with a `desk` and a way to go on of its own."""
    from app.calls import thanks
    from app.script import read_call

    policy, of_metal = session.policy, desk is None
    if of_metal:
        desk, only_who, goes_on = session.policy.metal, _only_who(text), _goes_on  # type: ignore[attr-defined]
        got_it = f"Got it, {desk.wish()}." if desk.changed and desk.wish() and not desk.missing() else ""
    ids = read_call([*before, {"role": "user", "content": only_who}])
    if not ids.told_id or not (ids.customer or ids.phone):
        return None
    said = _say(f"My customer ID is CUST-{ids.customer}." if ids.customer else "", f"The last four digits of my phone are {ids.phone}." if ids.phone else "")
    desk.silent = True
    try:
        line = await session._from_the_script(said, before)
    finally:
        desk.silent = False
    if not policy.verified:
        return line if ids.phone else _say(got_it, line)
    if policy.operator_note():
        desk.clear()
        return line
    result = next((item["result"] for item in reversed(session.state.tool_events) if item["name"] == "verify_caller"), {})
    desk.changed = True  # Nothing is quoted yet that they could have heard as theirs.
    line = _say(thanks(result), await asyncio.to_thread(goes_on, session.state))
    if session.history and session.history[-1].get("role") == "assistant":
        session.history[-1] = {"role": "assistant", "content": line}
    return line


def _goes_on(state: CallState) -> str:
    desk = state.policy.metal  # type: ignore[attr-defined]
    told = _tells(state.policy, desk, "") if desk.heard.asks else ""  # type: ignore[arg-type]
    return _next(state, desk, told) or ""


def _only_who(text: str) -> str:
    """Their words without the trade in them: "Sell 10 ounces, I'm 1001, 4412" has no 10 in it for the ID."""
    text = ears.plain(ears.mended(text))
    for one in reversed(ears.weighed(text)):
        text = f"{text[: one.start]} {text[one.end :]}"
    text = re.sub(r"\$\s?\d[\d,.]*|\b\d[\d,.]* (?:dollars?|bucks)\b", " ", text, flags=_I)
    return re.sub(r"\b(?:gold|silver|buy|sell|dollars?)\b", " ", text, flags=_I)


def _ours(session: CallSession, line: str) -> str:
    from app.guard import sentences

    desk = session.policy.metal  # type: ignore[attr-defined]
    desk.answered = desk.spoke_last = True
    desk.ours = set(sentences(line))
    session.guard.claims.our_words |= desk.ours
    session._because("the script", "it's about gold or silver, and code knows the way")
    return line


def and_the_metal(session: CallSession, line: str) -> str:
    """The script has answered something else. If they asked what they have, the metal belongs to it. And a trade that waits is read out again: a
    yes counts only for what they heard last."""
    from app.config import GOODBYE, HANDED_OVER
    from app.guard import sentences
    from app.metals.policy import MetalPolicy, PreparedMetal
    from app.metals.words import THIS_TOO
    from app.script import CAN_DO, NOT_FOLLOWED, NOT_FOLLOWED_AGAIN

    policy = session.policy
    if session.turn or not isinstance(policy, MetalPolicy) or policy.metal.answered:
        return line
    if CAN_DO in line and THIS_TOO not in line:
        line = line.replace(CAN_DO, f"{CAN_DO} {THIS_TOO}")
        session.guard.claims.our_words.add(THIS_TOO)
    if not policy.verified:
        return line
    desk, added = policy.metal, ""
    desk.spoke_last = False
    balances = (policy.crm.get_customer(str((policy.customer or {}).get("customer_id"))) or {}).get("balances")
    if balances and not policy.operator_note() and (told := coins.balance_line(balances)) in line:
        added = words.held_line(policy.in_the_vault(), liked={one: unit for one, (_, unit) in policy.traded.items()}, more=True)
        line = line.replace(told, f"{told} {added}")
    if policy.prepared and is_metal(policy.prepared) and GOODBYE not in line and HANDED_OVER not in line:
        ready, again = _ready(session.state, desk)
        if ready:
            kept = [part for part in sentences(line) if not part.endswith("?") and part not in (NOT_FOLLOWED, NOT_FOLLOWED_AGAIN)]
            line, added = _say(*kept, again), _say(added, again)
    desk.ours = set(sentences(added)) if added else set()
    session.guard.claims.our_words |= desk.ours
    return line

