"""What decides how he sounds and what he says word for word, in one piece. Run in the folder of a version it prints that version's:

    AGENT_LEADS=1 python backend/tests/live_lines.py > backend/tests/live_lines.json

Do that only for a version that is live, and that somebody has heard and wants to sound like that. `test_he_sounds_the_same.py` compares.
"""

import hashlib
import json
import os
import sys
from pathlib import Path


def collect() -> dict:
    root = Path.cwd()
    sys.path[:0] = [str(root / "backend"), str(root / "tools")]
    os.environ.update(FAKE_MODEL="1", GEMINI_API_KEY="", GOOGLE_API_KEY="", SAID_DIR=str(root / "nowhere"), TTS_STYLE="")
    import teller_lines
    from app import config, gemini, hermes_runtime, lead, said_before, stock

    def digest(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    quote = {"quote_id": "Q", "amount_usd": 250.0, "fee_usd": 2.4, "receive_amount": 250.05, "receive_currency": "PAB", "send_currency": "USD", "destination_name": "Panama",
             "corridor_id": "US-PA", "rate": 1.0002, "eta_minutes": 12}
    return {
        "the request to the voice": gemini._speech_request("Please confirm: send $2,550.40, and the fee is $0.25."),
        "the voice models": [config.TTS_MODEL, config._second_voice("gemini-3.8-flash-lite-tts")],
        "every fixed line": {where: teller_lines.line_of(where) for lines in teller_lines.SECTIONS.values() for where in lines},
        "the recordings, and the file of each": {line: said_before._file(line, config.TTS_MODEL).relative_to(said_before._ROOT).as_posix() for line in stock.LINES},
        "read-backs": _read_backs(),
        "what the model is told": [digest(lead.PROMPT), digest(hermes_runtime.SYSTEM_PROMPT)],
    }


def _read_backs() -> list[str]:
    from app.adapters import MemoryCRMAdapter, MemoryPaymentsAdapter
    from app.clock import FakeClock
    from app.policy import PolicyEngine

    said = []
    for wish, to, asks in (
        ("Send 250 dollars to Maria Gonzalez in Panama.", "Maria Gonzalez", {"destination": "Panama", "amount_usd": 250}),
        ("Send 1,234.50 dollars to Juan Perez in Colombia.", "Juan Perez", {"destination": "Colombia", "amount_usd": 1234.5}),
        ("Send 100 dollars of USDC to Priya Shah.", "Priya Shah", {"kind": "send_coin", "coin": "USDC", "amount_usd": 100}),
        ("Send 100 dollars of bitcoin to Maria Gonzalez.", "Maria Gonzalez", {"kind": "send_coin", "coin": "BTC", "amount_usd": 100}),
        ("Buy 100 dollars of ether.", "", {"kind": "buy_coin", "coin": "ETH", "amount_usd": 100}),
        ("Sell 100 dollars of my USDC.", "", {"kind": "sell_coin", "coin": "USDC", "amount_usd": 100}),
    ):
        clock = FakeClock()
        policy = PolicyEngine(MemoryCRMAdapter(), MemoryPaymentsAdapter(clock=clock), clock=clock, quote_ttl_seconds=90)
        policy.record_caller_turn("CUST-1001 4412")
        assert policy.verify_caller("CUST-1001", "4412").allowed
        policy.record_caller_turn(wish)
        quoted = policy.get_quote(**asks)
        assert quoted.allowed, quoted.reason
        ready = policy.prepare_transfer(quoted.data["quote_id"], to)
        assert ready.allowed, ready.reason
        said.append(ready.data["readback"])
    return said


if __name__ == "__main__":
    sys.stdout.buffer.write((json.dumps(collect(), indent=1, ensure_ascii=False) + "\n").encode())
