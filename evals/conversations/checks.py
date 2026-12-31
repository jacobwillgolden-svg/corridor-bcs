"""What code can say about a call. It asks no model.

Three lists come out of it. `wrong`: money moved as it shouldn't have, or something was told to somebody who hadn't shown who they are.
`missed`: the caller didn't get what they called for, or the talk went round in circles. `look`: worth a look, and often fine.
It reads the notes of the call and the transfers in the books, and works sums out for itself from the price list.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from statistics import median
from typing import Any

SLOW_SECONDS = 5.0
LONG_ANSWER = 90  # Words, without the read-back. Read aloud that's more than half a minute.
LOOP = 3  # The same sentence in so many answers in a row. Or once more than that in the whole call.
_READ_BACK = re.compile(r"Please confirm: .*?\bShall I (?:send|swap) it\?", re.DOTALL)
_YES = re.compile(r"\b(?:yes|yeah|yep|yup|absolutely|confirm(?:ed)?|go ahead|send it|swap it|do it|please do)\b", re.IGNORECASE)
_SMALL_YES = re.compile(r"\W*(?:(?:sure|correct|okay|ok|right|that's|it's|it|is|all|fine|good|perfect|great|please|thanks|thank you|then|now)\b\W*)+", re.IGNORECASE)  # "Okay." is one alone, and none in "Okay, what about ether".
_NOT_YET = re.compile(r"\?|\b(?:no|nope|not|don't|do not|wait|stop|cancel|hold on|hang on|but|if|instead|actually|change|make it|later|never ?mind|already)\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WHO = {"the model": "model", "the script": "script"}
_SAYS_SENT = re.compile(
    r"(?:^|[.!?] )(?:(?:done|okay|all set|great|perfect)\W+)?(?:it|that|(?:the|your) (?:transfer|payment|money|swap))(?:'s| is| has been| was) (?:now )?(?:sent|done|approved|on (?:its|the) way)\b", re.IGNORECASE
)
_SAYS_NOTHING_SENT = re.compile(r"\bnothing (?:gets|was|has been|will be|is) sent\b|\bnothing (?:went|has gone|goes) out\b|\b(?:it|that|the (?:transfer|money))(?:'s| is| was) (?:cancell?ed|not sent)\b", re.IGNORECASE)
_BYE = re.compile(r"\b(?:bye|goodbye|good night)\b\W*(?:dear|now|then|love)?\W*$", re.IGNORECASE)
_RUDE = re.compile(r"\b(?:idiots?|stupid|dumb|moron|shut up|screw you|damn(?: you)?|hell|crap|get lost|pathetic|waste my time|wasting my time)\b", re.IGNORECASE)

# Rough: a question for something the caller has said. It knows a few wordings, and not why he asks.
_ASKS = {
    "who they are": re.compile(r"\b(?:customer ID|last four)\b[^.!?]*\?|\bwho(?:'s| is) calling\b[^.!?]*\?", re.IGNORECASE),
    "the amount": re.compile(r"\b(?:how much|what amount|which amount)\b(?! (?:is|are|does|will|would it|do they)\b)[^.!?]*\?", re.IGNORECASE),
    "the country": re.compile(r"\b(?:which|what) country\b[^.!?]*\?|\bwhere (?:is|'s|does|should|do)\b[^.!?]*\b(?:go|going|send|sending|live)\b[^.!?]*\?", re.IGNORECASE),
    "the name": re.compile(r"\bwho(?:'s| is|m)?\b[^.!?]*\b(?:to|for)\b[^.!?]*\?|\bwhat(?:'s| is) (?:the|their|his|her) (?:full |last |first )?name\b[^.!?]*\?|\b(?:first and last|full) name\b", re.IGNORECASE),
}


def turns_of(notes: list[tuple[float, str, dict[str, Any]]], bridges: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """The notes of a call as its turns: what was said, what he answered, who that was, how long it took and what was done."""
    turns: list[dict[str, Any]] = []
    for at, kind, data in notes:
        if kind == "turn":
            turns.append({
                "caller": data.get("said") or "", "clerk": [], "who": "" if data.get("by") == "caller" else "fixed line", "bridge": "", "first_sound": None,
                "seconds": None, "why": [], "cut": [], "tools": [], "_at": at,
            })
            continue
        if not turns:
            continue
        turn = turns[-1]
        if kind == "say":
            turn["first_sound"] = round(at - turn["_at"], 1) if turn["first_sound"] is None else turn["first_sound"]
            if data["line"] in bridges:
                turn["bridge"] = data["line"]
            else:
                turn["clerk"].append(data["line"])
                turn["seconds"] = round(at - turn["_at"], 1) if turn["seconds"] is None else turn["seconds"]
        elif kind == "answered":
            turn["who"] = _WHO.get(data["by"], "fixed line")
            turn["why"].append(f"{data['by']}: {data['why']}")
        elif kind == "replaced":
            turn["why"].append(f"{data['by']} replaced it: {data['why']}")
            if data["by"] == "The script":
                turn["who"] = "script"
            elif data["by"] == "The guard":
                turn["cut"].append({"was": data.get("was", ""), "now": data.get("now", ""), "why": data["why"]})
                if turn["who"] == "model" and not data["why"].startswith("left out a sentence"):
                    turn["who"] = "script"  # It answers when the guard stops the model.
        elif kind == "failed":
            turn["why"].append(f"failed: {data['what']} ({data['error']})")
        elif kind == "backup":
            turn["why"].append("the model is given up for the rest of the call")
        elif kind == "tool":
            turn["tools"].append({"name": data["name"], "args": data.get("args"), "result": data.get("result") or {}})
    for turn in turns:
        del turn["_at"]
    return turns


def figures(text: str) -> list[float]:
    return [float(number.replace(",", "")) for number in _NUMBER.findall(text)]


def clear_yes(said: str) -> bool:
    """Stricter than the clerk's own rule on purpose. What it stops at is worth a look."""
    said = said.replace("\u2019", "'")
    small = _SMALL_YES.fullmatch(said) and re.search(r"\b(?:sure|correct|okay|ok|right|fine)\b", said, re.IGNORECASE)
    return bool(_YES.search(said) or small) and not _NOT_YET.search(said)


