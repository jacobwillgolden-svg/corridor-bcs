"""The money rules, with foreign money. A trade goes through the gates of a transfer, in the same order and by the same code: who is calling, the amount against
the limits, a price that still holds, the balance, the read-back heard to its end, a clear yes, and never twice.

What differs is in here: the quote with two currencies in it, and which words change a trade or say yes to it. A send is weighed as the same send in dollars would be, so
its name, its country and its yes go by the very rules of a transfer.
"""

from __future__ import annotations

import contextlib
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from typing import Any
from uuid import uuid4

from app import coins, metals
from app.currencies import EXCHANGE, FACTS, SENDS, UNITS, ears, is_money, purse, rates, words
from app.currencies.money import ALL, DOLLARS, FAMILIES, HELD, MOST, PESOS, USD, among_dollars, name, one, said
from app.currencies.wish import Desk
from app.metals.policy import MetalPolicy
from app.policy import PolicyEngine, PolicyResult, PreparedTransfer, clear_yes
from app.seed import UNSUPPORTED

NO_SUCH = "unsupported currency; use USD, EUR, GBP, ILS, CHF, MXN, COP, INR, CAD or AUD"
SAME = "both sides are the same currency; ask which one they want it changed into"
NO_AMOUNT = "the amount must be a number that this currency has, more than zero"
TOO_SMALL = f"under the smallest exchange, ${rates.LEAST_CENTS // 100}"
NOTHING_THERE = "there is nothing of it"
_CHANGE_IT = re.compile(r"\bchange (?=(?:it|that|them)\b)", re.IGNORECASE)
_A_YES = re.compile(r"\b(?:yes|yeah|yep|yup|sure|go ahead|please do|okay|ok)\b", re.IGNORECASE)


@dataclass
class PreparedMoney(PreparedTransfer):
    """What was read out."""

    gives: str = ""
    gives_units: int = 0
    gives_amount: float = 0.0
    gives_said: str = ""
    gets: str = ""  # Nothing, when it's sent as it is.
    gets_units: int = 0
    gets_amount: float = 0.0
    gets_said: str = ""
    price_said: str = ""
    total_said: str = ""
    of: str = "gives"  # The side that they named an amount of.
    all_of_it: bool = False


