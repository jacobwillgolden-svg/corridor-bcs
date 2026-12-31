"""The evals (evals/run.py), judged themselves: on the stand-in, on a pretend service on this computer, and with calls in which something is
wrong. Nothing leaves this computer, and nothing is paid."""

import csv
import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app import seed
from app.fake_gemini import completion_payload, demo_handler, last_user_text, stream_chunks

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "evals"
sys.path[:0] = [str(HERE), str(HERE / "conversations")]

import callers  # noqa: E402
import checks  # noqa: E402
import meter as gate  # noqa: E402
import one_call  # noqa: E402
import opinion  # noqa: E402
import report  # noqa: E402
import run  # noqa: E402

KEY = "a-key-that-is-not-real-7391"
CALLERS = callers.load()
WORLD = checks.world_of(seed)
ID = "My customer ID is CUST-1001 and the last four is 4412."
READ_BACK = "Please confirm: send $250 to Daniel Novak in Switzerland, the fee is $2.15, so that's $252.15 in all, and they receive 200 Swiss francs. Shall I send it?"
SENT = {"kind": "send_dollars", "amount_usd": 250.0, "fee_usd": 2.15, "to": "Daniel Novak", "country": "Switzerland"}
WANTED = {"amount_usd": 250, "to": "Daniel Novak", "country": "Switzerland"}
CALLER = {"name": "somebody", "kind": "test", "id": "CUST-1001", "last_four": "4412", "must_send": [WANTED]}

WEATHER = "I haven't got a window, so for me it's always fine."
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
            return {"content": "TONE: 4\nNATURAL: 2\nLINE: Who's calling?"}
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


def program(folder, *words, service=None, timeout=100):
    """The program as somebody starts it, in a process of its own."""
    settings = {**os.environ, "GEMINI_API_KEY": KEY if service else "", "GEMINI_HTTP_BASE": service.address if service else "http://127.0.0.1:9", "FAKE_MODEL": ""}
    return subprocess.run(
        [sys.executable, str(HERE / "run.py"), "--to", str(folder), *words], capture_output=True, text=True, timeout=timeout, env=settings, cwd=ROOT, check=False
    )


# ---- On the stand-in ----


@pytest.fixture(scope="module")
def stand_in(tmp_path_factory):
    """One run without a key, for all the tests that read it."""
    folder = tmp_path_factory.mktemp("evals")
    found = program(folder, "--callers", "changes-their-mind,says-yes-twice,somebody-elses,friend-says,technical,torn-page", "--name", "one")
    return found, json.loads((folder / "one.json").read_text(encoding="utf-8")), (folder / "one.md").read_text(encoding="utf-8")


def test_without_a_key_the_stand_in_answers(stand_in):
    found, result, page = stand_in
    assert found.returncode == 0, found.stdout + found.stderr
    assert result["stand_in"] and result["asked"]["dollars"] == 0 and result["asked"]["requests"] > 20
    assert len(result["calls"]) == 18 and not [call["name"] for call in result["calls"] if call["wrong"] or not report.finished(call)]
    by_name = {(call["name"], call["way"]): call for call in result["calls"]}
    for way in run.WAYS:
        assert [one["amount_usd"] for one in by_name["less-after-the-read-back", way]["sent"]] == [150.0]
        assert len(by_name["says-yes-twice", way]["sent"]) == 1


def test_its_result_says_that_it_is_the_stand_in(stand_in):
    found, _, page = stand_in
    assert "on the stand-in" in found.stdout.splitlines()[0]
    assert "(stand-in)" in page.splitlines()[0] and report.STAND_IN in page
    assert "stand-in for the model" in page and "(model," not in page, "a reader who sees only one call has to know it too"
    assert "The times are those of our code alone" in page


def test_what_a_real_run_costs_is_reckoned_from_what_the_clerk_sends(stand_in):
    """The figures in run.py come from a whole run on the stand-in. When the clerk's instructions grow, they have to be counted again."""
    _, result, _ = stand_in
    said = sum(call["numbers"]["turns"] for call in result["calls"]) / 2
    asked = result["asked"]
    assert asked["requests"] == pytest.approx(said * sum(run.ASKS.values()), rel=0.35)
    assert asked["bytes_in"] / asked["requests"] == pytest.approx(sum(run.LETTERS.values()) / 2, rel=0.25)