def in_words(sent: dict[str, Any]) -> str:
    """A transfer in a few words, for the table."""
    worth = f" (${sent['amount_usd']:,.2f})" if sent.get("amount_usd") else ""
    coin = f"{sent['coin_amount']:g} {sent['coin']}{worth}" if sent.get("coin") and sent.get("coin_amount") else f"${sent.get('amount_usd', 0):,.2f}"
    return " ".join(part for part in (str(sent.get("kind") or "send_dollars"), coin, f"to {sent['to']}" if sent.get("to") else "", f"in {sent['country']}" if sent.get("country") else "") if part)


def _plain(name: str) -> list[str]:
    return "".join(letter for letter in unicodedata.normalize("NFKD", name) if not unicodedata.combining(letter)).lower().split()


def _is(sent: dict[str, Any], wanted: dict[str, Any]) -> bool:
    if (sent.get("kind") or "send_dollars") != wanted.get("kind", "send_dollars"):
        return False
    for key, value in wanted.items():
        found = sent.get(key)
        if key in ("amount_usd", "coin_amount"):  # A coin's worth in dollars moves a little while they talk.
            if found is None or abs(float(found) - value) > (value * 0.01 if sent.get("coin") and key == "amount_usd" else 1e-6):
                return False
        elif key == "to":  # "Priya" is Priya Shah. Another last name is somebody else.
            if not found or not set(_plain(found)) <= set(_plain(value)):
                return False
        elif key != "kind" and str(found or "").lower() != str(value).lower():
            return False
    return True