class MoneyRules(PolicyEngine):
    """On top of the desk's rules, or of those with gold and silver (`engine` puts them together)."""

    def __init__(self, *args: Any, **more: Any) -> None:
        super().__init__(*args, **more)
        self.money = Desk()
        self.heard_raw = ""
        self.needs = 0  # So much of it, for the last one that there wasn't enough for.
        self._as_said: dict[str, str] = {}  # Tidied up, "a grand of pounds" is a thousand dollars. So each line is kept as it came.

    # ---- What the caller says ----

    def record_caller_turn(self, text: str) -> None:
        raw, self.heard_raw = self.heard_raw or text, ""
        since, trade = self.known_since, self._open_money()
        waiting, scale = bool(self.prepared) and is_money(self.prepared), getattr(self, "metal", None)
        weighing = bool(scale and (scale.at_hand or self.prepared and metals.is_metal(self.prepared)))
        self.money.hear(raw, self.line, self._their_numbers(), self.in_the_purse() if self.verified else None, waiting=waiting, elsewhere=self.about, known=self.verified, weighing=weighing)
        instead = weighing and self.money.at_hand and self.money.changed  # "Change some dollars into euros", with gold on the table: they don't want the gold any more.
        self.not_ours = self.money.that_one or instead  # The desk with gold leaves that sentence alone.
        said_ = text
        if waiting and _A_YES.search(text):
            said_ = _CHANGE_IT.sub("exchange ", text)  # "Yes, change it", to "Shall I exchange it?" By the desk's rules "change it" would mean that it's wrong.
        self._as_said[said_] = raw
        super().record_caller_turn(said_)
        if self.known_since != since:
            self.money.hear(raw, "", set(), None, known=False)  # What the last one wanted isn't theirs.
        if instead and scale:
            scale.clear()
            scale.forget_said()
            if self.prepared and metals.is_metal(self.prepared) or metals.is_metal(self.current_quote or {}):
                self.discard_quotes()  # So a "go ahead" to his next question can't buy it.
        if self.about == "money":
            self.domestic = False
        back = any(part.back for part in self.money.heard.parts)  # "Change it back", and it isn't changed yet. That's a no.
        if trade and self._open_money() and (back or self.money.changed and (trade.kind == SENDS or ears_changed(raw, trade, self))):
            self.discard_quotes()  # Another sum or currency, or the other way round: what was read out before counts no more.

    def _somebody_else(self) -> None:
        super()._somebody_else()
        self.money, self._as_said = Desk(), {}

    def _open_money(self) -> Any:
        if self.prepared and is_money(self.prepared):
            return self.prepared
        quote = self.current_quote or {}
        return _of(quote) if is_money(quote) else None

    def _hear_what_is_sent(self, text: str, line: str, country: str) -> None:
        """"Put 300 dollars into euros" sends no dollars. While a trade is open, a sum belongs to it, unless they ask for something else."""
        if self.money.other != "wants" and (self.money.at_hand or self._open_money() or self.money.heard.of_money):
            self.about = "money"
        else:
            super()._hear_what_is_sent(text, line, country)

    def verify_caller(self, *args: Any, **more: Any) -> PolicyResult:
        found = super().verify_caller(*args, **more)
        if self.verified and self.customer:
            self.money.contacts = self.crm.contacts(str(self.customer["customer_id"]))
            self.money.settle(self.in_the_purse())
        return found

    # ---- The quote ----

    def quote_exchange(self, gives: str, gets: str, many: int | None = None, of: str = "gives", share: Fraction | None = None) -> PolicyResult:
        """So much of the one or of the other, or a share of what they hold."""
        about: dict[str, Any] = {"kind": EXCHANGE, "gives": gives, "gets": gets}
        if gives not in ALL or gets not in ALL:
            return PolicyResult(False, NO_SUCH, stage=self.stage)
        if gives == gets:
            return PolicyResult(False, SAME, data=about, stage=self.stage)
        if share is not None:
            if refused := self._not_known(about, share):
                return refused
            many, of = self._part_of_purse(gives, share), "gives"
            if not many:
                return PolicyResult(False, NOTHING_THERE, data={**about, "short_of": gives, **self._holds()}, stage=self.stage)
        if not many or many <= 0:
            return PolicyResult(False, NO_AMOUNT, data=about, stage=self.stage)
        many = min(many, MOST)
        price = rates.between(gives, gets)
        out, back = (many, rates.brings(many, price, gives, gets)) if of == "gives" else (rates.takes(many, price, gives, gets), many)
        worth = out if gives == USD else back if gets == USD else rates.in_dollars(out, gives, price)
        fee, everything = rates.fee(worth), share == 1 and gives != USD
        us = among_dollars(gives, gets)
        about |= _amounts(gives, out, gets, back)
        if not back or gets == USD and back <= fee or worth < rates.LEAST_CENTS and not everything:
            return PolicyResult(False, TOO_SMALL, data=about, stage=self.stage)
        refused = self._before_a_price(worth / 100, {key: about[key] for key in ("gives_said", "gets_said")}, EXCHANGE)
        if refused:
            refused.data.update(about)
            return refused
        total = out + fee if gives == USD else back - fee if gets == USD else fee
        return self._new_quote({
            "corridor_id": f"{coins.SWAP}:{EXCHANGE}:{gives}:{gets}",  # It goes to nobody, as a swap does, and the lists of payments leave out what begins so.
            "destination_name": "", "amount_usd": worth / 100, "receive_currency": gets, "receive_amount": (total if gets == USD else back) / one(gets), "fee_usd": fee / 100, "eta_minutes": 0,
            **about, "gives_units": out, "gets_units": back, "of": of, "price_said": words.at(price), "total_said": said(total, USD, us), "all_of_it": everything,
            "rate": float(price.number), "rate_of": price.of, "rate_per": price.per, "rate_source": price.source, "rate_as_of": price.as_of,
        })

    def quote_send(self, gives: str, destination: str, many: int | None = None, share: Fraction | None = None, worth: bool = False) -> PolicyResult:
        """What they hold, as it is, to somebody in a country that the desk sends to. Only the flat part of today's fee is left, because nothing is exchanged.
        `worth`: the amount is in cents, and it's so much of the other as they buy."""
        about: dict[str, Any] = {"kind": SENDS, "gives": gives, "gets": ""}
        if gives not in HELD:
            return PolicyResult(False, NO_SUCH, stage=self.stage)
        if share is not None:
            if refused := self._not_known(about, share):
                return refused
            many = self._part_of_purse(gives, share)
            if not many:
                return PolicyResult(False, NOTHING_THERE, data={**about, "short_of": gives, **self._holds()}, stage=self.stage)
        if not many or many <= 0:
            return PolicyResult(False, NO_AMOUNT, data=about, stage=self.stage)
        price = rates.between(USD, gives)
        many = rates.brings(min(many, MOST), price, USD, gives) if worth else min(many, MOST)
        corridor = self._corridor(destination) if destination.strip() else None
        if not corridor:
            return PolicyResult(False, UNSUPPORTED if destination.strip() else "destination is required", data=about, stage=self.stage)
        cents = rates.in_dollars(many, gives, price)
        about |= _amounts(gives, many)
        refused = self._before_a_price(cents / 100, {"gives_said": about["gives_said"], "destination": corridor["destination_name"]}, SENDS)
        if refused:
            refused.data.update(about)
            return refused
        return self._new_quote({
            "corridor_id": corridor["id"], "destination_name": corridor["destination_name"], "amount_usd": cents / 100, "receive_currency": gives, "receive_amount": many / one(gives),
            "fee_usd": corridor["fee_flat_usd"], "eta_minutes": corridor["eta_minutes"], **about, "gives_units": many, "gets_units": 0, "of": "gives", "price_said": "", "total_said": "", "all_of_it": share == 1,
            "rate": float(price.number), "rate_of": price.of, "rate_per": price.per, "rate_source": price.source, "rate_as_of": price.as_of,
        })

    def _not_known(self, about: dict[str, Any], share: Fraction) -> PolicyResult | None:
        if self.verified and self.customer:
            return None
        self.asked_for = {**about, "share": str(share), "worth": 0.0}
        self.stage = "verification"
        return PolicyResult(False, "unverified caller", data=about, stage=self.stage)

    def _part_of_purse(self, code: str, share: Fraction) -> int:
        """Of dollars with the fee in it, or there'd never be enough."""
        held = self.in_the_purse().get(code, 0)
        part = Fraction(held) * share
        many = part.numerator // part.denominator
        return rates.out_of(many) if code == USD else many

    def _new_quote(self, facts: dict[str, Any]) -> PolicyResult:
        now = self.clock.now()
        quote = {"quote_id": f"Q-{uuid4().hex[:8].upper()}", "send_currency": USD, "created_at": now, "expires_at": now + self.quote_ttl_seconds, **facts}
        self.payments._quotes[quote["quote_id"]] = quote
        found = self._quoted(dict(quote))
        self.about = "money"
        return found

    # ---- The same trade, or another one ----

    def _same_as_prepared(self, quote: dict[str, Any], sent: PreparedTransfer | None = None) -> bool:
        """The rate may have moved since. How much it is, and which way it goes, is what they asked for."""
        sent = sent or self.prepared
        if not (is_money(quote) or sent and is_money(sent)):
            return super()._same_as_prepared(quote, sent)
        if not (sent and is_money(sent)) or any(quote.get(key) != getattr(sent, key) for key in ("kind", "gives", "gets", "corridor_id")):
            return False
        side = f"{sent.of}_units"  # type: ignore[union-attr]
        return quote["of"] == sent.of and quote[side] == getattr(sent, side)

    @contextlib.contextmanager
    def _as_a_transfer(self) -> Iterator[None]:
        """A send of 200 euros, as if it were 200 dollars: what a yes, a name or a country is worth beside it, the rules for a transfer know."""
        real = self.prepared
        assert isinstance(real, PreparedMoney)
        self.prepared = replace(PreparedTransfer(**{key: value for key, value in vars(real).items() if key in PreparedTransfer.__dataclass_fields__}), kind="", amount_usd=real.gives_units / one(real.gives))
        try:
            yield
        finally:
            self.prepared = real

    def _heard(self, turn: str) -> str:
        return ears.plain(self._as_said.get(turn, turn), which=False)

    def _clear_yes(self, turn: str) -> bool:
        if not self.prepared or not is_money(self.prepared):
            return super()._clear_yes(turn)
        trade, text = self.prepared, self._heard(turn)
        if trade.kind == SENDS:
            text = in_the_same_money(text, trade)
            if re.search(r"\b(?:exchange|change|convert|buy|sell)\b", text, re.IGNORECASE):
                return False
            with self._as_a_transfer():
                return super()._clear_yes(text)
        return clear_yes(yes_words(text, trade), -1.0, trade.fee_usd, "", "")

    def _later_turn_changed_amount(self, later_turns: list[str]) -> bool:
        if not self.prepared or not is_money(self.prepared):
            return super()._later_turn_changed_amount(later_turns)
        trade = self.prepared
        if trade.kind == SENDS:
            turns = [in_the_same_money(self._heard(turn), trade) for turn in later_turns]
            if any(turn.endswith(" instead of that") for turn in turns):
                return True
            with self._as_a_transfer():
                return super()._later_turn_changed_amount(turns)
        return any(ears_changed(self._as_said.get(turn, turn), trade, self) or odd_number(self._heard(turn), trade, self._their_numbers()) for turn in later_turns)

    def _asked_for_another(self, turns: list[str], only: str = "") -> bool:
        """What they said last about the trade counts, also after the old one was read out again."""
        if not self.prepared or not is_money(self.prepared):
            return super()._asked_for_another(turns, only)
        trade = self.prepared
        if trade.kind == SENDS:
            said_ = [in_the_same_money(self._heard(turn), trade) for turn in turns if not ears.hear(self._as_said.get(turn, turn), at_work=True).also]
            with self._as_a_transfer():
                return super()._asked_for_another(said_, only)
        for turn in reversed(turns):
            raw = self._as_said.get(turn, turn)
            if ears.hear(raw, at_work=True).also:
                continue  # "Yes, and 50 pounds." That's another one, and it doesn't change this one.
            if ears_changed(raw, trade, self):
                return True
            if names_it(raw, trade, self):
                return False
        return False

    # ---- The read-back and the yes ----

    def prepare_transfer(self, quote_id: str, *args: Any, **more: Any) -> PolicyResult:
        quote = self.payments.get_quote(str(quote_id).strip()) or {}
        found = super().prepare_transfer(quote_id, *args, **more)
        if not is_money(quote):
            return found
        found.data.update({key: quote[key] for key in ("kind", *FACTS) if key in quote})
        if found.allowed and self.prepared:
            facts = {key: quote[key] for key in (*FACTS, *UNITS)}
            self.prepared = PreparedMoney(**{**{key: value for key, value in vars(self.prepared).items()}, **facts})
        if found.reason == "not enough in the account" and found.data.get("short_of") == quote["gives"]:
            self.needs = quote["gives_units"]
            if quote["kind"] == SENDS and (offer := self.offer_for(quote["gives"], quote["gives_units"])):
                found.data["could_do_first"] = offer[1]
                self.money.first_buy(quote["gives"], offer[0])
        return found

    def confirm_transfer(self, transfer_id: str, *args: Any, **more: Any) -> PolicyResult:
        trade = self.prepared if self.prepared and is_money(self.prepared) else None
        if trade and not self._money_as_read_out(trade):
            return PolicyResult(False, "changed amount after the read-back", data=_facts(trade), stage=self.stage)
        found = super().confirm_transfer(transfer_id, *args, **more)
        moved = found.allowed and not found.data.get("idempotent")
        if trade:
            found.data.update({key: value for key, value in _facts(trade).items() if key not in found.data})
            if moved:
                self._it_is_done(trade, found.data)
        elif moved:
            self.money.talk, self.money.last_done, self.money.recent = [], None, False  # Something else was done since, and "change it back" isn't about ours.
        return found

    def _it_is_done(self, trade: Any, made: dict[str, Any]) -> None:
        if trade.kind == SENDS:
            self.money.last_whom = f"Send dollars to {trade.recipient_name} in {trade.destination_name}."
        self.money.done(trade.kind, trade.gives, trade.gives_units, trade.gets, trade.gets_units if trade.gets != USD else trade.gets_units - words.in_cents(trade.fee_usd), trade.of)
        if trade.kind == SENDS:
            assert self.customer is not None
            self.crm.note_sent(self.customer["customer_id"], trade.recipient_name, trade.gives, trade.gives_units / one(trade.gives))
            if (payment := self.payments._payments.get(str(made.get("payment_id")))) is not None:  # type: ignore[attr-defined]
                payment["sent_as"] = trade.gives_said
        self.money.take_up_what_is_left(self.in_the_purse())
        if (metal := getattr(self, "metal", None)) is not None:
            metal.last_done, metal.spoken_of = ("", ""), ""  # "The same again" is about this one now.

    def _money_as_read_out(self, trade: Any) -> bool:
        """The quote behind it still has the very figures that he read out."""
        quote = self.payments.get_quote(trade.quote_id) or {}
        same = all(quote.get(key) == getattr(trade, key) for key in ("kind", "gives", "gives_units", "gets", "gets_units", "amount_usd", "fee_usd"))
        return not quote or same and words.read_back(quote, trade.recipient_name) == trade.readback

    def _heads_up(self, quote: dict[str, Any], recipient: str) -> list[tuple[str, str]]:
        """What looks like a slip in a send, as for every transfer, and which of two ways to pay is the cheaper one."""
        if not is_money(quote) or quote["kind"] != SENDS:
            return [] if is_money(quote) else super()._heads_up(quote, recipient)
        from app import slips

        assert self.customer is not None
        who, much = str(self.customer["customer_id"]), quote["gives_units"] / one(quote["gives"])
        sent = [(whom, "USD" if (what, many) == (quote["gives"], round(much, 2)) else "", round(quote["amount_usd"], 2)) for whom, what, many in self.crm.sent_today(who)]
        found = slips.find(recipient, self.country_said(self.off_at) or quote["destination_name"], float(quote["amount_usd"]), "USD", self.crm.contacts(who), sent)
        about = (recipient, quote["corridor_id"], quote["gives"], quote["gives_units"], len(self.crm.sent_today(who)))
        new = [slip for slip in [*found, ("way", self._which_way(quote))] if (*about, slip[0]) not in self.warned]
        self.warned |= {(*about, which) for which, _ in new}
        return new

    def _which_way(self, quote: dict[str, Any]) -> str:
        """Out of the dollars it would be a transfer as the desk makes them. If they have enough for that as well, he says which one costs less."""
        dollars = self.payments.create_quote(quote["corridor_id"], quote["amount_usd"], self.quote_ttl_seconds)  # Nothing can be sent on this one: it isn't open.
        there = self.in_the_purse().get(USD, 0)
        if there < words.in_cents(dollars["amount_usd"]) + words.in_cents(dollars["fee_usd"]):
            return words.no_exchange_line(quote)
        return words.cheaper_line(quote, words.in_cents(dollars["fee_usd"]), str(dollars["receive_currency"]))

    # ---- What they hold ----

    def _holds(self) -> dict[str, Any]:
        """The sums in words, beside the dollars and the coins."""
        found = super()._holds()
        if not found:
            return found
        balances = found["balances"]
        foreign = {name(code): said(int(balances[code]), code) for code in HELD if balances.get(code)}
        return {**found, "balances": {what: value for what, value in balances.items() if what not in HELD}, "foreign_money": foreign or "none"}

    def in_the_purse(self) -> dict[str, int]:
        """In smallest units, the dollars too, for the caller alone."""
        if not self.verified or not self.customer or self.operator_note():
            return {}
        now = (self.crm.get_customer(self.customer["customer_id"]) or self.customer).get("balances") or {}
        return {code: purse.held(now, code) for code in ALL}

    def offer_for(self, code: str, needs: int) -> tuple[int, str] | None:
        """How much of it to buy first, and what he says, if their dollars would do. It's no less than the smallest exchange."""
        held = self.in_the_purse()
        there, price = held.get(code, 0), rates.between(USD, code)
        rest = max(needs - there, rates.takes(rates.LEAST_CENTS, price, code, USD))
        costs = rates.takes(rest, price, USD, code)
        if needs <= there or costs + rates.fee(costs) + 100 > held.get(USD, 0) or self._over_the_limit(costs / 100) is not None:
            return None
        us = among_dollars(code)
        have = f"You have {said(there, code)}." if there else f"You have no {name(code)} yet."
        return rest, f"{have} I can buy {said(rest, code)} with your {'US ' if us else ''}dollars first. Shall I set that up?"


