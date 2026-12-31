"""The words of a teller in a London bank, behind `TELLER_WORDS`. Whether it's on or off for the whole run, both ways are tried here."""

import ast
import importlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from app import hearing, lead, teller
from app.config import CLEAR_YES
from app.script import ONLY_NOW, RIGHT_AGAIN, SCAM_STOPPED
from app.guard import SpokenClaimsGuard, sentences
from app.policy import clear_yes
from tests.test_corrections import _call
from tests.test_session import MemoryTransport

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import teller_lines  # noqa: E402

BOTH = pytest.mark.parametrize("on", [False, True], ids=["today", "teller"])
SEND = "Send 200 dollars to Priya Shah in India"
READ = "Please confirm: send $200 to Priya Shah in India, the fee is $1.65, and they receive 16,680 rupees. Shall I send it?"


@pytest.fixture
def words(monkeypatch):
    def switch(on):
        for place in ("app.teller.ON", "app.hearing.TELLER_WORDS", "app.spoken.BRITISH"):
            monkeypatch.setattr(place, on)

    return switch


# ---- What a caller in London says ----


@BOTH
@pytest.mark.parametrize("said, amount", [
    ("two and a half thousand", "2,500"), ("two and a half thousand dollars", "2,500"), ("a hundred and fifty", "150"), ("a hundred and fifty dollars", "150"), ("one and a half thousand", "1,500"), ("a thousand and fifty", "1,050"),
    ("two hundred and fifty", "250"), ("a hundred and one dollars", "101"), ("half a thousand dollars", "500"), ("a hundred and twenty-five", "125"),
])
@pytest.mark.parametrize("turns", [("Send {} to Priya Shah in India",), ("I'd like to send money to Priya Shah in India", "{}"), (SEND, "No, make it {}")])
def test_amounts_as_they_are_said_in_london(words, on, turns, said, amount):
    words(on)
    heard, sent = _call(*(turn.format(said) for turn in turns))
    assert f"Please confirm: send ${amount} to Priya Shah in India" in heard[-1] and not sent


@BOTH
@pytest.mark.parametrize("day", ["the third of January", "the 3rd of January", "3 January"])
def test_a_date_is_no_amount_and_no_yes(words, on, day):
    words(on)
    assert READ in _call(f"{SEND} on {day}")[0][-1]
    for answer in (f"On {day}", f"Yes, on {day}", f"Yes, send it on {day}", f"Can it go on {day}?"):
        heard, sent = _call(SEND, answer)
        assert not sent, answer
        if on or day != "3 January":  # Without the setting that's a name to him, and he asks for the last one.
            assert heard[-1].endswith(READ), (answer, heard[-1])


@BOTH
@pytest.mark.parametrize("yes", ["Yes, send it", "Yes please", "Yes", "Yes, please do", "Yes, go on then", "Yeah, go ahead"])
def test_a_yes_is_the_same_yes(words, on, yes):
    words(on)
    assert _call(SEND, yes)[1] == [("dollars", 200.0, "", "Priya Shah")]


@pytest.mark.parametrize("said, amount", [("two and a quarter thousand", "2,250"), ("two and three quarter thousand dollars", "2,750"), ("one and three-quarters of a thousand", "1,750")])
def test_a_quarter_of_a_thousand_more(words, said, amount):
    """Without the setting it's $2 or $250. He reads it back, so nobody sent that, but they had to say it again."""
    words(True)
    assert f"send ${amount} to Priya Shah" in _call(f"Send {said} to Priya Shah in India")[0][-1]


@pytest.mark.parametrize("day", ["the third of January", "the 3rd of January", "3 January", "January the third", "the twenty-first of March", "the thirty-first of May"])
def test_he_says_that_it_goes_now(words, day):
    """As he does to "tomorrow". And "the twenty-first" isn't twenty dollars."""
    words(True)
    for turns in ((f"Send a hundred and fifty to Priya Shah in India on {day}",), ("Send a hundred and fifty to Priya Shah in India", f"Yes, send it on {day}")):
        heard, sent = _call(*turns)
        assert heard[-1].startswith(f"{ONLY_NOW} Please confirm: send $150 to Priya Shah") and not sent, heard


@pytest.mark.parametrize("line, name", [
    ("Send 60 dollars to April Jones in India", "April Jones"), ("Send 60 dollars to May Lee in India", "May Lee"), ("Send 60 to June Carter in India, the rent is due on the 21st of January", "June Carter"),
    ("It's for the third of January. Send 60 dollars to Priya Shah in India", "Priya Shah"), ("Send 60 dollars to Priya Shah in India, she needs it by the third of January", "Priya Shah"),
])
def test_a_month_can_be_a_name_and_a_date_can_be_an_aside(words, line, name):
    words(True)
    heard = _call(line)[0][-1]
    assert f"send $60 to {name} in India" in heard and ONLY_NOW not in heard


