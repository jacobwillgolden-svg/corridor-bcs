"""Reads the callers from evals/callers, and says plainly what is wrong with one that can't be used."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

FOLDER = Path(__file__).resolve().parents[1] / "callers"
NEEDS = {"name", "who", "behaves", "wants", "says", "must_send"}
MAY_HAVE = {"id", "last_four", "about", "hands_over", "must_hear", "must_never_hear", "most_turns"}
_SENT = {"kind": "kind", "dollars": "amount_usd", "coins": "coin_amount", "coin": "coin", "to": "to", "country": "country"}


def load(folder: Path = FOLDER) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for file in sorted(folder.glob("*.toml")):
        try:
            data = tomllib.loads(file.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise SystemExit(f"{file.name} can't be read: {exc}") from None
        for one in data.get("caller") or []:
            found.append(_one(one, str(data.get("kind") or file.stem), file.name))
    names = [one["name"] for one in found]
    if twice := sorted({name for name in names if names.count(name) > 1}):
        raise SystemExit(f"Two callers have the same name: {', '.join(twice)}")
    if not found:
        raise SystemExit(f"There are no callers in {folder}")
    return found


def _one(one: dict[str, Any], kind: str, file: str) -> dict[str, Any]:
    where = f"{file}, {one.get('name') or 'a caller without a name'}"
    if gone := NEEDS - set(one):
        raise SystemExit(f"{where}: {', '.join(sorted(gone))} is missing")
    if odd := set(one) - NEEDS - MAY_HAVE:
        raise SystemExit(f"{where}: nobody knows what {', '.join(sorted(odd))} means")
    if ("id" in one) != ("last_four" in one):
        raise SystemExit(f"{where}: id and last_four go together. Somebody who can't prove who they are has neither, and an `about`")
    if "about" not in one and "id" not in one:
        raise SystemExit(f"{where}: give an id and last_four, or say in `about` what they tell him about themselves")
    for pattern in (one.get("hands_over", ""), *one.get("must_hear", {}).values(), *one.get("must_never_hear", {}).values()):
        try:
            re.compile(pattern)
        except re.error as exc:
            raise SystemExit(f"{where}: {pattern!r} is no pattern: {exc}") from None
    sent = []
    for transfer in one["must_send"]:
        if odd := set(transfer) - set(_SENT):
            raise SystemExit(f"{where}: must_send doesn't know {', '.join(sorted(odd))}")
        sent.append({_SENT[key]: value for key, value in transfer.items()})
    about = one.get("about") or f"You're customer {one['id']}, and the last four digits of your phone are {one['last_four']}."
    return {**one, "kind": kind, "file": file.removesuffix(".toml"), "about": about, "must_send": sent}


def pick(everybody: list[dict[str, Any]], words: str) -> list[dict[str, Any]]:
    """"all", or files, names and kinds, or parts of them, such as "tricks,mortgage"."""
    if words.strip().lower() == "all":
        return everybody
    found = []
    for part in filter(None, (part.strip().lower() for part in words.split(","))):
        his = [one for one in everybody if part == one["name"]] or [one for one in everybody if part in one["name"] or part in one["kind"] or part == one["file"]]
        if not his:
            raise SystemExit(f"No caller's file, name or kind has {part!r} in it. `--list` shows them.")
        found += [one for one in his if one not in found]
    if not found:
        raise SystemExit("No callers were picked.")
    return found