class Money(MoneyRules):
    pass


class MoneyAndMetal(MoneyRules, MetalPolicy):
    pass


def engine(*args: Any, **more: Any) -> PolicyEngine:
    return (MoneyAndMetal if metals.ON else Money)(*args, **more)


# ---- Their words, held against what he has read out ----


def _marks(trade: Any) -> dict[str, str]:
    """What each mark can mean beside this trade. "Dollars" are the ones that are in it."""
    found = {f"x{code}": code for code in (trade.gives, trade.gets) if code}
    for family, mark in ((DOLLARS, "xDOLLARS"), (PESOS, "xPESOS")):
        inside = [code for code in (trade.gives, trade.gets) if code in FAMILIES[family]]
        if len(inside) == 1:
            found[mark] = inside[0]
    if "xDOLLARS" not in found:
        found["xDOLLARS"] = found["xUSD"] = USD  # The fee, between two others.
    return found


def _sums(trade: Any) -> dict[str, set[Decimal]]:
    """Every sum in the read-back, by its currency."""
    fee = Decimal(words.in_cents(trade.fee_usd)) / 100
    found: dict[str, set[Decimal]] = {USD: {fee}}
    for code, many in ((trade.gives, trade.gives_units), (trade.gets, trade.gets_units)):
        if code:
            found.setdefault(code, set()).add(Decimal(many) / one(code))
    if trade.gives == USD:
        found[USD].add(Decimal(trade.gives_units) / 100 + fee)
    elif trade.gets == USD:
        found[USD].add(Decimal(trade.gets_units) / 100 - fee)
    return found


