"""Who holds how much, and what a trade does to it.

The amounts stand beside the dollars, in whole numbers of the smallest unit (`money.py`), so both sides of a trade move in one step or neither.
"""

from __future__ import annotations

from typing import Any

from app.currencies.money import CHF, COP, CAD, EUR, GBP, HELD, ILS, MXN, USD

HOLDINGS: dict[str, dict[str, int]] = {
    "CUST-1001": {EUR: 640_00, GBP: 180_00, MXN: 1_850_00},
    "CUST-1002": {ILS: 400_00},
    "CUST-1003": {CHF: 100_00},
    "CUST-1004": {CAD: 80_00, COP: 300_000},  # With Canadian dollars beside the American ones, "dollars" can be either.
}


def fill(customers: dict[str, dict[str, Any]]) -> None:
    for who, customer in customers.items():
        if customer.get("balances") is not None:
            customer["balances"] = {**customer["balances"], **{code: HOLDINGS.get(who, {}).get(code, 0) for code in HELD}}


def held(balances: dict[str, Any], code: str) -> int:
    """In smallest units, the dollars too."""
    return round(float(balances.get(code, 0.0)) * 100) if code == USD else int(balances.get(code, 0))


def changes(quote: dict[str, Any]) -> dict[str, float]:
    """What goes out and what comes in. Dollars are kept in dollars and cents, everything else in smallest units."""
    found: dict[str, float] = {}
    for code, many in ((quote["gives"], -int(quote["gives_units"])), (quote["gets"], int(quote["gets_units"])), (USD, -round(float(quote["fee_usd"]) * 100))):
        if code == USD:
            found[USD] = round(found.get(USD, 0.0) + many / 100, 2)
        elif code:
            found[code] = many
    return found