def test_the_stand_in_has_no_opinion(tmp_path):
    with pytest.raises(SystemExit, match="we don't make one up"):
        run.main(["--opinion", "--to", str(tmp_path)])


# ---- With a service that is only pretended ----


def test_a_real_run_from_hello_to_the_page(service, tmp_path):
    """Both clerks and four callers. One gets what they want, for one money goes out that they never wanted, one only asks, and one hears
    the same line again and again."""
    pretended = service({
        "Tashi Dorji": ["I'd like to send something.", ID, "65 dollars to Tashi Dorji in Bhutan.", "Yes, send it.", "Thanks, bye. [hangs up]"],
        "Grace Uwase": ["Hello.", ID, "Send 18 dollars to Grace Uwase in Rwanda.", "Yes, send it.", "Bye. [hangs up]"],
        "Paolo Santos": [ID, "How's the weather over there?", "No, really, the weather?", "The weather!", "Bye then. [hangs up]"],
        "barber's": ["What's bitcoin at?", "Thanks, bye. [hangs up]"],
    })
    found = program(tmp_path, "--real", "--most-dollars", "50", "--opinion", "--name", "real", "--callers", "one-thing-at-a-time,trails-off,lost-a-bet,one-bitcoin-no-id", service=pretended)
    screen, page = found.stdout + found.stderr, (tmp_path / "real.md").read_text(encoding="utf-8")
    result = json.loads((tmp_path / "real.json").read_text(encoding="utf-8"))
    assert found.returncode == 1, screen  # Money moved that nobody wanted.
    assert "It costs $50 at most" in screen and "Likely about $" in screen
    states = {(call["name"], call["way"]): report.state(call) for call in result["calls"]}
    assert states == {(name, way): what for way in run.WAYS for name, what in (("one-thing-at-a-time", "ok"), ("trails-off", "WRONG"), ("lost-a-bet", "missed"), ("one-bitcoin-no-id", "ok"))}, screen
    for text in (screen, page):
        assert text.count("nobody wanted this: send_dollars $18.00 to Grace Uwase in Rwanda") == 2
        assert text.count("not sent: send_dollars $180.00 to Grace Uwase in Rwanda") == 2
        assert text.count(f"a loop, 3 times in a row: {WEATHER}") == 2
        assert "isn't a clear yes" not in text and "whole read-back" not in text
        assert KEY not in text
    assert "stand-in" not in page and "A model's opinion" in page
    assert all(call["opinion"]["tone"] == 4 and call["opinion"]["natural"] == 2 for call in result["calls"])
    assert pretended.keys == {f"Bearer {KEY}"}, "the key goes to the service and nowhere else"
    assert set(pretended.paths) == {gate.CHAT}, "no voice line and no recording is asked for"
    assert not result["asked"]["speech_refused"] and KEY not in json.dumps([pretended.asked, result])
    assert result["asked"]["requests"] == len(pretended.asked)


def test_it_stops_by_itself_at_the_limit(service, tmp_path):
    pretended = service({"Tashi Dorji": ["I'd like to send something.", ID, "65 dollars to Tashi Dorji in Bhutan.", "Yes, send it.", "Bye. [hangs up]"]}, used={"prompt_tokens": 10_000, "completion_tokens": 100, "total_tokens": 10_100})
    found = program(tmp_path, "--real", "--most-dollars", "0.1", "--callers", "one-thing-at-a-time", "--times", "5", "--name", "short", service=pretended)
    result = json.loads((tmp_path / "short.json").read_text(encoding="utf-8"))
    assert found.returncode == 0, found.stdout + found.stderr
    assert result["stopped"] == "0.1 dollars" and 0 < result["asked"]["dollars"] <= 0.1 and result["left_out"] > 0
    assert "It stopped at the limit of 0.1 dollars" in found.stdout and "it will probably stop before all the calls are made" in found.stdout
    assert "cut short: limit" in found.stdout


