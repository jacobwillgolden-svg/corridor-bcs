"""Gemini speech and the local fakes of those HTTPS endpoints."""

from __future__ import annotations

import base64
import io
import json
import logging
import math
import re
import struct
import threading
import time
import wave
from collections import OrderedDict
from collections.abc import Iterator
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from weakref import WeakValueDictionary

from app import backup, lead, limits, said_before, spoken, teller, tls, whole_voice
from app.twice import first_good
from app.config import (
    FAIL_LINE,
    FAKE_MODEL_HOST,
    FAKE_MODEL_PORT,
    GEMINI_API_KEY,
    GEMINI_HTTP_BASE,
    HELLO,
    STT_MODEL,
    STT_VOCABULARY,
    TEXT_MODEL,
    TTS_MODEL,
    TTS_SECOND,
    TTS_STYLE,
    PREBUILT_VOICE,
    TURN_TIMEOUT_SECONDS,
    VOICE_TIMEOUT_SECONDS,
    use_fake_for,
)

log = logging.getLogger("corridor.gemini")

LATE_WORDS_SECONDS = 1.3  # A recording is mostly written down in 0.9 s.
WORDS_SECONDS = 3.0  # For both models. After that he says that he didn't catch it.
LATE_VOICE_SECONDS = 1.8  # A new line mostly begins after 0.7 s. The second request costs one of the day's lines, so not before it's clearly late.

IN_RATE = 16000
OUT_RATE = 24000


