"""Who holds how much gold and silver, what they usually trade, and the limits that metal has beside those of the account.

The weight stands beside the dollars, in whole numbers (`weights.py`), so a trade moves both in one step or neither. So does what has been traded today.
"""

from __future__ import annotations

from typing import Any

from app.metals import BUY, GOLD, METALS, SILVER, TODAY
from app.metals.weights import GRAM, OUNCE

HOLDINGS: dict[str, dict[str, int]] = {
    "CUST-1001": {GOLD: 20 * GRAM, SILVER: 10 * OUNCE},
    "CUST-1002": {GOLD: 5 * GRAM, SILVER: 100 * GRAM},
    "CUST-1003": {GOLD: 1 * OUNCE, SILVER: 0},
    "CUST-1004": {GOLD: 0, SILVER: 0},  # Nothing yet.
}
USUAL: dict[str, dict[str, tuple[int, str]]] = {  # What they mostly trade at a time. A weight far away from it is pointed out once.
    "CUST-1001": {GOLD: (5 * GRAM, "g"), SILVER: (2 * OUNCE, "oz")},
}
FAR_MORE, FAR_LESS = 5, 10  # Times. Grams said and ounces meant is thirty times.

# Metal has limits of its own, and what is traded counts for the account's as well. The lower one stops it.
MOST_A_TRADE = 250_000  # Cents.
MOST_A_DAY = 400_000


def fill(customers: dict[str, dict[str, Any]]) -> None:
    for who, customer in customers.items():
        if customer.get("balances") is not None:
            held = HOLDINGS.get(who, {})
            customer["balances"] = {**customer["balances"], **{metal: held.get(metal, 0) for metal in METALS}, TODAY: 0}


def held(balances: dict[str, Any], metal: str) -> int:
    return int(balances.get(metal, 0))


def changes(quote: dict[str, Any]) -> dict[str, float]:
    """What a trade does to the account: the dollars with the fee, the weight, and today's count."""
    usd, charge, weight = float(quote["amount_usd"]), float(quote["fee_usd"]), int(quote["weight"])
    today = {TODAY: round(usd * 100)}
    if quote["kind"] == BUY:
        return {"USD": -round(usd + charge, 2), quote["metal"]: weight, **today}
    return {"USD": round(usd - charge, 2), quote["metal"]: -weight, **today}
