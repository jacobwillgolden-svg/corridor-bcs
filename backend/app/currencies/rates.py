"""What each currency is worth now, and every sum with it.

The rates are the desk's own (`ticker.py`), so an exchange and a transfer never differ: one real rate a day where there is one, with small made-up moves in
between, and a made-up one that is named so where there isn't. Mexican pesos are the exception, because the desk pays out in every other one of them. Their
rate comes from the same service, and is looked after in here.

What is rounded goes against the caller, and never by a whole smallest unit: what they get is rounded down, and what they pay is rounded up.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction

from app import ticker
from app.currencies.money import MXN, USD, one
from app.market import REFRESH_SECONDS, MarketRates, RateRecord, _price

PESO_SEED = 18.0  # Made up and round, as the desk's other demo rates are.
PESO_SANE = (8.0, 60.0)  # Outside of these it's a mistake of theirs, or another unit.
FEE_BPS = 50  # Half a percent, as for coins. Named in dollars, before the yes.
LEAST_CENTS = 1_000


class PesoRates(MarketRates):
    """Mexican pesos for a dollar, once a day, from the service that has the other rates."""

    def refresh_if_due(self, code: str | None = None) -> None:
        if not self._is_enabled():
            return
        today = datetime.fromtimestamp(self._clock.now(), timezone.utc).date()
        day = today - timedelta(days=max(0, today.weekday() - 4))  # Friday's at a weekend, when no bank sets any.
        params = {"quotes": MXN, **({"date": day.isoformat()} if day < today else {})}
        self._fetch("currencies", REFRESH_SECONDS, params, lambda rows: self._take(rows, day))

    def _take(self, rows: list[dict], until: date) -> None:
        fresh: dict[str, RateRecord] = {}
        for row in rows:
            rate = _price(MXN, row.get("rate"))
            try:
                day = date.fromisoformat(str(row.get("date")))
            except ValueError:
                continue
            if (row.get("base"), row.get("quote")) != (USD, MXN) or not rate or not PESO_SANE[0] <= rate <= PESO_SANE[1] or not 0 <= (until - day).days <= 10:
                continue
            if MXN not in fresh or day.isoformat() >= fresh[MXN].as_of:
                fresh[MXN] = RateRecord(rate, day.isoformat())
        self._update((MXN,), fresh)


def _peso_ticker() -> ticker.Ticker:
    spec = ticker._make_spec(MXN, "currency", f"{MXN}/USD", PESO_SEED, 75, 0.01, 0.0015, 0.08)
    return ticker.Ticker(market=PesoRates(), specs={MXN: spec})


_PESOS: ticker.Ticker | None = None
_LOCK = threading.Lock()


def pesos() -> ticker.Ticker:
    global _PESOS
    with _LOCK:
        _PESOS = _PESOS or _peso_ticker()
        return _PESOS


def refresh() -> None:
    """Asks for what is due, and waits a moment for it. Never while anybody holds the lock of a call."""
    asking = [threading.Thread(target=each.refresh, name="currencies", daemon=True) for each in (ticker.get_ticker(), pesos())]
    for each in asking:
        each.start()
    for each in asking:
        each.join()  # Each of them waits for a second at most.


# ---- One price ----


@dataclass(frozen=True)
class Price:
    """So many `of` for one `per`. It's said like that, and reckoned with like that, so that anybody can do the sum."""

    number: Decimal
    of: str
    per: str
    source: str
    as_of: str
    for_a_dollar: tuple[tuple[str, Decimal], ...] = ()  # Both rates that it's made of, from the same moment.


def _entry(code: str) -> tuple[Decimal, str, str]:
    """How many for a dollar, whose rate that is, and of which day."""
    if code == USD:
        return Decimal(1), "", ""
    found = (pesos() if code == MXN else ticker.get_ticker()).quote(code)
    return Decimal(str(found["mid"])), str(found["source"]), str(found["as_of"])[:10]


def between(gives: str, gets: str) -> Price:
    """The one price of an exchange. With dollars it's the desk's rate as it is. Between two others it's made of both rates of this moment, so many of the
    weaker for one of the stronger, and to as many places as the desk's rates have."""
    (give, *_), (get, *_) = rows = _entry(gives), _entry(gets)
    sources, days = {row[1] for row in rows} - {""}, sorted({row[2] for row in rows} - {""})
    source = next((one_ for one_ in ("simulated", "last", "live") if one_ in sources), "simulated")
    if USD in (gives, gets):
        return Price(give * get, gets if gives == USD else gives, USD, source, days[0], ((gives, give), (gets, get)))
    weak_goes = give >= get
    exact = Fraction(give) / Fraction(get) if weak_goes else Fraction(get) / Fraction(give)
    number = _to_places(exact, 2 if exact >= 1000 else 4, up=weak_goes)
    return Price(number, *((gives, gets) if weak_goes else (gets, gives)), source, days[0], ((gives, give), (gets, get)))


def _to_places(exact: Fraction, many: int, up: bool) -> Decimal:
    scaled = exact * 10**many
    whole = -((-scaled.numerator) // scaled.denominator) if up else scaled.numerator // scaled.denominator
    return Decimal(whole).scaleb(-many)


def _whole(exact: Fraction, up: bool) -> int:
    return -((-exact.numerator) // exact.denominator) if up else exact.numerator // exact.denominator


def _turned(many: int, price: Price, from_code: str, to_code: str, up: bool) -> int:
    of_one = Fraction(many, one(from_code))
    exact = of_one * Fraction(price.number) if to_code == price.of else of_one / Fraction(price.number)
    return _whole(exact * one(to_code), up)


def brings(many: int, price: Price, gives: str, gets: str) -> int:
    """What so much of the one brings of the other."""
    return _turned(many, price, gives, gets, up=False)


def takes(many: int, price: Price, gives: str, gets: str) -> int:
    """What has to go out so that so much comes in."""
    return _turned(many, price, gets, gives, up=True)


def in_dollars(many: int, code: str, price: Price) -> int:
    """What it counts for at the limits, in cents, by the rate that is quoted."""
    return many if code == USD else _whole(Fraction(many, one(code)) / Fraction(dict(price.for_a_dollar)[code]) * 100, up=True)


def fee(cents: int) -> int:
    """Up to the next cent."""
    return -(-cents * FEE_BPS // 10_000)


def out_of(total: int) -> int:
    """The most that can be changed for so much with the fee in it. "Change all my dollars into euros.\""""
    amount = total * 10_000 // (10_000 + FEE_BPS) + 1
    while amount > 0 and amount + fee(amount) > total:
        amount -= 1
    return amount


def figure(number: Decimal) -> str:
    """0.86 and 4,120: no zeros that say nothing."""
    return f"{number:,.4f}".rstrip("0").rstrip(".")

