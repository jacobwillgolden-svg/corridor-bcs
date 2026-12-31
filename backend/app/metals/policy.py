"""The money rules, with gold and silver. A trade goes through the gates of a transfer, in the same order and by the same code: who is calling, the
amount against the limits, a price that still holds, the balance, the read-back heard to its end, a clear yes, and never twice.

What differs is in here: the quote by weight, the limits that metal has of its own, and which words change a trade or say yes to it.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any
from uuid import uuid4

from app import coins
from app.metals import BUY, FACTS, KINDS, METALS, NAMES, TODAY, ears, is_metal, prices, vault, weights, words
from app.metals.desk import Desk, about_something_else
from app.policy import PolicyEngine, PolicyResult, PreparedTransfer, clear_yes

NO_KIND = "say whether it is buy or sell"
NO_METAL = "unsupported metal; there is only gold and silver"
NO_AMOUNT = "the amount must be a weight of at most three decimals, or dollars"
TOO_SMALL = f"under the smallest trade, ${prices.LEAST_CENTS // 100}"
NOTHING_THERE = "there is nothing to sell"


@dataclass
class PreparedMetal(PreparedTransfer):
    """What was read out. It goes to nobody, so there's no name in it."""

    metal: str = ""
    weight: int = 0  # In whole numbers, as in `weights`.
    unit: str = ""
    price_usd: float = 0.0  # For one of that unit.
    total_usd: float = 0.0  # What they pay in all, or get.
    all_of_it: bool = False
    weight_said: str = ""
    metal_name: str = ""


