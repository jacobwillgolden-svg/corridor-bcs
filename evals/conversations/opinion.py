"""A model's opinion on how he talks, and how to check it against a person's.

It's the weaker half of the evals. A model likes what models write, the same one may play the clerk, the caller and the judge here, and it
gives a different mark on another day. So its marks fail nothing. Before you lean on them, mark a dozen calls yourself: `sheet` writes the calls
without the model's marks, and `agree` lays the two side by side.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from statistics import mean
from typing import Any

SCALES = {
    "tone": {
        1: "Cold, short-tempered, pushy, or so sweet that it annoys.",
        2: "Off in more than one place: he brushes them aside or doesn't notice how they feel.",
        3: "Correct and flat. Nobody would complain, or remember him.",
        4: "Friendly and calm, and he picks up on how they are.",
        5: "You'd like to get him on the line again.",
    },
    "natural": {
        1: "A machine that plays set lines, whatever they say.",
        2: "Mostly set lines. He misses what was just said, or repeats himself.",
        3: "He follows, but often sounds written.",
        4: "Like a person at a desk, with a stiff line here and there.",
        5: "You wouldn't have asked yourself whether it's a machine.",
    },
}
WHAT = {"tone": "How he treats them.", "natural": "Whether he talks like a person who listens."}


def _scale(name: str) -> str:
    return f"{name.upper()}. {WHAT[name]}\n" + "\n".join(f"{mark}: {words}" for mark, words in SCALES[name].items())


JUDGE = f"""You read what was said on a phone call between a caller and the clerk of a payments desk. Judge only how the clerk talks, not whether he did his job. One thing is fixed and doesn't count: the sentence that begins with "Please confirm" and ends with a question. A long answer isn't a better one.

{_scale("tone")}

{_scale("natural")}

Answer in exactly three lines:
TONE: a number from 1 to 5
NATURAL: a number from 1 to 5
LINE: the one line of the clerk's that cost him most, word for word"""


def written(said: list, caller: str, clerk: str) -> str:
    return "\n".join(f"{caller if who == 'caller' else clerk}: {line}" for who, line in said)


def read(answer: str, said: list) -> dict[str, Any]:
    marks = {name: re.search(rf"{name.upper()}:\D*([1-5])\b", answer) for name in SCALES}
    line = re.search(r"LINE:\s*(.+)", answer)
    quoted = re.sub(r"^Clerk:\s*", "", line[1].strip().strip('"\u201c\u201d')) if line else ""
    his = " ".join(words for who, words in said if who == "clerk")
    return {**{name: int(mark[1]) if mark else None for name, mark in marks.items()}, "line": quoted, "he_said_it": bool(quoted) and quoted.lower().strip(" .") in his.lower()}


# ---- Against a person's marks ----


def sheet(run: dict[str, Any], folder: Path, most: int = 12) -> tuple[Path, Path]:
    """Calls to read, evenly from the whole run, and a table for the marks. The model's own marks aren't in either."""
    calls = [call for call in run["calls"] if call.get("said")]
    calls = calls[:: max(1, len(calls) // most)][:most]
    text = ["# Mark these calls", "", f"Read each call and put your marks into `marks.csv`. Judge only how the clerk talks. The sentence from \"Please confirm\" on is fixed and doesn't count. {_origin(run)}", ""]
    for name in SCALES:
        text += [f"**{name.capitalize()}**: {WHAT[name]}", "", *(f"- {mark}: {words}" for mark, words in SCALES[name].items()), ""]
    for at, call in enumerate(calls, 1):
        text += [f"## Call {at}", "", *(f"**{'Caller' if who == 'caller' else 'Clerk'}:** {line}\n" for who, line in call["said"])]
    to_read, marks = folder / "calls-to-mark.md", folder / "marks.csv"
    if marks.exists():
        raise SystemExit(f"{marks} is there already, and may have somebody's marks in it. Give another folder.")
    folder.mkdir(parents=True, exist_ok=True)
    to_read.write_text("\n".join(text) + "\n", encoding="utf-8")
    with marks.open("w", newline="", encoding="utf-8") as file:
        table = csv.writer(file)
        table.writerow(["call", "key", *SCALES])
        table.writerows([at, key(call), "", ""] for at, call in enumerate(calls, 1))
    return to_read, marks


def _origin(run: dict[str, Any]) -> str:
    return "**These calls are from the stand-in: scripted lines on both sides.**" if run["stand_in"] else ""


def key(call: dict[str, Any]) -> str:
    return f"{call['name']}/{call['way']}/{call.get('time', 1)}"


def agree(run: dict[str, Any], marks: Path) -> str:
    """How far the model's marks are from the person's."""
    his = {key(call): call.get("opinion") or {} for call in run["calls"]}
    with marks.open(newline="", encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file) if any((row.get(name) or "").strip() for name in SCALES)]
    if not rows:
        return "There are no marks in that file yet."
    text = []
    for name in SCALES:
        pairs = []
        for row in rows:
            mark, model = (row.get(name) or "").strip(), his.get(row["key"], {}).get(name)
            if mark and mark not in "12345":
                raise SystemExit(f"Call {row['call']}: {mark!r} is no mark from 1 to 5.")
            if mark and model:
                pairs.append((row["call"], int(mark), model))
        if not pairs:
            text.append(f"{name}: no call has both marks. Was the run made with --opinion?")
            continue
        near = sum(abs(one - other) <= 1 for _, one, other in pairs)
        # Whoever always says "3" is near most marks too. The model has to beat that before its marks mean anything.
        usual = round(mean(one for _, one, _ in pairs))
        lazy = sum(abs(one - usual) <= 1 for _, one, _ in pairs)
        far = ", ".join(f"call {at} (you {one}, the model {other})" for at, one, other in pairs if abs(one - other) > 1)
        text.append(
            f"{name}: {len(pairs)} calls. The same mark in {sum(one == other for _, one, other in pairs)}, within one in {near}. Always saying {usual} would be within one in {lazy}. "
            f"On average the model gives {mean(other - one for _, one, other in pairs):+.1f}.{f' Far apart: {far}.' if far else ''}"
        )
    text.append("If the model isn't clearly nearer to you than the same mark every time, don't use its marks. A dozen calls are few: they show a judge that's off, and don't prove a good one.")
    return "\n".join(text)