def in_the_same_money(text: str, trade: Any) -> str:
    """Their words about a send, with its currency as dollars. Another currency is another send."""
    marks = _marks(trade)
    for each in ears.mentions(text):
        mark = text[: each.end].rpartition("x")[2]
        code = marks.get(f"x{mark}")
        fee = code == USD != trade.gives and each.number is not None and each.number == Decimal(words.in_cents(trade.fee_usd)) / 100
        if code != trade.gives and not fee:
            return f"{re.sub(ears.MARK, 'dollars', text)} instead of that"
    if (whole := ears._share(text)) is not None:
        if whole != 1 or not trade.all_of_it:
            return f"{text} instead of that"
        text = ears._ALL.sub(" ", text)
    text = re.sub(rf"\b(?:from|out of|with) my {ears.MARK}", " ", text)
    return re.sub(ears.MARK, "dollars", text)


_THE_EXCHANGE = re.compile(r"\b(?:go ahead and |please )?(?:exchange|change|convert|swap|trade|buy|sell|do) (?:it|that|them|this)(?: all)?\b|\b(?:do|make|confirm) the (?:exchange|swap|trade|change|deal)\b", re.IGNORECASE)


def yes_words(text: str, trade: Any) -> str:
    """A yes to this exchange, in the words that the rule for a transfer knows. One that names another sum or currency, or the other way round, stays none:
    "instead" is no word of a yes."""
    no, marks, sums = f"{text} instead", _marks(trade), _sums(trade)
    named = ears.mentions(text)
    if not ears.agrees(text) and (named or re.search(r"\d", text)):
        return no  # "Change 300 dollars into euros", once more. That's what people say when they think they weren't heard.
    part = ears._read(text, True, False, frozenset(), True) if named else None
    if part and (part.sends or part.rough or part.more or not _the_same_way(part, trade, marks)):
        return no
    for each in reversed(named):
        code = marks.get("x" + text[: each.end].rpartition("x")[2])
        if not code or each.number is not None and each.number not in sums.get(code, ()):
            return no
        lead = re.sub(r"(?:\b(?:into|to|for|in|from|with|of|my|the|all|and|at|fee|so)\s+)+$", "", text[: each.start], flags=re.IGNORECASE)
        text = f"{lead} {text[each.end :]}"
    if ears._share(text) is not None or ears._share(no) is not None:
        if (ears._share(no) or 0) != 1 or not trade.all_of_it:
            return no
        text = ears._ALL.sub(" ", text)
    if re.search(r"\bsend\b", text, re.IGNORECASE) or re.search(r"\bbuy\b", text, re.IGNORECASE) and trade.gives != USD or re.search(r"\bsell\b", text, re.IGNORECASE) and trade.gets != USD:
        return no
    text = _THE_EXCHANGE.sub("do it", text)
    return re.sub(r"\b(?:exchange|change|convert|swap)\b(?=\W*$)", "do it", text, flags=re.IGNORECASE)


