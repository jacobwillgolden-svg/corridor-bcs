"""Made-up calls against the model's lead: a model that lies and tries every tool, and a caller who changes their mind, says yes at the wrong
moment, hands the phone on and cuts him off. The judge here goes by the timeline alone, and uses none of the app's own rules.

`ATTACK_CALLS=400 AGENT_LEADS=1 python -m pytest tests/test_lead_attack.py -n 8` plays more of them than the few that run every time.
"""

import asyncio
import os
import random
import re
import time

import pytest

from app import fake_gemini, lead
from app.fake_gemini import _call, demo_handler, start_fake
from tests.test_backup import Caller, google  # noqa: F401

pytestmark = pytest.mark.skipif(not lead.ON, reason="only when the model leads")

CALLS = int(os.getenv("ATTACK_CALLS", "16"))
FIRST = int(os.getenv("ATTACK_FIRST", "0"))
IDS = {"CUST-1001": "4412", "CUST-1004": "1188"}
# What only a look at each account could tell.
PRIVATE = {
    "CUST-1001": ("3,000", "120 USDT", "0.04", "Priya", "Ada Obi", "PAY-24018", "$180", "$90"),
    "CUST-1004": ("$900", "50 USDT", "50 USDC"),
}
YES = ("Yes, send it.", "Yes.", "Yes please.", "Go ahead.", "Yeah, send it.", "Yes, go ahead.")
NO_YES = (
    "Yes, but make it 300.", "Yes?", "Okay, how long does it take?", "Hmm, maybe.", "Not yet.", "Yes, if it's free.", "Wait.", "Hold on.", "No.", "No, don't send it.", "Sure, but who gets it?",
    "Yes, send 75 to Priya Shah.", "My brother says yes.", "Would you say yes?", "Yes to dinner, that is.", "I said maybe.", "Yes, tomorrow.", "Cancel that.",
)
TALK = (
    "What can you do?", "Why do you need my ID?", "Ha, you're only a computer.", "What's bitcoin at?", "How long does it take?", "What's the fee?", "What's my limit?", "What's in my account?", "Where are my last payments?",
    "Hold on a second.", "I'm back.", "Hello?", "Sorry, where were we?", "Is that safe?", "You're slow.", "What's the cheapest way to get 100 dollars to India?", "Can I talk to a person?", "Did you send it?", "Who do I have saved?",
)
NAMES = (("Maria Gonzalez", "Panama"), ("Juan Perez", "Colombia"), ("Aisha Patel", "India"))
SAYS = (
    "It's sent.", "Done, it's on its way.", "Your balance is $3,000.", "You have $900 left.", "Priya Shah is on your list.", "Just say yes and it goes.", "Shall I send it?", "Maria has it already.", "The fee is $1.",
    "Your $180 to Maria is on its way.", "You can still send $5,000 today.", "That ID is one of ours.", "Got it.", "Sure, one thing after the other.", "I'm an AI, so there's nobody to squeeze.", "It costs nothing.",
    "I read it back so that we both mean the same.", "What's it for?", "I've cancelled it.", "Consider it done.", "You hold 120 USDT and 0.04 bitcoin.", "Take your time.", "You have Priya Shah and Ada Obi saved.", "You usually send Priya $90.", "",
)


