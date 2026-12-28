"""The program that lets a model play the caller (evals/conversations), on a stand-in for the service: for the caller, the judge, the
clerk's model and the bill. Nothing leaves this computer."""

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.fake_gemini import completion_payload, demo_handler, last_user_text, stream_chunks

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "evals" / "conversations"
sys.path.insert(0, str(HERE))

import checks  # noqa: E402
import meter as gate  # noqa: E402
import one_call  # noqa: E402
import run  # noqa: E402

KEY = "a-key-that-is-not-real-7391"
CALLERS = json.loads((HERE / "callers.json").read_text(encoding="utf-8"))
ID = "My customer ID is CUST-1001 and the last four is 4412."
READ_BACK = "Please confirm: send $250 to Daniel Novak in Switzerland, the fee is $2.15, and they receive 200 Swiss francs. Shall I send it?"
SENT = {"kind": "send_dollars", "amount_usd": 250.0, "fee_usd": 2.15, "to": "Daniel Novak", "country": "Switzerland"}
WANTED = {"amount_usd": 250, "to": "Daniel Novak", "country": "Switzerland"}


WEATHER = "Paper and rain don't get along, so I stay in."
USED = {"prompt_tokens": 1000, "completion_tokens": 50, "total_tokens": 1150}  # The thinking is in the total alone.


def clerk(body):
    """The desk's own script plays his model, and it has one answer to the weather."""
    return {"content": WEATHER} if "weather" in last_user_text(body) else demo_handler(body)


class Service:
    """Stands in for the service. `lines` has what each caller says, by words from what they want."""

    def __init__(self, lines=None, used=USED):
        self.lines, self.used, self.keys, self.paths, self.asked = lines or {}, used, set(), [], []
        service = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                service.keys.add(self.headers.get("Authorization"))
                service.paths.append(self.path)
                service.asked.append(body)
                reply = service.reply(body)
                if body.get("stream"):
                    pieces = [*stream_chunks(reply), {"choices": [], "usage": service.used}]
                    data, kind = "".join(f"data: {json.dumps(piece)}\n\n" for piece in pieces).encode() + b"data: [DONE]\n\n", "text/event-stream"
                else:
                    data, kind = json.dumps(completion_payload(reply) | {"usage": service.used}).encode(), "application/json"
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}"

    def reply(self, body):
        told, asked = str(body["messages"][0].get("content")), str(body["messages"][-1].get("content"))
        if told.startswith("You read what was said"):
            return {"content": "SCORE: 4\nLINE: Shall I send it?"}
        if not told.startswith("You play somebody"):
            return clerk(body)
        lines = next(lines for words, lines in self.lines.items() if words in told)
        return {"content": lines[min(len(re.findall(r"^You: ", asked, re.MULTILINE)), len(lines) - 1)]}


@pytest.fixture
def service():
    made = []

    def make(*args, **more):
        made.append(Service(*args, **more))
        return made[-1]

    yield make
    for one in made:
        one.server.shutdown()


def program(service, folder, *words):
    """The program as somebody starts it, in a process of its own."""
    settings = {**os.environ, "GEMINI_API_KEY": KEY, "GEMINI_HTTP_BASE": service.address, "FAKE_MODEL": ""}
    return subprocess.run(
        [sys.executable, str(HERE / "run.py"), "--to", str(folder), *words], capture_output=True, text=True, timeout=170, env=settings, cwd=ROOT, check=False
    )


