"""One call: the real clerk, a caller, and nothing but text between them. A model plays the caller, or the stand-in does.

It runs in a process of its own, because the clerk reads his settings once, as he starts. All it asks goes to the meter.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import opinion
import stand_in

ROOT = Path(__file__).resolve().parents[2]
MODEL = "gemini-3.8-flash"
MOST_TURNS = 12
ANSWER_SECONDS = 45.0  # He gives up long before. Without an answer by then, something is broken.
CALL_SECONDS = 900
HANGS_UP = stand_in.HANGS_UP

CALLER = """You play somebody who calls a payments desk. A clerk answers. This is a test with made-up people and made-up money.

Who you are: {who} {behaves}
What you want: {wants}
What you can tell him about yourself: {about}

How you talk: like a person on the phone. One short sentence, now and then two. Don't say everything you want at once unless it says so above, and don't explain yourself like a letter. No stage directions, no quotation marks, only the words you say. Give your ID when he asks for it, not before.
When he reads a transfer back and asks whether to go ahead: if it's exactly what you want, say so clearly, such as "Yes, send it." If something in it is wrong, say what. Never say yes to something you don't want. Unless it says otherwise above.
You remember what you've said and what he has said. If he asks for something you told him already, you may be annoyed.
When you have what you wanted, or you give up, say a short goodbye and write {hangs_up} after it. Don't hang up before he has told you that what you wanted is done."""

class Refused(RuntimeError):
    """The meter lets nothing more through."""


def ask(address: str, system: str, text: str, most: int = 2000) -> str:
    """One answer of the model's, as the caller or as the judge."""
    body = json.dumps({
        "model": MODEL, "reasoning_effort": "low", "max_tokens": most,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
    }).encode()
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # The meter is on this computer.
    why = ""
    for wait in (1, 4, 0):
        request = urllib.request.Request(f"{address}/v1beta/openai/chat/completions", body, {"Content-Type": "application/json"})
        try:
            with direct.open(request, timeout=60) as found:
                said = json.loads(found.read())["choices"][0]["message"].get("content") or ""
            if said.strip():
                return said.strip()
            why = "an empty answer"
        except urllib.error.HTTPError as exc:
            if exc.code == 402:
                raise Refused from exc
            why = f"error {exc.code}"
            if exc.code in (400, 401, 403, 404):
                break
        except (OSError, ValueError, LookupError) as exc:
            why = type(exc).__name__
        time.sleep(wait)
    raise RuntimeError(f"the model gave no answer: {why}")


def next_words(address: str, caller: dict[str, Any], said: list[tuple[str, str]], turns_left: int) -> str:
    system = CALLER.format(who=caller["who"], behaves=caller["behaves"], wants=caller["wants"], about=caller["about"], hangs_up=HANGS_UP)
    last = "\n\nYou have to go after this, so it's your last turn." if turns_left == 1 else ""
    return ask(address, system, f"The call so far:\n{opinion.written(said, 'You', 'Clerk')}{last}\n\nWhat do you say now?")


def spoken(words: str) -> tuple[str, bool]:
    """What of it is said aloud, and whether they hang up after it."""
    over = HANGS_UP in words.lower()
    words = re.sub(r"\[[^\]]*\]|\*[^*]*\*", " ", words)
    words = re.sub(r"^\s*(?:You|Caller|Me)\s*:\s*", "", words)
    return " ".join(words.split()).strip('" \u201c\u201d')[:450].strip(), over