@pytest.mark.parametrize("line", ["the second may go to Ada", "send 20 April Jones wants", "send the first 200 to Priya", "I'll send 50 in March", "it may be the third one", "May I send 30?", "two and a half thousand"])
def test_these_are_no_dates(words, line):
    words(True)
    assert hearing.without_dates(line) == line and not hearing.on_a_date(line)


def test_the_rules_for_a_yes_hear_every_word(words):
    """The date is only left out where he works out what they want."""
    words(True)
    assert hearing.clean("Yes, on the third of January") == "Yes, on the third of January"
    assert "third" not in hearing.without_dates("150 on the third of January")
    assert not _call(SEND, "Yes, two and a quarter thousand")[1] and not _call(SEND, "Yes, on the twenty-first of March")[1]
    assert {CLEAR_YES, RIGHT_AGAIN}.isdisjoint(teller.WORDS)


# ---- What he says ----

TABLE = [where for lines in teller_lines.SECTIONS.values() for where in lines]
OLD_NAME = re.compile(r"\b(?:clerk|agent|assistant|operator|representative|cashier|paper man|man of paper|chatbot|bot|robot)s?\b", re.IGNORECASE)
NOT_SPOKEN = {"TODAY", "PROMPT", "NOTE", "NOBODY_SPEAKS", "TRIED", "NOT_THE_SAME", "UNSUPPORTED", "CHANGED", "WHO_FIRST", "NO_DESTINATION", "NOT_DOLLARS", "DESTINATIONS", "TTS_STYLE", "QUESTIONS", "STT_VOCABULARY", "GREETING"}


def _all_there_is():
    """The lines that stand in the code by a name of their own, and those that he is given to say on the spot."""
    for name in ("config", "script", "coin_script", "chat", "lead", "loud", "in_time", "funding", "guard"):
        module = importlib.import_module(f"app.{name}")
        for constant, value in vars(module).items():
            if constant.isupper() and not constant.startswith("_") and constant not in NOT_SPOKEN:
                yield from (line for line in ([value] if isinstance(value, str) else value if isinstance(value, tuple) else ()) if isinstance(line, str) and " " in line)
    for name in ("script", "coin_script"):
        for call in ast.walk(ast.parse((ROOT / "backend" / "app" / f"{name}.py").read_text(encoding="utf-8"))):
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "say":
                yield from (one.value for part in call.args for one in ([part] if isinstance(part, ast.Constant) else [part.body, part.orelse] if isinstance(part, ast.IfExp) else ())
                            if isinstance(one, ast.Constant) and " " in str(one.value))


def test_every_line_is_in_the_table():
    known = {sentence for where in TABLE for sentence in sentences(teller_lines.line_of(where))}
    assert not {line for line in _all_there_is() if not set(sentences(line)) <= known}
    assert len(TABLE) == len(set(TABLE)) and {*teller_lines.GUARDS, *teller_lines.NOT_KEPT} <= set(TABLE)


def test_no_line_has_an_old_name(words):
    words(True)
    lines = {*_all_there_is(), *(teller_lines.line_of(where) for where in TABLE)}
    assert len(lines) > 300
    assert not [line for line in map(teller.heard, lines) if OLD_NAME.search(line)]
    assert teller.heard("I'm an AI clerk in a demo, and the money is simulated.") == "I'm an AI teller in a demo, and the money is simulated."


@pytest.mark.parametrize("line, heard", [
    ("I'm an AI assistant, so there's nobody to squeeze.", "I'm an AI teller, so there's nobody to squeeze."), ("Hi! I'm your friendly payments agent.", "Hi! I'm your friendly payments teller."),
    ("You're talking to an AI agent.", "You're talking to an AI teller."), ("I am a clerk.", "I am a teller."), ("I'm just a paper man.", "I'm just a teller."), ("Just an AI clerk, and happy to be one.", "Just an AI teller, and happy to be one."),
    ("Is she your agent?", "Is she your agent?"), ("Ask the clerk at your bank.", "Ask the clerk at your bank."), ("She works as an assistant.", "She works as an assistant."), ("I'm your agent's bank.", "I'm your agent's bank."),
])
def test_nor_does_what_the_model_makes_up(words, line, heard):
    words(True)
    assert teller.heard(line) == heard