class MetalPolicy(PolicyEngine):
    def __init__(self, *args: Any, **more: Any) -> None:
        super().__init__(*args, **more)
        self.metal = Desk()
        self.overheard = ""
        self.not_ours = False  # "Sell half", of the pounds they have just asked about.
        self.traded: dict[str, tuple[int, str]] = {}  # On this call: the last weight of each, and its unit.

    # ---- What the caller says ----

    def record_caller_turn(self, text: str) -> None:
        raw, self.overheard = self.overheard or text, ""
        since, trade = self.known_since, self._open_trade()
        self.metal.hear("" if self.not_ours else text, "" if self.not_ours else raw, self.line, self._their_numbers(), waiting=bool(self.prepared) and is_metal(self.prepared), elsewhere=self.about in ("coins", "dollars", "money"), known=self.verified)
        super().record_caller_turn(text)
        if self.known_since != since:
            self.metal.hear(text, raw, "", set(), known=False)  # What the last one wanted isn't theirs.
        if self.about == "metal":
            self.domestic = False
        changed = self.metal.changed and not self.metal.heard.question and trade and ears.changes(text, trade, frozenset(self._their_numbers()))
        if changed and self._open_trade():
            self.discard_quotes()  # Another weight, unit or metal, or the other way round: what was read out before counts no more.

    def _somebody_else(self) -> None:
        super()._somebody_else()
        self.metal, self.traded = Desk(), {}

    def _open_trade(self) -> Any:
        if self.prepared and is_metal(self.prepared):
            return self.prepared
        quote = self.current_quote or {}
        return _of(quote) if is_metal(quote) else None

    def _hear_what_is_sent(self, text: str, line: str, country: str) -> None:
        """"Put 500 dollars into gold" sends no dollars. While a trade is open, a sum belongs to it, unless they ask to send something."""
        if about_something_else(text) != "wants" and (self.metal.heard.of_metal or self.metal.at_hand or self._open_trade()):
            self.about = "metal"
        else:
            super()._hear_what_is_sent(text, line, country)

    # ---- The quote ----

    def quote_metal(self, kind: str, metal: str, weight: int | None = None, unit: str = "", cents: int | None = None, share: Fraction | None = None) -> PolicyResult:
        """A weight, a sum in dollars, or a share of what they hold (of their dollars, when they buy)."""
        about = {"kind": kind, "metal": metal, "metal_name": NAMES.get(metal, "")}
        if kind not in KINDS:
            return PolicyResult(False, NO_KIND, stage=self.stage)
        if metal not in METALS:
            return PolicyResult(False, NO_METAL, stage=self.stage)
        unit = unit if unit in weights.UNITS else self.traded.get(metal, (0, "g"))[1]
        price = prices.a_unit(metal, unit, found := prices.get_prices().quote(metal))
        everything, by_share = False, share is not None
        if share is not None:
            if not self.verified or not self.customer:
                self.asked_for = {**about, "share": str(share), "worth": 0.0}
                self.stage = "verification"
                return PolicyResult(False, "unverified caller", data=about, stage=self.stage)
            weight, cents, unit, everything = self._share_of(kind, metal, share, unit)
            price = prices.a_unit(metal, unit, found)
            if not weight and not cents:
                return PolicyResult(False, NOTHING_THERE if kind != BUY else "not enough in the account", data={**about, "short_of": metal if kind != BUY else "USD", **self._holds()}, stage=self.stage)
        if weight is not None and weight > 0:
            worth = prices.worth(weight, unit, price)
        elif cents is not None and cents > 0:
            worth, step = cents, weights.STEP[unit]
            exact = cents * weights.UNITS[unit]
            weight = exact // price // step * step if kind == BUY else -(-exact // price // step) * step  # Never more metal than the dollars are worth.
        else:
            return PolicyResult(False, NO_AMOUNT, data=about, stage=self.stage)
        about |= {"weight": weight, "weight_said": weights.said(weight, unit), "unit": unit}
        if worth < prices.LEAST_CENTS:
            return PolicyResult(False, TOO_SMALL, data=about, stage=self.stage)
        refused = self._before_a_price(worth / 100, {**{key: about[key] for key in ("metal", "metal_name", "weight_said")}}, kind)
        if refused:
            refused.data.update(about)
            return refused
        fee = prices.fee(worth)
        total = worth + fee if kind == BUY else worth - fee
        now = self.clock.now()
        quote = {
            "quote_id": f"Q-{uuid4().hex[:8].upper()}",
            "corridor_id": f"{coins.SWAP}:{kind}:{metal}",  # It goes to nobody, as a swap does, and the lists of payments leave out what begins so.
            "destination_name": "", "amount_usd": worth / 100, "send_currency": "USD", "receive_currency": "USD", "fee_usd": fee / 100,
            "receive_amount": worth / 100 if kind == BUY else total / 100, "eta_minutes": 0, "rate": price / 100,
            "rate_source": found["source"], "rate_as_of": found["as_of"], "created_at": now, "expires_at": now + self.quote_ttl_seconds,
            **about, "price_usd": price / 100, "price_said": f"{words.dollars(price)} {weights.A_UNIT[unit]}", "total_usd": total / 100, "all_of_it": everything, "by": "share" if by_share else "dollars" if cents is not None else "weight",
        }
        self.payments._quotes[quote["quote_id"]] = quote
        return self._quoted(dict(quote))

    def _share_of(self, kind: str, metal: str, share: Fraction, unit: str) -> tuple[int | None, int | None, str, bool]:
        assert self.customer is not None
        now = (self.crm.get_customer(self.customer["customer_id"]) or self.customer).get("balances") or {}
        if kind == BUY:  # "Put half my dollars into gold." With the fee in it, or there'd never be enough.
            return None, prices.out_of(int(round(float(now.get("USD", 0.0)) * 100) * share)), unit, False
        held = vault.held(now, metal)
        if share == 1:
            return held, None, weights.best_unit(held, self.traded.get(metal, (0, ""))[1]), True
        unit = weights.best_unit(held, self.traded.get(metal, (0, ""))[1])
        step = weights.STEP[unit]
        return int(held * share) // step * step, None, unit, False

    def _quoted(self, quote: dict[str, Any]) -> PolicyResult:
        found = super()._quoted(quote)
        if is_metal(quote):
            self.about = "metal"
        return found

    # ---- The same trade, or another one ----

    def _same_as_prepared(self, quote: dict[str, Any], sent: PreparedTransfer | None = None) -> bool:
        """The price may have moved since. How much metal it is, and which way it goes, is what they asked for."""
        sent = sent or self.prepared
        if not (is_metal(quote) or sent and is_metal(sent)):
            return super()._same_as_prepared(quote, sent)
        if not (sent and is_metal(sent)) or (quote.get("kind"), quote.get("metal")) != (sent.kind, sent.metal):
            return False
        return quote["weight"] == sent.weight

    def _clear_yes(self, turn: str) -> bool:
        if not self.prepared or not is_metal(self.prepared):
            return super()._clear_yes(turn)
        said, trade = ears.yes_words(turn, self.prepared), self.prepared
        return any(clear_yes(said, usd, trade.fee_usd, "", "") for usd in (trade.amount_usd, trade.total_usd))

    def _later_turn_changed_amount(self, later_turns: list[str]) -> bool:
        if not self.prepared or not is_metal(self.prepared):
            return super()._later_turn_changed_amount(later_turns)
        theirs = frozenset(self._their_numbers())
        return any(ears.changes(turn, self.prepared, theirs) or ears.odd_number(turn, self.prepared, theirs) for turn in later_turns)

    def _asked_for_another(self, turns: list[str], only: str = "") -> bool:
        """What they said last about the trade counts, also after the old one was read out again."""
        if not self.prepared or not is_metal(self.prepared):
            return super()._asked_for_another(turns, only)
        theirs = frozenset(self._their_numbers())
        for turn in reversed(turns):
            if ears.hear(turn, at_work=True, theirs=theirs).also:
                continue  # "Yes, and 5 ounces of silver." That's another one, and it doesn't change this one.
            if ears.changes(turn, self.prepared, theirs):
                return True
            if ears.names_it(turn, self.prepared):
                return False
        return False

    # ---- The gates that metal adds to ----

    def _limit_gate(self, amount_usd: float, kind: str = "") -> PolicyResult | None:
        """First what the account may move, then what may be traded in metal, each trade and each day."""
        refused = super()._limit_gate(amount_usd, kind)
        if refused or kind not in KINDS:
            return refused
        over = self._over_for_metal(amount_usd)
        if over is None:
            return None
        self.stage = "refused"
        return PolicyResult(False, "over limit", data={"kind": kind, "of_metal": True, **over}, stage=self.stage)

    def _over_for_metal(self, amount_usd: float) -> dict[str, Any] | None:
        assert self.customer is not None
        now = self.crm.get_customer(self.customer["customer_id"]) or self.customer
        amount = round(amount_usd * 100) if amount_usd < 1e12 else vault.MOST_A_DAY + 1
        if amount > vault.MOST_A_TRADE:
            return {}
        return {"today": True} if amount + int((now.get("balances") or {}).get(TODAY, 0)) > vault.MOST_A_DAY else None

    def _what_they_asked_for(self, asked: dict[str, Any]) -> dict[str, Any]:
        found = super()._what_they_asked_for(asked)
        if asked.get("kind") in KINDS and "over_limit" not in found and (over := self._over_for_metal(asked["worth"])) is not None:
            return {**found, "over_limit": True, **over}
        return found

    def left_of_metal(self) -> int:
        """In cents, for today."""
        assert self.customer is not None
        now = self.crm.get_customer(self.customer["customer_id"]) or self.customer
        return min(max(0, vault.MOST_A_DAY - int((now.get("balances") or {}).get(TODAY, 0))), round(float(now["daily_remaining_usd"]) * 100))

    def _heads_up(self, quote: dict[str, Any], recipient: str) -> list[tuple[str, str]]:
        if not is_metal(quote):
            return super()._heads_up(quote, recipient)
        about = (quote["kind"], quote["metal"], quote["weight"])
        line = self._far_off(quote)
        if not line or (*about, "weight") in self.warned:
            return []
        self.warned.add((*about, "weight"))
        return [("weight", line)]

    def _far_off(self, quote: dict[str, Any]) -> str:
        """Grams said and ounces meant: thirty times too much, or too little. Selling all of it is no slip."""
        assert self.customer is not None
        metal, weight = quote["metal"], quote["weight"]
        usual = vault.USUAL.get(str(self.customer["customer_id"]), {}).get(metal) or self.traded.get(metal)
        far_less = usual and quote["by"] == "weight" and weight * vault.FAR_LESS <= usual[0]  # Fifty dollars are fifty dollars, whatever they weigh.
        if quote["by"] == "share" or not usual or not far_less and weight < usual[0] * vault.FAR_MORE:
            return ""
        in_grams = f", which is {weights.said(weight, 'g')}" if quote["unit"] != "g" else ""
        return f"Check the weight: this is {weights.said(weight, quote['unit'])}{in_grams}, and you mostly trade about {weights.said(*usual)} of {NAMES[metal]} at a time."

    # ---- The read-back and the yes ----

    def prepare_transfer(self, quote_id: str, *args: Any, **more: Any) -> PolicyResult:
        quote = self.payments.get_quote(str(quote_id).strip()) or {}
        found = super().prepare_transfer(quote_id, *args, **more)
        if not is_metal(quote):
            return found
        found.data.update({key: quote[key] for key in ("kind", *FACTS) if key in quote})
        if found.allowed and self.prepared:
            facts = {key: quote[key] for key in ("metal", "weight", "unit", "price_usd", "total_usd", "all_of_it", "weight_said", "metal_name")}
            self.prepared = PreparedMetal(**{**vars(self.prepared), **facts})
        return found

    def confirm_transfer(self, transfer_id: str, *args: Any, **more: Any) -> PolicyResult:
        trade = self.prepared if self.prepared and is_metal(self.prepared) else None
        if trade and not self._as_read_out(trade):
            return PolicyResult(False, "changed amount after the read-back", data=_facts(trade), stage=self.stage)
        found = super().confirm_transfer(transfer_id, *args, **more)
        if trade:
            found.data.update({key: value for key, value in _facts(trade).items() if key not in found.data})
            if found.allowed and not found.data.get("idempotent"):
                self.traded[trade.metal] = (trade.weight, trade.unit)
                wish = self.metal
                much = (wish.number, wish.unit, wish.cents) if wish.number or wish.cents else (weights.in_unit(trade.weight, trade.unit), trade.unit, None)
                self.metal.done(trade.kind, trade.metal, much)
        return found

    def _as_read_out(self, trade: PreparedMetal) -> bool:
        """The quote behind it still has the very figures that he read out."""
        quote = self.payments.get_quote(trade.quote_id) or {}
        same = all(quote.get(key) == getattr(trade, key) for key in ("kind", "metal", "weight", "unit", "price_usd", "amount_usd", "fee_usd", "total_usd"))
        return not quote or same and words.read_back(quote) == trade.readback

    # ---- What they hold ----

    def _holds(self) -> dict[str, Any]:
        """The weights in words, beside the dollars and the coins."""
        found = super()._holds()
        if not found:
            return found
        balances = found["balances"]
        liked = {metal: unit for metal, (_, unit) in self.traded.items()}
        metal = {NAMES[one]: weights.said(balances.get(one, 0), weights.best_unit(balances.get(one, 0), liked.get(one, ""))) if balances.get(one) else "none" for one in METALS}
        return {**found, "balances": {what: value for what, value in balances.items() if what not in (*METALS, TODAY)}, "gold_and_silver": metal}

    def in_the_vault(self) -> dict[str, int]:
        """In whole numbers, for the caller alone."""
        if not self.verified or not self.customer or self.operator_note():
            return {}
        now = (self.crm.get_customer(self.customer["customer_id"]) or self.customer).get("balances") or {}
        return {metal: vault.held(now, metal) for metal in METALS}


def _of(quote: dict[str, Any]) -> PreparedMetal:
    """A quote, to be compared like a trade that was read out."""
    return PreparedMetal(
        "", quote["quote_id"], quote["amount_usd"], "USD", "USD", quote["fee_usd"], "", "", "", "", 0, quote["corridor_id"], kind=quote["kind"], metal=quote["metal"], weight=quote["weight"],
        unit=quote["unit"], price_usd=quote["price_usd"], total_usd=quote["total_usd"], all_of_it=quote["all_of_it"], weight_said=quote["weight_said"], metal_name=quote["metal_name"],
    )


def _facts(trade: PreparedMetal) -> dict[str, Any]:
    return {key: getattr(trade, key) for key in ("kind", "metal", "metal_name", "weight", "weight_said", "unit", "price_usd", "total_usd", "all_of_it", "amount_usd", "fee_usd")}


