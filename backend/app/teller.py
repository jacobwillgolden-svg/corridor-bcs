"""His words as a courteous teller in a London bank. Behind one setting, `TELLER_WORDS`. Off, every line stays as it is.

Only what a caller hears and reads changes, and only at the very end, when a line goes out. The rules, the script and the record of the call go
on with the words they have always had. So what counts as a yes can't change with it, nor what an answer is an answer to.

What guards the money isn't in here, and stays word for word: the read-back, the question for a clear yes, refusals and limits.
"""

from __future__ import annotations

import re
from typing import Any

from app.config import TELLER_WORDS as ON
from app.guard import sentences

# What he says today, and what he says instead. One sentence, or a few that belong together.
WORDS = {
    "I'm an AI clerk in a demo, and the money is simulated.": "I'm an AI teller in a demo, and the money is simulated.",
}  # fmt: skip
_LONGEST = max(len(sentences(line)) for line in WORDS)

# What else he may call himself, in words of the model's. "Is she your agent?" and "ask an operator there" aren't about him.
_NAMES = r"(?:clerk|assistant|agent|operator|representative|cashier|paper man|chatbot|bot)"
_KIND = r"(?:(?:AI|payments?|bank|friendly|Corridor|virtual|digital|simple|paper)[ -])"
_CALLS_HIMSELF = re.compile(
    rf"\b(I(?:'m| am|\u2019m) (?:(?:just|only|really|still|actually) )*)(an?|the|your) ({_KIND}*){_NAMES}\b(?!'s)|"
    rf"(\b(?:talking|speaking) (?:to|with) |^(?:Just |Only )?)(an?|the|your) ({_KIND}*AI[ -]{_KIND}*){_NAMES}\b(?!'s)", re.IGNORECASE
)


def heard(line: str) -> str:
    """A line as the caller hears and reads it."""
    if not ON or not line:
        return line
    parts, said, at = sentences(line), [], 0
    while at < len(parts):
        if parts[at].startswith("Please confirm"):  # From here on it's the read-back, and his to change in nothing.
            said += parts[at:]
            break
        for many in range(min(_LONGEST, len(parts) - at), 0, -1):
            if instead := _instead(" ".join(parts[at : at + many])):
                break
        else:
            many, instead = 1, _CALLS_HIMSELF.sub(_the_teller, parts[at])
        said.append(instead)
        at += many
    return line if said == parts else " ".join(said)


def _instead(line: str) -> str:
    return WORDS.get(line, "")


def _the_teller(match: re.Match[str]) -> str:
    before, article, kind = match.group(1, 2, 3) if match[2] else match.group(4, 5, 6)
    if article.lower() in ("a", "an"):
        article = article[0] + ("n" if kind[:1].lower() == "a" else "")
    return f"{before}{article} {re.sub(r'paper[ -]', '', kind, flags=re.IGNORECASE)}teller"


def told(prompt: str) -> str:
    """The model's instructions, with the one name for him."""
    if not ON:
        return prompt
    return re.sub(r"\bclerk\b", "teller", prompt)


def recalls(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The talk so far, for the model: under the name that the caller has heard. The rest of it stays, because the script reads it too."""
    if not ON:
        return messages
    return [
        {**one, "content": " ".join(_CALLS_HIMSELF.sub(_the_teller, part) for part in sentences(one["content"]))}
        if one.get("role") == "assistant" and isinstance(one.get("content"), str) and _CALLS_HIMSELF.search(one["content"]) else one
        for one in messages
    ]