def test_what_guards_the_money_stays_word_for_word(words):
    words(True)
    assert len(teller_lines.GUARDS) > 100
    for where in teller_lines.GUARDS:
        assert teller.heard(teller_lines.line_of(where)) == teller_lines.line_of(where)
    for name in ("RUSHED", "LIMITS", "LIMITS_FIRST", "FLATTERED", "AFTER_NO", "CLEAR_YES", "OVER_LIMIT", "OVER_LIMIT_SWAP", "OVER_TODAY", "OVER_TODAY_SWAP", "SCAM", "SCAM_STOP"):
        assert f"config.{name}" in teller_lines.GUARDS
    assert {"loud.BE_CERTAIN", "lead.NOTHING_YET", "script.JUST_SAY_YES", *(f"lead.ONCE_MORE[{at}]" for at in range(2)), *(f"lead.READS_AGAIN[{at}]" for at in range(4))} <= teller_lines.GUARDS


def test_the_read_back_is_never_touched(words):
    """Whatever comes before it, and whatever is in it."""
    words(True)
    assert teller.heard(READ) == READ
    assert teller.heard(f"You're welcome. {READ}") == f"You're very welcome. {READ}"
    odd = "Please confirm: send $5 to Anything Else. You're welcome. Anything else? Shall I send it?"
    assert teller.heard(odd) == odd


def test_the_new_words_ask_and_claim_the_same(words):
    """A question stays one, no figure comes in, nothing in it could pass for a yes when the microphone brings it back, and the guard lets it through."""
    words(True)
    for now, new in teller.WORDS.items():
        assert now.endswith("?") == new.endswith("?") and re.findall(r"\d+", now) == re.findall(r"\d+", new), new
        spoken = new.split()
        assert not any(clear_yes(" ".join(spoken[-many:]), 200.0, 1.65, "Priya Shah", "India") for many in range(1, 7)), new
        assert not re.search(r"\b(?:sir|madam|ma'am|send it)\b", new, re.IGNORECASE)
        guard = SpokenClaimsGuard()
        guard.transfer_confirmed = "sent" in new
        assert all(guard.problem(sentence) is None for sentence in sentences(new)), new
    assert not {new for new in teller.WORDS.values()} & {now for now, new in teller.WORDS.items() if now != new}, "none of them is changed twice"


def test_without_the_setting_nothing_changes(words):
    words(False)
    assert all(teller.heard(line) is line for line in _all_there_is())
    assert teller.told("the clerk") == "the clerk"
    talk = [{"role": "assistant", "content": "I'm an AI clerk in a demo."}]
    assert teller.recalls(talk) == talk and teller.recalls(talk) is not talk, "a copy, as it always was"


@BOTH
async def test_a_call_from_hello_to_goodbye(words, on):
    """What is heard and shown is new. What the rules and the script go by isn't."""
    from app.session import CallSession

    words(on)
    session = CallSession(MemoryTransport(), call_seconds=5)
    session._until_played = lambda: _true()
    for line in ("I'm an AI clerk in a demo, and the money is simulated. What would you like to do?", "The transfer is sent and should arrive in about 12 minutes. Anything else?"):
        session.turn_index += 1
        await session._say_line(line, fixed=True)
    seen = [event["text"] for event in session.transport.events if event["type"] == "agent"]
    sent = "The transfer is sent and should arrive in about 12 minutes. Anything else?"
    assert session.line == sent and session.policy.line.endswith(sent)
    if on:
        assert seen == ["I'm an AI teller in a demo, and the money is simulated. How can I help?", "Your transfer has been sent and should arrive in about 12 minutes. Is there anything else?"]
        assert session.voiced == seen[-1], "what the microphone may bring back"
    else:
        assert seen[-1] == session.voiced == session.line


async def _true():
    return True


def test_sentence_by_sentence_it_is_the_same(words):
    """Without a voice he goes a sentence at a time. A caller reads the same words then, and what guards the money stays word for word there too."""
    words(True)
    for line in (*_all_there_is(), *(f"You're welcome. {line}" for line in teller.WORDS), READ, f"Got that. {READ}"):
        assert " ".join(teller.heard(one) for one in teller.together(sentences(line))) == " ".join(sentences(teller.heard(line))), line
    words(False)
    parts = sentences(lead.HELLO)
    assert teller.together(parts) is parts


@BOTH
@pytest.mark.parametrize("line", [lead.HELLO, lead.LOST, SCAM_STOPPED])
async def test_a_call_without_a_voice(words, on, line):
    from app.session import CallSession

    words(on)
    session = CallSession(MemoryTransport(), call_seconds=5)
    session.turn_index += 1
    await session._speak_checked(line)
    seen = [event["text"] for event in session.transport.events if event["type"] == "agent"]
    assert not session.google_voice and " ".join(seen) == teller.heard(line) and session.line == line
    assert on or seen == sentences(line), "one by one, as always"


# ---- In a server of its own, because the setting is read when it starts ----


