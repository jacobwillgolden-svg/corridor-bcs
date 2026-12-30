"""What plays the parts of a real run when there's no key: nobody clever, and nothing leaves this computer.

The caller says the lines under `says` in their file, one after the other, whatever he answers. The clerk's model is the script that comes
with the app. So a run on the stand-in tests our code: the tools, the rules, the guard and what the caller hears. It says nothing about how
well a real model talks.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

NAME = "stand-in"
HANGS_UP = "[hangs up]"


def says(caller: dict[str, Any], said: list[tuple[str, str]], _turns_left: int = 0) -> str:
    lines, at = caller["says"], sum(who == "caller" for who, _ in said)
    return lines[at] + (f" {HANGS_UP}" if at == len(lines) - 1 else "") if at < len(lines) else HANGS_UP


def service(backend: Path, settings: dict[str, str]) -> Callable[[dict], tuple[bytes, str]]:
    """The app's own script, as the service would send its answers. It's loaded from the backend that is tried."""
    os.environ.update(settings)
    sys.path.insert(0, str(backend))
    from app.fake_gemini import completion_payload, demo_handler, stream_chunks

    def answer(body: dict[str, Any]) -> tuple[bytes, str]:
        reply = demo_handler(body)
        if not body.get("stream"):
            return json.dumps(completion_payload(reply)).encode(), "application/json"
        return "".join(f"data: {json.dumps(piece)}\n\n" for piece in stream_chunks(reply)).encode() + b"data: [DONE]\n\n", "text/event-stream"

    return answer
