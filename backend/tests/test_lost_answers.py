"""Two answers in a row don't come, and the script goes on. What he has to say before a read-back is still said, and a question about a place
is no country for the money."""

import json
import re

import pytest

from app import lead, where
from tests.test_backup import google  # noqa: F401  (a fixture)
from tests.test_lead import call, last, model, sent, tool  # noqa: F401  (`model` is a fixture)

leads = pytest.mark.skipif(not lead.ON, reason="AGENT_LEADS is off")

AWAY = {"status": 500, "error": "broke"}
FIRST = "CUST-1001, four four one two. Send 2,500 dollars to Maria Gonzalez in Panama."
CHECK = "Check the country: your saved Maria Gonzalez is in Panama, not the United Kingdom."


async def _ends(caller):
    for event in caller.transport.events:  # "$2,500" has a 500 in it, and that looks like an error of the server's.
        if isinstance(event, dict) and "2,500" in str(event.get("text")):
            event["text"] = event["text"].replace("2,500", "2,400")
    await caller.hang_up()


def _sends_what_is_ready(body):
    return tool("confirm_transfer", transfer_id=re.findall(r"PREP-\d+", json.dumps(body["messages"]))[-1])


async def _until_two_are_lost(model, monkeypatch, second):  # noqa: F811
    monkeypatch.setattr(lead, "AGAIN_SECONDS", 0)
    model.on("2,500 dollars", tool("prepare_transfer", kind="send_dollars", amount_usd=2500, destination="Panama", recipient_name="Maria Gonzalez"))
    model.on("What leaves", "With the fee that's $2,520.40 in total.")
    model.on("make it 300", AWAY)
    model.on(second, AWAY)
    model.on("Yes, please", _sends_what_is_ready, "It's ready when you are.")
    caller = await call(FIRST, "What leaves my account in total?", "Actually, make it 300.")
    assert last(caller) == lead.LOST
    await caller.says(second)
    return caller


@leads
async def test_the_rain_in_london_is_no_country_for_the_money(model, monkeypatch):  # noqa: F811
    caller = await _until_two_are_lost(model, monkeypatch, "Is it raining in London?")
    assert "send $300 to Maria Gonzalez in Panama" in last(caller) and "United Kingdom" not in str(caller.seen("agent")) and not sent(caller)
    await _ends(caller)


@leads
async def test_a_changed_country_comes_with_its_warning(model, monkeypatch):  # noqa: F811
    caller = await _until_two_are_lost(model, monkeypatch, "Send it to the United Kingdom instead.")
    assert f"{CHECK} Please confirm: send $300 to Maria Gonzalez in the United Kingdom" in last(caller) and not caller.seen("stopped")
    assert not sent(caller)
    await caller.says("Sorry, what?")
    assert "Check the country" not in last(caller), "it's said once"
    await _ends(caller)


@leads
async def test_a_warning_that_was_stopped_is_still_owed(model, monkeypatch):  # noqa: F811
    from app.session import CallSession

    checked = CallSession._checked
    monkeypatch.setattr(CallSession, "_checked", lambda self, text: ([], ("said a country that does not match", "")) if CHECK in text else checked(self, text))
    caller = await _until_two_are_lost(model, monkeypatch, "Send it to the United Kingdom instead.")
    assert "Check the country" not in last(caller)
    monkeypatch.setattr(CallSession, "_checked", checked)
    await caller.says("Yes, please send it.")
    assert f"{CHECK} Please confirm: send $300" in last(caller) and not sent(caller)
    await _ends(caller)


@pytest.mark.parametrize("said", [
    "Is it raining in London?", "What's the weather like in India?", "So what's the time in Colombia?", "How's life in Lagos?", "Is there an earthquake in Japan?",
    "By the way, is it cold in the United Kingdom?", "Who's the president in France?",
])
def test_a_question_about_a_place_sends_nothing_there(said):
    assert not where.read(said, "", True).given


@pytest.mark.parametrize("said, country", [
    ("London?", "United Kingdom"), ("Is it cheaper in India?", "India"), ("What's the fee in Colombia?", "Colombia"), ("Can he pick it up in Lagos?", "Nigeria"),
    ("What about India?", "India"), ("Is it possible in India?", "India"), ("How long does it take in Nigeria?", "Nigeria"), ("What's the rate in Japan?", "Japan"),
    ("Is it okay if she's in India?", "India"), ("Is it raining in London? Send it to India.", "India"), ("How much would they get in Panama?", "Panama"),
    ("What's the money worth in Japan?", "Japan"), ("My sister's in London.", "United Kingdom"),
])
def test_and_one_about_the_money_still_counts(said, country):
    assert where.read(said, "", True).country == country


def test_a_place_is_the_answer_when_he_has_just_asked():
    assert where.read("Is it in India?", "Which country is it going to?", True).country == "India"


PERSON, NO_WINDOW = "No, I'm an AI teller for this demo.", "I'm an AI, so I've no window."


@leads
@pytest.mark.parametrize("words, says, heard", [
    ("No, leave it.", f"{PERSON} We'll leave that transfer aside. Anything else today?", "We'll leave that transfer aside. Anything else today?"),
    ("Sorry, say that again.", f"{PERSON} I run on a computer.", f"{PERSON} I run on a computer."),
    ("Are you sure?", f"{PERSON} I run on a computer.", f"{PERSON} I run on a computer."),
    ("Fine, thanks.", PERSON, PERSON),
    ("Fine, thanks.", f"{PERSON} {NO_WINDOW}", NO_WINDOW),
])
@pytest.mark.parametrize("on", [True, False])
async def test_he_doesnt_begin_with_his_last_answer(model, monkeypatch, on, words, says, heard):  # noqa: F811
    monkeypatch.setattr("app.config.NO_REPEATS", on)
    heard = heard if on else says
    model.on("real person", PERSON)
    model.on(words, says)
    caller = await call("Are you a real person?", words)
    assert last(caller) == heard
    await caller.hang_up()


@leads
async def test_what_is_about_the_money_may_be_said_twice(model, monkeypatch):  # noqa: F811
    monkeypatch.setattr("app.config.NO_REPEATS", True)
    model.on("250 dollars", "Nothing has been sent yet. Tell me your ID first, please.")
    model.on("Fine", "Nothing has been sent yet. I still need your ID.")
    caller = await call("Send 250 dollars to Maria Gonzalez in Panama.", "Fine.")
    assert last(caller).startswith("Nothing has been sent yet.")
    await caller.hang_up()


@leads
@pytest.mark.parametrize("words, goes", [("Yes, 252.40 in all.", True), ("Yes, 252.40.", True), ("Yes, send 252.40.", False)])
async def test_the_total_in_a_yes(model, monkeypatch, words, goes):  # noqa: F811
    monkeypatch.setattr("app.config.SAYS_TOTAL", True)
    model.on("250 dollars", tool("prepare_transfer", kind="send_dollars", amount_usd=250, destination="Panama", recipient_name="Maria Gonzalez"))
    model.on("252.40", "Let me read it once more.")
    caller = await call("CUST-1001, 4412. Send 250 dollars to Maria Gonzalez in Panama.", words)
    assert [one["amount_usd"] for one in caller.session.state.transfers()] == ([250] if goes else []), last(caller)
    await caller.hang_up()
