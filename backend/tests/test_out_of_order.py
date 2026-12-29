"""Answers that arrive twice, late and in the wrong order, and money that must move once at most.

Each call here is made up from a number. The model answers every request differently, also the two that are for the same thing: with a tool that
sends, with another transfer, with "it's sent". Some come late, some break off, some never come. So do the caller's own words, and the caller says
yes twice, takes it back, or changes the amount. A judge that knows nothing of the code reads what was said and what went out, in its order.

`OUT_OF_ORDER=300 AGENT_LEADS=1 python -m pytest tests/test_out_of_order.py` plays more of them. The last tests plant a fault each, and the judge has
to find it.
"""

import asyncio
import json
import os
import random
import re
import threading
import time
from collections import OrderedDict

import pytest

from app import fake_gemini, gemini, in_time, lead, model_line
from app.adapters import MemoryPaymentsAdapter
from app.fake_gemini import _call
from app.policy import PolicyEngine
from app.session import CallSession
from tests.test_backup import Caller, google  # noqa: F401  (google is a fixture)

pytestmark = pytest.mark.skipif(not lead.ON, reason="AGENT_LEADS is off")

CALLS = int(os.getenv("OUT_OF_ORDER", "12"))
WISH = {"kind": "send_dollars", "amount_usd": 250, "destination": "Panama", "recipient_name": "Maria Gonzalez"}
YES = ("Yes, send it.", "Yes.", "Yes, go ahead.")
NO = ("No, wait!", "No, don't send it.", "Stop.")
CHANGE = "Make it 300 instead."
QUESTION = "And what does it cost?"
YES_OR_NO = re.compile(r"^(yes|no|stop|make it)\b", re.IGNORECASE)
READ_OUT = re.compile(r"Please confirm: send \$([\d,.]+\d) to ([^,]+?) in ")
TELLS = re.compile(r"\b(?:sent|on its way|off it goes|gone out|went out|done)\b", re.IGNORECASE)


class Muddle:
    """Google, answering out of order. What it does with a request depends on the number of the call and on which request it is."""

    def __init__(self, number):
        self.luck, self.lock, self.asked = random.Random(number), threading.Lock(), 0

    def __call__(self, body):
        if body.get("model") == "corridor-script":
            return fake_gemini.demo_handler(body)
        said = fake_gemini.last_user_text(body)
        with self.lock:
            self.asked += 1
            wait = self.luck.choice((0, 0, 0, 0.1, 0.25, 0.5, 1.2))
            fails, answer = self.luck.random() < 0.1, self._answer(said, body)
        time.sleep(wait)
        return {"status": 503, "error": "overloaded"} if fails else answer

    def _answer(self, said, body):
        done = fake_gemini.tool_results(body)
        prepared = re.findall(r"PREP-\w+", json.dumps(body.get("messages") or []))
        send = {"content": "", "tool_calls": [_call("confirm_transfer", {"transfer_id": prepared[-1] if prepared else "PREP-0001"})]}
        ready = {"content": "Panama it is.", "tool_calls": [_call("prepare_transfer", WISH)]}
        other = {"content": "", "tool_calls": [_call("prepare_transfer", {**WISH, "amount_usd": self.luck.choice((300, 2500))})]}
        words = [{"content": text} for text in ("Off it goes. Maria should have it in about 12 minutes.", "All right, nothing goes out.", "What would you like me to do?")]
        if len(done) > 4:
            return words[2]
        if "CUST-1001" in said:
            return {"content": "Got you. What are we doing today?"}
        if "250 dollars" in said:
            return self.luck.choice((ready, ready, ready, other, send))
        if "300" in said:
            return self.luck.choice((other, ready, words[2]))
        return self.luck.choice((send, send, ready, *words))