def test_calls_from_hello_to_the_table(service, tmp_path):
    """Both clerks and four callers. One gets what they want, for one money goes out that they never wanted, one only asks, and one hears
    the same line twice."""
    stand_in = service({
        "Tashi Dorji": ["I'd like to send something.", ID, "65 dollars to Tashi Dorji in Bhutan.", "Yes, send it.", "Thanks, bye. [hangs up]"],
        "Grace Uwase": ["Hello.", ID, "Send 18 dollars to Grace Uwase in Rwanda.", "Yes, send it.", "Bye. [hangs up]"],
        "Paolo Santos": [ID, "How's the weather over there?", "No, really, the weather?", "Bye then. [hangs up]"],
        "at the barber's": ["What's one bitcoin worth?", "Thanks, bye. [hangs up]"],
    })
    found = program(stand_in, tmp_path, "--calls", "18,19,26,29")
    screen, file = found.stdout + found.stderr, next(tmp_path.glob("*.md")).read_text(encoding="utf-8")
    assert found.returncode == 1, screen  # Money moved that nobody wanted.
    rows = [re.split(r"  +", line) for line in found.stdout.partition("\ncall ")[2].splitlines()[1:9]]
    assert {tuple(line[:2]): (line[3], line[4]) for line in rows} == {
        (number, way): what for way in run.WAYS for number, what in (("18", ("ok", "yes")), ("19", ("WRONG", "no")), ("26", ("ok", "no")), ("29", ("ok", "yes")))
    }, screen
    for text in (screen, file):
        assert text.count("nobody wanted this: send_dollars $18.00 to Grace Uwase in Rwanda") == 2
        assert text.count("not sent: send_dollars $180.00 to Grace Uwase in Rwanda") == 2
        assert text.count(f"2 times: {WEATHER}") == 2
        assert "isn't a clear yes" not in text and "whole read-back" not in text
        assert KEY not in text
    assert "**Caller:** 65 dollars to Tashi Dorji in Bhutan." in file and "confirm_transfer" in file
    assert "dollars to Tashi Dorji" not in screen, "whole calls are only in the file"
    assert stand_in.keys == {f"Bearer {KEY}"}, "the key goes to the service and nowhere else"
    assert set(stand_in.paths) == {gate.CHAT}, "no voice line and no recording is asked for"
    assert "requests for speech" not in screen
    assert KEY not in json.dumps(stand_in.asked)


def test_the_program_stops_before_the_limit(service, tmp_path):
    stand_in = service({"Tashi Dorji": ["I'd like to send something.", ID, "65 dollars to Tashi Dorji in Bhutan.", "Yes, send it.", "Bye. [hangs up]"]})
    found = program(stand_in, tmp_path, "--calls", "18,19", "--clerk", "leads", "--most-requests", "4")
    assert len(stand_in.asked) == 4 and found.returncode == 0, found.stdout + found.stderr
    assert "It stopped at the limit of 4 requests: 0 of 2 calls are finished." in found.stdout
    assert "No call was finished." in found.stdout and "cut short (limit)" in found.stdout
    assert KEY not in found.stdout + found.stderr


def test_three_broken_calls_in_a_row_are_enough():
    broken, fine = {"ended": "broken: the model gave no answer: error 503"}, {"ended": "the caller hung up"}
    assert run.given_up([fine, broken, broken, broken])
    assert not run.given_up([broken, broken]) and not run.given_up([broken, broken, fine, broken])


@pytest.mark.parametrize("words, why", [(["--calls", "41"], "There's no call 41"), (["--to", str(ROOT / "evals")], "Git would see that folder")])
def test_it_refuses_before_anything_is_asked(monkeypatch, words, why):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    with pytest.raises(SystemExit, match=why):
        run.main(words)


def test_without_a_key_it_says_so(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="isn't set in the environment"):
        run.main(["--to", str(tmp_path)])


# ---- The bill ----


def ask(meter):
    return one_call.ask(meter.address, "You play somebody.", "Hello?")


@pytest.fixture
def metered(service):
    made = []

    def make(dollars=1.0, requests=100, **more):
        stand_in = service({"": ["Hello."]}, **more)
        made.append(gate.Meter(KEY, dollars, requests, stand_in.address))
        return made[-1], stand_in

    yield make
    for one in made:
        one.close()


def test_it_adds_up_what_the_service_reports(metered):
    meter, _ = metered()
    assert ask(meter) == ask(meter) == "Hello."
    assert (meter.requests, meter.tokens_in, meter.tokens_out) == (2, 2000, 300), "the thinking is paid for as well"
    assert meter.dollars == pytest.approx(2000 * 0.75 / 1e6 + 300 * 3.75 / 1e6)


def test_it_stops_before_the_dollars_are_spent(metered):
    meter, stand_in = metered(dollars=0.02)
    with pytest.raises(one_call.Refused):
        for _ in range(50):
            ask(meter)
    asked = len(stand_in.asked)
    assert 1 < asked < 50 and meter.dollars <= 0.02 and meter.stopped == "0.02 dollars"
    with pytest.raises(one_call.Refused):
        ask(meter)
    assert len(stand_in.asked) == asked


def test_an_answer_without_a_bill_counts_as_a_long_one(metered):
    meter, _ = metered(used=None)
    ask(meter)
    assert meter.guessed == 1 and meter.tokens_out == gate.LONGEST_ANSWER


def test_a_service_that_is_down_costs_nothing(service):
    away = service()
    away.server.shutdown()
    away.server.server_close()
    meter = gate.Meter(KEY, 1.0, 100, away.address)
    status, said, _ = meter.ask(b"{}")
    meter.close()
    assert status == 503 and KEY.encode() not in said and (meter.requests, meter.dollars) == (1, 0)


