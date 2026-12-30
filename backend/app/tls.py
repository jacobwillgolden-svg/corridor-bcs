"""One set of certificates for all connections to Google. Reading them takes a few milliseconds, or far more on a server that has just started, and it
was done for each line of his voice, each recording and, on the thread that sends his sound, each line that listens."""

from __future__ import annotations

import functools
import ssl


@functools.cache
def _context() -> ssl.SSLContext:
    return ssl.create_default_context()


def for_url(url: str) -> ssl.SSLContext | None:
    return _context() if url.startswith(("https:", "wss:")) else None


def warm_up() -> None:
    _context()
