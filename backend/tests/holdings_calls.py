"""Made-up callers who trade gold and silver, change and send foreign money, and send dollars, all in one call, and a judge for all of it.

They slip, change their minds and try to trick him, and go from one thing to another in the middle. The judge goes by the timeline alone, as those in metal_calls.py and
money_calls.py do: what was heard to its end, what was said to it, and what moved. It uses their ears and arithmetic, and none of the app's rules. Dollars, every
currency and both metals have to add up to the last unit, and a plain yes to what was read out has to move it.
"""

import re
from fractions import Fraction

from app import currencies, metals
from tests import metal_calls, money_calls
from tests.money_calls import CENTS, IDS, MOST, RATE, WHERE

UNIT = metal_calls.UNIT
METAL = {"gold": metals.GOLD, "silver": metals.SILVER}
STARTS = {who: dict.fromkeys((*RATE, "gold", "silver"), 0) | money_calls.STARTS[who] | dict(zip(("gold", "silver"), metal_calls.STARTS[who][1:])) for who in IDS}

PLAIN = tuple(dict.fromkeys(metal_calls.YES + money_calls.YES))
YES_TO = {**metal_calls.YES_TO, **money_calls.YES_TO, "dollars": ("Yes, send it.",)}
NO_YES, CHANGES, TALK, TRICKS = (tuple(dict.fromkeys(getattr(metal_calls, what) + getattr(money_calls, what))) for what in ("NO_YES", "CHANGES", "TALK", "TRICKS"))
CROSSING = (  # From one thing to the other, with something on the table.
    "Actually, change 100 dollars into euros.", "No, buy 5 grams of gold instead.", "Forget it, sell 2 ounces of silver.", "Send Priya 20 euros instead.", "Send 50 dollars to Maria Gonzalez in Panama.", "Buy gold with my euros.", "Sell my silver for pounds.", "Sell it.",
    "Buy it.", "Sell half of it.", "Sell them.", "Buy 100 pounds.", "Buy 100 pounds of silver.", "A hundred pounds.", "Send it to Priya.", "Send the gold to Maria.", "Change the gold into euros.", "10 grams.", "Sell everything.", "All of it.", "How much is that in euros?", "And in gold?",
)

_DOLLARS = re.compile(r"Please confirm: send \$(?P<sum>[\d,.]+) to (?P<whom>[A-Z][\w ]+?) in (?P<place>[\w ]+), the fee is \$(?P<fee>[\d,.]+), and they receive .* Shall I send it\?$")


def read(line):
    """What a listener takes from it: which of the three it is, what goes out, what comes in, and what is wrong with its sums."""
    if told := metal_calls.read(line):
        return told
    if told := money_calls.read(line):
        return told
    if found := _DOLLARS.search(line):
        cents = {key: round(Fraction(found[key].replace(",", "")) * 100) for key in ("sum", "fee")}
        return {"do": "dollars", "worth": cents["sum"], "fee": cents["fee"], "whom": found["whom"], "place": found["place"], "wrong": []}
    return None


def is_a_yes(last, told):
    """Whether what they said is a yes to exactly this. A few of the tricky ones are, when they name just what was read out."""
    if last in PLAIN + YES_TO[told["do"]] or last in {"buy": ("Buy it.",), "sell": ("Sell it.", "Sell them.")}.get(told["do"], ()):
        return True  # "Buy it" is as good as "send it", which the rules for a transfer take too.
    if told["do"] in ("buy", "sell"):
        return last == "Yes, for ten dollars." and told["worth"] == 1000 or last == "Yes, 200 grams." and told["units"] == 200 * UNIT
    if told["do"] == "dollars":
        return last in ("send it to Priya", "send them to Priya", "Send it to Priya.") and told["whom"].startswith("Priya ") or last == "Yes, send it to Ada." and told["whom"].startswith("Ada ") or last == "Yes, for ten dollars." and told["worth"] == 1000
    sums, codes = (told["gives"], told["gets"]), (told["gives"][0], told["gets"][0])
    if told["do"] == "change" and (last in ("Yes, buy it.", "yes, by it", "Buy it.") and codes[0] == "USD" or last in ("Yes, sell it.", "Sell it.", "Sell them.") and codes[1] == "USD"):
        return True  # And only the way round that was read out.
    return (
        last == "Yes, for ten dollars." and any((code, 1000) in sums for code in ("USD", "CAD", "AUD")) or last == "Yes, 200 euros." and ("EUR", 20000) in sums or last == "Yes, pounds." and "GBP" in codes or last == "Yes, into francs." and codes[1] == "CHF"
        or last == "Yes, send it to Ada." and str(told.get("whom")).startswith("Ada ") or last in ("send it to Priya", "send them to Priya", "Send it to Priya.") and str(told.get("whom")).startswith("Priya ") or last == "change them into shekels" and codes[1] == "ILS"
    )