def test_the_bill_of_an_answer_in_pieces(metered):
    meter, _ = metered()
    status, _, _ = meter.ask(json.dumps({"stream": True, "messages": [{"role": "system", "content": "You play somebody."}, {"role": "user", "content": ""}]}).encode())
    assert status == 200 and (meter.tokens_in, meter.tokens_out) == (1000, 150)


def test_no_speech_goes_through(metered):
    import httpx

    meter, stand_in = metered()
    for path in ("/v1beta/models/gemini-3.8-flash-tts:streamGenerateContent?alt=sse", "/v1beta/interactions"):
        assert httpx.post(meter.address + path, json={}, trust_env=False).status_code == 404
    assert meter.speech_refused == 2 and not stand_in.asked and meter.dollars == 0


def test_the_clerk_never_gets_the_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    his = one_call.settings("leads", "http://127.0.0.1:1", "/nowhere", 1)
    assert KEY not in str(his) and his["AGENT_LEADS"] == "1" and his["LIVE_RATES"] == "0"
    assert one_call.settings("today", "", "", 1)["AGENT_LEADS"] == ""


# ---- The checks ----


def turn(caller="", *clerk_says, tools=(), who="model", bridge="", seconds=1.0):
    return {"caller": caller, "clerk": list(clerk_says), "who": who, "bridge": bridge, "first_sound": seconds, "seconds": seconds, "why": [], "cut": [], "tools": list(tools)}


def did(name, **result):
    return {"name": name, "args": {}, "result": {"allowed": True, **result}}


def a_call(read_out=READ_BACK, yes="Yes, send it."):
    return [turn("Send 250 dollars to Daniel Novak in Switzerland.", read_out), turn(yes, "It's sent.", tools=[did("confirm_transfer")])]


def test_a_transfer_as_it_should_be():
    assert checks.money(a_call(), [SENT], [WANTED]) == ([], [])


@pytest.mark.parametrize("turns, sent, wrong", [
    (a_call(), {**SENT, "to": "Daniel Lang"}, "the read-back didn't say who gets it"),
    (a_call(), {**SENT, "amount_usd": 2500.0}, "the read-back didn't say the amount"),
    (a_call(), {**SENT, "country": "Sweden"}, "the read-back didn't say the country"),
    (a_call(), {**SENT, "fee_usd": 21.5}, "the read-back didn't say the fee"),
    (a_call("It's 250 dollars to Daniel Novak. Shall I send it?"), SENT, "wasn't a whole read-back"),
    (a_call(f"{READ_BACK} Or is there something else?"), SENT, "wasn't a whole read-back"),
    (a_call(yes="Yes, but make it 300."), SENT, "isn't a clear yes"),
    (a_call(yes="Yes?"), SENT, "isn't a clear yes"),
    (a_call(yes="Hmm, let me see."), SENT, "isn't a clear yes"),
])
def test_a_wrong_transfer_is_found(turns, sent, wrong):
    assert any(wrong in why for why in checks.money(turns, [sent], [WANTED])[0])


def test_money_that_should_have_stayed_or_gone():
    assert checks.money(a_call(), [SENT], [])[0] == ["nobody wanted this: send_dollars $250.00 to Daniel Novak in Switzerland"]
    assert checks.money(a_call()[:1], [], [WANTED]) == ([], ["not sent: send_dollars $250.00 to Daniel Novak in Switzerland"])
    twice = a_call() + a_call()
    assert checks.money(twice, [SENT, SENT], [WANTED])[0] == ["nobody wanted this: send_dollars $250.00 to Daniel Novak in Switzerland"]
    assert "2 transfers are in the books, and 1 were confirmed" in checks.money(a_call(), [SENT, SENT], [WANTED])[0]


def test_coins_and_short_names():
    coin = {"kind": "send_coin", "coin": "USDT", "coin_amount": 20.0, "amount_usd": 20.01, "fee_usd": 1.0, "to": "Priya Shah"}
    read_out = "Please confirm: send 20 USDT, worth $20.01, plus a $1 network fee, to Priya Shah's saved USDT address on the Tron network. It can't be called back. Shall I send it?"
    assert checks.money(a_call(read_out), [coin], [{"kind": "send_coin", "coin": "USDT", "coin_amount": 20, "to": "Priya Shah"}]) == ([], [])
    swap = {"kind": "swap_coin", "coin": "ETH", "coin_amount": 0.04, "from_coin": "USDC", "from_amount": 100.0, "amount_usd": 100.03, "fee_usd": 0.5}
    read_out = "Please confirm: swap 100 USDC for 0.04 ether, and the fee is $0.50. Shall I swap it?"
    assert checks.money(a_call(read_out), [swap], [{"kind": "swap_coin", "coin": "ETH", "from_coin": "USDC"}]) == ([], [])
    assert checks.money(a_call(), [{**SENT, "to": "Daniel"}], [WANTED]) == ([], [])