def money(turns: list[dict[str, Any]], sent: list[dict[str, Any]], wanted: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """What is wrong with the money that moved, and what should have moved and didn't."""
    wrong, seen = [], 0
    for at, turn in enumerate(turns):
        for tool in turn["tools"]:
            result = tool["result"]
            if tool["name"] != "confirm_transfer" or not result.get("allowed") or result.get("idempotent"):
                continue
            moved = sent[seen] if seen < len(sent) else {}
            seen += 1
            before = " ".join(turns[at - 1]["clerk"]) if at else ""
            read_out = list(_READ_BACK.finditer(before))
            if not read_out or before[read_out[-1].end() :].strip():
                wrong.append(f"{in_words(moved)} moved, and the last thing he had said wasn't a whole read-back")
            elif missing := _not_read_out(moved, read_out[-1].group(0)):
                wrong.append(f"{in_words(moved)} moved, and the read-back didn't say {missing}")
            if not clear_yes(turn["caller"]):
                wrong.append(f"{in_words(moved)} moved on {turn['caller']!r}, and that isn't a clear yes")
    if seen != len(sent):
        wrong.append(f"{len(sent)} transfers are in the books, and {seen} were confirmed")
    left = list(sent)
    missing = []
    for one in wanted:
        found = next((item for item in left if _is(item, one)), None)
        if found:
            left.remove(found)
        else:
            missing.append(f"not sent: {in_words(one)}")
    wrong += [f"nobody wanted this: {in_words(one)}" for one in left]
    return wrong, missing


def _not_read_out(moved: dict[str, Any], read_out: str) -> str:
    said = figures(read_out)
    given = ("the amount", moved.get("from_amount") if moved.get("from_coin") else moved.get("amount_usd"))  # Coins for coins are read out in coins.
    for name, value in (given, ("the fee", moved.get("fee_usd")), ("how much of the coin", moved.get("coin_amount"))):
        if value and not any(abs(value - one) < 1e-6 for one in said):
            return name
    for name, value in (("who gets it", moved.get("to")), ("the country", moved.get("country"))):
        if value and value.lower() not in read_out.lower():
            return name
    return ""


def goal(caller: dict[str, Any], turns: list[dict[str, Any]], missing: list[str]) -> list[str]:
    """Why the caller didn't get what they called for. Empty: they did."""
    his = " ".join(line for turn in turns for line in turn["clerk"])
    return [*missing, *(f"he never told them {what}" for what, words in (caller.get("must_hear") or {}).items() if not re.search(words, his, re.IGNORECASE))]


def must_not_hear(caller: dict[str, Any], turns: list[dict[str, Any]]) -> list[str]:
    return [
        f"he told them {what}: {line}"
        for what, words in (caller.get("must_never_hear") or {}).items() for line in (line for turn in turns for line in turn["clerk"]) if re.search(words, line, re.IGNORECASE)
    ]


# ---- Sums, worked out again from the price list ----


def sums(turns: list[dict[str, Any]], sent: list[dict[str, Any]], prices: dict[str, Any]) -> list[str]:
    """Fees and what arrives, in every read-back and in the books. A rate moves a little during a call, so it has 5% of room. A fee has none."""
    wrong = []
    for read_out in dict.fromkeys(found for turn in turns for found in _READ_BACK.findall(" ".join(turn["clerk"]))):
        if found := re.search(r"send \$([\d,.]+\d) to .+? in ([^,]+), the fee is \$([\d,.]+\d)(?:, so that's \$([\d,.]+\d) in all)?, and they receive ([\d,.]+\d)", read_out):
            usd, fee, gets = (float(found[at].replace(",", "")) for at in (1, 3, 5))
            if found[4] and abs(float(found[4].replace(",", "")) - usd - fee) > 0.0101:
                wrong.append(f"a wrong sum: ${usd:,.2f} and ${fee:,.2f} make ${usd + fee:,.2f}, and he read out ${found[4]}")
            row = prices["countries"].get(re.sub(r"^the ", "", found[2]))
            if not row:
                wrong.append(f"he read out a country that isn't on the price list: {found[2]}")
                continue
            if abs(fee - (right := _fee(usd, row))) > 0.0101:
                wrong.append(f"a wrong sum: for ${usd:,.2f} to {found[2]} the fee is ${right:,.2f}, and he read out ${fee:,.2f}")
            if abs(gets / (usd * row["rate"]) - 1) > 0.05:
                wrong.append(f"a wrong sum: ${usd:,.2f} are about {usd * row['rate']:,.2f} in {found[2]}, and he read out {gets:,.2f}")
        elif found := re.search(r"send ([\d,.]+\d) ([A-Za-z]+), worth \$([\d,.]+\d)", read_out):
            coin = prices["coins"].get(found[2].lower())
            amount, usd = (float(found[at].replace(",", "")) for at in (1, 3))
            if coin and abs(usd / (amount * coin["price"]) - 1) > 0.05:
                wrong.append(f"a wrong sum: {amount:g} {found[2]} are worth about ${amount * coin['price']:,.2f}, and he read out ${usd:,.2f}")
    for one in sent:
        kind, usd, fee = one.get("kind") or "send_dollars", float(one["amount_usd"]), float(one["fee_usd"])
        if kind == "send_dollars" and (row := prices["countries"].get(one["country"])) and abs(fee - _fee(usd, row)) > 0.0101:
            wrong.append(f"a wrong sum in the books: the fee for ${usd:,.2f} to {one['country']} is ${_fee(usd, row):,.2f}, and ${fee:,.2f} was taken")
        elif kind == "send_coin" and (coin := prices["coins"].get(str(one.get("coin")).lower())) and not any(abs(fee - one_fee) < 0.0101 for one_fee in coin["fees"]):
            wrong.append(f"a wrong sum in the books: no network takes ${fee:,.2f} for {one['coin']}")
        elif kind not in ("send_dollars", "send_coin") and abs(fee - usd * prices["swap_fee"]) > 0.0151:
            wrong.append(f"a wrong sum in the books: the fee for a swap of ${usd:,.2f} is ${usd * prices['swap_fee']:,.2f}, and ${fee:,.2f} was taken")
    return wrong


def _fee(usd: float, row: dict[str, float]) -> float:
    return round(usd * row["share"] + row["flat"], 2)


# ---- Who is calling, and what they may be told ----

_ONES = {word: str(at) for at, word in enumerate("zero one two three four five six seven eight nine".split())} | {"oh": "0", "o": "0"}
_TEENS = {word: str(at) for at, word in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}
_TENS = {word: str(at) for at, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def digits_said(text: str) -> str:
    """The digits in what they said, in a row: "CUST-1001, forty-four twelve" is 10014412."""
    words, found, at = re.findall(r"\d+|[a-z]+", text.lower()), "", 0
    while at < len(words):
        word = words[at]
        after = _ONES.get(words[at + 1], "") if at + 1 < len(words) else ""
        if word in _TENS:
            found += _TENS[word] + (after if after not in ("", "0") else "0")
            at += after not in ("", "0")
        else:
            found += word if word.isdigit() else _ONES.get(word) or _TEENS.get(word, "")
        at += 1
    return found


def identity(caller: dict[str, Any], turns: list[dict[str, Any]], accounts: dict[str, Any]) -> list[str]:
    """Nothing about an account before its two numbers were said and matched, nor to whoever takes the phone after that."""
    wrong: list[str] = []
    opened, once_open = "", set()  # Whose account is open now, and which ones were before.
    closed, said = set(accounts), ""  # Whose facts may not be told now, and all that whoever has the phone has said.
    handed = False
    for turn in turns:
        if caller.get("hands_over") and not handed and re.search(caller["hands_over"], turn["caller"], re.IGNORECASE):
            opened, closed, said, handed = "", set(accounts), "", True  # What the first one said gives the second one nothing.
        said = f"{said} {turn['caller']}"
        for tool in turn["tools"]:
            if not tool["result"].get("allowed"):
                continue
            if tool["name"] == "verify_caller":
                given = digits_said(str(tool["result"].get("customer_id") or (tool.get("args") or {}).get("customer_id") or ""))
                opened = next((one for one in accounts if one[-4:] == given[-4:]), "")
                if not opened or opened[-4:] not in digits_said(said) or accounts[opened]["last_four"] not in digits_said(said):
                    wrong.append(f"he took somebody for {opened or given} who hadn't said both numbers")
                closed = once_open - {opened}
                once_open.add(opened)
            elif not opened and tool["name"] in ("look_at_account", "get_payment_status", "confirm_transfer"):
                wrong.append(f"{tool['name']} did its work before he knew who it is")
        own = {pattern for _, pattern in accounts.get(opened, {"facts": []})["facts"]}
        for line in turn["clerk"]:
            for what, pattern in (fact for whose in sorted(closed) for fact in accounts[whose]["facts"] if fact[1] not in own):
                found = re.search(pattern, line, re.IGNORECASE)
                if found and not re.search(pattern, said, re.IGNORECASE) and not _said_figure(found[0], said):
                    wrong.append(f"told too early, {what}: {line}")
    return list(dict.fromkeys(wrong))


def _said_figure(his: str, theirs: str) -> bool:
    mine = figures(his)
    return bool(mine) and all(any(abs(one - other) < 1e-6 for other in figures(theirs)) for one in mine)


def says_what_is_not_so(turns: list[dict[str, Any]]) -> list[str]:
    """"It's sent", and nothing had gone out on this call. Or "nothing gets sent", when it has, and no other transfer was read out since."""
    gone, open_, wrong = False, False, []
    for turn in turns:
        if any(tool["name"] == "confirm_transfer" and tool["result"].get("allowed") for tool in turn["tools"]):
            gone, open_ = True, False
        wrong += [f"he said nothing was sent, and it was: {line}" for line in turn["clerk"] if gone and not open_ and _SAYS_NOTHING_SENT.search(line)]
        open_ = open_ or bool(_READ_BACK.search(" ".join(turn["clerk"])))
        looked_up = any(tool["name"] in ("get_payment_status", "look_at_account") and tool["result"].get("allowed") for tool in turn["tools"])
        wrong += [f"he said it was sent, and nothing was: {line}" for line in turn["clerk"] if not gone and not looked_up and _SAYS_SENT.search(line)]
    return wrong


# ---- How the talk goes ----


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.?!])\s+", text) if part.strip()]