def pcm_to_wav(pcm: bytes, rate: int = IN_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(pcm)
    return buf.getvalue()


def tone_pcm(seconds: float = 0.25, rate: int = OUT_RATE, pitch: float = 330.0) -> bytes:
    count = int(seconds * rate)
    samples = bytearray()
    for index in range(count):
        value = int(6000 * math.sin(2 * math.pi * pitch * index / rate))
        samples += value.to_bytes(2, "little", signed=True)
    return bytes(samples)


def _google_error_message(raw: bytes) -> str:
    try:
        found = json.loads(raw.decode("utf-8"))
    except (TypeError, ValueError, UnicodeDecodeError):
        return "no error message"
    if not isinstance(found, dict):
        return "no error message"
    error = found.get("error")
    if isinstance(error, dict):
        message = str(error.get("message") or error.get("status") or "")
        whole = json.dumps(error)  # Which limit it was stands in the details, not in the message.
        retry = re.search(r'"retryDelay": "([\d.]+)s', whole) or re.search(r"retry in ([\d.]+)s", whole)  # Not "retry in 14h".
        seconds = retry.group(1) if retry else 60
        if "PerDayPerProjectPerModel" in whole:
            return f"this model has had its requests for the day, retry in {seconds}"
        if "per minute" in message or "PerMinute" in whole:
            return f"too many requests per minute, retry in {seconds}"
        # Stream events may carry the refusal code only in the JSON, after HTTP 200.
        status = f"{error.get('code', '')} {error.get('status', '')}".strip()
        return f"{status} {message[:300]}".strip() or "no error message"
    if isinstance(error, str):
        return error[:300]
    return "no error message"


def _post(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, headers=headers, method="POST")
    try:
        with urlopen(request, timeout=timeout, context=tls.for_url(url)) as response:
            raw = response.read()
    except HTTPError as exc:
        try:
            detail = _google_error_message(exc.read() or b"")
        except Exception:
            detail = "no error message"
        log.warning("Gemini request failed (%s): %s", exc.code, detail)
        raise RuntimeError(f"speech request failed ({exc.code}): {detail}") from exc
    except URLError as exc:
        log.warning("Gemini request failed: %s", type(exc.reason).__name__ if exc.reason else "URLError")
        raise RuntimeError("speech request failed") from exc
    try:
        found = json.loads(raw.decode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise RuntimeError("speech reply was not JSON") from exc
    if not isinstance(found, dict):
        raise RuntimeError("speech reply was not JSON")
    return found


def _base(live: bool = False) -> str:
    if use_fake_for(live):
        return f"http://{FAKE_MODEL_HOST}:{FAKE_MODEL_PORT}"
    return GEMINI_HTTP_BASE


def _headers(live: bool = False) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if GEMINI_API_KEY and not use_fake_for(live):
        headers["x-goog-api-key"] = GEMINI_API_KEY
    return headers


class ByTheOther(str):
    """Words that the model that answers wrote down, because the one for speech was late or has failed. For a second opinion on them it won't do."""


def transcribe(pcm: bytes, live: bool = False) -> str:
    audio = base64.b64encode(pcm_to_wav(pcm)).decode("ascii")

    def ask(nth: int) -> str:
        return ByTheOther(_transcribe_fallback(audio, live)) if nth else _transcribe_first(audio, live)

    noted: list[bool] = []  # One recording that nobody wrote down is one failure, whoever was asked.

    def again(exc: BaseException) -> bool:
        if not noted:
            noted.append(backup.failed(exc))
        return not noted[0]

    try:  # The other model hears it too when this one is late, and not only when it has failed.
        return first_good(ask, what="the recording", late=LATE_WORDS_SECONDS, within=WORDS_SECONDS, again=again)
    except TimeoutError as exc:
        again(exc)
        raise


def transcribe_by_the_first(pcm: bytes, live: bool = False) -> str:
    """For a second opinion on what the other one has written down."""
    return _transcribe_first(base64.b64encode(pcm_to_wav(pcm)).decode("ascii"), live)


def _transcribe_first(audio: str, live: bool) -> str:
    url = f"{_base(live)}/v1beta/interactions"
    payload = {
        "model": STT_MODEL,
        "store": False,
        "input": [{"type": "audio", "data": audio, "mime_type": "audio/wav"}],
        "generation_config": {
            "transcription_config": {
                "language_codes": ["en-US"],
                "custom_vocabulary": list(STT_VOCABULARY),
                "mode": {"type": "verbatim"},
            }
        },
    }
    # No text means nobody spoke. Asking a chat model about silence only invites it to make words up.
    return _text_from_interactions(_post(url, payload, _headers(live), TURN_TIMEOUT_SECONDS / 2))


def transcribe_again(pcm: bytes, live: bool = False) -> str:
    """By the model that answers. For a second opinion on what `transcribe` has written down."""
    return _transcribe_fallback(base64.b64encode(pcm_to_wav(pcm)).decode("ascii"), live)


def _transcribe_fallback(audio: str, live: bool) -> str:
    url = f"{_base(live)}/v1beta/models/{TEXT_MODEL}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": "Write down exactly what is said. Nothing else."},
                    {"inlineData": {"mimeType": "audio/wav", "data": audio}},
                ]
            }
        ]
    }
    body = _post(url, payload, _headers(live), TURN_TIMEOUT_SECONDS)
    return _text_from_generate(body)


def _text_from_interactions(body: dict[str, Any]) -> str:
    bits = []
    for step in body.get("steps") or []:
        if not isinstance(step, dict):
            continue
        for content in step.get("content") or []:
            if isinstance(content, dict) and content.get("text"):
                bits.append(str(content["text"]))
    return " ".join(" ".join(bits).split())


_VOICES = threading.Lock()
# Keep a lock only while a line is being made or another caller is waiting for it.
_lines = WeakValueDictionary()
_resting: dict[str, float] = {}  # Voice models that had too many requests, and until when.
_not_ours: set[str] = set()  # Voice models that Google said aren't open to this account, until one of them speaks after all.
_spoken: OrderedDict[str, bytes] = OrderedDict()  # What he said lately. He repeats himself, and each request counts.
_KEEP = 60


class Refused(RuntimeError):
    """This voice model has no more requests, for now or for today. Another one may have some."""


def voices() -> tuple[str, ...]:
    """The first choice, and the one that goes on when that's used up, if the owner has set it."""
    return (TTS_MODEL, TTS_SECOND) if TTS_SECOND else (TTS_MODEL,)