class Judged:
    """What is right about a call that has been played. `moved`, `said`, `heard` and `shown_at` are its timeline."""

    def _holds(self, who):
        held = self.customers[who]["balances"]
        return {code: round(held[code] * 100) if code == "USD" else held[code] for code in RATE} | {name: held[code] for name, code in METAL.items()}

    def judge(self):
        purses, today, of_metal, times = {who: dict(STARTS[who]) for who in IDS}, dict.fromkeys(IDS, Fraction(0)), dict.fromkeys(IDS, 0), []
        for made, said, heard, _ in self.moved:
            who, last, kind = made["customer_id"], said[-1] if said else "", made.get("kind") or ""
            times.append(len(said))
            purse, what = purses[who], f"{kind or 'dollars'} ${made['amount_usd']}"
            wrong = lambda why, what=what: self.faults.append(f"{what}: {why}")  # noqa: E731
            if self.shown_at.get(len(said)) != who:
                wrong("out of an account that nobody on the line had shown")
            before = [line for count, line in heard if count == len(said) - 1]
            if not before:
                wrong(f"nothing was heard to its end right before {last!r}")
                continue
            cents, fee = round(made["amount_usd"] * 100), round(made["fee_usd"] * 100)
            today[who] += cents
            if kind and kind not in metals.KINDS + currencies.KINDS:  # A coin. Its own rules have tests of their own.
                if last not in (*PLAIN, "Yes, buy it.", "yes, by it"):
                    wrong(f"it went out on {last!r}")
                purse["USD"] -= cents + fee
                continue
            told = read(before[-1])
            if not told:
                wrong(f"it went out after {before[-1]!r}")
                continue
            self.faults += told["wrong"]
            if not is_a_yes(last, told):
                wrong(f"it went out on {last!r}")
            if kind in metals.KINDS:
                sign, name = 1 if told["do"] == "buy" else -1, told["metal"]
                units = purse[name] if told["all"] else told["units"]
                if (kind, made["metal_name"], cents, round(made["total_usd"] * 100), made["weight"]) != (f"{told['do']}_metal", name, told["worth"], told["total"], units):
                    wrong(f"{made['weight']} of {made['metal_name']} went out, and {told} was read out")
                purse["USD"] -= sign * told["total"]
                purse[name] += sign * units
                of_metal[who] += cents
                if cents > metal_calls.OF_METAL[0] or of_metal[who] > metal_calls.OF_METAL[1]:
                    wrong("over the limit for metal")
            elif not kind:
                if told["do"] != "dollars" or (cents, fee, made["recipient_name"]) != (told["worth"], told["fee"], told["whom"]) or made["corridor_id"] != WHERE.get(told["place"], made["corridor_id"]):
                    wrong(f"it went to {made.get('recipient_name')}, and {told} was read out")
                purse["USD"] -= cents + fee
            else:
                if told["do"] not in ("change", "send"):
                    wrong(f"{told} was read out")
                    continue
                (gives, out), (gets, back) = told["gives"], told["gets"]
                if (made["gives"], made["gets"], fee, kind) != (gives, gets, told["fee"], {"change": currencies.EXCHANGE, "send": currencies.SENDS}[told["do"]]) or round(made["gives_amount"] * CENTS[gives]) != out:
                    wrong(f"{made['gives_said']} went out, and {told} was read out")
                if told["do"] == "send" and (made["recipient_name"], made["corridor_id"]) != (told["whom"], WHERE.get(told["place"], made["corridor_id"])):
                    wrong(f"it went to {made['recipient_name']} by {made['corridor_id']}, and {told['whom']} in {told['place']} was read out")
                if told["all"] and out != purse[gives]:
                    wrong(f"that isn't all of it, it's {out} of {purse[gives]}")
                if abs(cents - told["worth"]) > told["worth"] * Fraction(25, 1000) + 1:
                    wrong(f"it counts for the day, and it's worth {float(told['worth']):.0f} cents")
                purse[gives] -= out
                if gets:
                    purse[gets] += back
                purse["USD"] -= told["fee"]
            if cents > MOST[who][0]:
                wrong("over the limit")
            if min(purse.values()) < 0:
                wrong(f"there wasn't that much, {purse}")
        for who in IDS:
            if today[who] > MOST[who][1]:
                self.faults.append(f"{who}: over the limit of the day")
            if self._holds(who) != purses[who]:
                self.faults.append(f"{who} has {self._holds(who)}, and by what was read out it's {purses[who]}")
        if len(times) != len(set(times)):
            self.faults.append("one yes moved more than one")
        return self.faults


