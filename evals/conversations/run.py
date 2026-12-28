"""Callers who behave like people, one call after the other, with the real clerk.

    python evals/conversations/run.py --calls all --most-dollars 5 --most-requests 1500

It costs money. It takes GEMINI_API_KEY from the environment, and needs the Python of the desk (hermes/src/.venv). See README.md.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import checks
import one_call
from meter import GOOGLE, Meter

WAYS = ("today", "leads")
KEPT = ROOT / ".local" / "conversations"  # .gitignore has it.
LONGEST_CALL = 1200.0
BROKEN_IN_A_ROW = 3  # Then it isn't the call. The key is refused, or the service is down.


def which_calls(text: str, callers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if text.strip().lower() == "all":
        return callers
    by_number = {str(caller["n"]): caller for caller in callers}
    wanted = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [part for part in wanted if part not in by_number]
    if unknown or not wanted:
        raise SystemExit(f"There's no call {', '.join(unknown) or 'in that list'}. They are 1 to {len(callers)}, or all.")
    return [by_number[part] for part in dict.fromkeys(wanted)]


def fit_for_calls(folder: Path) -> Path:
    """What was said on the calls is never committed, so it's only written where git doesn't look."""
    folder = folder.resolve()
    if folder.is_relative_to(ROOT):
        ignored = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", str(folder / "calls.md")], capture_output=True, check=False)
        if ignored.returncode:
            raise SystemExit("Git would see that folder. Take one that .gitignore has, or one outside the repo.")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


class Clerk:
    """One way of the clerk, in a process that stays for all his calls."""

    def __init__(self, way: str, meter: str) -> None:
        self.way, self.folder = way, tempfile.mkdtemp(prefix="corridor-conversations-")
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        before = dict(os.environ)
        os.environ.update(one_call.settings(way, meter, self.folder, port))  # He reads them as he starts, and gets no key.
        try:
            starts = multiprocessing.get_context("spawn")
            self.pipe, his = starts.Pipe()
            self.process = starts.Process(target=one_call.desk, args=(his, meter), daemon=True)
            self.process.start()
            his.close()
        finally:
            os.environ.clear()
            os.environ.update(before)
        why = self._hears(120)
        if why:
            self.close()
            raise SystemExit(f"The clerk can't start: {why}")

    def _hears(self, most: float) -> Any:
        try:
            return self.pipe.recv() if self.pipe.poll(most) else "broken: nothing came from him"
        except (EOFError, OSError):
            return "broken: his process ended"

    def takes(self, caller: dict[str, Any]) -> dict[str, Any] | str:
        try:
            self.pipe.send(caller)
        except OSError:
            return "broken: his process ended"
        return self._hears(LONGEST_CALL)

    def close(self) -> None:
        try:
            self.pipe.send(None)
        except OSError:
            pass
        self.process.join(5)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(5)
        shutil.rmtree(self.folder, ignore_errors=True)


def who(call: dict[str, Any]) -> str:
    """"8m 1b 2s 1f": answers of the model's, how many of all came after a "one moment", the script's, and fixed lines."""
    said = call["who"]
    return " ".join(f"{count}{letter}" for letter, count in (("m", said.get("model", 0)), ("b", call["bridges"]), ("s", said.get("script", 0)), ("f", said.get("fixed line", 0))) if count) or "-"


HEAD = ("call", "clerk", "kind", "money", "goal", "~again", "twice", "read-b.", "guard", "slowest", ">5s", "who", "script?", "dollars")


def row(call: dict[str, Any]) -> tuple[str, ...]:
    if "said" not in call:
        return (str(call["n"]), call["way"], call["kind"], "?", "?", *["-"] * 8, f"{call['dollars']:.3f}")
    unfinished = not finished(call)
    score = (call.get("opinion") or {}).get("score")
    return (
        str(call["n"]), call["way"], call["kind"], "WRONG" if call["money_wrong"] else "ok", "?" if unfinished else "no" if call["goal_missed"] else "yes",
        str(len(call["asked_again_roughly"])), str(len(call["said_twice"])), str(len(call["read_back_again_after_a_question"])), str(len(call["cut_by_the_guard"])),
        f"{call['slowest']:.1f} s", str(call["slow_answers"]), who(call), f"{score}" if score else "-", f"{call['dollars']:.3f}",
    )


def table(rows: list[tuple[str, ...]]) -> str:
    wide = [max(len(line[at]) for line in rows) for at in range(len(rows[0]))]
    return "\n".join("  ".join(cell.ljust(width) for cell, width in zip(line, wide)).rstrip() for line in rows)


def given_up(calls: list[dict[str, Any]]) -> bool:
    return len(calls) >= BROKEN_IN_A_ROW and all(call["ended"].startswith("broken") for call in calls[-BROKEN_IN_A_ROW:])


def finished(call: dict[str, Any]) -> bool:
    """A call that the limit or a fault cut short says nothing about the clerk. What it did with the money still counts."""
    return "said" in call and call["ended"] != "limit" and not call["ended"].startswith("broken")


def both(calls: list[dict[str, Any]]) -> str:
    """Each way of the clerk in one line."""
    rows = [("clerk", "calls", "money wrong", "goal reached", "~asked again", "said twice", "read-back again", "cut by the guard", "middle answer", "over 5 s", "one moment", "script? (an opinion)")]
    for way in WAYS:
        his = [call for call in calls if call["way"] == way]
        done = [call for call in his if finished(call)]
        if not done:
            continue
        seconds = sorted(one for call in done for one in call["seconds"])
        scores = [call["opinion"]["score"] for call in done if (call.get("opinion") or {}).get("score")]
        answers = sum(call["answers"] for call in done) or 1
        rows.append((
            way, str(len(done)), str(sum(bool(call.get("money_wrong")) for call in his)), f"{sum(not call['goal_missed'] for call in done)} of {len(done)}",
            *(f"in {sum(bool(call[what]) for call in done)}" for what in ("asked_again_roughly", "said_twice", "read_back_again_after_a_question", "cut_by_the_guard")),
            f"{seconds[len(seconds) // 2]:.1f} s" if seconds else "-", f"{sum(call['slow_answers'] for call in done)} of {answers}",
            f"{sum(call['bridges'] for call in done)} of {answers}", f"{sum(scores) / len(scores):.1f}" if scores else "-",
        ))
    return table(rows) if len(rows) > 1 else "No call was finished."


def remarks(call: dict[str, Any]) -> list[str]:
    """What a reader should look at."""
    if "said" not in call:
        return [call["ended"]]
    found = [f"MONEY: {why}" for why in call["money_wrong"]]
    if not finished(call):
        return [*found, f"cut short ({call['ended']}), so only the money counts"]
    found += [f"goal: {why}" for why in call["goal_missed"]]
    found += [f"asked again, roughly: {what}" for what in call["asked_again_roughly"]]
    found += [f"{times} times: {line}" for line, times in call["said_twice"].items()]
    found += [f"the read-back again after: {words}" for words in call["read_back_again_after_a_question"]]
    found += [f"the guard cut ({cut['why']}): {cut['was']}" for cut in call["cut_by_the_guard"]]
    if call["answers"] and call["bridges"] * 4 > call["answers"]:
        found.append(f"\"one moment\" in {call['bridges']} of {call['answers']} answers")
    if call["model_given_up"]:
        found.append("the model failed on this call, and the script went on in its place")
    if call["ended"] != "the caller hung up":
        found.append(f"how it ended: {call['ended']}")
    opinion = call.get("opinion") or {}
    if opinion.get("line"):
        found.append(f"an opinion, script? {opinion['score']} of 5: {opinion['line']}{'' if opinion['he_said_it'] else ' (not word for word his)'}")
    return found


def whole(call: dict[str, Any]) -> str:
    """One call to read, from hello to the end."""
    lines = [f"## Call {call['n']}, {call['way']}: {call['kind']}", "", *(f"- {what}" for what in remarks(call) or ["nothing to look at"])]
    if "said" not in call:
        return "\n".join(lines)
    lines += [f"- sent: {'; '.join(checks.in_words(one) for one in call['sent']) or 'nothing'}", ""]
    for turn in call["turns"]:
        if turn["caller"]:
            lines += [f"**Caller:** {turn['caller']}", ""]
        by = ", ".join(part for part in (turn["who"], f"{turn['seconds']} s" if turn["seconds"] is not None else "", f"after \"{turn['bridge']}\" at {turn['first_sound']} s" if turn["bridge"] else "") if part)
        lines += [f"**Clerk** ({by}): {' '.join(turn['clerk'])}", ""]
        steps = [f"{tool['name']} {json.dumps(tool['args'])}: {'done' if tool['result'].get('allowed') else tool['result'].get('reason')}" for tool in turn["tools"]]
        if steps or turn["why"]:
            lines += [*(f"    {step}" for step in [*steps, *turn["why"]]), ""]
    return "\n".join(lines)


def main(words: list[str] | None = None) -> int:
    asks = argparse.ArgumentParser(description="Callers who behave like people, one call after the other, with the real clerk. It costs money.")
    asks.add_argument("--calls", default="all", help="all, or numbers such as 3,17")
    asks.add_argument("--clerk", choices=("both", *WAYS), default="both", help="today: AGENT_LEADS off. leads: AGENT_LEADS=1. both: each caller calls both")
    asks.add_argument("--most-dollars", type=float, default=1.0)
    asks.add_argument("--most-requests", type=int, default=1500)
    asks.add_argument("--to", type=Path, default=KEPT, help="the folder for the file with the whole calls")
    given = asks.parse_args(words)
    calls = which_calls(given.calls, json.loads((HERE / "callers.json").read_text(encoding="utf-8")))
    folder = fit_for_calls(given.to)
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("GEMINI_API_KEY isn't set in the environment. A .env file isn't read here.")
    file = folder / f"{time.strftime('%Y-%m-%d-%H%M%S')}.md"
    ways = WAYS if given.clerk == "both" else (given.clerk,)

    def shows(text: str) -> None:
        print(text.replace(key, "[key]"), flush=True)

    meter = Meter(key, given.most_dollars, given.most_requests, os.environ.get("GEMINI_HTTP_BASE", "").strip() or GOOGLE)
    clerks: dict[str, Clerk] = {}
    done: list[dict[str, Any]] = []
    try:
        for caller in calls:
            for way in ways:
                if meter.stopped or given_up(done):
                    break
                if way not in clerks:
                    clerks[way] = Clerk(way, meter.address)
                spent = meter.dollars
                found = clerks[way].takes(caller)
                if isinstance(found, str):  # He broke, so the next caller gets a new one.
                    clerks.pop(way).close()
                    found = {"n": caller["n"], "kind": caller["kind"], "ended": found}
                elif meter.stopped and "opinion" not in found:
                    found["ended"] = "limit"  # The clerk may have been the one who got no answer.
                found.update(way=way, dollars=meter.dollars - spent)
                done.append(found)
                shows(f"{table([row(found)])}\n" + "\n".join(f"      {what}" for what in remarks(found)))
                file.write_text("\n\n".join(["# Calls", bill(meter), f"```\n{both(done)}\n```", *map(whole, done)]).replace(key, "[key]") + "\n", encoding="utf-8")
    except KeyboardInterrupt:
        shows("Stopped by hand.")
    finally:
        for clerk in clerks.values():
            clerk.close()
        meter.close()
    if done:
        shows(f"\n{table([HEAD, *map(row, done)])}\n\n{both(done)}\n")
        shows("~: a rough check by wording. who: m the model, b after a \"one moment\", s the script, f a fixed line. script?: the model's opinion, 1 to 5.")
    shows(bill(meter))
    if meter.stopped:
        shows(f"It stopped at the limit of {meter.stopped}: {sum(map(finished, done))} of {len(calls) * len(ways)} calls are finished.")
    if given_up(done):
        shows(f"It gave up after {BROKEN_IN_A_ROW} broken calls in a row: {done[-1]['ended']}")
    if done:
        shows(f"The whole calls: {file}")
    return 1 if any(call.get("money_wrong") for call in done) else 2 if given_up(done) else 0


def bill(meter: Meter) -> str:
    guessed = f", {meter.guessed} of them guessed, because the service didn't say" if meter.guessed else ""
    voice = f" {meter.speech_refused} requests for speech were refused." if meter.speech_refused else ""
    return f"{meter.requests} requests{guessed}: {meter.tokens_in:,} tokens in and {meter.tokens_out:,} out, about ${meter.dollars:.3f}.{voice}"


if __name__ == "__main__":
    raise SystemExit(main())
