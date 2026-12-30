"""One call to a desk whose Google has a bad day, and what the caller hears of it.

The desk is the real server in a process of its own. The caller is what the page is to it: sound goes out in pieces of 40 ms as it's spoken, his
voice is played as the page plays it, and every silence is measured from the caller's last sound, not from when the desk knows of it.
"""

from __future__ import annotations

import argparse
import array
import ast
import asyncio
import contextlib
import json
import os
import secrets
import shlex
import shutil
import socket
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import uvicorn
import websockets

from google import Google, recording, speech

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
FRAME = 1280  # Bytes: 40 ms.
STOPPED = 0.64  # Seconds of silence after which the page says that a line is over (SILENCE_FRAMES in live.ts).
SPOKEN = 1.3  # Seconds that a line of the caller's takes here. Nothing depends on it.
CUSHION = 0.3  # Seconds of him that are there before he begins (audio.ts).
PING = 2.0  # Seconds between two signs of life, in which the page says what it has had (line.ts).
LONGEST = 45.0  # For one answer.
A_LINE = speech("How every line begins.")

WISH = {"kind": "send_dollars", "amount_usd": 250, "destination": "Panama", "recipient_name": "Maria Gonzalez"}
LINES = [
    "You're a funny little man, what are you?",
    "I'm CUST-1001 and the last four is 4412.",
    "Send 250 dollars to Maria Gonzalez in Panama.",
    "Yes, send it.",
    "What would 300 to Turkey cost me?",
    "Do you ever get bored in there?",
]
ANSWERS = {
    "funny little": ["I'm an AI with a telephone, so there's no window for me to stare out of."],
    "CUST-1001": ["Got you. What are we doing today?"],
    "250 dollars": [{"content": "Panama it is.", "tool_calls": [{"name": "prepare_transfer", "arguments": WISH}]}],
    "Yes, send it": ["Off it goes. Maria should have it in about 12 minutes."],
    "300 to Turkey": [
        {"content": "", "tool_calls": [{"name": "get_quote", "arguments": {"kind": "send_dollars", "amount_usd": 300, "destination": "Turkey"}}]},
        "I've got the price in front of me. Want me to get it ready, and who is it for?",
    ],
    "get bored": ["Never. There's always another page to read, and I like the company."],
}


def said_in(tree: Path, module: str, *names: str) -> list[str]:
    """Lines that stand in a module of the desk's, read and not run."""
    found, file = [], tree / "backend" / "app" / module
    for node in ast.parse(file.read_text(encoding="utf-8")).body if file.exists() else []:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in names:
            with contextlib.suppress(ValueError):
                value = ast.literal_eval(node.value)
                found += [value] if isinstance(value, str) else [one for one in value if isinstance(one, str)]
    return found


def moments(tree: Path) -> set[str]:
    """Said in place of silence. They are no answer."""
    return {*said_in(tree, "lead.py", "BRIDGES"), *said_in(tree, "in_time.py", "MOMENTS")}


def honest(tree: Path) -> set[str]:
    """He says that he couldn't get it."""
    return {*said_in(tree, "lead.py", "LOST", "TANGLED"), *said_in(tree, "config.py", "MISHEARD", "CANT_HEAR"), *said_in(tree, "in_time.py", "NOT_HEARD", "READ_IT")}


