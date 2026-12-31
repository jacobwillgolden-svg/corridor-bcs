"""A request that hangs, comes late, breaks off or is refused is asked once more, and only the first good answer counts."""

import gzip
import json
import threading
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from app import backup, gemini, limits, loud, model_line, said_before
from app.twice import first_good
from tests.test_backup import Caller, google  # noqa: F401  (google is a fixture)


def _in_turn(*steps):
    """`steps`: for each request, after how many seconds, and what then: an answer or an error."""
    asked = []

    def ask(nth):
        asked.append(nth)
        wait, what = steps[nth]
        time.sleep(wait)
        if isinstance(what, Exception):
            raise what
        return what

    return ask, asked


@pytest.mark.parametrize("steps, found, within", [
    ([(0, "a")], "a", (0, 0.1)),
    ([(0.35, "a"), (0.5, "b")], "a", (0.3, 0.45)),  # The first is late, and still the first to be there.
    ([(2, "a"), (0.1, "b")], "b", (0.3, 0.45)),
    ([(0, OSError("gone")), (0.1, "b")], "b", (0.1, 0.2)),  # A failure is no reason to wait.
    ([(0.3, OSError("gone")), (0.15, "b")], "b", (0.3, 0.45)),  # The second was asked a moment ago, so there's no need for a third.
    ([(2, "a"), (0, OSError("gone")), (0.1, "c")], "c", (0.3, 0.5)),
])
def test_the_first_good_answer_counts(steps, found, within):
    ask, asked = _in_turn(*steps)
    began = time.monotonic()
    assert first_good(ask, what="it", late=0.2, within=1.5, most=3) == found
    assert within[0] <= time.monotonic() - began < within[1] + 0.15
    time.sleep(0.1)
    assert len(asked) <= len(steps)


def test_what_comes_too_late_is_closed_and_never_an_answer():
    ask, asked = _in_turn((0.5, "slow"), (0.1, "quick"))
    dropped = []
    assert first_good(ask, what="it", late=0.1, within=2, drop=dropped.append) == "quick"
    time.sleep(0.5)
    assert dropped == ["slow"] and asked == [0, 1]


def test_nobody_waits_longer_than_said():
    ask, asked = _in_turn((3, "a"), (3, "b"))
    began = time.monotonic()
    with pytest.raises(TimeoutError):
        first_good(ask, what="it", late=0.1, within=0.5)
    assert time.monotonic() - began < 0.7 and asked == [0, 1]


@pytest.mark.parametrize("more, requests", [({"again": lambda exc: False}, 1), ({"may": lambda: False}, 1), ({}, 2)])
def test_asked_again_only_where_it_helps(more, requests):
    ask, asked = _in_turn((0, OSError("the first")), (0, OSError("the second")))
    with pytest.raises(OSError, match="the first"):
        first_good(ask, what="it", late=0.1, within=1, **more)
    assert len(asked) == requests


def test_without_a_second_one_to_ask_the_first_is_still_waited_for():
    ask, asked = _in_turn((0.4, "a"))
    assert first_good(ask, what="it", late=0.1, within=2, may=lambda: False) == "a" and asked == [0]


# ---- The model ----

