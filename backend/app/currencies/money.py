"""The nine currencies that a caller can hold beside dollars, what each is called, and amounts in whole numbers of the smallest unit."""

from __future__ import annotations

from decimal import Decimal

USD, EUR, GBP, ILS, CHF, MXN, COP, INR, CAD, AUD = "USD", "EUR", "GBP", "ILS", "CHF", "MXN", "COP", "INR", "CAD", "AUD"
HELD = (EUR, GBP, ILS, CHF, MXN, COP, INR, CAD, AUD)
ALL = (USD, *HELD)
NAMES = {
    USD: ("dollar", "dollars"), EUR: ("euro", "euros"), GBP: ("pound", "pounds"), ILS: ("shekel", "shekels"), CHF: ("Swiss franc", "Swiss francs"), MXN: ("Mexican peso", "Mexican pesos"),
    COP: ("Colombian peso", "Colombian pesos"), INR: ("Indian rupee", "Indian rupees"), CAD: ("Canadian dollar", "Canadian dollars"), AUD: ("Australian dollar", "Australian dollars"),
}
US = ("US dollar", "US dollars")  # Beside Canadian or Australian ones.
WHOLE = {COP}  # Nobody pays with a hundredth of a Colombian peso. All the others have two places.
DOLLARS, PESOS = "dollars", "pesos"  # Said alone, each may be one of several.
FAMILIES = {DOLLARS: (USD, CAD, AUD), PESOS: (MXN, COP)}
WHICH = {USD: "US", CAD: "Canadian", AUD: "Australian", MXN: "Mexican", COP: "Colombian"}

MOST = 10**15  # In smallest units. Four hundred digits are a joke, or a try to break him.


def places(code: str) -> int:
    return 0 if code in WHOLE else 2


def one(code: str) -> int:
    """So many of the smallest unit are one of it."""
    return 10 ** places(code)


def units(amount: Decimal, code: str) -> int | None:
    """None: nothing, less than nothing, or finer than there is. More than there is anywhere is MOST, which is over every limit."""
    if amount <= 0:
        return None
    exact = min(amount, Decimal(MOST)) * one(code)
    return min(int(exact), MOST) if exact == int(exact) else None


def family(code: str) -> str:
    return next((name for name, members in FAMILIES.items() if code == name or code in members), "")


def figure(many: int, code: str) -> str:
    """1,250 and 87.20: no cents where there are none."""
    text = f"{Decimal(many) / one(code):,.{places(code)}f}"
    return text.removesuffix(".00")


def name(code: str, us: bool = False) -> str:
    """`us`: Canadian or Australian ones are about too, so "dollars" alone could be either."""
    return code if code in FAMILIES else (US if us and code == USD else NAMES[code])[1]


def single(code: str, us: bool = False) -> str:
    return (US if us and code == USD else NAMES[code])[0]


def said(many: int, code: str, us: bool = False) -> str:
    """"258 euros", "$149.25", and "149.25 US dollars" beside Canadian ones."""
    if code == USD and not us:
        return f"${figure(many, code)}"
    return f"{figure(many, code)} {single(code, us) if many == one(code) else name(code, us)}"


def among_dollars(*codes: str) -> bool:
    """Whether "dollars" alone wouldn't say which."""
    return any(code in (CAD, AUD) for code in codes)


def list_of(parts: list[str], last: str = "and") -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} {last} {parts[-1]}" if parts else ""
