"""With TELLER_WORDS=1 the teller's lines really go out, and the tests that go by today's words read them back.

What is remembered is each line that `teller.heard` changed, just as it changed it. So a line that never went through it stays as it is, and a
test that waits for it fails. Which words he has as a teller is checked in test_teller_words.py and test_british_sums.py.
"""

from app import teller
from app.guard import sentences

_BEFORE: dict[str, str] = {}
_heard = teller.heard


def _remembers(line: str) -> str:
    out = _heard(line)
    if out != line:
        _BEFORE[out] = line
    return out


teller.heard = _remembers


def todays(text: str) -> str:
    """A line as it was before it got the teller's words: the longest pieces first, for two sentences can have become one."""
    if not teller.ON or not text or text in _BEFORE:
        return _BEFORE.get(text, text)
    parts, out, at = sentences(text), [], 0
    while at < len(parts):
        many = next((many for many in range(len(parts) - at, 0, -1) if " ".join(parts[at : at + many]) in _BEFORE), 0)
        piece = " ".join(parts[at : at + (many or 1)])
        out.append(_BEFORE.get(piece, piece))
        at += many or 1
    return text if out == parts else " ".join(out)