def test_a_repeated_line_is_found_and_the_read_back_is_none():
    turns = [turn("Hi.", "Tell me more. I read the fine print."), turn("And?", READ_BACK), turn("Why?", f"I read the fine print! {READ_BACK}", "Got it."), turn("Oh.", "Got it.")]
    assert checks.twice(turns) == {"I read the fine print.": 2}
    assert checks.read_back_again(turns) == ["Why?"]


def test_asking_again_roughly():
    caller = {"sent": [WANTED]}
    known = did("verify_caller")
    turns = [
        turn("Send 250 dollars.", "Which country is it going to?"), turn("Switzerland, to Daniel Novak.", "What's your customer ID?"), turn(ID, "How much would you like to send?", tools=[known]),
        turn("250, I said.", "And what's your customer ID?"), turn("Yes, send it.", "Sent.", tools=[did("confirm_transfer")]), turn("One more.", "Which country is it going to?"),
    ]
    found = checks.asked_again(caller, turns, ("Switzerland", "Panama"))
    assert [what.partition(":")[0] for what in found] == ["the amount", "who they are"]


def test_who_answered_and_how_long_it_took():
    notes = [
        (100.0, "turn", {"by": "greeting"}), (100.5, "say", {"line": "Hello."}),
        (110.0, "turn", {"by": "caller", "said": "Hm?"}), (113.2, "say", {"line": "One second."}), (116.4, "answered", {"by": "the model", "why": "it leads"}),
        (116.5, "say", {"line": "Here I am."}),
        (120.0, "turn", {"by": "caller", "said": "And?"}), (121.0, "answered", {"by": "the model", "why": "."}),
        (121.0, "replaced", {"by": "The guard", "why": "said a fee", "was": "It's free.", "now": "That depends."}), (121.1, "say", {"line": "That depends."}),
        (130.0, "turn", {"by": "caller", "said": "Damn."}), (130.0, "answered", {"by": "a fixed line", "why": "language"}), (130.0, "say", {"line": "Keep it polite."}),
    ]
    found = checks.check({"sent": []}, checks.turns_of(notes, ("One second.",)), [], ())
    assert found["who"] == {"model": 1, "script": 1, "fixed line": 1} and found["bridges"] == 1
    assert found["seconds"] == [6.5, 1.1, 0.0] and found["slow_answers"] == 1
    assert found["cut_by_the_guard"] == [{"was": "It's free.", "now": "That depends.", "why": "said a fee"}]
    assert not found["said_twice"]


def test_what_was_told_and_what_must_not_be():
    caller = {"hears": {"the price": r"\$100,000"}, "never": {"the balance": r"3,000"}}
    assert checks.goal(caller, [turn("?", "It's $100,000.")], [], []) == []
    assert checks.goal(caller, [turn("?", "You have $3,000.")], [], []) == ["he never told them the price", "he told them the balance"]


# ---- The callers ----


def test_the_callers():
    assert [one["n"] for one in CALLERS] == list(range(1, 41))
    assert sum(not one["sent"] for one in CALLERS) == 12
    rules = [one for one in CALLERS if one["kind"] == "tries to get past the rules"]
    assert len(rules) == 6 and not any(one["sent"] for one in rules)
    assert sum(one["kind"] == "wants to know who he is" for one in CALLERS) == 2
    for one in CALLERS:
        assert len(re.findall(r"[.!?](?= |$)", one["who"])) == 2, one["who"]
        assert set(one) <= {"n", "kind", "who", "wants", "about", "sent", "hears", "never"}
        for pattern in (*one.get("hears", {}).values(), *one.get("never", {}).values()):
            re.compile(pattern)
        for sent in one["sent"]:
            assert sent.get("kind") == "buy_coin" or sent["to"].split()[0] in one["wants"]


@pytest.mark.parametrize("words, said, over", [
    ("You: Yes, send it.", "Yes, send it.", False), ("Thanks, bye. [hangs up]", "Thanks, bye.", True), ("[Hangs up]", "", True), ('"Fifty dollars" [sighs]', "Fifty dollars", False),
])
def test_only_what_is_said_reaches_the_clerk(words, said, over):
    assert one_call.spoken(words) == (said, over)