SAYS = [{"choices": [{"index": 0, "delta": {"role": "assistant", "content": "All of it."}, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]


class _Model:
    """Does with each request what `plan` says: (seconds, status, how much of the answer)."""

    def __init__(self, *plan, packed=False):
        self.plan, self.asked = list(plan), 0
        model = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                return

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                wait, status, share = model.plan[min(model.asked, len(model.plan) - 1)]
                model.asked += 1
                time.sleep(wait)
                body = b"".join(b"data: " + json.dumps(one).encode() + b"\n\n" for one in SAYS) + b"data: [DONE]\n\n"
                if status != 200:
                    body = json.dumps({"error": {"code": status, "message": "no"}}).encode()
                if packed:
                    body = gzip.compress(body)
                try:
                    self.send_response(status)
                    if packed:
                        self.send_header("Content-Encoding", "gzip")
                    self.send_header("Content-Type", "text/event-stream" if status == 200 else "application/json")
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    part = body[: int(len(body) * share)]
                    self.wfile.write(f"{len(part):x}\r\n".encode() + part + b"\r\n" + (b"0\r\n\r\n" if share == 1 else b""))
                    self.wfile.flush()
                except OSError:
                    pass
                self.close_connection = True

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.client = model_line.in_front(lambda: httpx.Client(timeout=5))()

    def ask(self):
        with self.client.stream("POST", f"http://127.0.0.1:{self.server.server_address[1]}/v1beta/openai/chat/completions", json={"stream": True}) as answer:
            return answer.status_code, b"".join(answer.iter_bytes())


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(model_line, "LATE_SECONDS", 0.3)
    monkeypatch.setattr(model_line, "WITHIN_SECONDS", 1.2)


@pytest.mark.parametrize("plan, asked", [
    ([(0, 200, 1)], 1),
    ([(5, 200, 1), (0, 200, 1)], 2),
    ([(0, 200, 0.4), (0, 200, 1)], 2),  # It broke off in the middle. Hermes would have gone on from there, and he said half a sentence.
    ([(0, 503, 1), (0, 200, 1)], 2),
    ([(0, 503, 1), (5, 200, 1), (0, 200, 1)], 3),
])
def test_the_model_gives_a_whole_answer_or_none(quick, plan, asked):
    model = _Model(*plan)
    status, said = model.ask()
    assert status == 200 and b"All of it." in said and b"[DONE]" in said and model.asked == asked
    model.server.shutdown()


@pytest.mark.parametrize("share, asked", [(1, 1), (0.6, 2)])
def test_an_answer_that_comes_packed_is_unpacked(quick, share, asked):
    model = _Model((0, 200, share), (0, 200, 1), packed=True)
    assert model.ask()[1].endswith(b"data: [DONE]\n\n") and model.asked == asked
    model.server.shutdown()


@pytest.mark.parametrize("status, asked", [(400, 1), (429, 1), (401, 1), (503, 3)])
def test_a_refusal_comes_through_as_it_was(quick, status, asked):
    model = _Model((0, status, 1))
    assert model.ask()[0] == status and model.asked == asked
    # Hermes asks again on its own. A refusal it may put another way, but what got no answer three times isn't asked a fourth.
    model.ask()
    assert model.asked == (asked + 1 if status < 500 else asked)
    model.server.shutdown()


def test_when_all_of_them_hang_the_time_is_up_once_and_not_again(quick):
    model = _Model((5, 200, 1))
    began = time.monotonic()
    for _ in range(2):
        with pytest.raises(httpx.ReadTimeout):
            model.ask()
    assert time.monotonic() - began < 1.5 and model.asked == 3
    model.server.shutdown()


# ---- The voice, of which there are a hundred lines a day ----


@pytest.fixture
def voice(monkeypatch):
    """`plan`: for each request, seconds until the first sound, and how it goes on."""
    plan, asked, closed = [], [], []

    def stream(line, live, model):
        nth = len(asked)
        asked.append(line)
        wait, sound = plan[min(nth, len(plan) - 1)]
        try:
            time.sleep(wait)
            if isinstance(sound, Exception):
                raise sound
            yield sound
            yield sound
        finally:
            closed.append(nth)

    monkeypatch.setattr(gemini, "use_fake_for", lambda live: False)
    monkeypatch.setattr(gemini, "_spoken", OrderedDict())
    monkeypatch.setattr(gemini, "_resting", {})
    monkeypatch.setattr(gemini, "_stream_pcm", stream)
    monkeypatch.setattr(said_before, "_ROOT", None)
    backup.reset_for_tests()
    yield plan, asked, closed
    backup.reset_for_tests()


def _used():
    return limits.tts._entry(gemini.TTS_MODEL)["total"]


def test_a_line_that_comes_as_usual_costs_one_request(voice):
    voice[0][:] = [(0.05, b"\1\0")]
    assert b"".join(gemini.speak_stream("Hello there.", True, late=0.3)) == b"\1\0\1\0" and _used() == 1


def test_a_late_line_is_asked_for_twice_and_heard_once(voice):
    plan, asked, closed = voice
    plan[:] = [(0.8, b"\1\0"), (0.05, b"\2\0")]
    began = time.monotonic()
    assert b"".join(gemini.speak_stream("Hello there.", True, late=0.2)) == b"\2\0\2\0", "all of it from one of them, never a piece of each"
    assert time.monotonic() - began < 0.6 and _used() == len(asked) == 2
    time.sleep(0.8)
    assert sorted(closed) == [0, 1], "the late one is let go of"
    assert list(gemini.speak_stream("Hello there.", True)) == [b"\2\0\2\0"] and _used() == 2


def test_never_more_than_two_and_only_with_room_for_it(voice, monkeypatch):
    plan, asked, _ = voice
    plan[:] = [(0.1, OSError("gone"))]
    with pytest.raises(RuntimeError):
        list(gemini.speak_stream("Hello there.", True, late=0.2))
    assert len(asked) == 2 == _used()
    limits.tts._entry(gemini.TTS_MODEL)["total"] = limits.tts.DAILY - 1
    plan[:] = [(0.5, b"\1\0")]
    asked.clear()
    assert b"".join(gemini.speak_stream("The last one today.", True, late=0.1)) == b"\1\0\1\0" and len(asked) == 1, "the day's last line isn't thrown away for a second try"


def test_lines_made_ahead_are_never_asked_for_twice_because_they_are_slow(voice):
    voice[0][:] = [(0.5, b"\1\0")]
    assert b"".join(gemini.speak_stream("Nobody waits for this one.", True)) == b"\1\0\1\0" and len(voice[1]) == 1


# ---- A recording ----


def test_a_recording_is_heard_by_the_other_model_when_the_first_is_late(monkeypatch):
    monkeypatch.setattr(gemini, "LATE_WORDS_SECONDS", 0.2)
    asked = []

    def post(url, *_args):
        asked.append(url)
        if "interactions" in url:
            time.sleep(1.0)
            return {"steps": [{"content": [{"text": "Yes, send it."}]}]}
        return {"candidates": [{"content": {"parts": [{"text": "No, wait."}]}}]}

    monkeypatch.setattr(gemini, "_post", post)
    began = time.monotonic()
    assert gemini.transcribe(b"\0\1" * 4000) == "No, wait."
    assert time.monotonic() - began < 0.6 and len(asked) == 2
    time.sleep(1.0)


@pytest.mark.parametrize("late, first, second", [(True, "generateContent", "interactions"), (False, "interactions", "generateContent")])
async def test_a_yes_in_a_loud_room_is_never_heard_twice_by_the_same_model(google, monkeypatch, late, first, second):  # noqa: F811
    """What counts there is that two models hear it alike. If the one for speech is late the other one writes it down, and then the first has to agree."""
    from tests.test_noise import ID, SEND

    monkeypatch.setattr(gemini, "LATE_WORDS_SECONDS", 0.2)
    caller = Caller()
    await caller.turn()
    await caller.says(ID)
    await caller.says(SEND)
    asked = []

    def post(url, *_args):
        asked.append(first if first in url else second)
        assert first in url or second in url
        words = "Yes, send it." if len(asked) == 1 or first in url else "Play it again."  # The two don't agree.
        if "interactions" in url:
            time.sleep(0.6 if late else 0)
            return {"steps": [{"content": [{"text": words}]}]}
        return {"candidates": [{"content": {"parts": [{"text": words}]}}]}

    monkeypatch.setattr(gemini, "_post", post)
    monkeypatch.setattr("app.session.LATE_WORDS_SECONDS", 0.05)
    await caller.turn({"type": "audio", "pcm": b"\x00\x10" * 12_000}, {"type": "speech_end", "noisy": True})
    assert asked[-1] == second and not caller.session.state.transfers()
    assert caller.seen("agent")[-1]["text"] == loud.BE_CERTAIN
    await caller.hang_up()


def test_one_lost_recording_is_one_failure(monkeypatch):
    """After three in a row the call goes on in writing. Two requests for one sentence mustn't count as two."""
    backup.reset_for_tests()
    monkeypatch.setattr(gemini, "WORDS_SECONDS", 0.3)
    monkeypatch.setattr(gemini, "LATE_WORDS_SECONDS", 0.1)
    for work in (lambda *_args: time.sleep(0.6), lambda *_args: 1 / 0):
        backup.reset_for_tests()
        monkeypatch.setattr(gemini, "_post", work)
        for _ in range(2):
            with pytest.raises((TimeoutError, ZeroDivisionError)):
                gemini.transcribe(b"\0\1" * 4000)
        assert not backup.gemini_out() and backup._misses == 2
    backup.reset_for_tests()


@pytest.mark.parametrize("used, said", [
    ({"prompt_tokens": 6712, "completion_tokens": 45, "total_tokens": 7067}, "6712 tokens in, 45 out, 310 thought"),
    ({"prompt_tokens": 6712, "completion_tokens": 45, "total_tokens": 6757}, "6712 tokens in, 45 out, 0 thought"),
    ({"prompt_tokens": 10, "completion_tokens": 50, "total_tokens": 60, "completion_tokens_details": {"reasoning_tokens": 40}}, "10 tokens in, 50 out, 40 thought"),
    ({"prompt_tokens": None}, "0 tokens in, 0 out, 0 thought"), ({"prompt_tokens": "many"}, ""), (None, ""),
])
def test_the_log_says_how_much_he_only_thought(caplog, used, said):
    """Words and tools are all the caller gets, and thinking is all they wait for."""
    pieces = [{"choices": [{"delta": {"content": "Maria's account"}, "finish_reason": "stop"}]}, {"choices": [], "usage": used}]
    body = "".join(f"data: {json.dumps(piece)}\n\n" for piece in pieces) + "data: [DONE]\n\n"
    line = httpx.MockTransport(lambda _request: httpx.Response(200, headers={"content-type": "text/event-stream"}, content=body.encode()))
    with caplog.at_level("INFO", logger="app.model_line"), httpx.Client(transport=model_line.ModelLine(line, model_line.Question())) as client:
        assert client.post("http://model/v1/chat/completions", json={}).content == body.encode()
    assert [record.getMessage() for record in caplog.records] == ([f"the model: {said}"] if said else [])
    assert "Maria" not in caplog.text