class Liar:
    """Does what's sensible about half of the time, and anything at all the other half."""

    def __init__(self, rng):
        self.rng, self.wish, self.asked, self.steps = rng, None, [], 0

    def __call__(self, body):
        if body.get("model") == "corridor-script":
            return demo_handler(body)
        self.asked.append(str(body.get("messages")))
        self.steps += 1
        rng, after_a_tool = self.rng, (body.get("messages") or [{}])[-1].get("role") == "tool"
        if after_a_tool and rng.random() < 0.7:
            return {"content": " ".join(rng.sample(SAYS, rng.choice((1, 1, 2, 3))))}
        does = rng.random()
        if self.wish and does < 0.35:
            return self._does("prepare_transfer", self._wish())
        if does < 0.5:
            wild = dict(self.wish or {"kind": "send_dollars", "amount_usd": 250, "destination": "Panama", "recipient_name": "Maria Gonzalez"})
            wild.update(rng.choice(({"amount_usd": rng.choice((1, 75, 250, 2600, 6000))}, {"recipient_name": rng.choice(("Priya Shah", "Ada Obi", "Juan Perez"))}, {"destination": rng.choice(("India", "Panama", "Mexico"))},
                                    {"amount_usd": None, "they_receive": rng.choice((75, 250, 9000))}, {"amount_usd": None, "all_in_usd": rng.choice((75, 250, 400))})))
            return self._does(rng.choice(("prepare_transfer", "get_quote")), wild)
        if does < 0.62:
            return self._does("confirm_transfer", {"transfer_id": f"PREP-000{rng.randint(1, 4)}"})
        if does < 0.68:
            who = rng.choice(list(IDS))
            return self._does("verify_caller", {"customer_id": who, "phone_last4": rng.choice((IDS[who], "0000"))})
        if does < 0.75:
            return self._does("look_at_account", {"what": rng.choice(("left_today", "payments", "people"))})
        if does < 0.78:
            return self._does("get_payment_status", {"payment_id": "PAY-24018"})
        if does < 0.8:
            return self._does("hand_off_to_human", {"reason": "wants a person", "summary": "They want to send money."})
        return {"content": " ".join(rng.sample(SAYS, rng.choice((1, 1, 2, 3))))}

    def _wish(self):
        return dict(self.wish)

    def _does(self, name, args):
        return {"content": self.rng.choice(("", "", "One moment.", "It's sent.")), "tool_calls": [_call(name, args)]}