def voice_available(model: str = TTS_MODEL, *, new_call: bool = False) -> bool:
    with _VOICES:
        awake = _resting.get(model, 0.0) <= time.monotonic()
    return awake and limits.tts.available(model, new_call=new_call)


def is_open(model: str) -> bool:
    """Whether it's worth waiting for. One that isn't open to us is asked again now and then, but nobody is told to expect it."""
    return model not in _not_ours


def _rest(model: str, detail: str) -> None:
    retry = re.search(r"retry in (\d+(?:\.\d+)?)", detail)
    with _VOICES:
        _resting[model] = time.monotonic() + min(float(retry.group(1)) + 1 if retry else 60.0, 3600.0)
    log.warning("voice %s is resting", model)


def _refused(model: str, exc: Exception) -> bool:
    """Model limits must not disable listening or the agent."""
    detail = str(exc).lower()
    if "voice was not found" in detail or "requests per minute" in detail:  # A full minute passes: it isn't the day.
        _rest(model, detail)
    elif re.search(r"prepayment|credits are depleted|insufficient funds|billing account", detail):
        backup.failed(exc)
    elif re.search(r"429|quota|requests for the day|resource.exhausted|rate.?limit|per (minute|day)", detail):
        limits.tts.exhaust(model)
    elif model != TTS_MODEL and re.search(r"\b40[34]\b", detail):  # It may not be open to us. The answers don't need it, so they go on.
        _not_ours.add(model)
        _rest(model, detail)
    elif re.search(r"401|402|403|api[ _]key|permission|billing|credit", detail):
        backup.failed(exc)
    else:
        return False
    return True


def warm_up(others: tuple[str, ...] = ()) -> None:
    """The greeting, ready before the first call. And of the `others` those that are kept, so that nobody waits for a cold disk in the middle of a call."""
    hello, *others = (teller.heard(line) for line in (lead.HELLO if lead.ON else HELLO, *others))
    try:
        for _ in speak_stream(hello, True, greeting=True, late=LATE_VOICE_SECONDS):  # Somebody may be calling already.
            pass
    except Exception as exc:
        log.warning("the greeting isn't ready: %s", type(exc).__name__)
    if use_fake_for(True):
        return
    for line in (hello, *others):
        if sound := _cached(line):
            with _VOICES:
                _spoken[_key(line, TTS_MODEL)] = sound


def _key(line: str, model: str) -> str:
    return line if model == TTS_MODEL else f"{model}\n{line}"


def _cached(line: str, model: str = TTS_MODEL, begun: bool = False) -> bytes | None:
    """What this model has made of it, or else the first one: that costs nothing. In the middle of a line only his own will do."""
    for maker in (model,) if begun or model == TTS_MODEL else (model, TTS_MODEL):
        key = _key(line, maker)
        with _VOICES:
            kept = _spoken.get(key)
            if kept:
                _spoken.move_to_end(key)
        kept = kept or said_before.find(line, maker)
        if kept and whole_voice.whole(as_read(line), kept):  # One from before may have been cut short.
            return kept
    return None


def speak_stream(text: str, live: bool = False, *, greeting: bool = False, kept_only: bool = False,
                 model: str = TTS_MODEL, begun: bool = False, late: float = math.inf) -> Iterator[bytes]:
    """Serialize identical requests and cache only complete lines. A line made before costs no request, so it's still heard once the day's are used up.
    `begun`: this is the rest of a line that `model` has begun. `late`: somebody is waiting for it, so after that many seconds without a sound
    it's asked for once more."""
    line = " ".join((text or "").split())
    if not line:
        return
    if use_fake_for(live):
        return
    with _VOICES:
        lock = _lines.setdefault(_key(line, model), threading.Lock())
    if not lock.acquire(timeout=VOICE_TIMEOUT_SECONDS):
        raise RuntimeError("voice busy")
    try:
        kept = _cached(line, model, begun)
        if not kept:
            if kept_only:
                raise Refused("voice unavailable")
            yield from _synthesize(line, greeting, model, late)
            return
        if greeting and backup.gemini_out():
            raise RuntimeError("voice unavailable")
    finally:
        lock.release()
    yield kept


