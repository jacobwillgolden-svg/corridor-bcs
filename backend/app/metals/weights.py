"""Weights in whole numbers. One of ours is a ten-billionth of a gram, because a troy ounce is 31.1034768 grams: like this a thousandth of an
ounce is a whole number of them too, and nothing is ever rounded away between grams and ounces."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

GRAM = 10_000_000_000
KILO = 1000 * GRAM
OUNCE = 311_034_768_000  # Troy: 31.1034768 g. The kitchen's ounce has 28.35, and nobody weighs metal with it.
UNITS = {"g": GRAM, "kg": KILO, "oz": OUNCE}
STEP = {"g": GRAM // 1000, "kg": GRAM, "oz": OUNCE // 1000}  # The least that is weighed: a thousandth, so that he can say it. Of a kilogram it's a gram.
MOST = 1_000_000 * KILO  # More than there is on any scale.
NAMES = {"g": ("gram", "grams"), "kg": ("kilogram", "kilograms"), "oz": ("troy ounce", "troy ounces")}
A_UNIT = {"g": "a gram", "kg": "a kilogram", "oz": "an ounce"}
_PARTS = {Decimal("0.5"): "half", Decimal("0.25"): "a quarter of", Decimal("0.75"): "three quarters of"}


def number(value: object) -> Decimal | None:
    """A figure from a tool call or from their words: finite, and nothing but a figure."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        found = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        return None
    return found if found.is_finite() else None


TOP = Decimal(10) ** 12  # No figure is taken for more than this. Four hundred digits are a joke, or a try to break him.


def capped(amount: Decimal) -> Decimal:
    return max(-TOP, min(TOP, amount))


def to_a_thousandth(amount: Decimal) -> Decimal:
    return capped(amount).quantize(Decimal("0.001"), ROUND_HALF_UP)


def weigh(amount: Decimal, unit: str) -> int | None:
    """So many of a unit. None: nothing, less than nothing, finer than he weighs, or more than any scale takes."""
    if unit not in UNITS or not 0 < amount < TOP:
        return None
    exact = amount * UNITS[unit]
    weight = int(exact)
    if exact != weight or weight % STEP[unit] or weight > MOST:
        return None
    return weight


def in_unit(weight: int, unit: str) -> Decimal:
    """To a thousandth."""
    return (Decimal(weight) / UNITS[unit]).quantize(Decimal("0.001"), ROUND_HALF_UP)


def is_exact(weight: int, unit: str) -> bool:
    return weight % STEP[unit] == 0


def figure(weight: int, unit: str) -> str:
    """1,250 and 4.318: no zeros that say nothing."""
    text = f"{in_unit(weight, unit):,.3f}"
    return text.rstrip("0").rstrip(".")


def said(weight: int, unit: str) -> str:
    """"10 grams", "half a troy ounce", "2.5 troy ounces"."""
    one, many = NAMES[unit]
    amount = in_unit(weight, unit)
    if amount in _PARTS:
        return f"{_PARTS[amount]} a {one}"
    return f"{figure(weight, unit)} {one if amount == 1 else many}"


def best_unit(weight: int, liked: str = "") -> str:
    """The unit he says a holding in: the one they last used, if it can be said in that, or the one that it comes out even in."""
    for unit in (liked, "g", "oz"):
        if unit and unit != "kg" and is_exact(weight, unit):
            return unit
    return "g"