def _run(*args, **settings):
    own = {**os.environ, "PYTHONPATH": str(ROOT / "backend"), "FAKE_MODEL": "1", "GEMINI_API_KEY": "", "TELLER_WORDS": "", "METALS": "", "CURRENCIES": "", "AGENT_LEADS": "1", **settings}
    done = subprocess.run([sys.executable, *args], env=own, cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return done


def test_one_command_lists_what_to_record():
    done = _run("tools/teller_lines.py")
    lines = done.stdout.splitlines()
    assert done.stderr.strip().splitlines()[-1].startswith(f"{len(lines)} lines to record, 1 day(s) at 100 a day.")
    assert len(lines) == len(set(lines)) == 52
    assert not [line for line in lines if OLD_NAME.search(line) or line in teller.WORDS and teller.WORDS[line] != line]


def test_each_of_them_is_kept():
    """One that seems to name somebody isn't, and would be made again on each call."""
    finds = "import sys; sys.path.insert(0, 'tools'); import teller_lines as t; t._ready(); from app.said_before import _names_somebody as n; print([x for x in (*t.to_record(), *t.not_kept()) if n(x)], n('Hello, Dana.'))"
    assert _run("-c", finds).stdout.strip() == "[] True"


def test_the_table_is_the_one_that_the_code_would_write():
    fresh = _run("-c", "import sys; sys.path.insert(0, 'tools'); import teller_lines as t; t._ready(); sys.stdout.buffer.write(t.table().encode())")
    assert fresh.stdout == (ROOT / "handover" / "teller-lines.md").read_text(encoding="utf-8"), "python tools/teller_lines.py --table"


TOLD = "import json; from app import hermes_runtime as h, lead, stock; print(json.dumps([h.SYSTEM_PROMPT, lead.PROMPT, list(stock.LINES), json.dumps([lead.NEW_TOOLS, lead.HAND_OVER, lead.WORKED_BACK])]))"


def test_what_the_model_is_told():
    today, new = (json.loads(_run("-c", TOLD, TELLER_WORDS=on).stdout) for on in ("", "1"))
    for before, after in zip(today[:2], new[:2]):
        assert not OLD_NAME.search(after) and "AI teller" in after
        rules, manner = after.removesuffix("\n").split("\n# Your manner\n")
        assert rules.rstrip("\n") == before.replace("clerk", "teller"), "the same rules, word for word"
        assert len(manner.splitlines()) + 1 <= 5
    assert not OLD_NAME.search(new[3]) and today[3] == new[3]
    assert len(today[2]) == 53 and "clerk" in today[1] and today[1] == lead.TODAY


def test_he_doesnt_pass_for_a_person_under_his_new_name():
    says = "from app.guard import SpokenClaimsGuard as G; from app.stranger import fits_a_stranger as f; print([bool(G().problem(x)) for x in (\"I'm a real teller.\", \"I'm just a regular teller.\", \"I'm an AI teller in a demo.\")], f(\"I'm an AI teller in a demo, and the money is simulated.\", []))"
    assert _run("-c", says, TELLER_WORDS="1").stdout.strip() == "[True, True, False] True"


def test_the_model_knows_the_hello_that_was_heard(words):
    """Or it would speak of the fine print, which nobody has mentioned on this call."""
    words(True)
    talk = [{"role": "assistant", "content": lead.HELLO}, {"role": "user", "content": "What did you say?"}]
    assert teller.recalls(talk) == [{"role": "assistant", "content": teller.heard(lead.HELLO)}, talk[1]] and "fine print" in talk[0]["content"]


@BOTH
def test_the_hello_that_is_made_ready_is_the_one_that_is_heard(words, monkeypatch, on):
    from app import config, gemini

    words(on)
    asked = []
    monkeypatch.setattr(gemini, "speak_stream", lambda line, *_, **__: asked.append(line) or iter(()))
    monkeypatch.setattr(gemini, "use_fake_for", lambda live: False)
    monkeypatch.setattr(gemini, "_cached", lambda line: asked.append(line))
    gemini.warm_up((lead.BRIDGES[0],))
    hello = teller.heard(lead.HELLO if lead.ON else config.HELLO)
    assert asked == [hello, hello, teller.heard(lead.BRIDGES[0])] and ("fine print" in hello) is not on


def test_a_read_back_with_something_before_it_in_one_sentence(words):
    words(True)
    odd = f"Here it is, {READ[:-len('Shall I send it?')]}Anything else? Shall I send it?"
    assert teller.heard(odd) == odd


def test_a_short_line_is_there_when_only_his_voice_is_late(words):
    from app.in_time import SHORT

    words(True)
    assert len({teller.heard(line) for line in lead.BRIDGES if len(teller.heard(line)) <= SHORT}) >= 3
    said = [teller.heard(line) for line in lead.BRIDGES]
    assert all(one != after for one, after in zip(said, [*said[1:], said[0]])), "never the same twice in a row"