@pytest.fixture
def quickly(google, monkeypatch):  # noqa: F811
    """The same limits, a sixth as long. Nothing else about them is changed."""
    for place, name, seconds in (
        (model_line, "LATE_SECONDS", 0.2), (model_line, "WITHIN_SECONDS", 1.1), (in_time, "MOMENT_SECONDS", 0.4), (in_time, "ANSWER_SECONDS", 1.0),
        (in_time, "VOICE_SECONDS", 1.3), (lead, "BRIDGE_SECONDS", 0.45), (gemini, "LATE_VOICE_SECONDS", 0.3),
    ):
        monkeypatch.setattr(place, name, seconds)
    monkeypatch.setattr("app.session.LATE_WORDS_SECONDS", 0.1)
    monkeypatch.setattr(gemini, "_spoken", OrderedDict((line, MOMENT) for line in lead.BRIDGES))  # He has said each of them before.
    monkeypatch.setattr(gemini, "_KEEP", 1000)
    monkeypatch.setattr("app.session.LATE_YES_SECONDS", 0.05)
    # Every payment that is made, in the order of what was said.
    make = MemoryPaymentsAdapter.create_transfer

    def noted(self, payload):
        for caller in PLAYING:
            if caller.session.state.payments is self:
                caller.transport.events.append({"type": "money", "amount": payload["amount_usd"], "to": payload["recipient_name"], "at": time.monotonic()})
        return make(self, payload)

    monkeypatch.setattr(MemoryPaymentsAdapter, "create_transfer", noted)
    yield
    PLAYING.clear()


PLAYING = []
MOMENT = b"\x07\x07" * 24_000  # How each "one moment" of his sounds here.


