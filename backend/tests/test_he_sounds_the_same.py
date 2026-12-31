"""Nothing changes how he sounds or talks unless somebody has heard it and said yes to it. With the settings of the live server he has the voice, the
fixed lines, the recordings, the read-backs and the instructions that are in `live_lines.json`, letter for letter."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LIVE = json.loads((ROOT / "backend/tests/live_lines.json").read_text(encoding="utf-8"))
ONLY_WITH_A_SETTING = {"script.RECEIPT", "script.RECEIPT_COMES"}


def _now(**settings: str) -> dict:
    plain = {name: value for name, value in os.environ.items() if name not in ("TELLER_WORDS", "SAYS_TOTAL", "SAYS_RECEIPT", "NO_REPEATS", "TTS_STYLE")}
    done = subprocess.run([sys.executable, "backend/tests/live_lines.py"], cwd=ROOT, env={**plain, "AGENT_LEADS": "1", **settings}, capture_output=True, timeout=120)
    assert done.returncode == 0, done.stderr.decode()[-800:]
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def now():
    return _now()


@pytest.mark.parametrize("what", LIVE)
def test_it_is_as_it_is_live(now, what):
    found = now[what]
    if what == "every fixed line":
        assert set(found) - set(LIVE[what]) == ONLY_WITH_A_SETTING
        found = {where: line for where, line in found.items() if where not in ONLY_WITH_A_SETTING}
    assert found == LIVE[what]


def test_there_is_something_to_compare():
    assert set(LIVE) == set(_now()) and len(LIVE["every fixed line"]) > 300 and len(LIVE["the recordings, and the file of each"]) > 50


def test_it_would_notice():
    """Each setting that changes his talk, on by itself."""
    for name in ("TELLER_WORDS", "SAYS_TOTAL"):
        assert _now(**{name: "1"})["read-backs" if name == "SAYS_TOTAL" else "the recordings, and the file of each"] != LIVE["read-backs" if name == "SAYS_TOTAL" else "the recordings, and the file of each"]