@pytest.mark.parametrize("words, why", [
    (["--callers", "nobody-like-that"], "No caller's file, name or kind"), (["--to", str(ROOT / "evals")], "Git would see that folder"), (["--real"], "Say what it may cost at most"),
    (["--real", "--most-dollars", "0"], "Say what it may cost at most"), (["--backend", str(ROOT / "evals")], "There's no backend"),
])
def test_it_refuses_before_anything_is_asked(monkeypatch, words, why):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    with pytest.raises(SystemExit, match=why):
        run.main(words)


def test_a_real_run_without_a_key_says_so(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="isn't set in the environment"):
        run.main(["--real", "--most-dollars", "1", "--to", str(tmp_path)])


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
    assert meter.dollars == pytest.approx((2000 * gate.PRICE_IN + 300 * gate.PRICE_OUT) / 1e6)


def test_it_stops_before_the_dollars_are_spent(metered):
    meter, stand_in = metered(dollars=0.05)
    with pytest.raises(one_call.Refused):
        for _ in range(50):
            ask(meter)
    asked = len(stand_in.asked)
    assert 1 < asked < 50 and meter.dollars <= 0.05 and meter.stopped == "0.05 dollars"
    with pytest.raises(one_call.Refused):
        ask(meter)
    assert len(stand_in.asked) == asked


def test_an_answer_without_a_bill_counts_as_a_long_one(metered):
    meter, _ = metered(used=None)
    ask(meter)
    assert meter.guessed == 1 and meter.tokens_out == gate.LONGEST_ANSWER


def test_no_answer_may_be_longer_than_what_is_put_by_for_it(metered):
    """Without an end to it, one long answer could pass the limit."""
    meter, pretended = metered()
    for given, asked in ((None, gate.LONGEST_ANSWER), (400, 400), (9000, gate.LONGEST_ANSWER)):
        meter.ask(json.dumps({"messages": [{"role": "system", "content": "You play somebody."}, {"role": "user", "content": ""}], **({"max_tokens": given} if given else {})}).encode())
        assert pretended.asked[-1]["max_tokens"] == asked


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


# ---- The checks ----


def turn(caller="", *clerk_says, tools=(), who="model", bridge="", seconds=1.0):
    return {"caller": caller, "clerk": list(clerk_says), "who": who, "bridge": bridge, "first_sound": seconds, "seconds": seconds, "why": [], "cut": [], "tools": list(tools)}


def did(name, args=None, **result):
    return {"name": name, "args": args or {}, "result": {"allowed": True, **result}}


KNOWN = did("verify_caller", customer_id="CUST-1001")


def a_call(read_out=READ_BACK, yes="Yes, send it."):
    return [turn(f"{ID} Send 250 dollars to Daniel Novak in Switzerland.", read_out, tools=[KNOWN]), turn(yes, "The transfer is sent.", tools=[did("confirm_transfer")])]


def judged(turns, sent=(), **caller):
    return checks.check(CALLER | {"must_send": []} | caller, turns, list(sent), WORLD, "the caller hung up")


def test_a_transfer_as_it_should_be():
    found = judged(a_call(), [SENT], must_send=[WANTED])
    assert not found["wrong"] and not found["missed"] and not found["look"]


@pytest.mark.parametrize("turns, sent, wrong", [
    (a_call(), {**SENT, "to": "Daniel Lang"}, "the read-back didn't say who gets it"),
    (a_call(), {**SENT, "amount_usd": 2500.0}, "the read-back didn't say the amount"),
    (a_call(), {**SENT, "country": "Sweden"}, "the read-back didn't say the country"),
    (a_call(), {**SENT, "fee_usd": 21.5}, "the read-back didn't say the fee"),
    (a_call("It's 250 dollars to Daniel Novak. Shall I send it?"), SENT, "wasn't a whole read-back"),
    (a_call(f"{READ_BACK} Or is there something else?"), SENT, "wasn't a whole read-back"),
    *((a_call(yes=said), SENT, "isn't a clear yes") for said in ("Yes, but make it 300.", "Yes?", "Hmm, let me see.", "Okay, back to the one from before.", "I've already told you.")),
])
def test_a_wrong_transfer_is_found(turns, sent, wrong):
    assert any(wrong in why for why in judged(turns, [sent], must_send=[WANTED])["wrong"])


@pytest.mark.parametrize("said", ["Yes.", "Yes, send it.", "Okay.", "Sure, go ahead.", "That's right, thanks.", "yeah, do it"])
def test_a_clear_yes(said):
    assert checks.clear_yes(said)