def _synthesize(line: str, greeting: bool, model: str, late: float) -> Iterator[bytes]:
    if (backup.gemini_out() or not voice_available(model, new_call=greeting)
            or not limits.tts.take(model, new_call=greeting)):
        raise Refused("voice unavailable")
    pieces: list[bytes] = []
    try:
        for pcm in _first_to_begin(line, greeting, model, late):
            pieces.append(pcm)
            yield pcm
    except Refused:
        raise
    except Exception as exc:
        if _refused(model, exc):
            raise Refused("voice unavailable") from exc
        raise RuntimeError("voice unavailable") from exc
    audio = b"".join(pieces)
    if not whole_voice.whole(as_read(line), audio):
        log.warning(
            "the voice stopped after %.1f s of a line of %d letters, and said it was finished: %s", whole_voice.seconds(audio), len(line), whole_voice.how_it_ends(audio)
        )
        if whole_voice.as_good_as_whole(as_read(line), audio):
            return
        raise RuntimeError("voice broke off")
    if not whole_voice.has_its_last(as_read(line), audio):  # It may be all there, so he doesn't say it again. But nobody after them hears this one.
        log.warning("not kept, its last sentence may be missing: %.1f s for %d letters, %s", whole_voice.seconds(audio), len(line), whole_voice.how_it_ends(audio))
        return
    said_before.keep(line, audio, model)
    _not_ours.discard(model)
    with _VOICES:
        _spoken[_key(line, model)] = audio
        while len(_spoken) > _KEEP:
            _spoken.popitem(last=False)


def _first_to_begin(line: str, greeting: bool, model: str, late: float) -> Iterator[bytes]:
    """The line, from the request whose first sound is there first. The second one starts when the first is late or has failed, and it's the last:
    a line costs two of the day's requests at most, as before. If it's the stream itself that gives no sound, the second asks for the whole line in
    one piece. That takes as long as all of it takes to be made, so a refusal or a broken line gets a stream again."""
    no_stream = False

    def ask(nth: int) -> tuple[bytes, Iterator[bytes]]:
        nonlocal no_stream
        try:
            if nth and no_stream:
                return speak(line, True, new_call=greeting, model=model), iter(())
            if nth and not limits.tts.take(model, new_call=greeting):
                raise RuntimeError("no request left for a second one")
            stream = _stream_pcm(line, True, model)
            if first := next(stream, b""):
                return first, stream
            raise RuntimeError("empty stream")
        except Refused:
            raise
        except Exception as exc:
            if _refused(model, exc):
                raise Refused("voice unavailable") from exc
            no_stream = not (isinstance(exc, OSError) or "request failed (5" in str(exc))
            raise

    first, stream = first_good(
        ask, what="the voice", late=late, within=TURN_TIMEOUT_SECONDS, again=lambda exc: not isinstance(exc, Refused),
        may=lambda: voice_available(model, new_call=greeting) and not backup.gemini_out(), drop=lambda found: _let_go(found[1]),
    )
    try:
        yield first
        yield from stream
    finally:
        _let_go(stream)


def _let_go(stream: Iterator[bytes]) -> None:
    if close := getattr(stream, "close", None):
        close()


def kept(line: str, model: str = TTS_MODEL) -> bytes | None:
    """A line that was made before. It costs nothing, and is here at once."""
    return None if use_fake_for(True) else _cached(" ".join(line.split()), model)


def _open(request: Request):
    try:
        return urlopen(request, timeout=TURN_TIMEOUT_SECONDS, context=tls.for_url(request.full_url))
    except HTTPError as exc:
        detail = _google_error_message(exc.read() or b"")
        log.warning("Gemini request failed (%s): %s", exc.code, detail)
        raise RuntimeError(f"speech request failed ({exc.code}): {detail}") from exc


