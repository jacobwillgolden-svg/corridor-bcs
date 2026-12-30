"""Optional cache for stock speech. Avoid storing names outside the demo data."""

from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path

from app import spoken
from app.config import SAID_DIR, STT_VOCABULARY, TELLER_WORDS, TTS_MODEL, TTS_STYLE, PREBUILT_VOICE
from app.seed import COINS, CONTACTS

log = logging.getLogger("corridor.said")

MOST = 400  # Files. One is about 400 KB.
_ROOT = Path(SAID_DIR) if SAID_DIR else None
_OURS = {
    word.lower()
    for text in (*STT_VOCABULARY, str(COINS), *(one["name"] for saved in CONTACTS.values() for one in saved))
    for word in re.findall(r"[^\W\d_]+", text)
} | {"i", "us", "usd", "btc", "eth", "id", "ai", "english", "corridor"}
_OPENERS = {"sure", "okay", "ok", "yes", "no", "thanks", "well", "right", "so", "then", "sorry", "hmm", *(["hello"] if TELLER_WORDS else [])}  # "Hello, this is Corridor."


def _file(line: str, model: str) -> Path | None:
    if _ROOT is None:
        return None
    made_by = "" if model == TTS_MODEL else f"\n{model}"  # The first one's folder is from before there was a second.
    voice = hashlib.sha256(f"{PREBUILT_VOICE}\n{TTS_STYLE}{made_by}".encode()).hexdigest()[:12]
    said = spoken.in_words(line)
    if said != spoken.in_words(line, british=False):  # One from before says the sum the American way.
        line = f"{line}\n{said}"
    return _ROOT / voice / f"{hashlib.sha256(line.encode()).hexdigest()[:32]}.pcm"


def _names_somebody(line: str) -> bool:
    """A capital inside a sentence, or a first word before a comma ("Dana, ..."), that the demo doesn't have itself."""
    first = re.findall(r"(?:^|[.?!:] )([^\W\d_]+),", line)
    if any(word.lower() not in _OURS | _OPENERS for word in first):
        return True
    inside = re.findall(r"(?<![.?!:] )(?<!^)\b[^\W\d_]+", line)
    return any(word[0].isupper() and word.lower() not in _OURS for word in inside)


def keeps() -> bool:
    return _ROOT is not None


def find(line: str, model: str = TTS_MODEL) -> bytes | None:
    file = _file(line, model)
    try:
        if file is None or not file.exists():
            return None
        os.utime(file)  # The ones not used for longest go first.
        return file.read_bytes() or None
    except OSError:
        return None


def keep(line: str, pcm: bytes, model: str = TTS_MODEL) -> None:
    file = _file(line, model)
    if file is None or not pcm or _names_somebody(line):
        return
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        new = file.with_suffix(f".{os.getpid()}.tmp")
        new.write_bytes(pcm)
        os.replace(new, file)
        files = sorted(_ROOT.rglob("*.pcm"), key=lambda one: one.stat().st_mtime)
        for old in files[: max(0, len(files) - MOST)]:
            old.unlink(missing_ok=True)
    except OSError as exc:
        log.warning("could not keep a line: %s", type(exc).__name__)
