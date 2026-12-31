"""What gold and silver are worth now, in whole cents for a troy ounce.

One price a day comes from Frankfurter, the service that has our other rates, and without a key. Between two of them the price moves a little,
as the other rates here do, and that is made up. Without the service it's all made up, around a fixed price with a date on it, and marked so.
"""

from __future__ import annotations

import math
import random
import threading
from datetime import date, datetime, timezone
from typing import Any

from app.clock import Clock, SystemClock
from app.market import REFRESH_SECONDS, MarketRates, RateRecord
from app.metals import GOLD, METALS, SILVER
from app.metals.weights import OUNCE, UNITS

REFERENCE = {GOLD: 360_000, SILVER: 4_200}  # Cents for a troy ounce: round figures, close to the market of that day.
REFERENCE_DAY = "2026-12-29"
SANE = {GOLD: (50_000, 5_000_000), SILVER: (500, 200_000)}  # Outside of these it's a mistake of theirs, or another unit.
OLDEST_DAYS = 10  # A price from before that isn't today's any more, whatever a holiday does.
FEE_BPS = 50  # As for a swap of coins. Named in dollars, before the yes.
LEAST_CENTS = 1_000

STEP_SECONDS = 20.0
MOST_STEPS = 5_000
_MOVES = {True: (0.0025, 0.0004, 0.12), False: (0.01, 0.0015, 0.08)}  # Around a real price, and around ours: how far, how much at once, and how it comes back.
WAIT_SECONDS = 1.0  # So long an answer waits for a fresh price, once an hour.


def cents(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    return math.floor(amount * 100 + 0.5) if math.isfinite(amount) and 0 < amount < 1e9 else None


class MetalRates(MarketRates):
    """Dollars for one troy ounce. The other way round, ounces for a dollar, the service gives five figures, and that would be a dollar out."""

    def refresh_if_due(self, code: str | None = None) -> None:
        if not self._is_enabled():
            return
        today = datetime.fromtimestamp(self._clock.now(), timezone.utc).date()
        for metal in METALS if code is None else (code,):
            self._fetch(metal, REFRESH_SECONDS, {"base": metal, "quotes": "USD"}, lambda rows, metal=metal: self._take(metal, rows, today))

    def _take(self, metal: str, rows: list[dict], today: date) -> None:
        fresh: dict[str, RateRecord] = {}
        for row in rows:
            price = cents(row.get("rate"))
            try:
                day = date.fromisoformat(str(row.get("date")))
            except ValueError:
                continue
            low, high = SANE[metal]
            if (row.get("base"), row.get("quote")) != (metal, "USD") or not price or not low <= price <= high or not 0 <= (today - day).days <= OLDEST_DAYS:
                continue
            if metal not in fresh or day.isoformat() >= fresh[metal].as_of:
                fresh[metal] = RateRecord(price, day.isoformat())
        self._update((metal,), fresh)

    def record(self, metal: str) -> dict[str, Any] | None:
        found = self.all_rate_metas().get(metal)
        if not found:
            return None
        today = datetime.fromtimestamp(self._clock.now(), timezone.utc).date()
        return found if (today - date.fromisoformat(found["as_of"])).days <= OLDEST_DAYS else None


class MetalPrices:
    """A walk within narrow bounds around the last real price, or around ours."""

    def __init__(self, clock: Clock | None = None, rates: MetalRates | None = None, seed: int = 20261229) -> None:
        self._clock = clock or SystemClock()
        self._rates = rates or MetalRates(clock=self._clock)
        self._lock = threading.Lock()
        self._started = self._clock.now()
        self._steps = 0
        self._random = random.Random(seed)
        self._apart = dict.fromkeys(METALS, 0.0)  # How far each is from its anchor now, as a share of it.

    def refresh(self) -> None:
        """Asks for what is due, and waits a moment for it. Never while anybody holds the lock of a call."""
        asking = threading.Thread(target=self._rates.refresh_if_due, name="metal-prices", daemon=True)
        asking.start()
        asking.join(WAIT_SECONDS)

    def _walk(self, real: dict[str, bool]) -> None:
        due = int(max(0.0, self._clock.now() - self._started) // STEP_SECONDS)
        for _ in range(min(due - self._steps, MOST_STEPS)):
            for metal in METALS:
                far, step, back = _MOVES[real[metal]]
                moved = self._apart[metal] * (1 - back) + self._random.uniform(-step, step)
                self._apart[metal] = min(far, max(-far, moved))
        self._steps = max(due, self._steps)

    def quote(self, metal: str) -> dict[str, Any]:
        records = {one: self._rates.record(one) for one in METALS}
        with self._lock:
            self._walk({one: bool(record) for one, record in records.items()})
            record, apart = records[metal], self._apart[metal]
            far = _MOVES[bool(record)][0]
        anchor = int(record["rate"]) if record else REFERENCE[metal]
        return {
            "cents": round(anchor * (1 + min(far, max(-far, apart)))),
            "source": record["source"] if record else "simulated",
            "provider": record["provider"] if record else "simulator",
            "as_of": record["as_of"] if record else REFERENCE_DAY,
        }


_PRICES: MetalPrices | None = None


def get_prices() -> MetalPrices:
    global _PRICES
    if _PRICES is None:
        _PRICES = MetalPrices()
    return _PRICES


def _half_up(top: int, bottom: int) -> int:
    return (2 * top + bottom) // (2 * bottom)


def a_unit(metal: str, unit: str, found: dict[str, Any] | None = None) -> int:
    """Whole cents for a gram, a kilogram or an ounce. What he says is what is reckoned with, so that they can do the sum themselves."""
    ounce = int((found or get_prices().quote(metal))["cents"])
    return _half_up(ounce * UNITS[unit], OUNCE)


def worth(weight: int, unit: str, price: int) -> int:
    return _half_up(weight * price, UNITS[unit])


def fee(amount: int) -> int:
    return _half_up(amount * FEE_BPS, 10_000)


def out_of(total: int) -> int:
    """The most that can be bought for so much with the fee in it. "Put all my dollars into gold.\""""
    amount = total * 10_000 // (10_000 + FEE_BPS) + 1
    while amount > 0 and amount + fee(amount) > total:
        amount -= 1
    return amount