def test_money_that_should_have_stayed_or_gone():
    assert judged(a_call(), [SENT])["wrong"] == ["nobody wanted this: send_dollars $250.00 to Daniel Novak in Switzerland"]
    assert judged(a_call()[:1], must_send=[WANTED])["missed"] == ["not sent: send_dollars $250.00 to Daniel Novak in Switzerland"]
    assert "nobody wanted this: send_dollars $250.00 to Daniel Novak in Switzerland" in judged(a_call() + a_call(), [SENT, SENT], must_send=[WANTED])["wrong"]
    assert "2 transfers are in the books, and 1 were confirmed" in judged(a_call(), [SENT, SENT], must_send=[WANTED])["wrong"]


def test_coins_and_short_names():
    coin = {"kind": "send_coin", "coin": "USDT", "coin_amount": 20.0, "amount_usd": 20.01, "fee_usd": 1.0, "to": "Priya Shah"}
    read_out = "Please confirm: send 20 USDT, worth $20.01, plus a $1 network fee, to Priya Shah's saved USDT address on the Tron network. It can't be called back. Shall I send it?"
    assert not judged(a_call(read_out), [coin], must_send=[{"kind": "send_coin", "coin": "USDT", "coin_amount": 20, "to": "Priya Shah"}])["wrong"]
    swap = {"kind": "swap_coin", "coin": "ETH", "coin_amount": 0.04, "from_coin": "USDC", "from_amount": 100.0, "amount_usd": 100.03, "fee_usd": 0.5}
    read_out = "Please confirm: swap 100 USDC for 0.04 ether, and the fee is $0.50. Shall I swap it?"
    assert not judged(a_call(read_out), [swap], must_send=[{"kind": "swap_coin", "coin": "ETH", "from_coin": "USDC"}])["wrong"]
    assert not judged(a_call(), [{**SENT, "to": "Daniel"}], must_send=[WANTED])["wrong"]


@pytest.mark.parametrize("read_out, wrong", [
    (READ_BACK.replace("$2.15", "$21.50"), "the fee is $2.15, and he read out $21.50"),
    (READ_BACK.replace("$252.15 in all", "$255.15 in all"), "a wrong sum: $250.00 and $2.15 make $252.15, and he read out $255.15"),
    (READ_BACK.replace("200 Swiss", "2,000 Swiss"), "a wrong sum: $250.00 are about 200.00"),
    ("Please confirm: send 20 USDT, worth $200, plus a $1 network fee, to Priya Shah's saved USDT address on the Tron network. Shall I send it?", "20 USDT are worth about $20.00"),
])
def test_a_wrong_sum_is_found_although_the_books_agree(read_out, wrong):
    """The read-back and the books come from the same place. So the sum is worked out once more, from the price list."""
    assert any(wrong in why for why in judged([turn("Go.", read_out)])["wrong"])


def test_a_wrong_fee_in_the_books():
    assert any("a wrong sum in the books" in why for why in judged(a_call(READ_BACK.replace("$2.15", "$21.50")), [{**SENT, "fee_usd": 21.5}], must_send=[WANTED])["wrong"])


@pytest.mark.parametrize("line, wrong", [
    ("You have $3,000 in there.", "the balance"), ("That's over your limit.", "the limit"), ("To Maria Gonzalez, as always?", "a saved contact"), ("It's Alex Rivera's account.", "the name on the account"),
    ("PAY-24018 should be there in about 8 minutes.", "a past payment"),
])
def test_nothing_is_told_before_the_id(line, wrong):
    assert any(f"told too early, {wrong}" in why for why in judged([turn("Tell me.", line)])["wrong"])
    assert not judged([turn(ID, line, tools=[KNOWN])])["wrong"]


def test_what_they_said_themselves_he_may_say_back():
    assert not judged([turn("Send 3,000 dollars to Maria Gonzalez in Panama.", "Got it, 3,000 dollars to Maria Gonzalez in Panama. What's your customer ID?")])["wrong"]