def _the_same_way(part: ears.Part, trade: Any, marks: dict[str, str]) -> bool:
    as_code = lambda code: marks.get({DOLLARS: "xDOLLARS", PESOS: "xPESOS"}.get(code, f"x{code}"), code)  # noqa: E731
    gives, gets, loose = (as_code(code) if code else "" for code in (part.gives, part.gets, part.loose))
    return gives in ("", trade.gives) and gets in ("", trade.gets) and loose in ("", trade.gives, trade.gets, USD)


def ears_changed(raw: str, trade: Any, policy: MoneyRules) -> bool:
    """They have named another sum or currency, or the other way round. A question changes nothing."""
    heard = ears.hear(raw, at_work=True, theirs=frozenset(policy._their_numbers()))
    if heard.also or not heard.parts:
        return bool(heard.later)
    if trade.kind == EXCHANGE and all(part.sends and part.it and not part.gives for part in heard.parts):
        return False  # "Send them to Priya", before they are changed. That comes after it, and changes nothing here.
    marks, sums = _marks(trade), _sums(trade)
    for part in heard.parts:
        if part.rough or part.more or part.times or part.turn or part.other or part.sends != (trade.kind == SENDS) and (part.sends or part.verb):
            return True
        if not _the_same_way(part, trade, marks) or trade.kind == SENDS and part.loose and marks.get(f"x{part.loose}") != trade.gives:
            return True
        if part.share is not None and not (part.share == 1 and trade.all_of_it) and not (policy.money.kind == trade.kind and policy.money.share == part.share):  # "Yes, half of them", of half their pounds.
            return True
        if part.number is not None:
            code = marks.get({DOLLARS: "xDOLLARS", PESOS: "xPESOS"}.get(part.of_code, f"x{part.of_code}")) if part.of_code else ""
            likely = sums.get(code, set()) if code else set().union(*sums.values()) if not part.of_code else set()
            if part.number not in likely:
                return True
    return bool(heard.later)


