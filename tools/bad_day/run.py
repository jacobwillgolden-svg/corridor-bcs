"""All kinds of bad days, one call each, and what the callers heard. `python tools/bad_day/run.py --tree <a checkout>`, with the desk's own Python.

Each call has a server of its own, because a desk remembers for a minute that Google didn't answer. A dozen of them run side by side: they mostly wait.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
FAULTS = ("hang", "late", "break", "refuse")
WHO = {"hearing": ("hearing",), "model": ("model",), "voice": ("voice",), "all": ("hearing", "model", "voice")}


def days(seeds: int, share: str) -> dict[str, list[list[str]]]:
    """By name: the calls of that kind of day, as `caller.py` takes them."""
    found = {"normal": [["--seed", str(seed)] for seed in range(1, seeds + 1)]}
    for who, services in WHO.items():
        for when in ("once", "always"):
            found[f"{who}, {when}"] = [[*(f"--bad={service}:{fault}:{when}" for service in services), "--turns=0,1,2,3"] for fault in FAULTS]
    found["loud room"] = [["--loud", "--turns=0,1,2,3"], *(["--loud", f"--bad=hearing:{fault}:second", "--turns=0,1,2,3"] for fault in ("hang", "refuse"))]
    found[f"mixed, {float(share):.0%}"] = [[*(f"--bad={service}:any:{share}" for service in WHO["all"]), "--seed", str(seed)] for seed in range(1, 2 * seeds + 1)]
    return found


async def _call(tree: Path, given: list[str], starting: asyncio.Semaphore, running: asyncio.Semaphore) -> dict:
    async with running:
        await starting.acquire()
        one = await asyncio.create_subprocess_exec(
            sys.executable, str(HERE / "caller.py"), "--tree", str(tree), *given, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        reading = asyncio.create_task(one.stdout.read())
        problems = []
        async for line in one.stderr:
            if starting and line.strip() == b"up":
                starting.release()
                starting = None
            elif line.strip():
                problems.append(line.decode(errors="replace"))
        if starting:
            starting.release()
        said = await reading
        await one.wait()
        if not said.strip():
            raise SystemExit(f"{given}: no result\n{''.join(problems)[-3000:]}")
        return {"given": given, **json.loads(said)}


def _middle(values: list[float]) -> str:
    return f"{statistics.median(values):.1f}" if values else "-"


def _most(values: list[float]) -> str:
    return f"{max(values):.1f}" if values else "-"


def table(found: dict[str, list[dict]]) -> str:
    """Seconds, from the caller's last sound."""
    rows = [("day", "turns", "first word", "worst", "silence", "over 4 s", "answer", "worst", "over 9 s", "couldn't", "written", "moments", "sent", "model", "voice", "hearing")]
    for name, calls in found.items():
        turns = [turn for one in calls for turn in one["turns"]]
        first, silence, answer = ([turn[what] if turn[what] is not None else 45.0 for turn in turns] for what in ("first", "silence", "answer"))
        asked = [{"model": one["asked"].get("model", 0), "voice": sum(n for kind, n in one["asked"].items() if kind.startswith("voice")),
                  "hearing": sum(one["asked"].get(kind, 0) for kind in ("line", "recording", "second ear"))} for one in calls]  # fmt: skip
        rows.append((
            name, str(len(turns)), _middle(first), _most(first), _most(silence), str(sum(one > 4 for one in silence)), _middle(answer), _most(answer), str(sum(one > 9 for one in answer)),
            str(sum(turn["honest"] for turn in turns)), str(sum(bool(turn["written"]) for turn in turns)), str(sum(turn["moments"] for turn in turns)),
            "/".join(str(one["sent"]) for one in calls), *(f"{sum(one[kind] for one in asked) / max(1, len(turns)):.1f}" for kind in ("model", "voice", "hearing")),
        ))  # fmt: skip
    wide = [max(len(row[at]) for row in rows) for at in range(len(rows[0]))]
    return "\n".join("  ".join(cell.ljust(wide[at]) if not at else cell.rjust(wide[at]) for at, cell in enumerate(row)) for row in rows)


async def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("--tree", type=Path, default=TREE)
    ask.add_argument("--only", default="", help="days whose name has this in it")
    ask.add_argument("--seeds", type=int, default=3)
    ask.add_argument("--share", default="0.2", help="of the requests on a mixed day that are bad")
    ask.add_argument("--at-a-time", type=int, default=14)
    ask.add_argument("--out", type=Path)
    given = ask.parse_args()
    starting, running = asyncio.Semaphore(3), asyncio.Semaphore(given.at_a_time)
    wanted = {name: calls for name, calls in days(given.seeds, given.share).items() if given.only in name}
    done = await asyncio.gather(*(_call(given.tree.resolve(), call, starting, running) for calls in wanted.values() for call in calls))
    left = iter(done)
    found = {name: [next(left) for _ in calls] for name, calls in wanted.items()}
    if given.out:
        given.out.write_text(json.dumps(found, indent=1), encoding="utf-8")
    print(table(found))


if __name__ == "__main__":
    asyncio.run(main())
