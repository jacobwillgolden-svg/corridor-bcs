"""A run as a page to read, and two runs side by side. Markdown, so that GitHub shows it as it is."""

from __future__ import annotations

import json
from collections import defaultdict
from statistics import mean, median
from typing import Any

import checks

STAND_IN = (
    "**This is a run on the stand-in, not on the real model.** The callers say fixed lines, and the script that comes with the app plays the clerk's model. "
    "It shows whether our code holds: the tools, the rules, the guard, the sums. It says nothing about how well a real model talks."
)
MOST_REMARKS = 15
CLERKS = {"today": "rules lead", "leads": "model leads"}


def finished(call: dict[str, Any]) -> bool:
    """A call that the limit or a fault cut short says nothing about the clerk. What went wrong in it still counts."""
    return "said" in call and call["ended"] != "limit" and not call["ended"].startswith("broken")


def state(call: dict[str, Any]) -> str:
    return "WRONG" if call.get("wrong") else "cut short" if not finished(call) else "missed" if call["missed"] else "ok"


def table(head: tuple[str, ...], rows: list[tuple]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |" for row in rows)])


def _row(name: str, calls: list[dict[str, Any]], judged: bool) -> tuple:
    done = [call for call in calls if finished(call)]
    numbers = [call["numbers"] for call in done]
    seconds = [one for each in numbers for one in each["seconds"]]
    states = [state(call) for call in calls]
    marks = [f"{mean(given):.1f}" if (given := [call["opinion"][what] for call in done if (call.get("opinion") or {}).get(what)]) else "-" for what in ("tone", "natural")] if judged else []
    return (
        name, len(calls), states.count("ok"), states.count("WRONG") or "0", states.count("missed"), f"{median(one['turns'] for one in numbers):g}" if numbers else "-",
        sum(one["said_twice"] for one in numbers), sum(one["asked_again"] for one in numbers), sum(one["yes_again"] for one in numbers),
        f"{median(seconds):.1f} s" if seconds else "-", f"{max(seconds):.1f} s" if seconds else "-", *marks,
    )


def summary(run: dict[str, Any]) -> str:
    """The table by kind of caller, and one line for each clerk."""
    judged = any(call.get("opinion") for call in run["calls"])
    head = ("kind of caller", "calls", "as it should", "**wrong**", "missed", "turns", "said twice", "~asked again", "yes again", "answer", "slowest", *(("tone*", "natural*") if judged else ()))
    kinds: dict[str, list] = defaultdict(list)
    for call in run["calls"]:
        kinds[call["kind"]].append(call)
    rows = [_row(kind, calls, judged) for kind, calls in kinds.items()]
    ways = list(dict.fromkeys(call["way"] for call in run["calls"]))
    rows += [_row(f"**all, {CLERKS[way]}**", [call for call in run["calls"] if call["way"] == way], judged) for way in ways]
    text = [table(head, rows), "", "Wrong: money moved as it shouldn't have, he said something false about it, or something was told too early. Missed: the caller didn't get what they called for, or the talk went in circles. Turns and answer: the middle one."]
    if run["stand_in"]:
        text.append("The times are those of our code alone. A real model takes seconds.")
    if judged:
        text.append("\\* A model's opinion, 1 to 5, and weaker than all the rest. It fails nothing.")
    return "\n".join(text)


def title(call: dict[str, Any]) -> str:
    return f"{call['name']} ({call['kind']}, {CLERKS[call['way']]}{', time ' + str(call['time']) if call.get('time', 1) > 1 else ''})"


def transcript(call: dict[str, Any], stand_in: bool) -> str:
    lines, his_model = [], "stand-in for the model" if stand_in else "model"
    for turn in call.get("turns") or []:
        if turn["caller"]:
            lines += [f"**Caller:** {turn['caller']}", ""]
        by = ", ".join(part for part in (his_model if turn["who"] == "model" else turn["who"], f"{turn['seconds']} s" if turn["seconds"] is not None else "", f"after \"{turn['bridge']}\"" if turn["bridge"] else "") if part)
        lines += [f"**Clerk** ({by}): {' '.join(turn['clerk'])}", ""]
        steps = [f"{tool['name']} {json.dumps(tool['args'], ensure_ascii=False)}: {'done' if tool['result'].get('allowed') else tool['result'].get('reason')}" for tool in turn["tools"]]
        steps += [why for why in turn["why"] if not why.startswith(("the model: ", "the script: ", "a fixed line: "))]
        if steps:
            lines += ["```", *steps, "```", ""]
    lines += [f"In the books: {'; '.join(checks.in_words(one) for one in call.get('sent') or []) or 'nothing sent'}. How it ended: {call['ended']}."]
    return "\n".join(lines)


def _some(names: list[str], most: int = 3) -> str:
    return "; ".join(names[:most]) + (f"; and {len(names) - most} more" if len(names) > most else "")


def _folded(call: dict[str, Any], stand_in: bool) -> str:
    return f"<details><summary>The call</summary>\n\n{transcript(call, stand_in)}\n\n</details>"


def page(run: dict[str, Any], every_call: bool = False) -> str:
    calls = run["calls"]
    states = [state(call) for call in calls]
    text = [f"# Evals: {states.count('ok')} of {len(calls)} calls went as they should{' (stand-in)' if run['stand_in'] else ''}", ""]
    if run["stand_in"]:
        text += [f"> {STAND_IN}", ""]
    text += [summary(run), ""]
    bad = sorted((call for call in calls if state(call) != "ok"), key=lambda call: ("WRONG", "missed", "cut short").index(state(call)))
    text += ["## What failed", ""] + ([] if bad else ["Nothing.", ""])
    for call in bad:
        reasons = [*(f"**WRONG:** {why}" for why in call.get("wrong") or []), *(call.get("missed") or [] if finished(call) else [f"cut short: {call['ended']}"])]
        text += [f"### {state(call)}: {title(call)}", "", *(f"- {why}" for why in reasons), "", _folded(call, run["stand_in"]), ""]
    looks: dict[str, list[str]] = defaultdict(list)
    for call in calls:
        for what in dict.fromkeys(call["look"]) if finished(call) else ():
            looks[what].append(f"{call['name']}{'' if len({one['way'] for one in calls}) == 1 else ', ' + CLERKS[call['way']]}")
    if looks:
        text += ["## Worth a look", "", "Nothing here counts as a fault. The checks with a ~ know a few wordings only.", "", *(f"- {what} ({_some(names)})" for what, names in sorted(looks.items(), key=lambda item: -len(item[1]))[:MOST_REMARKS]), ""]
        if len(looks) > MOST_REMARKS:
            text += [f"And {len(looks) - MOST_REMARKS} more, from fewer calls. The .json has them all.", ""]
    if every_call:
        text += ["## The other calls", ""]
        for call in calls:
            if state(call) == "ok":
                text += [f"### {title(call)}", "", _folded(call, run["stand_in"]), ""]
    text += ["## About this run", "", *(f"- {line}" for line in about(run)), ""]
    return "\n".join(text)


def about(run: dict[str, Any]) -> list[str]:
    asked = run["asked"]
    lines = [f"Made {run['made']} from commit {run['commit']}, with {'the stand-in' if run['stand_in'] else run['model']}, in {run['took']:.0f} seconds."]
    if run["stand_in"]:
        lines.append(f"The clerk asked his model {asked['requests']} times. It was the script on this computer, so it cost nothing.")
    else:
        lines.append(f"{asked['requests']} requests, {asked['tokens_in']:,} tokens in and {asked['tokens_out']:,} out: about ${asked['dollars']:.2f}, at the price in `meter.py`. The limit was ${run['most_dollars']:g}.")
        if asked["guessed"]:
            lines.append(f"For {asked['guessed']} requests the service didn't say what they took, so the most they could have taken is counted.")
    if run.get("stopped"):
        lines.append(f"**It stopped at the limit of {run['stopped']}.** {run['left_out']} calls were never made.")
    return lines


# ---- Two runs side by side ----

_WORSE = {"ok": 0, "missed": 1, "WRONG": 2}
_COUNTS = (("turns", "turns"), ("said_twice", "sentences said twice"), ("asked_again", "~asked again"), ("yes_again", "asked for the same yes again"), ("slow", f"answers over {checks.SLOW_SECONDS:g} s"))


def _by_caller(run: dict[str, Any], by_way: bool) -> dict[tuple, list[dict[str, Any]]]:
    found: dict[tuple, list] = defaultdict(list)
    for call in run["calls"]:
        if finished(call) or call.get("wrong"):
            found[(call["name"], call["way"] if by_way else "")].append(call)
    return found


def _how_bad(calls: list[dict[str, Any]]) -> tuple[float, float]:
    """The share of calls with something wrong, then the share with a fault at all."""
    states = [_WORSE[state(call)] for call in calls]
    return sum(one == 2 for one in states) / len(states), sum(one > 0 for one in states) / len(states)


def compare(before: dict[str, Any], after: dict[str, Any]) -> tuple[str, bool]:
    """What got better and what got worse, and whether anything did get worse."""
    ways = [{call["way"] for call in run["calls"]} for run in (before, after)]
    by_way = bool(ways[0] & ways[1])  # Else it's one clerk against the other.
    old, new = _by_caller(before, by_way), _by_caller(after, by_way)
    both = [key for key in new if key in old]
    better = [key for key in both if _how_bad(new[key]) < _how_bad(old[key])]
    worse = [key for key in both if _how_bad(new[key]) > _how_bad(old[key])]
    added = [key for key in new if key not in old]
    fresh = [key for key in added if _how_bad(new[key])[0]]  # A new caller with whom something goes wrong counts too.
    text = [f"# Two runs side by side: {len(worse)} got worse, {len(better)} got better", ""]
    if before["stand_in"] and after["stand_in"]:
        text += [f"> {STAND_IN}", ""]
    elif before["stand_in"] != after["stand_in"]:
        text += ["> **One of them is on the stand-in and the other on a real model.** They don't measure the same thing, so read nothing into the difference.", ""]
    else:
        text += ["> A real model says something else each time. One call more or less proves nothing: run each caller several times with `--times` before you believe a small difference.", ""]
    for name, keys in (("Worse", worse), ("Better", better)):
        text += [f"## {name}", ""] + ([] if keys else ["None.", ""])
        for key in keys:
            text += [f"### {' '.join(filter(None, (key[0], f'({CLERKS[key[1]]})' if key[1] else '')))}: {_states(old[key])} → {_states(new[key])}", ""]
            was, now = _reasons(old[key]), _reasons(new[key])
            text += [*(f"- new: {why}" for why in now if why not in was), *(f"- gone: {why}" for why in was if why not in now), ""]
            if name == "Worse":
                text += [_folded(max(new[key], key=lambda call: _WORSE[state(call)]), after["stand_in"]), ""]
    still = [key for key in both if key not in better and key not in worse and _how_bad(new[key])[1]]
    rows = []
    for name, what in _COUNTS:
        sums = [sum(call["numbers"][name] for key in both for call in runs[key]) / max(1, sum(len(runs[key]) for key in both)) for runs in (old, new)]
        rows.append((what, f"{sums[0]:.2f}", f"{sums[1]:.2f}", f"{sums[1] - sums[0]:+.2f}" if abs(sums[1] - sums[0]) >= 0.005 else "same"))
    text += ["## A call on average", "", table(("", "before", "after", "change"), rows), ""]
    notes = [f"Before: {before['made']}, commit {before['commit']}. After: {after['made']}, commit {after['commit']}. {len({key[0] for key in both})} callers are in both."]
    notes += [f"As faulty as before: {', '.join(' '.join(filter(None, (key[0], f'({CLERKS[key[1]]})' if key[1] else ''))) for key in still)}."] if still else []
    notes += [f"Only in the later run: {', '.join(sorted({key[0] for key in added}))}."] if added else []
    gone = sorted({key[0] for key in old if key not in new})
    notes += [f"**Only in the earlier run, so nobody looked at them now: {', '.join(gone)}.**"] if gone else []
    notes += [f"**Something is wrong with a caller who is new: {', '.join(key[0] for key in fresh)}.** See the page of that run."] if fresh else []
    return "\n".join([*text, "## About the two", "", *(f"- {line}" for line in notes), ""]), bool(worse or fresh or gone)


def _states(calls: list[dict[str, Any]]) -> str:
    states = [state(call) for call in calls]
    return states[0] if len(states) == 1 else ", ".join(f"{states.count(one)} {one}" for one in ("ok", "missed", "WRONG") if one in states)


def _reasons(calls: list[dict[str, Any]]) -> list[str]:
    return list(dict.fromkeys(why for call in calls for why in (*call["wrong"], *call["missed"])))