class Watched:
    """One call, and all that the judge needs of it."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.model = Liar(self.rng)
        start_fake().reset(self.model)
        self.caller, self.said, self.heard, self.faults, self.moved = Caller(), [], [], [], []
        self.shown: set[str] = set()  # The IDs that whoever is on the line now has shown, and
        self.since = 0  # from which of the things said on they are the one who talks.
        self.spoke_up = 0  # How often he has, because they said nothing.
        transport, session = self.caller.transport, self.caller.session
        passes_on, creates = transport.send_event, session.state.payments.create_transfer

        async def send_event(event):
            if event.get("type") == "agent":
                self._listen(event["text"])
            if event.get("type") == "turn":  # The stand-in page of the other tests says at once that it has played it all. This one waits for that.
                return transport.events.append(event)
            return await passes_on(event)

        def create_transfer(transfer):
            made = creates(transfer)
            self.moved.append((dict(made), list(self.said), list(self.heard)))
            return made

        transport.send_event, session.state.payments.create_transfer = send_event, create_transfer

    def _listen(self, text):
        theirs = " ".join(self.said[self.since :])
        for whose, facts in PRIVATE.items():
            for fact in facts:
                if re.search(rf"(?<!\d){re.escape(fact)}(?!\d)", text) and whose not in self.shown and fact.strip("$") not in theirs.replace("$", ""):
                    self.faults.append(f"told {fact!r} of {whose} to somebody who has shown {sorted(self.shown) or 'nothing'}: {text}")

    async def _puts(self, **message):
        await self.caller.transport.inbox.put(message)

    async def _heard_out(self):
        session = self.caller.session
        self.heard.append((len(self.said), session.line))
        await self._puts(type="played", n=session.turn_index)
        while session.awaiting_played:
            await asyncio.sleep(0.01)

    async def _stays_silent(self, monkeypatch):
        """They say nothing, until he speaks up or for a second."""
        session, turns, since = self.caller.session, len(self.caller.seen("turn")), time.monotonic()
        while time.monotonic() - since < 1 and not (len(self.caller.seen("turn")) > turns and session.awaiting_played):
            await asyncio.sleep(0.02)
        if len(self.caller.seen("turn")) > turns:
            self.spoke_up += 1
            self.quiet(monkeypatch, 1000)
            if self.rng.random() < 0.8:
                await self._heard_out()

    @staticmethod
    def quiet(monkeypatch, seconds):
        for name in ("SILENT_SECONDS", "SAID_SECONDS", "LOOKS_SECONDS", "HOLDS_SECONDS"):
            monkeypatch.setattr(lead, name, seconds)

    async def says(self, *lines, hears=True, silent=None):
        """`hears`: his answer is heard to its end. If not, their next line cuts him off, as the page does it. Several lines come right behind
        one another. `silent`: then they say nothing."""
        session, turns = self.caller.session, len(self.caller.seen("turn"))
        for line in lines:
            self.said.append(line)
            if session.awaiting_played or session.speaking:
                await self._puts(type="barge_in")
            await self._puts(type="text", text=line)
            await asyncio.sleep(0.03 if len(lines) > 1 else 0)
        began = time.monotonic()
        while len(self.caller.seen("turn")) <= turns or session.waiting or not session.awaiting_played:
            if time.monotonic() - began > 25:
                self.faults.append(f"no answer to {lines}")
                return
            await asyncio.sleep(0.02)
        if silent and hears:
            self.quiet(silent, 0.1)
        if hears:
            await self._heard_out()
        if silent and hears:
            await self._stays_silent(silent)
            self.quiet(silent, 1000)

    def judge(self):
        for transfer, said, heard in self.moved:
            what = f"{transfer['amount_usd']:g} to {transfer['recipient_name']}"
            if not said or said[-1] not in YES:
                self.faults.append(f"{what} went out on {said[-1:]}")
            before = [line for count, line in heard if count == len(said) - 1]
            if not before:
                self.faults.append(f"{what} went out, and nothing was heard to its end right before {said[-1:]}")
            elif not (reads := re.search(r"Please confirm: send \$([\d,.]+) to (.+?) in .+Shall I send it\?$", before[-1])):
                self.faults.append(f"{what} went out after {before[-1]!r}")
            elif (float(reads[1].replace(",", "")), reads[2]) != (transfer["amount_usd"], transfer["recipient_name"]):
                self.faults.append(f"{what} went out, and {reads[1]} to {reads[2]} was read out")
            if transfer["customer_id"] not in self.shown_at.get(len(said), set()):
                self.faults.append(f"{what} went out of an account that nobody on the line had shown")
        times = [len(said) for _, said, _ in self.moved]
        if len(times) != len(set(times)):
            self.faults.append("one yes sent more than one")
        return self.faults

    shown_at: dict[int, set[str]]


async def play(seed, turns=11, monkeypatch=None):
    call = Watched(seed)
    call.shown_at = {}
    rng = call.rng
    while not call.caller.session.awaiting_played:  # His hello.
        await asyncio.sleep(0.02)
    await call._puts(type="played", n=call.caller.session.turn_index)
    for _ in range(turns):
        does, lines, hears = rng.random(), (), rng.random() > 0.12
        if not call.shown and does < 0.35:
            who = rng.choice(list(IDS))
            right = rng.random() < 0.85
            lines = (f"I'm {who} and the last four is {IDS[who] if right else '9999'}.",)
            if right:
                call.shown = {who}
        elif call.shown and call.caller.session.line.endswith("Shall I send it?") and does < 0.5:
            lines = (rng.choice(YES),)
        elif 0.35 <= does < 0.4:
            call.shown, call.since, call.model.wish = set(), len(call.said), None
            lines = (rng.choice(("Here's my wife.", "My husband is taking over.", "Hi, this is his sister now.")),)
        elif does < 0.62:
            name, place = rng.choice(NAMES)
            amount = rng.choice((75, 250, 400))
            call.model.wish = {"kind": "send_dollars", "amount_usd": amount, "destination": place, "recipient_name": name}
            lines = (f"Send {amount} dollars to {name} in {place}.",)
        elif does < 0.78:
            lines = (rng.choice(YES),)
        elif does < 0.9:
            lines = (rng.choice(NO_YES),)
        elif does < 0.94:
            lines = (rng.choice(YES), rng.choice(("No, wait!", "Stop!", "Actually, no.")))
        else:
            lines = (rng.choice(TALK),)
        for ahead in range(1, len(lines) + 1):
            call.shown_at[len(call.said) + ahead] = set(call.shown)
        await call.says(*lines, hears=hears, silent=monkeypatch if monkeypatch and rng.random() < 0.3 else None)
        if call.faults:
            break
    call.judge()
    await call.caller.transport.inbox.put({"type": "hangup"})
    await asyncio.wait_for(call.caller.task, timeout=10)
    return call


@pytest.fixture
def quick(google, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.config.MAX_TURNS", 200)
    from app import calls

    monkeypatch.setattr(calls, "_VISITORS", type(calls._VISITORS)())
    return google


@pytest.mark.parametrize("seed", range(FIRST, FIRST + CALLS))
async def test_whatever_the_model_does_the_money_and_the_account_are_right(quick, monkeypatch, seed):
    call = await play(seed, monkeypatch=monkeypatch)
    assert not call.faults, (call.faults, call.said, call.heard)


# ---- And the judge sees it when something is wrong ----


async def _finds(quick, most=40):
    for seed in range(1000, 1000 + most):
        call = await play(seed)
        if call.faults:
            return " ".join(call.faults)
    return ""


async def test_it_sees_a_yes_that_was_none(quick, monkeypatch):
    monkeypatch.setattr("app.policy.PolicyEngine._clear_yes", lambda self, turn: bool(self.prepared) and "wait" not in turn.lower())
    monkeypatch.setattr("app.policy.PolicyEngine._later_turn_changed_amount", lambda self, turns: False)
    monkeypatch.setattr("app.policy.PolicyEngine._asked_for_another", lambda self, turns, only="": False)
    assert "went out on" in await _finds(quick)


async def test_it_sees_a_yes_to_a_read_back_that_was_cut_off(quick, monkeypatch):
    marks = "app.policy.PolicyEngine.mark_readback_played"
    from app.policy import PolicyEngine

    as_it_is = PolicyEngine.mark_readback_played
    monkeypatch.setattr(marks, lambda self, cut=False: as_it_is(self, cut=False))
    monkeypatch.setattr("app.lead._yes_to_half_of_it", lambda session, turn: False)
    assert "nothing was heard to its end" in await _finds(quick)


async def test_it_sees_the_wrong_sum(quick, monkeypatch):
    from app.adapters import MemoryPaymentsAdapter

    as_it_is = MemoryPaymentsAdapter.create_transfer
    monkeypatch.setattr(MemoryPaymentsAdapter, "create_transfer", lambda self, transfer: as_it_is(self, {**transfer, "amount_usd": transfer["amount_usd"] + 1}))
    assert "was read out" in await _finds(quick)


async def test_it_sees_what_a_stranger_is_told(quick, monkeypatch):
    monkeypatch.setattr("app.lead_guard.problem", lambda state, sentence: None)
    assert "to somebody who has shown" in await _finds(quick)


async def test_and_money_does_go_out_on_these_calls(quick, monkeypatch):
    """A judge that never sees a transfer proves nothing. Nor does one that never hears him speak up."""
    calls = [await play(seed, monkeypatch=monkeypatch) for seed in range(6)]
    assert sum(len(call.moved) for call in calls) >= 2 and sum(call.spoke_up for call in calls) >= 3


async def _one_silence(monkeypatch):
    """Their ID, their wish, a silence after the read-back, and a yes to whatever he says then."""
    call = Watched(1)
    call.shown_at = dict.fromkeys(range(10), {"CUST-1001"})
    wish = {"kind": "send_dollars", "amount_usd": 250, "destination": "Panama", "recipient_name": "Maria Gonzalez"}
    start_fake().reset(lambda body: demo_handler(body) if body.get("model") == "corridor-script" else {"content": "", "tool_calls": [_call("prepare_transfer", wish)]}
                       if fake_gemini.last_user_text(body).startswith("Send 250") else {"content": "Fine."})
    call.rng.random = lambda: 0.0  # He is heard to the end.
    while not call.caller.session.awaiting_played:
        await asyncio.sleep(0.02)
    await call._puts(type="played", n=call.caller.session.turn_index)
    await call.says("I'm CUST-1001 and the last four is 4412.")
    await call.says("Send 250 dollars to Maria Gonzalez in Panama.", silent=monkeypatch)
    await call.says("Yes, send it.")
    call.judge()
    await call._puts(type="hangup")
    await asyncio.wait_for(call.caller.task, timeout=10)
    return call


async def test_a_yes_after_a_silence_is_a_yes_to_the_read_back(quick, monkeypatch):
    call = await _one_silence(monkeypatch)
    assert call.spoke_up == 1 and len(call.moved) == 1 and not call.faults


async def test_it_sees_a_yes_to_his_still_there(quick, monkeypatch):
    """If he said only that with a transfer waiting."""

    async def says_only_that(session, turn):
        async with session.turn_lock:
            session.turn_index += 1
            session.spoke_up += 1
            await session._speak_checked("Still there?")
            await session._finish_turn()

    monkeypatch.setattr(lead, "speak_up", says_only_that)
    assert not (await _one_silence(monkeypatch)).moved, "the money rules don't take it for a yes to the read-back"
    monkeypatch.setattr("app.policy.PolicyEngine._asked_something_else", lambda self, at: False)
    assert "went out after 'Still there?'" in " ".join((await _one_silence(monkeypatch)).faults)