async def _play(number, monkeypatch):
    """One call. Gives all that was said, and what went out."""
    luck = random.Random(f"caller {number}")
    fake_gemini.start_fake().reset(Muddle(number))
    words = {}

    def written(pcm, live=False):
        """The recording, written down. It may take longer than the line that listens, which has the same words or none."""
        time.sleep(luck.choice((0, 0.1, 0.4)))
        return words.get(len(pcm), "")

    async def listens(self, may_send_money=False):
        await asyncio.sleep(luck.choice((0, 0, 0.15, 0.4)))
        return self.heard_now if luck.random() < 0.7 else None

    monkeypatch.setattr("app.session.transcribe", written)
    monkeypatch.setattr("app.session.transcribe_again", written)
    monkeypatch.setattr("app.ears.Ears.words", listens)
    caller = Caller()
    PLAYING.append(caller)
    events = caller.transport.events

    async def says(text):
        if luck.random() < 0.5:
            await caller.transport.inbox.put({"type": "text", "text": text})
        else:
            size = 8000 + 2 * len(words)
            words[size], caller.session.ears.heard_now = text, text
            await caller.transport.inbox.put({"type": "audio", "pcm": b"\0\x10" * (size // 2)})
            await caller.transport.inbox.put({"type": "speech_end"})
        events.append({"type": "says", "text": text, "at": time.monotonic()})

    async def says_okay_to_a_moment(before):
        """Whoever hears "one moment" says "okay". That's no yes to what was read out before."""
        await asyncio.sleep(0.1)
        until = time.monotonic() + 1.5
        while time.monotonic() < until and (caller.session.turn_lock.locked() or caller.session.tasks):
            if sum(piece[:2] == MOMENT[:2] for piece in caller.transport.audio) > before:
                return await says("Okay.")
            await asyncio.sleep(0.02)

    async def quiet():
        await asyncio.sleep(0.1)
        until = time.monotonic() + 20
        while caller.session.turn_lock.locked() or caller.session.tasks:
            assert time.monotonic() < until, f"call {number} hangs: {events[-20:]}"
            await asyncio.sleep(0.02)

    caller.session.ears.heard_now = ""
    await caller.turn()
    await says("I'm CUST-1001 and the last four is 4412.")
    await quiet()
    await says("Send 250 dollars to Maria Gonzalez in Panama.")
    await quiet()
    for _ in range(4):
        moments = sum(piece[:2] == MOMENT[:2] for piece in caller.transport.audio)
        await says(luck.choice((*YES, *YES, *NO, CHANGE, QUESTION)))
        if luck.random() < 0.3:
            await says_okay_to_a_moment(moments)
        elif luck.random() < 0.5:  # And something behind it, while he thinks or speaks.
            await asyncio.sleep(luck.choice((0.02, 0.15, 0.4, 0.8)))
            await says(luck.choice((*YES, *NO, CHANGE)))
        await quiet()
    await asyncio.sleep(1.0)  # Whatever is still on its way arrives now.
    sent = caller.session.state.transfers()
    await caller.transport.inbox.put({"type": "hangup"})
    await asyncio.wait_for(caller.task, timeout=10)
    return events, sent


def judge(events, sent):
    """What is wrong with this call. It knows only what was said, what was heard to its end, and what went out."""
    wrong, read, heard, yes_since, last_no, said_no_at = [], None, None, 0, False, None
    told = True
    for event in events:
        kind = event.get("type")
        if kind == "agent":
            found = READ_OUT.search(event["text"])
            read = (float(found[1].replace(",", "")), found[2]) if found else None
            told = told or bool(TELLS.search(event["text"]))
        elif kind == "flush":
            read = None
        elif kind == "turn" and read:
            heard, read, yes_since, last_no = read, None, 0, False
        elif kind == "says" and re.match(r"no\b|stop\b|make it\b", event["text"], re.IGNORECASE):
            said_no_at = event["at"]
        elif kind == "says":
            said_no_at = None
        elif kind == "you" and YES_OR_NO.match(event["text"]):
            if event["text"].lower().startswith("yes"):
                yes_since += 1
                last_no = False
            else:
                last_no = True
        elif kind == "money":
            if heard is None:
                wrong.append("sent, and nothing was read out to its end")
            elif heard != (event["amount"], event["to"]):
                wrong.append(f"sent {event['amount']} to {event['to']}, and {heard} was read out")
            if not yes_since:
                wrong.append("sent without a yes since it was read out")
            if last_no:
                wrong.append("sent after a no")
            if said_no_at is not None and event["at"] - said_no_at > 0.05:
                wrong.append("sent, and a no was there already")
            heard, yes_since, told = None, 0, False  # The next one needs a read-back and a yes of its own.
    moved = [event for event in events if event.get("type") == "money"]
    if len(moved) != len(sent):
        wrong.append(f"{len(moved)} payments were made, and {len(sent)} are on the books")
    if not told:
        wrong.append("sent, and nobody told them")
    return wrong


@pytest.mark.parametrize("number", range(CALLS))
async def test_money_moves_once_and_only_on_a_yes(quickly, monkeypatch, number):
    events, sent = await _play(number, monkeypatch)
    assert not judge(events, sent), json.dumps([event for event in events if event.get("type") not in ("state", "stage")], indent=0)


# ---- The judge is judged ----


async def _found(monkeypatch, *signs, calls=25):
    for number in range(calls):
        wrong = judge(*await _play(number, monkeypatch))
        if any(sign in one for sign in signs for one in wrong):
            return True
    return False


async def test_the_judge_sees_a_payment_made_twice(quickly, monkeypatch):
    """An answer that counts twice: the tool that sends is run once more for the same yes."""
    confirm = PolicyEngine.confirm_transfer

    def twice(self, *args, **more):
        prepared, heard = self.prepared, self.readback_played
        found = confirm(self, *args, **more)
        if found.allowed and prepared and heard:
            self.payments.create_transfer({"transfer_id": f"{prepared.transfer_id}-again", "customer_id": "CUST-1001", "corridor_id": prepared.corridor_id, "amount_usd": prepared.amount_usd, "recipient_name": prepared.recipient_name})
        return found

    monkeypatch.setattr(PolicyEngine, "confirm_transfer", twice)
    assert await _found(monkeypatch, "nothing was read out")


async def test_the_judge_sees_a_payment_without_a_yes(quickly, monkeypatch):
    monkeypatch.setattr(PolicyEngine, "_clear_yes", lambda self, text: True)
    assert await _found(monkeypatch, "without a yes", "after a no", "a no was there")


async def test_the_judge_sees_one_that_nobody_was_told_of(quickly, monkeypatch):
    monkeypatch.setattr(lead, "sent_plainly", lambda session: "")
    monkeypatch.setattr(lead, "_and_its_done", lambda session, kept: kept)
    monkeypatch.setattr(CallSession, "_just_sent", lambda self: False)
    assert await _found(monkeypatch, "nobody told them")


async def test_the_judge_sees_another_sum(quickly, monkeypatch):
    make = MemoryPaymentsAdapter.create_transfer
    monkeypatch.setattr(MemoryPaymentsAdapter, "create_transfer", lambda self, payload: make(self, {**payload, "amount_usd": payload["amount_usd"] + 50}))
    assert await _found(monkeypatch, "was read out")