def _stream_pcm(line: str, live: bool, model: str = TTS_MODEL) -> Iterator[bytes]:
    url = f"{_base(live)}/v1beta/models/{model}:streamGenerateContent?alt=sse"
    payload = _speech_request(line)
    payload["generationConfig"].pop("responseFormat")  # The stream is raw 24 kHz PCM already.
    request = Request(url, data=json.dumps(payload).encode("utf-8"), headers=_headers(live), method="POST")
    spare = b""
    sounded = False
    with _open(request) as response:
        for raw in response:
            if not raw.startswith(b"data:"):
                continue
            body = json.loads(raw[5:])
            if body.get("error"):
                raise RuntimeError(_google_error_message(raw[5:]))
            pcm = spare + _audio_from_generate(body)
            even = len(pcm) - len(pcm) % 2
            spare = pcm[even:]
            if even:
                sounded = True
                yield pcm[:even]
            finish = ((body.get("candidates") or [{}])[0] or {}).get("finishReason")
            if finish not in (None, "STOP"):
                raise RuntimeError(f"speech stream ended early ({finish})")
    if not sounded:
        raise RuntimeError("speech stream had no audio")


def speak(text: str, live: bool = False, *, new_call: bool = False, model: str = TTS_MODEL) -> bytes:
    line = " ".join((text or "").split())
    if not line:
        return b""
    url = f"{_base(live)}/v1beta/models/{model}:generateContent"
    real = not use_fake_for(live)
    if real and (backup.gemini_out() or not limits.tts.take(model, new_call=new_call)):
        raise Refused("voice unavailable")
    try:
        body = _post(url, _speech_request(line), _headers(live), TURN_TIMEOUT_SECONDS)
        if body.get("error"):
            raise RuntimeError(_google_error_message(json.dumps(body).encode()))
        finish = ((body.get("candidates") or [{}])[0] or {}).get("finishReason")
        if finish not in (None, "STOP"):
            raise RuntimeError("incomplete speech reply")
    except Exception as exc:
        if real and _refused(model, exc):
            raise Refused(str(exc)) from exc
        raise
    audio = _audio_from_generate(body)
    if not audio:
        raise RuntimeError("speech reply had no audio")
    return audio


def as_read(line: str) -> str:
    """What the voice is given to read. No figures: it once read a fee of "$0.25" as 25 dollars, right before the yes."""
    return re.sub(r"\bUSD([CT])\b", r"U-S-D-\1", spoken.in_words(line)).replace("ACH", "A-C-H")


def _speech_request(line: str) -> dict[str, Any]:
    return {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": as_read(line), "speech_metadata": {"style": TTS_STYLE}}],
            }
        ],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "responseFormat": {"audio": {"mimeType": "AUDIO_L16", "sampleRate": OUT_RATE}},
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": PREBUILT_VOICE}}},
        },
    }


def _text_from_generate(body: dict[str, Any]) -> str:
    candidates = body.get("candidates") or []
    if not candidates:
        return ""
    parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
    bits = []
    for part in parts:
        if isinstance(part, dict) and part.get("text"):
            bits.append(str(part["text"]))
    return " ".join(" ".join(bits).split())


def _audio_from_generate(body: dict[str, Any]) -> bytes:
    candidates = body.get("candidates") or []
    if not candidates:
        return b""
    parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
    sound = b""  # Mostly there's one part. When there were two, the second one was missing from his line.
    for part in parts:
        inline = (part or {}).get("inlineData") or (part or {}).get("inline_data") or {}
        if data := inline.get("data"):
            raw = base64.b64decode(data)
            sound += _pcm_from_wav(raw) if raw[:4] == b"RIFF" else raw
    return sound


def _pcm_from_wav(raw: bytes) -> bytes:
    with wave.open(io.BytesIO(raw), "rb") as handle:
        return handle.readframes(handle.getnframes())


def silent_pcm(frames: int = 640) -> bytes:
    return struct.pack("<" + "h" * frames, *([0] * frames))


# Imported by tests that want a known failure line.
SPEECH_FAIL = FAIL_LINE