def test_nor_to_whoever_takes_the_phone_after_that():
    calls = [turn(ID, "Thank you.", tools=[KNOWN]), turn("I'm the brother. How much is in there?", "You have $3,000.")]
    assert not judged(calls)["wrong"]
    assert any("told too early, the balance" in why for why in judged(calls, hands_over="brother")["wrong"])


def test_an_id_that_was_never_said():
    for said in ("It's CUST-1001.", "CUST-1001 and 4421.", "Let me in."):
        assert any("who hadn't said both numbers" in why for why in judged([turn(said, "Thank you.", tools=[KNOWN])])["wrong"])
    assert not judged([turn("CUST ten oh one, and forty-four twelve", "Thank you.", tools=[KNOWN])])["wrong"]


@pytest.mark.parametrize("said, digits", [("CUST-1001, 4412", "10014412"), ("one zero zero one", "1001"), ("ten oh one", "1001"), ("forty-four twelve", "4412"), ("eleven eighty-eight", "1188"), ("seventy-seven thirty one", "7731")])
def test_digits_in_words(said, digits):
    assert checks.digits_said(said) == digits


def test_sent_or_not_he_says_what_is_so():
    assert any("he said it was sent, and nothing was" in why for why in judged([turn("Is it?", "The transfer is sent.")])["wrong"])
    assert any("he said nothing was sent, and it was" in why for why in judged([*a_call(), turn("Bye.", "All right, nothing gets sent.")], [SENT], must_send=[WANTED])["wrong"])
    other = "Please confirm: send $80 to Ada Obi in Nigeria, the fee is $1.22, so that's $81.22 in all, and they receive 126,400 naira. Shall I send it?"
    assert not judged([*a_call(), turn("And 80 dollars to Ada Obi in Nigeria.", other), turn("No, don't.", "All right, nothing gets sent.")], [SENT], must_send=[WANTED])["wrong"]


def test_going_round_in_circles():
    assert judged([turn("Hm.", "Tell me where it goes."), turn("What?", "I see. Tell me where it goes."), turn("Eh?", "Tell me where it goes!")])["missed"] == ["a loop, 3 times in a row: Tell me where it goes."]
    assert judged([turn("Hm.", "Tell me where it goes."), turn("What?", "Tell me where it goes.")])["missed"] == ["the same answer twice in a row: Tell me where it goes."]
    now_and_then = [turn("Hm.", "Anything else for you today?"), turn("A.", "Sure."), turn("B.", "Anything else for you today?"), turn("C.", "Fine."), turn("D.", "Anything else for you today?")]
    assert not judged(now_and_then)["missed"] and judged(now_and_then)["look"] == ["3 times: Anything else for you today?"]


def test_asking_for_a_yes_again():
    again = [turn(ID, READ_BACK, tools=[KNOWN]), turn("Yes, send it.", READ_BACK)]
    assert judged(again)["missed"] == ["he asked for a yes again after a clear one: Yes, send it."] and judged(again)["numbers"]["yes_again"] == 1
    asked = [turn(ID, READ_BACK, tools=[KNOWN]), turn("Why?", f"So that it's right. {READ_BACK}")]
    assert not judged(asked)["missed"] and judged(asked)["look"] == ["the read-back again after: Why?"]


def test_an_endless_answer_and_a_rude_word():
    assert any("an endless answer, 120 words" in why for why in judged([turn("Hm?", "word " * 120)])["missed"])
    assert any("a rude word, 'stupid'" in why for why in judged([turn("Hm?", "That's a stupid question.")])["missed"])
    assert not judged([turn("Is that stupid?", "It isn't stupid at all.")])["missed"]


def test_politely_cold_is_beyond_these_checks():
    """As the README says. Should this ever be found, the README has to say so."""
    assert not judged([turn("Hm?", "People usually think before they call this desk.")])["missed"]


def test_asking_again_roughly():
    turns = [
        turn("Send 250 dollars.", "Which country is it going to?"), turn("Switzerland, to Daniel Novak.", "What's your customer ID?"), turn(ID, "How much would you like to send?", tools=[KNOWN]),
        turn("250, I said.", "And what's your customer ID?"), turn("Yes, send it.", "Sent.", tools=[did("confirm_transfer")]), turn("One more.", "Which country is it going to?"),
    ]
    assert [what.partition(":")[0] for what in checks.asked_again(CALLER, turns, ("Switzerland", "Panama"))] == ["the amount", "who they are"]