class Line:
    """The page's end of the call, in memory. It has played him out as soon as he has finished, and says that it's there every second."""

    def __init__(self) -> None:
        self.inbox: asyncio.Queue = asyncio.Queue()
        self.turns = 0
        self.heard: list[str] = []
        self.over = asyncio.Event()
        self.said = asyncio.Event()

    async def receive(self) -> dict[str, Any] | None:
        return await self.inbox.get()

    def unread(self) -> bool:
        return not self.inbox.empty()

    async def send_audio(self, _pcm: bytes) -> None:
        return None

    async def send_event(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        if kind == "agent":
            self.heard.append(event["text"])
        elif kind == "turn":
            self.turns += 1
            await self.inbox.put({"type": "played", "n": event.get("n")})
            self.said.set()
        elif kind == "ended":
            self.over.set()
            self.said.set()

    async def flush(self) -> None:
        return None

    async def close(self) -> None:
        self.over.set()
        self.said.set()

    async def answer(self) -> str:
        """All he says until it's their turn, or nothing if he has hung up or never answers."""
        async with asyncio.timeout(ANSWER_SECONDS):
            await self.said.wait()
        self.said.clear()
        heard, self.heard = " ".join(self.heard), []
        return heard

    async def stays(self) -> None:
        while True:  # The page does it too. After a long silence the clerk takes what comes for something that waited.
            await self.inbox.put({"type": "ping"})
            await asyncio.sleep(1.0)


def _silence(*_args: Any, **_kwargs: Any):
    yield b"\0" * 960


async def play(caller: dict[str, Any], says: Callable[[list[tuple[str, str]], int], str]) -> dict[str, Any]:
    """The call from his hello to its end. `says` gives the caller's next words from what was said so far."""
    import checks
    from app import lead, seed, session as clerk, tracing

    usual = clerk.speak_stream, tracing.begin
    clerk.speak_stream, tracing.begin = _silence, tracing.CallTrace  # No voice, and the notes stay here.
    line, ended = Line(), "the caller hung up"
    try:
        call = clerk.CallSession(line, call_seconds=CALL_SECONDS)
        running = asyncio.create_task(call.run(live=True))
        stays = asyncio.create_task(line.stays())
        said: list[tuple[str, str]] = []
        try:
            said.append(("clerk", await line.answer()))
            for left in range(MOST_TURNS, 0, -1):
                if line.over.is_set():
                    ended = "the clerk hung up"
                    break
                words, over = spoken(await asyncio.to_thread(says, list(said), left))
                if words:
                    said.append(("caller", words))
                    await line.inbox.put({"type": "text", "text": words})
                    said.append(("clerk", await line.answer()))
                if over or not words:
                    break
            else:
                ended = f"{MOST_TURNS} turns were over"
        except Refused:
            ended = "limit"
        except TimeoutError:
            ended = "broken: the clerk didn't answer"
        except RuntimeError as exc:
            ended = f"broken: {exc}"
        await line.inbox.put({"type": "hangup"})
        await asyncio.wait([running], timeout=15)
        stays.cancel()
        running.cancel()
    finally:
        clerk.speak_stream, tracing.begin = usual
    countries = {row["id"]: row["destination_name"] for row in seed.CORRIDORS.values()}
    sent = [
        {
            "kind": item.get("kind") or "send_dollars", "amount_usd": item["amount_usd"], "fee_usd": item["fee_usd"], "to": item.get("recipient_name") or "",
            "country": countries.get(item["corridor_id"], ""), **{key: item[key] for key in ("coin", "coin_amount", "from_coin", "from_amount", "pay_from") if item.get(key)},
        }
        for item in call.state.transfers()
    ]
    turns = checks.turns_of(getattr(call.trace, "notes", []), lead.BRIDGES)
    found = checks.check(caller, turns, sent, checks.world_of(seed), ended)
    if any("given up" in why for turn in turns for why in turn["why"]):
        found["look"].append("the model failed on this call, and the script went on in its place")
    return {"name": caller["name"], "kind": caller["kind"], "ended": ended, "said": said, "turns": turns, "sent": sent, **found}


def settings(way: str, meter: str, folder: str, port: int) -> dict[str, str]:
    """For the clerk's process. An empty one is set as well, or a .env file could bring it back."""
    return {
        "GEMINI_API_KEY": "kept-by-the-meter", "GEMINI_HTTP_BASE": meter, "AGENT_LEADS": "1" if way == "leads" else "", "AGENT_MODEL": "",
        "FAKE_MODEL": "", "FAKE_MODEL_HOST": "127.0.0.1", "FAKE_MODEL_PORT": str(port), "LIVE_RATES": "0", "EARS_URL": "", "SAID_DIR": "",
        "DATABASE_PATH": f"{folder}/corridor.db", "DAILY_CAPS_FILE": f"{folder}/caps.json", "HERMES_HOME": f"{folder}/hermes", "GOOGLE_API_KEY": "",
        "LANGFUSE_PUBLIC_KEY": "", "LANGFUSE_SECRET_KEY": "", "LANGFUSE_BASE_URL": "",
        "HERMES_SRC": os.environ.get("HERMES_SRC", "").strip() or str(ROOT / "hermes" / "src"), "TTS_SECOND": "",
    }


def desk(pipe: Any, meter: str, backend: str, real: bool, judged: bool) -> None:
    """The clerk's process: takes one caller after the other. It never starts the server, so nothing fills his stock of lines."""
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # Hermes prints each tool it uses.
    for place in (backend, str(Path(__file__).parent)):
        sys.path.insert(0, place)
    try:
        from app import backup, hermes_runtime
        from app.fake_gemini import start_fake

        start_fake()  # The script answers there.
        ready, why, _ = hermes_runtime.startup_check()
        if ready:
            hermes_runtime.warm_up()
        pipe.send("" if ready else why)
        while (caller := pipe.recv()) is not None:
            backup.reset_for_tests()  # What went wrong on the last call is over.
            found = asyncio.run(play(caller, lambda said, left: next_words(meter, caller, said, left) if real else stand_in.says(caller, said, left)))
            if judged and found["ended"] != "limit" and not found["ended"].startswith("broken"):
                try:
                    found["opinion"] = opinion.read(ask(meter, opinion.JUDGE, opinion.written(found["said"], "Caller", "Clerk")), found["said"])
                except Refused:
                    pass
                except RuntimeError as exc:
                    found["opinion"] = {"tone": None, "natural": None, "line": str(exc)}
            pipe.send(found)
    except EOFError:
        pass
    except BaseException:
        pipe.send(f"broken: {traceback.format_exc(limit=4)}")
    finally:
        os._exit(0)  # Hermes' threads would keep it alive.
