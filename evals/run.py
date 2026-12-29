"""How good are the clerk's conversations? 53 callers, one command.

    python evals/run.py                                  on the stand-in: free, no key, nothing leaves this computer
    python evals/run.py --real --most-dollars 5          with the real model. It takes GEMINI_API_KEY from the environment, and costs money
    python evals/run.py compare before.json after.json   what got better, and what got worse

Use the Python of the desk (hermes/src/.venv/bin/python). See evals/README.md.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import queue
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE / "conversations"))

import callers
import one_call
import opinion
import report
import stand_in
from meter import GOOGLE, PRICE_IN, PRICE_OUT, Meter

WAYS = ("today", "leads")
KEPT = ROOT / ".local" / "evals"  # .gitignore has it.
LONGEST_CALL = 1200.0
BROKEN_IN_A_ROW = 3  # Then it isn't the call. The key is refused, or the service is down.


class Clerk:
    """One way of the clerk, in a process that stays for all his calls."""

    def __init__(self, way: str, meter: str, backend: Path, real: bool, judged: bool) -> None:
        self.folder = tempfile.mkdtemp(prefix="corridor-evals-")
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        with _ENVIRONMENT:
            before = dict(os.environ)
            os.environ.update(one_call.settings(way, meter, self.folder, port))  # He reads them as he starts, and gets no key.
            try:
                starts = multiprocessing.get_context("spawn")
                self.pipe, his = starts.Pipe()
                self.process = starts.Process(target=one_call.desk, args=(his, meter, str(backend), real, judged), daemon=True)
                self.process.start()
                his.close()
            finally:
                os.environ.clear()
                os.environ.update(before)
        if why := self._hears(120):
            self.close()
            raise RuntimeError(f"The clerk can't start: {why}")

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


_ENVIRONMENT = threading.Lock()


def all_calls(work: list[tuple[str, int, dict]], meter: Meter, backend: Path, real: bool, judged: bool, at_once: int, shows) -> tuple[list[dict[str, Any]], str]:
    """Several clerks side by side, each taking the next caller for his way. What broke comes back too."""
    waiting = {way: queue.SimpleQueue() for way in WAYS}
    for one in work:
        waiting[one[0]].put(one)
    done: list[dict[str, Any]] = []
    failed, in_a_row, lock = "", 0, threading.Lock()

    def desk(first: str) -> None:
        nonlocal failed, in_a_row
        for way in sorted(WAYS, key=lambda one: one != first):
            clerk = None
            try:
                while not meter.stopped and not failed:
                    try:
                        _, count, caller = waiting[way].get_nowait()
                    except queue.Empty:
                        break
                    clerk = clerk or Clerk(way, meter.address, backend, real, judged)
                    found = clerk.takes(caller)
                    if isinstance(found, str):  # He broke, so the next caller gets a new one.
                        clerk.close()
                        clerk, found = None, {"name": caller["name"], "kind": caller["kind"], "ended": found}
                    found |= {"way": way, "time": count}
                    if meter.stopped:  # Some of his answers may be the script's already, so this call says nothing about him.
                        found["ended"] = "limit"
                    with lock:
                        done.append(found)
                        in_a_row = in_a_row + 1 if found["ended"].startswith("broken") else 0
                        if in_a_row >= BROKEN_IN_A_ROW:
                            failed = f"{BROKEN_IN_A_ROW} calls broke one after the other: {found['ended']}"
                        shows(f"{len(done):>4} of {len(work)}  {report.state(found):<9}  {report.title(found)}")
            except Exception as exc:
                failed = failed or str(exc)
            finally:
                if clerk:
                    clerk.close()

    ways = list(dict.fromkeys(way for way, _, _ in work))
    desks = [threading.Thread(target=desk, args=(ways[at % len(ways)],), daemon=True) for at in range(min(at_once, len(work)))]
    for one in desks:
        one.start()
    try:
        for one in desks:
            while one.is_alive():
                one.join(0.5)  # So that Ctrl+C is heard.
    except KeyboardInterrupt:  # What was paid for is still written down.
        failed = "Stopped by hand."
        for one in desks:
            one.join(10)
    order = {(way, count, caller["name"]): at for at, (way, count, caller) in enumerate(work)}
    return sorted(done, key=lambda call: order[(call["way"], call["time"], call["name"])]), failed


# ---- What a real run may cost ----

# Counted on the stand-in, which sends the clerk's real requests with his real instructions and tools: for each thing a caller says, how often
# he asks his model, and how long a request is on average. A test counts them again, so that they don't go stale.
ASKS = {"today": 0.81, "leads": 1.52}
LETTERS = {"today": 25_700, "leads": 24_700}
LETTERS_IN_A_TOKEN = 4
CALLERS_TOKENS, JUDGES_TOKENS = 1000, 1300  # In, for one request of the caller's or the judge's, with half a call in it.
TOKENS_OUT = 250  # For any answer, with the thinking. A guess.


def likely(work: list[tuple[str, int, dict]], price: tuple[float, float], judged: bool, turns: float | None = None) -> tuple[int, float]:
    """Requests and dollars, if a real caller says as much as the stand-in does, or `turns` things."""
    requests = tokens = 0.0
    for way, _, caller in work:
        said = turns or len(caller["says"])
        requests += said * (ASKS[way] + 1) + judged
        tokens += said * (ASKS[way] * LETTERS[way] / LETTERS_IN_A_TOKEN + CALLERS_TOKENS) + judged * JUDGES_TOKENS
    return round(requests), (tokens * price[0] + requests * TOKENS_OUT * price[1]) / 1e6


# ---- The commands ----


def commit(backend: Path) -> str:
    def git(*words: str) -> str:
        return subprocess.run(["git", "-C", str(backend), *words], capture_output=True, text=True, check=False).stdout.strip()

    return (git("rev-parse", "--short", "HEAD") or "unknown") + (" with changes" if git("status", "--porcelain", "--", str(backend)) else "")


def fit_for_calls(folder: Path) -> Path:
    """What was said on real calls is never committed, so it's only written where git doesn't look."""
    folder = folder.resolve()
    if folder.is_relative_to(ROOT):
        ignored = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", str(folder / "calls.md")], capture_output=True, check=False)
        if ignored.returncode:
            raise SystemExit("Git would see that folder. Take one that .gitignore has, or one outside the repo.")
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def read_run(file: Path) -> dict[str, Any]:
    try:
        found = json.loads(file.read_text(encoding="utf-8"))
        found["calls"], found["stand_in"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"{file} isn't the result of a run ({type(exc).__name__}).") from None
    return found


def run(words: list[str]) -> int:
    asks = argparse.ArgumentParser(prog="run.py", description="The clerk's conversations, judged by code. Free on the stand-in, and with --real it costs money.")
    asks.add_argument("--callers", default="all", help="all, or files, names and kinds, such as tricks,mortgage")
    asks.add_argument("--list", action="store_true", help="show the callers and stop")
    asks.add_argument("--clerk", choices=("both", *WAYS), default="both", help="today: AGENT_LEADS off. leads: AGENT_LEADS=1. both: each caller calls both")
    asks.add_argument("--times", type=int, default=1, help="how often each caller calls. A real model says something else each time")
    asks.add_argument("--at-once", type=int, default=0, help="calls side by side. 4 on the stand-in, and 2 with the real model")
    asks.add_argument("--backend", type=Path, default=ROOT / "backend", help="the backend folder to try, such as one of an older checkout")
    asks.add_argument("--to", type=Path, default=KEPT, help="the folder for the result")
    asks.add_argument("--name", default="", help="the result's file name. Without it, the time")
    asks.add_argument("--every-call", action="store_true", help="put the calls that went well on the page too")
    asks.add_argument("--real", action="store_true", help="use the real model. It costs money, and needs GEMINI_API_KEY and --most-dollars")
    asks.add_argument("--most-dollars", type=float, help="with --real: it stops by itself before this is spent")
    asks.add_argument("--most-requests", type=int, default=5000, help="and before it asks more often than this")
    asks.add_argument("--opinion", action="store_true", help="with --real: a model's opinion on tone and naturalness too")
    asks.add_argument("--price-in", type=float, default=PRICE_IN, help="dollars for a million tokens in")
    asks.add_argument("--price-out", type=float, default=PRICE_OUT, help="and out")
    given = asks.parse_args(words)

    picked = callers.pick(callers.load(), given.callers)
    if given.list:
        for one in picked:
            print(f"{one['name']:<30} {one['kind']}")
        return 0
    ways = WAYS if given.clerk == "both" else (given.clerk,)
    work = [(way, count, caller) for count in range(1, max(1, given.times) + 1) for caller in picked for way in ways]
    key = os.environ.get("GEMINI_API_KEY", "").strip() if given.real else ""
    if given.real and not key:
        raise SystemExit("GEMINI_API_KEY isn't set in the environment. A .env file isn't read here.")
    if given.real and not (given.most_dollars and given.most_dollars > 0):
        raise SystemExit("Say what it may cost at most, such as --most-dollars 5.")
    if given.opinion and not given.real:
        raise SystemExit("--opinion needs --real. The stand-in has no opinion, and we don't make one up.")
    folder, backend = fit_for_calls(given.to), given.backend.resolve()
    if not (backend / "app" / "session.py").exists():
        raise SystemExit(f"There's no backend in {backend}.")
    price = (given.price_in, given.price_out)

    def shows(text: str) -> None:
        print(text.replace(key, "[key]") if key else text, flush=True)

    if given.real:
        requests, dollars = likely(work, price, given.opinion)
        shows(f"{len(work)} calls with the real model, at ${price[0]:g} for a million tokens in and ${price[1]:g} out.")
        shows(f"It costs ${given.most_dollars:g} at most: before that is spent, it stops by itself.")
        shows(f"Likely about ${dollars:.2f} in some {requests} requests, and up to ${likely(work, price, given.opinion, one_call.MOST_TURNS)[1]:.2f} if every call goes on for {one_call.MOST_TURNS} turns.")
        if dollars > given.most_dollars:
            shows("So it will probably stop before all the calls are made. Pick fewer with --callers, or raise the limit.")
        service = os.environ.get("GEMINI_HTTP_BASE", "").strip() or GOOGLE
    else:
        shows(f"{len(work)} calls on the stand-in: free, and nothing leaves this computer. It tests our code, not how well a real model talks.")
        service = stand_in.service(backend, one_call.settings("today", "http://127.0.0.1:9", tempfile.gettempdir(), 9) | {"FAKE_MODEL": "1"})
    began = time.monotonic()
    meter = Meter(key, given.most_dollars if given.real else float("inf"), given.most_requests if given.real else 10**9, service, price)
    try:
        done, failed = all_calls(work, meter, backend, given.real, given.opinion, given.at_once or (2 if given.real else 4), shows)
    finally:
        meter.close()
    found = {
        "stand_in": not given.real, "model": one_call.MODEL if given.real else stand_in.NAME, "made": time.strftime("%Y-%m-%d %H:%M"), "commit": commit(backend), "took": time.monotonic() - began,
        "most_dollars": given.most_dollars, "stopped": meter.stopped, "left_out": len(work) - len(done), "failed": failed,
        "asked": {name: getattr(meter, name) for name in ("requests", "bytes_in", "tokens_in", "tokens_out", "dollars", "guessed", "speech_refused")}, "calls": done,
    }
    name = given.name or f"{time.strftime('%Y-%m-%d-%H%M%S')}-{found['model']}"
    files = folder / f"{name}.json", folder / f"{name}.md"
    for file, text in zip(files, (json.dumps(found, ensure_ascii=False, indent=1), report.page(found, given.every_call))):
        file.write_text(text.replace(key, "[key]") if key else text, encoding="utf-8")
    if done:
        shows("\n" + report.summary(found) + "\n")
    for call in done:
        for why in (*(call.get("wrong") or ()), *((call.get("missed") or ()) if report.finished(call) else (f"cut short: {call['ended']}",))):
            shows(f"{report.state(call)}: {report.title(call)}: {why}")
    shows("\n" + "\n".join(report.about(found)))
    shows(f"To read: {files[1]}\nTo compare: {files[0]}")
    if failed:
        shows(f"It didn't get to the end. {failed}")
        return 2
    return 1 if any(call.get("wrong") for call in done) else 0


def main(words: list[str] | None = None) -> int:
    words = sys.argv[1:] if words is None else words
    what, rest = (words[0], words[1:]) if words[:1] and words[0] in ("compare", "sheet", "agree") else ("run", words)
    if what == "run":
        return run(rest)
    asks = argparse.ArgumentParser(prog=f"run.py {what}")
    if what == "compare":
        asks.add_argument("before", type=Path)
        asks.add_argument("after", type=Path)
        given = asks.parse_args(rest)
        text, worse = report.compare(read_run(given.before), read_run(given.after))
        print(text)
        return 1 if worse else 0
    asks.add_argument("run", type=Path, help="the .json of a run")
    if what == "sheet":
        asks.add_argument("--to", type=Path, default=KEPT / "marks", help="the folder for the calls to read and the table for your marks")
        given = asks.parse_args(rest)
        for file in opinion.sheet(read_run(given.run), fit_for_calls(given.to)):
            print(file)
        return 0
    asks.add_argument("marks", type=Path, help="marks.csv with your marks in it")
    given = asks.parse_args(rest)
    print(opinion.agree(read_run(given.run), given.marks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