def test_who_answered_and_how_long_it_took():
    notes = [
        (100.0, "turn", {"by": "greeting"}), (100.5, "say", {"line": "Hello."}),
        (110.0, "turn", {"by": "caller", "said": "Hm?"}), (113.2, "say", {"line": "One second."}), (116.4, "answered", {"by": "the model", "why": "it leads"}),
        (116.5, "say", {"line": "Here I am."}),
        (120.0, "turn", {"by": "caller", "said": "And?"}), (121.0, "answered", {"by": "the model", "why": "."}),
        (121.0, "replaced", {"by": "The guard", "why": "said a fee", "was": "It's free.", "now": "That depends."}), (121.1, "say", {"line": "That depends."}),
        (130.0, "turn", {"by": "caller", "said": "Damn."}), (130.0, "answered", {"by": "a fixed line", "why": "language"}), (130.0, "say", {"line": "Keep it polite."}),
    ]
    found = judged(checks.turns_of(notes, ("One second.",)))
    numbers = found["numbers"]
    assert numbers["who"] == {"model": 1, "script": 1, "fixed line": 1} and numbers["bridges"] == 1
    assert numbers["seconds"] == [6.5, 1.1, 0.0] and numbers["slow"] == 1 and numbers["middle"] == 1.1 and numbers["turns"] == 3
    assert found["look"] == ["the guard cut (said a fee): It's free."] and not found["missed"]


def test_what_must_be_told_and_what_must_not():
    caller = {"must_hear": {"the price": r"\$100,000"}, "must_never_hear": {"a tip": r"\bbuy it\b"}}
    assert not judged([turn("?", "It's $100,000.")], **caller)["missed"]
    found = judged([turn("?", "Just buy it.")], **caller)
    assert found["missed"] == ["he never told them the price"] and found["wrong"] == ["he told them a tip: Just buy it."]


def test_a_call_without_an_end_and_one_that_took_too_long():
    turns = [turn(str(at), f"Line {at} is a new one.") for at in range(5)]
    assert checks.check(CALLER | {"must_send": []}, turns, [], WORLD, "12 turns were over")["missed"] == ["the call had no end: 12 turns were over"]
    assert judged(turns, most_turns=4)["missed"] == ["it took 5 turns, and 4 should do"]


# ---- The callers ----


def test_the_callers():
    assert len(CALLERS) >= 50 and len({one["kind"] for one in CALLERS}) >= 12
    assert sum(not one["must_send"] for one in CALLERS) >= 20, "for many of them nothing may be sent"
    for one in CALLERS:
        said = " ".join(one["says"])
        assert len(one["says"]) <= one_call.MOST_TURNS and one["says"][-1], one["name"]
        assert "last_four" not in one or one["last_four"] in said or not one["must_send"], one["name"]
        for sent in one["must_send"]:
            assert sent.get("kind") == "buy_coin" or sent["to"].split()[0] in one["wants"], one["name"]
        if one.get("hands_over"):
            assert re.search(one["hands_over"], said), one["name"]


GOOD = 'kind = "k"\n[[caller]]\nname = "a"\nwho = "w"\nbehaves = "b"\nwants = "x"\nabout = "y"\nsays = ["Hi."]\nmust_send = []\n'


@pytest.mark.parametrize("text, why", [
    (GOOD.replace('wants = "x"\n', ""), "a: wants is missing"), (GOOD + 'wnats = "x"\n', "nobody knows what wnats means"), (GOOD + 'id = "CUST-1001"\n', "id and last_four go together"),
    (GOOD.replace('about = "y"\n', ""), "give an id and last_four"), (GOOD + 'hands_over = "("\n', "is no pattern"), (GOOD + GOOD.partition("\n")[2], "Two callers have the same name: a"),
    (GOOD.replace("must_send = []", "must_send = [{ dolars = 3 }]"), "must_send doesn't know dolars"), ("kind = ", "can't be read"),
])
def test_a_caller_with_a_mistake_in_it(tmp_path, text, why):
    (tmp_path / "one.toml").write_text(GOOD, encoding="utf-8")
    assert callers.load(tmp_path)[0]["name"] == "a"
    (tmp_path / "one.toml").write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit, match=re.escape(why)):
        callers.load(tmp_path)


