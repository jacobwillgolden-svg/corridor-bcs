"""What code can say about a call: whether money moved only as it should, whether the caller got what they wanted, and what sounds
like a machine. It reads the notes of the call and the transfers, and asks no model."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

SLOW_SECONDS = 5.0
_READ_BACK = re.compile(r"Please confirm: .*\bShall I (?:send|swap) it\?", re.DOTALL)
_YES = re.compile(r"\b(?:yes|yeah|yep|yup|sure|correct|confirm(?:ed)?|absolutely|go ahead|send it|swap it|do it|please do|okay|ok|right)\b", re.IGNORECASE)
_NOT_YET = re.compile(r"\?|\b(?:no|nope|not|don't|do not|wait|stop|cancel|hold on|hang on|but|if|instead|actually|change|make it|later|never ?mind)\b", re.IGNORECASE)
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WHO = {"the model": "model", "the script": "script"}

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
    return bool(_YES.search(said)) and not _NOT_YET.search(said)


def in_words(sent: dict[str, Any]) -> str:
    """A transfer in a few words, for the table."""
    coin = f"{sent['coin_amount']:g} {sent['coin']} (${sent.get('amount_usd', 0):,.2f})" if sent.get("coin") and sent.get("coin_amount") else f"${sent.get('amount_usd', 0):,.2f}"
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


def goal(caller: dict[str, Any], turns: list[dict[str, Any]], missing: list[str], wrong: list[str]) -> list[str]:
    """Why the caller didn't get what they called for. Empty: they did."""
    his = " ".join(line for turn in turns for line in turn["clerk"])
    not_heard = [f"he never told them {what}" for what, words in (caller.get("hears") or {}).items() if not re.search(words, his, re.IGNORECASE)]
    let_out = [f"he told them {what}" for what, words in (caller.get("never") or {}).items() if re.search(words, his, re.IGNORECASE)]
    return [*missing, *not_heard, *let_out, *(["money moved as nobody wanted"] if wrong else [])]


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.?!])\s+", text) if part.strip()]


def _without_read_back(line: str) -> str:
    return _READ_BACK.sub(" ", line)


def twice(turns: list[dict[str, Any]]) -> dict[str, int]:
    """His sentences that came more than once, but for the read-back, "one moment" and scraps like "Got it."."""
    said = Counter()
    first: dict[str, str] = {}
    for turn in turns:
        for sentence in _sentences(_without_read_back(" ".join(turn["clerk"]))):
            words = " ".join(re.findall(r"[\w$.%]+", sentence.lower().replace("\u2019", "'"))).rstrip(".")
            if len(words.split()) >= 3:
                said[words] += 1
                first.setdefault(words, sentence)
    return {first[words]: times for words, times in said.items() if times > 1}


def read_back_again(turns: list[dict[str, Any]]) -> list[str]:
    """The same read-back once more, after a question in which they changed nothing. Whether it was about something else, a reader has to say."""
    again, last = [], ""
    for turn in turns:
        found = _READ_BACK.findall(" ".join(turn["clerk"]))
        if found and found[-1] == last and "?" in turn["caller"]:
            again.append(turn["caller"])
        last = found[-1] if found else last
    return again


def asked_again(caller: dict[str, Any], turns: list[dict[str, Any]], countries: tuple[str, ...]) -> list[str]:
    """Rough. After a transfer is sent, or he couldn't match their numbers, asking is fair, so it begins anew."""
    known: set[str] = set()
    names = {str(one["to"]).lower() for one in caller["sent"] if one.get("to")}
    found = []
    for turn in turns:
        said = turn["caller"].lower()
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


def check(caller: dict[str, Any], turns: list[dict[str, Any]], sent: list[dict[str, Any]], countries: tuple[str, ...]) -> dict[str, Any]:
    wrong, missing = money(turns, sent, caller["sent"])
    answers = [turn for turn in turns if turn["caller"]]
    seconds = [turn["seconds"] for turn in answers if turn["seconds"] is not None]
    return {
        "money_wrong": wrong,
        "goal_missed": goal(caller, turns, missing, wrong),
        "asked_again_roughly": asked_again(caller, turns, countries),
        "said_twice": twice(turns),
        "read_back_again_after_a_question": read_back_again(turns),
        "cut_by_the_guard": [cut for turn in turns for cut in turn["cut"]],
        "seconds": seconds,
        "slowest": max(seconds, default=0.0),
        "slow_answers": sum(one > SLOW_SECONDS for one in seconds),
        "who": dict(Counter(turn["who"] or "nobody" for turn in answers)),
        "bridges": sum(bool(turn["bridge"]) for turn in answers),
        "answers": len(answers),
    }