class Page:
    """What the caller hears, by the clock."""

    def __init__(self, moment: set[str], sorry: set[str]) -> None:
        self.moment = moment
        self.tunes = {speech(line)[2:4]: line for line in sorted(moment | sorry)}  # He may say one of these while another stands on the screen.
        self.got = 0
        self.line = self.saying = ""
        self.said: list[dict] = []  # What he says now, and all pieces of sound and writing: when each begins and ends, and of which line.
        self.end, self.early = 0.0, []
        self.turn, self.played = 0, 0
        self.arrived: list[tuple[float, float]] = []  # Each piece of his voice: when, and how long it is.
        self.mic, self.over, self.sent, self.news = False, False, [], asyncio.Event()

    def take(self, message: str | bytes) -> dict:
        now = time.monotonic()
        if isinstance(message, bytes):
            self.got += 1
            seconds = len(message) / 48_000
            self.arrived.append((now, seconds))
            if message[:2] == A_LINE[:2] and message[4:200] == A_LINE[4:200]:  # The first piece of one.
                self._begin(now)
                self.saying = self.tunes.get(message[2:4], self.line)
            self.early.append(seconds)
            if self.end > now or sum(self.early) >= CUSHION:
                self._begin(now)
            return {}
        said = json.loads(message)
        kind = said.get("type")
        self.got += kind not in ("line", "gone", "pong")
        self._begin(now)  # Whatever comes after his voice, there's no more of that piece to wait for.
        if kind == "agent":
            self.line = self.saying = said["text"]
        elif kind == "voice":
            start = max(now, self.end)
            self.end = start + 0.6 + 0.06 * len(said["text"])
            self.said.append({"from": start, "to": self.end, "how": "written", "line": self.line})
        elif kind == "flush":
            self.end = min(self.end, now)
            self.said = [{**one, "to": min(one["to"], now)} for one in self.said if one["from"] < now]
        elif kind == "turn":
            self.turn = said["n"]
        elif kind == "ready":
            self.mic = bool(said["mic"])
        elif kind == "mic" or kind == "mode" and said["mode"] != "live":
            self.mic = False
        elif kind == "ended":
            self.over = True
        self.news.set()
        return said

    def _begin(self, now: float) -> None:
        if not self.early:
            return
        start = max(now, self.end)
        self.end = start + sum(self.early)
        self.early.clear()
        last = self.said[-1] if self.said else None
        if last and last["how"] == "aloud" and last["line"] == self.saying and abs(start - last["to"]) < 0.001:
            last["to"] = self.end
        else:
            self.said.append({"from": start, "to": self.end, "how": "aloud", "line": self.saying})

    def since(self, last_sound: float, at: int) -> dict:
        """What the caller waited for since then: seconds to his first word and to his answer, and the longest silence before he had said it all."""
        mine = self.said[at:]
        begins, silence = last_sound, 0.0
        for one in mine:
            silence, begins = max(silence, one["from"] - begins), max(begins, one["to"])
        answers = [one for one in mine if one["line"] not in self.moment]
        aloud = [one for one in mine if one["how"] == "aloud"]
        return {
            "first": round(mine[0]["from"] - last_sound, 2) if mine else None, "answer": round(answers[0]["from"] - last_sound, 2) if answers else None,
            "silence": round(silence, 2), "aloud": round(aloud[0]["from"] - last_sound, 2) if aloud else None,
            "moments": len({one["from"] for one in mine if one["line"] in self.moment}), "written": sum(one["how"] == "written" for one in mine),
            "line": answers[-1]["line"] if answers else "", "lines": list(dict.fromkeys(one["line"] for one in mine)),
        }


def _free_port() -> int:
    with socket.socket() as one:
        one.bind(("127.0.0.1", 0))
        return one.getsockname()[1]


def _keep_lines(tree: Path, env: dict[str, str]) -> None:
    """As on a server that has run for a day: the lines he says word for word are there, and so is each "one moment"."""
    extra = [*sorted(moments(tree)), *sorted(honest(tree))]
    code = (
        "import sys, json; sys.path.insert(0, sys.argv[1])\nfrom google import speech\nfrom app import gemini, said_before, stock\n"
        "for line in {*stock.LINES, *json.loads(sys.argv[2])}: said_before.keep(line, speech(gemini.as_read(line)))"
    )
    import subprocess

    subprocess.run([sys.executable, "-c", code, str(HERE), json.dumps(extra)], env={**env, "PYTHONPATH": str(tree / "backend")}, check=True, cwd=tree / "backend")