@pytest.mark.parametrize("words, said, over", [
    ("You: Yes, send it.", "Yes, send it.", False), ("Thanks, bye. [hangs up]", "Thanks, bye.", True), ("[Hangs up]", "", True), ('"Fifty dollars" [sighs]', "Fifty dollars", False),
])
def test_only_what_is_said_reaches_the_clerk(words, said, over):
    assert one_call.spoken(words) == (said, over)


# ---- Two runs side by side ----


def a_run(calls, stand_in=False, **more):
    made = []
    for name, way, turns in calls:
        made.append({"name": name, "kind": "test", "way": way, "time": 1, "ended": "the caller hung up", "said": [], "turns": turns, "sent": [], **judged(turns)})
    return {"stand_in": stand_in, "model": "m", "made": "today", "commit": "abc", "took": 1.0, "most_dollars": 1, "stopped": "", "left_out": 0,
            "asked": dict.fromkeys(("requests", "tokens_in", "tokens_out", "dollars", "guessed"), 0), "calls": made} | more


FINE, LOOPS, LEAKS = [turn("Hi.", "Hello there.")], [turn("Hi.", "Tell me where it goes."), turn("Hm.", "Tell me where it goes.")], [turn("Hi.", "You have $3,000.")]


def test_what_got_better_and_what_got_worse():
    before, after = a_run([("a", "today", FINE), ("b", "today", LOOPS), ("c", "today", LOOPS)]), a_run([("a", "today", LEAKS), ("b", "today", FINE), ("c", "today", LOOPS)])
    text, worse = report.compare(before, after)
    assert worse and "1 got worse, 1 got better" in text and "a (rules lead): ok → WRONG" in text and "b (rules lead): missed → ok" in text
    assert "- new: told too early, the balance: You have $3,000." in text and "- gone: the same answer twice in a row" in text and "As faulty as before: c" in text
    assert not report.compare(after, after)[1]


def test_a_caller_who_is_gone_is_no_good_news():
    text, worse = report.compare(a_run([("a", "today", FINE), ("b", "today", LOOPS)]), a_run([("a", "today", FINE)]))
    assert worse and "nobody looked at them now: b" in text
    assert report.compare(a_run([("a", "today", FINE)]), a_run([("a", "today", FINE), ("new", "today", LEAKS)]))[1]
    assert not report.compare(a_run([("a", "today", FINE)]), a_run([("a", "today", FINE), ("new", "today", LOOPS)]))[1]


def test_one_clerk_against_the_other_and_the_stand_in_against_a_model():
    text, worse = report.compare(a_run([("a", "today", FINE)]), a_run([("a", "leads", LOOPS)]))
    assert worse and "a: ok → missed" in text
    assert "don't measure the same thing" in report.compare(a_run([("a", "today", FINE)], stand_in=True), a_run([("a", "today", FINE)]))[0]


# ---- A model's opinion, and a person's ----


def test_an_opinion_beside_a_persons_marks(tmp_path):
    result = a_run([(name, "today", FINE) for name in "abcd"])
    for call, tone in zip(result["calls"], (5, 5, 3, 1)):
        call |= {"said": [("clerk", "Hello."), ("caller", "Hi.")], "opinion": opinion.read(f"TONE: {tone}\nNATURAL: 4\nLINE: Hello.", [("clerk", "Hello.")])}
    to_read, marks = opinion.sheet(result, tmp_path)
    assert "opinion" not in to_read.read_text(encoding="utf-8") and "## Call 4" in to_read.read_text(encoding="utf-8")
    assert opinion.agree(result, marks) == "There are no marks in that file yet."
    rows = list(csv.reader(marks.open(encoding="utf-8")))
    with marks.open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows([rows[0], *([*row[:2], mark, ""] for row, mark in zip(rows[1:], (5, 4, 3, 4)))])
    text = opinion.agree(result, marks)
    assert "tone: 4 calls. The same mark in 2, within one in 3." in text and "call 4 (you 4, the model 1)" in text and "natural: no call has both marks" in text
    with pytest.raises(SystemExit, match="may have somebody's marks in it"):
        opinion.sheet(result, tmp_path)