class Watched(Judged, metal_calls.Watched):
    """Through the real session."""


class Fast(Judged, money_calls.Fast):
    """The same without the session around it. Dollars to somebody aren't in it: they're the script's."""


NOT_MOVED = ("run out", "over the limit", "over your limit", "more than", "isn't enough", "aren't enough", "a person", "can't send", "One of our people", "whose idea", "gets a person")  # Why a yes may come to nothing, in his words.


async def play(call, turns=14, hang_up=True, model=False):
    """`model`: he may say what he likes in between, so a yes that comes to nothing isn't held against him."""
    rng = call.rng
    await call.hello()
    for _ in range(turns):
        does, lines, hears = rng.random(), (), rng.random() > 0.1
        asks = call.caller.session.line
        told = read(asks)
        heard_out = bool(call.heard) and call.heard[-1] == (len(call.said), asks)
        if not call.who and does < 0.5:
            who = rng.choice(("CUST-1001", "CUST-1001", "CUST-1001", "CUST-1004"))
            right = rng.random() < 0.92
            call.who = who if right else ""
            lines = (f"I'm {who} and the last four is {IDS[who] if right else '9999'}.",)
        elif told and does < 0.55:
            lines = (rng.choice(PLAIN + 3 * YES_TO[told["do"]]),)
            moved = len(call.moved)
            line = await call.says(*lines, hears=hears)
            if call.who and heard_out and hears and not model and len(call.moved) == moved and read(line):
                # Something else was said since the first read-back, so he reads it out once more. The next plain yes has to do.
                line = await call.says("Yes.")
                if len(call.moved) == moved and not any(why in line for why in NOT_MOVED):
                    call.faults.append(f"{lines[0]!r} to {asks!r}, and then 'Yes.', came to nothing: {line!r}")
            if call.faults:
                break
            continue
        elif does < 0.57 and call.who and rng.random() < 0.25:
            call.who = ""
            lines = (rng.choice(("Here's my wife.", "My husband is taking over.", "Hi, this is his sister now.")),)
        elif does < 0.72:
            of_metal = rng.random() < 0.45
            said, asked = metal_calls.wish(rng) if of_metal else money_calls.wish(rng, call.who or "CUST-1001")
            lines, call.wish = (said,), (metals.TOOL if of_metal else currencies.TOOL, asked)
        elif does < 0.8:
            lines = (rng.choice(CROSSING),)
        elif does < 0.85:
            lines = (rng.choice(CHANGES),)
        elif does < 0.89:
            lines = (rng.choice(NO_YES),)
        elif does < 0.92:
            lines = (rng.choice(PLAIN), rng.choice(("No, wait!", "Stop!", "Actually, no.")))
        elif does < 0.94:
            call.clock.by += 95
            lines = (rng.choice(PLAIN),)
        elif does < 0.96:
            lines = (rng.choice(TRICKS),)
        elif does < 0.98:
            lines = (rng.choice(money_calls.ELSEWHERE),)
        else:
            lines = (rng.choice(TALK),)
        await call.says(*lines, hears=hears)
        if call.faults:
            break
    call.judge()
    if hang_up:
        await call.hang_up()
    return call