class Desk:
    """The real server, with no key but a made-up one and nobody to ask but the stand-in."""

    def __init__(self, tree: Path, google: int, kept: bool, **more: str) -> None:
        self.tree, self.port, self.home = tree, _free_port(), Path(tempfile.mkdtemp(prefix="bad-day-"))
        self.env = {
            "PATH": os.environ["PATH"], "HOME": str(self.home), "GEMINI_API_KEY": "made-up", "GEMINI_HTTP_BASE": f"http://127.0.0.1:{google}",
            "EARS_URL": f"ws://127.0.0.1:{google}/listen", "AGENT_LEADS": "1", "LIVE_RATES": "0", "FAKE_MODEL_PORT": str(_free_port()), "FRONTEND_DIST": str(tree / "frontend" / "dist"),
            "DATABASE_PATH": str(self.home / "corridor.db"), "HERMES_HOME": str(self.home / "hermes"), "SAID_DIR": str(self.home / "said"),
            "HERMES_SRC": os.environ.get("HERMES_SRC") or str(TREE / "hermes" / "src"), "TTS_SECOND": "", **more,
        }  # fmt: skip
        if kept:
            _keep_lines(tree, self.env)

    async def open(self) -> None:
        self.log = (self.home / "server.log").open("wb")
        self.server = await asyncio.create_subprocess_exec(
            *shlex.split(os.environ.get("RUN_THE_DESK_WITH", "")), sys.executable, "-m", "uvicorn", "app.door:app", "--app-dir", str(self.tree / "backend"), "--port", str(self.port), "--ws-max-size", "262144",
            "--ws-per-message-deflate", "false", "--log-level", "warning", env=self.env, cwd=self.home, stdout=self.log, stderr=self.log,
        )  # fmt: skip

    async def ready(self, *, desk: bool = True) -> None:
        """Until a call can be made. The door is open long before the desk is there, and a call that comes then waits."""
        async with asyncio.timeout(90):
            while True:
                with contextlib.suppress(OSError):
                    reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
                    if not desk:
                        return writer.close()
                    writer.write(b"GET /api/health HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
                    if b'"ok":true' in await reader.read():
                        return
                await asyncio.sleep(0.1)

    async def close(self) -> None:
        with contextlib.suppress(ProcessLookupError):
            self.server.terminate()
        try:
            await asyncio.wait_for(self.server.wait(), 10)
        except TimeoutError:
            self.server.kill()
            await self.server.wait()
        self.log.close()

    def sent(self) -> list[dict]:
        """Every transfer that went out, as the desk's own log has it."""
        with contextlib.closing(sqlite3.connect(self.home / "corridor.db")) as log:
            tools = [json.loads(payload) for (payload,) in log.execute("SELECT payload FROM events WHERE kind = 'tool' ORDER BY id")]
        return [one["result"] for one in tools if one["name"] == "confirm_transfer" and one["result"].get("allowed") and not one["result"].get("idempotent")]


async def _speak(socket, number: int, noisy: bool) -> float:
    """A line of the caller's, as long as it takes. When the last sound of it was."""
    sound = recording(number, SPOKEN)
    began, silence = time.monotonic(), bytes(FRAME)
    frames = [sound[at : at + FRAME] for at in range(0, len(sound), FRAME)]
    last = began + len(frames) * 0.04
    for at, frame in enumerate([*frames, *[silence] * round(STOPPED / 0.04)]):
        await asyncio.sleep(max(0.0, began + (at + 1) * 0.04 - time.monotonic()))
        await socket.send(frame)
    await socket.send(json.dumps({"type": "speech_end", **({"noisy": True} if noisy else {})}))
    return last


async def call(desk: Desk, google: Google, turns: list[int], bad: dict[str, tuple[str, str]], from_turn: int, moment: set[str], sorry: set[str], noisy: bool = False) -> dict:
    page, results, spoke_at = Page(moment, sorry), [], time.monotonic()
    async with websockets.connect(f"ws://127.0.0.1:{desk.port}/ws/call", max_size=None, compression=None, open_timeout=60) as socket:
        await socket.send(json.dumps({"type": "start", "line": secrets.token_hex(16)}))

        async def reads() -> None:
            with contextlib.suppress(websockets.ConnectionClosed):
                async for message in socket:
                    page.take(message)
            page.over = True
            page.news.set()

        async def pings() -> None:
            while True:
                await asyncio.sleep(PING)
                await socket.send(json.dumps({"type": "ping", "got": page.got}))

        async def until_said() -> bool:
            """All of his answer is here. What is left of it is only played, so nobody waits for that."""
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(LONGEST):
                    while page.turn <= page.played and not page.over:
                        page.news.clear()
                        await page.news.wait()
                    if page.over:
                        return False
                    page.played, page.end = page.turn, time.monotonic()
                    await socket.send(json.dumps({"type": "played", "n": page.turn}))
                    await asyncio.sleep(0.15)
                    return True
            return False

        tasks = [asyncio.create_task(reads()), asyncio.create_task(pings())]
        alive = await until_said()
        gaps = [later - at for (at, _), (later, _) in zip(page.arrived, page.arrived[1:])]
        greeting = {"first": round(page.said[0]["from"] - spoke_at, 2) if page.said else None, "gap": round(max(gaps, default=0.0), 3), "aloud": bool(page.arrived)}
        google.bad = bad
        for number in turns:
            for again in range(3):
                if not alive:
                    break
                google.turn += 1
                google.bad = bad if google.turn >= from_turn else {}
                at, typed = len(page.said), not page.mic
                if typed:
                    last_sound = time.monotonic()
                    await socket.send(json.dumps({"type": "text", "text": LINES[number]}))
                else:
                    last_sound = await _speak(socket, number, noisy)
                alive = await until_said()
                found = page.since(last_sound, at)
                results.append({"said": LINES[number], "typed": typed, "again": again, "done": alive, "honest": found["line"] in sorry, **found})
                if not results[-1]["honest"]:
                    break
        with contextlib.suppress(websockets.ConnectionClosed):
            await socket.send('{"type": "hangup"}')
            await asyncio.wait_for(tasks[0], 5)
        for task in tasks:
            task.cancel()
    return {"greeting": greeting, "turns": results, "lost": not alive}


async def one_day(tree: Path, bad: dict[str, tuple[str, str]], seed: int, turns: list[int], from_turn: int = 1, kept: bool = True, at_once: bool = False, keep_log: str = "", noisy: bool = False) -> dict:
    google = Google(LINES, ANSWERS, seed)
    server = uvicorn.Server(uvicorn.Config(google, port=_free_port(), log_level="critical", lifespan="off", timeout_graceful_shutdown=1))
    serving = asyncio.create_task(server.serve())
    desk = Desk(tree, server.config.port, kept)
    try:
        await desk.open()
        if not at_once:
            await desk.ready()
            print("up", file=sys.stderr, flush=True)
            before = google.asked.total()
            await asyncio.sleep(1.5)  # He gets his greeting ready.
        else:
            await desk.ready(desk=False)
            before = 0
        google.asked.clear()
        found = await call(desk, google, turns, bad, from_turn, moments(tree), honest(tree), noisy)
    finally:
        await desk.close()
        server.should_exit = True
        with contextlib.suppress(Exception):
            await asyncio.wait_for(serving, 5)
    found.update(asked=dict(google.asked), before_the_call=before, sent=len(desk.sent()), bad=bad, seed=seed)
    if keep_log:
        shutil.copy(desk.home / "server.log", keep_log)
    shutil.rmtree(desk.home, ignore_errors=True)
    return found


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("--tree", type=Path, default=TREE)
    ask.add_argument("--bad", action="append", default=[], help="service:fault:when, such as model:hang:once or voice:any:0.2")
    ask.add_argument("--turns", default="0,1,2,3,4,5")
    ask.add_argument("--from-turn", type=int, default=1)
    ask.add_argument("--seed", type=int, default=1)
    ask.add_argument("--nothing-kept", action="store_true")
    ask.add_argument("--at-once", action="store_true", help="call while the server is still starting")
    ask.add_argument("--loud", action="store_true", help="it's loud around the caller, so a yes and a number are listened to twice")
    ask.add_argument("--log", default="")
    given = ask.parse_args()
    bad = {service: (fault, when) for service, fault, when in (one.split(":") for one in given.bad)}
    turns = [int(one) for one in given.turns.split(",")]
    print(json.dumps(asyncio.run(one_day(given.tree.resolve(), bad, given.seed, turns, given.from_turn, not given.nothing_kept, given.at_once, given.log, given.loud))))


if __name__ == "__main__":
    main()