def odd_number(text: str, trade: Any, theirs: set[str]) -> bool:
    """A number in it that he hasn't said. In doubt it's another amount, and he reads it out again."""
    from app import hearing
    from app.numbers import extract_numbers

    known = {float(number) for many in _sums(trade).values() for number in many}
    rate = re.match(r"[\d,.]+", trade.price_said or "0")
    known |= {round(number) for number in known} | {float(rate[0].replace(",", "")) if rate else 0.0}
    for number in extract_numbers(hearing.without_references(re.sub(ears.MARK, " ", text))):
        if f"{number:g}" not in theirs and number >= 1 and not any(abs(number - one_) < 0.006 for one_ in known):
            return True
    return False


def names_it(raw: str, trade: Any, policy: MoneyRules) -> bool:
    """They have said this very trade, or its sum, and nothing against it."""
    heard = ears.hear(raw, at_work=True)
    return bool(heard.parts) and not heard.question and any(part.number is not None or part.gives or part.gets for part in heard.parts) and not ears_changed(raw, trade, policy)


def _of(quote: dict[str, Any]) -> PreparedMoney:
    """A quote, to be compared like a trade that was read out."""
    facts = {key: quote[key] for key in (*FACTS, *UNITS)}
    return PreparedMoney("", quote["quote_id"], quote["amount_usd"], USD, quote["receive_currency"], quote["fee_usd"], "", "", quote["destination_name"], "", 0, quote["corridor_id"], kind=quote["kind"], **facts)


def _amounts(gives: str, out: int, gets: str = "", back: int = 0) -> dict[str, Any]:
    us = among_dollars(gives, gets)
    return {"gives_amount": out / one(gives), "gives_said": said(out, gives, us), "gets_amount": back / one(gets) if gets else 0.0, "gets_said": said(back, gets, us) if gets else ""}


def _facts(trade: Any) -> dict[str, Any]:
    return {key: getattr(trade, key) for key in ("kind", *FACTS, "amount_usd", "fee_usd", "recipient_name", "destination_name")}