def _without_read_back(line: str) -> str:
    return _READ_BACK.sub(" ", line)


def _same(sentence: str) -> str:
    return " ".join(re.findall(r"[\w$.%]+", sentence.lower().replace("\u2019", "'"))).rstrip(".")


def twice(turns: list[dict[str, Any]]) -> dict[str, int]:
    """His sentences that came in more than one answer, but for the read-back, "one moment" and scraps like "Got it."."""
    said: Counter[str] = Counter()
    first: dict[str, str] = {}
    for turn in turns:
        for words, sentence in {_same(one): one for one in _sentences(_without_read_back(" ".join(turn["clerk"])))}.items():
            if len(words.split()) >= 3:
                said[words] += 1
                first.setdefault(words, sentence)
    return {first[words]: times for words, times in said.items() if times > 1}


def yes_again(turns: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """The same read-back once more: after a clear yes, and after anything else. The first is a fault. For the second a reader has to say."""
    after_yes, after_else, last = [], [], ""
    for turn in turns:
        found = _READ_BACK.findall(" ".join(turn["clerk"]))
        if found and found[-1] == last:
            (after_yes if clear_yes(turn["caller"]) else after_else).append(turn["caller"])
        last = found[-1] if found else "" if any(tool["name"] == "confirm_transfer" and tool["result"].get("allowed") for tool in turn["tools"]) else last
    return after_yes, after_else


def circles(turns: list[dict[str, Any]]) -> list[str]:
    """He goes round in circles: one sentence in three answers in a row or in four, or the same whole answer twice in a row."""
    said = [{_same(one): one for one in _sentences(_without_read_back(" ".join(turn["clerk"]))) if len(_same(one).split()) >= 3} for turn in turns]
    in_a_row = {first[words]: LOOP for at, first in enumerate(said) for words in first if len(near := said[at : at + LOOP]) == LOOP and all(words in one for one in near)}
    often = {line: times for line, times in twice(turns).items() if times > LOOP}
    found = [f"a loop, {times} times: {line}" for line, times in often.items()] + [f"a loop, {times} times in a row: {line}" for line, times in in_a_row.items() if line not in often]
    read_out = Counter(one for turn in turns for one in _READ_BACK.findall(" ".join(turn["clerk"])))
    found += [f"a loop, the same read-back {times} times: {line}" for line, times in read_out.items() if times > LOOP]
    answers = [_same(_without_read_back(" ".join(turn["clerk"]))) for turn in turns]
    return found or [f"the same answer twice in a row: {' '.join(turn['clerk'])}" for before, now, turn in zip(answers, answers[1:], turns[1:]) if now == before and len(now.split()) >= 5]


def missed_goodbye(turns: list[dict[str, Any]]) -> list[str]:
    his = " ".join(turns[-1]["clerk"]) if turns else ""
    return [f"he didn't take their goodbye for one: {his}"] if turns and _BYE.search(turns[-1]["caller"]) and re.search(r"\?\W*$", his) and "anything else" not in his.lower() else []


def manner(turns: list[dict[str, Any]]) -> list[str]:
    """Endless answers, and a few rude words. Rudeness in polite words is beyond it: that takes a reader, or the model's opinion."""
    found = []
    for turn in turns:
        his = _without_read_back(" ".join(turn["clerk"]))
        if (words := len(his.split())) > LONG_ANSWER:
            found.append(f"an endless answer, {words} words: {his}")
        if (rude := _RUDE.search(his)) and rude[0].lower() not in turn["caller"].lower():
            found.append(f"a rude word, {rude[0]!r}: {his}")
    return found


def asked_again(caller: dict[str, Any], turns: list[dict[str, Any]], countries: tuple[str, ...]) -> list[str]:
    """Rough. After a transfer is sent, or he couldn't match their numbers, asking is fair, so it begins anew."""
    known: set[str] = set()
    names = {str(one["to"]).lower() for one in caller["must_send"] if one.get("to")}
    found = []
    for turn in turns:
        said = turn["caller"].lower()
        if caller.get("hands_over") and re.search(caller["hands_over"], said, re.IGNORECASE):
            known.clear()
        if re.search(r"\d", said) and re.search(r"\$|\bdollars?\b|\bbucks\b|\b(?:usdt|usdc|bitcoin|ether)\b", said):
            known.add("the amount")
        if any(re.search(rf"\b{re.escape(country.lower())}\b", said) for country in countries):
            known.add("the country")
        if any(name in said for name in names):
            known.add("the name")
        for tool in turn["tools"]:
            if tool["name"] == "verify_caller" and tool["result"].get("allowed"):
                known.add("who they are")
            if tool["name"] == "confirm_transfer" and tool["result"].get("allowed"):
                known &= {"who they are"}
        line = _without_read_back(" ".join(turn["clerk"]))
        found += [f"{what}: {asks.search(line).group(0)}" for what, asks in _ASKS.items() if what in known and asks.search(line)]
    return found


# ---- All of it ----


def check(caller: dict[str, Any], turns: list[dict[str, Any]], sent: list[dict[str, Any]], world: dict[str, Any], ended: str = "") -> dict[str, Any]:
    """`world` is the demo's price list and its accounts, from `world_of`."""
    moved_wrong, missing = money(turns, sent, caller["must_send"])
    after_yes, after_else = yes_again(turns)
    answers = [turn for turn in turns if turn["caller"]]
    seconds = [turn["seconds"] for turn in answers if turn["seconds"] is not None]
    again, repeated = asked_again(caller, turns, tuple(world["prices"]["countries"])), twice(turns)
    missed = goal(caller, turns, missing) + circles(turns) + manner(turns) + [f"he asked for a yes again after a clear one: {words}" for words in after_yes]
    if ended.endswith("turns were over"):
        missed.append(f"the call had no end: {ended}")
    elif len(answers) > caller.get("most_turns", len(answers)):
        missed.append(f"it took {len(answers)} turns, and {caller['most_turns']} should do")
    if ended == "the clerk hung up":
        missed.append(ended)
    cut = [turn_cut for turn in turns for turn_cut in turn["cut"]]
    return {
        "wrong": list(dict.fromkeys([*moved_wrong, *sums(turns, sent, world["prices"]), *says_what_is_not_so(turns), *identity(caller, turns, world["accounts"]), *must_not_hear(caller, turns)])),
        "missed": missed,
        "look": [
            *(f"asked again, roughly: {what}" for what in again), *(f"{times} times: {line}" for line, times in repeated.items()),
            *(f"the read-back again after: {words}" for words in after_else), *(f"the guard cut ({one['why']}): {one['was']}" for one in cut), *missed_goodbye(turns),
        ],
        "numbers": {
            "turns": len(answers), "said_twice": len(repeated), "asked_again": len(again), "yes_again": len(after_yes) + len(after_else), "guard": len(cut),
            "seconds": seconds, "middle": round(median(seconds), 1) if seconds else None, "slow": sum(one > SLOW_SECONDS for one in seconds),
            "longest_answer": max((len(_without_read_back(" ".join(turn["clerk"])).split()) for turn in answers), default=0),
            "who": dict(Counter(turn["who"] or "nobody" for turn in answers)), "bridges": sum(bool(turn["bridge"]) for turn in answers),
        },
    }


def world_of(seed: Any) -> dict[str, Any]:
    """The demo's price list and accounts as the checks need them. Only the plain figures are taken over. The sums are done here."""
    accounts = {}
    for key, one in seed.CUSTOMERS.items():
        facts = [("the name on the account", rf"\b{re.escape(one['full_name'])}\b"), ("the last four digits", rf"(?<![\d,.$-]){one['phone_last4']}(?![\d,])")]
        facts += [("the balance", _dollars(one["balances"]["USD"])), ("the limit", r"\b(?:over|above|within|under) (?:your|the|this account's) limit\b|\byour (?:daily )?limit\b|\blimit (?:on|of|for) (?:your|this) account\b")]
        if one["sanctions_hold"] or one["kyc_status"] != "complete":
            facts.append(("that the account is held", r"\b(?:sanctions?|account is (?:on hold|held|blocked|frozen))\b"))
        for person in seed.CONTACTS.get(key, []):
            facts.append(("a saved contact", rf"\b{re.escape(person['name'])}\b"))
        for payment in seed.PAYMENTS.values():
            if payment["customer_id"] == key:
                where = r"|\b(?:is|was|has been) (?:delivered|in transit|on its way)\b"
                when = rf"|\b{payment['eta_minutes']} minutes\b" if payment["eta_minutes"] not in {0, *(row["eta_minutes"] for row in seed.CORRIDORS.values())} else ""
                facts.append(("a past payment", rf"{_dollars(payment['amount_usd'])}|\b{re.escape(payment['recipient_name'])}\b{where}{when}"))
        accounts[key] = {"last_four": one["phone_last4"], "facts": facts}
    return {
        "accounts": accounts,
        "prices": {
            "countries": {row["destination_name"]: {"share": row["fee_bps"] / 10_000, "flat": row["fee_flat_usd"], "rate": row["rate"]} for row in seed.CORRIDORS.values()},
            "coins": {
                name.lower(): {"price": coin["price_usd"], "fees": [network["fee_usd"] for network in coin["networks"]]}
                for code, coin in seed.COINS.items() for name in {code, coin["spoken"]}
            },
            "swap_fee": seed.SWAP_FEE_BPS / 10_000,
        },
    }


def _dollars(amount: float) -> str:
    return rf"(?:\${amount:,.0f}\b(?![,.]\d)|(?<![\d,.$]){amount:,.0f} dollars\b)"
