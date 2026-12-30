"""His words as a courteous teller in a London bank. Behind one setting, `TELLER_WORDS`. Off, every line stays as it is.

Only what a caller hears and reads changes, and only at the very end, when a line goes out. The rules, the script and the record of the call go
on with the words they have always had. So what counts as a yes can't change with it, nor what an answer is an answer to.

What guards the money isn't in here, and stays word for word: the read-back, the question for a clear yes, refusals and limits.
Only a sum is said in another way there, "two hundred and fifty dollars", and written as ever: `app/spoken.py`.
`tools/teller_lines.py` writes all his fixed lines down in one table, and lists the ones to record.
"""

from __future__ import annotations

import re
from typing import Any

from app.config import TELLER_WORDS as ON
from app.guard import sentences

# What he says today, and what he says instead. One sentence, or a few that belong together.
WORDS = {
    # Hello.
    "Payments desk. I've read the fine print, so you don't have to. Who's calling?": "Hello, Corridor payments desk. Who's calling, please?",
    "Corridor, hello. I've read the fine print, so you don't have to. What can I do for you?": "Hello, this is Corridor. What can I do for you?",
    "Who's calling?": "Who's calling, please?",
    "I'm an AI clerk in a demo, and the money is simulated.": "I'm an AI teller in a demo, and the money is simulated.",
    # In place of silence. What is 18 letters or shorter stays so: those are for when only his voice is late.
    "Hmm, one second.": "One moment.",
    "Hold on, let me think.": "Let me just see.",
    "Give me a second with this.": "I won't be a moment.",
    "Still there?": "Are you still there?",
    # When something is lost.
    "Sorry, I lost my thread for a second there. Say that again for me?": "I'm so sorry, I lost my thread for a moment. Could you say that again, please?",
    "I got tangled up in my own fine print there. Ask me that once more?": "I'm sorry, I got into a muddle there. Could you ask me that once more, please?",
    "I've got two versions of that in my ear now. Tell me the whole thing once more, and I'll read it back.": "I've heard that two different ways now. Please tell me the whole thing once more, and I'll read it back.",
    "My voice is stuck just now. It's on your screen.": "I'm afraid my voice has gone for a moment. It's on your screen.",
    "Still no voice for that one. Please read it on your screen.": "I'm sorry, I've no voice for that one either. Please read it on your screen.",
    "Let me stick to what I can check.": "I'd better keep to what I can check.",
    "I didn't catch that. Say it once more?": "I'm sorry, I didn't catch that. Could you say it once more, please?",
    "I can't hear you well just now. Type it, and I'll carry on.": "I'm afraid I can't hear you very well just now. Please type it, and I'll carry on.",
    "It's loud where you are. Come closer to the microphone and say it once more, or type it to me.": "It's rather noisy where you are. Please come closer to the microphone and say it again, or type it to me.",
    "The noise got into that number. Say it once more, or type it to me.": "I'm afraid the noise got into that number. Please say it once more, or type it to me.",
    "I still can't make it out. Type it to me, and I'll carry on.": "I'm sorry, I still can't make it out. Please type it to me, and I'll carry on.",
    "I'm still not with you, sorry.": "I'm so sorry, I'm still not with you.",
    "That's a lot at once.": "That was rather a lot at once.",
    # Who is calling.
    "May I have your customer ID and the last four digits of your phone number, please?": "May I take your customer ID and the last four digits of your phone number, please?",
    "Both are on your screen.": "You'll find both on your screen.",
    "Now I only need your customer ID.": "I only need your customer ID now, please.",
    "Now I only need the last four digits of your phone number.": "I only need the last four digits of your phone number now, please.",
    "Not that one. It's the customer ID I need, and it starts with CUST.": "I'm afraid it isn't that one. It's the customer ID I need, and it starts with CUST.",
    "I can't see it from here, so I do need you to tell me.": "I can't see it from here, so I'm afraid I do need you to tell me.",
    "Only two numbers.": "Just the two numbers.",
    "Take your time, I'm not going anywhere.": "Take your time, there's no hurry at all.",
    "Go ahead, I'm listening.": "Please go ahead, I'm listening.",
    "Call again once you've parked, and we'll sort it out then.": "Ring again once you've parked, and we'll sort it out then.",
    # What they want.
    "What would you like to do?": "How can I help?",  # His hello has asked "What can I do for you?" already.
    "Which country is it going to?": "Which country is it going to, please?",
    "Who is it going to? Their first and last name, please.": "Who is it going to? Their first name and surname, please.",
    "I need the first and last name of the person it's for.": "I need the first name and surname of the person it's for, please.",
    "Then it's your own first and last name I need.": "Then it's your own first name and surname I need.",
    "And their first name?": "And their first name, please?",
    "And their last name?": "And their surname, please?",
    "What's their last name?": "What is their surname, please?",
    "Their full name, please, the way it's written on their ID.": "Their full name, please, as it's written on their ID.",
    "For a transfer in dollars I need the whole name from you, saved or not.": "For a transfer in dollars I need the full name from you, saved or not.",
    "Do you have its number? It starts with PAY.": "Do you have the payment number? It starts with PAY.",
    "I need the payment's number, the one that starts with PAY.": "I need the payment number, please, the one that starts with PAY.",
    "Got those already.": "Thank you, I have those already.",
    "I need the exact amount.": "I need the exact amount, please.",
    "What should I change: the amount, the country, or the name?": "What would you like me to change: the amount, the country, or the name?",
    "What should I change: the amount, the coin, or who it's for?": "What would you like me to change: the amount, the coin, or who it's for?",
    "What should I change: the amount, or the coin?": "What would you like me to change: the amount, or the coin?",
    "That's another payment, so this one first.": "That's a different payment, so let's finish this one first.",
    "Tell me that one again: how much, to which country, and who it's for.": "Please tell me that one again: how much, to which country, and who it's for.",
    "Where is the first one going, and how much?": "Where is the first one going, and how much is it?",
    "That quote ran out, so here's a fresh one.": "That quote has run out, so here's a fresh one.",
    "Which coin: bitcoin, ether, USDT or USDC?": "Which coin would you like: bitcoin, ether, USDT or USDC?",
    "How much? Dollars or coins, either works.": "How much would you like? Dollars or coins, either will do.",
    "What amount shall I put down? Dollars or coins, either works.": "What amount shall I put down? Dollars or coins, either will do.",
    "Who is it for? Their name is enough.": "Who is it for? Their name will do.",
    "Nobody has to read me an address.": "There's no need to read me an address.",
    "That one's yours to pick.": "I'm afraid that's for you to choose.",
    "There's no saved one for that coin, so I make a new one.": "There isn't a saved address for that coin, so I make a new one.",
    "Colombia recognizes the peso as money, but it doesn't give crypto that status.": "Colombia recognises the peso as money, but it doesn't give crypto that status.",
    "I don't have checked notes on crypto in that country.": "I'm afraid I don't have any checked notes on crypto in that country.",
    "That one I can't answer from here.": "I'm afraid I can't answer that one from here.",
    # How it ends.
    "Anything else?": "Is there anything else?",
    "Anything else I can do?": "Is there anything else I can do?",
    "No problem, it's cancelled, and nothing was sent.": "Of course, it's cancelled, and nothing was sent.",
    "The transfer is sent.": "Your transfer has been sent.",
    "The transfer was sent. I was slow to say so.": "Your transfer has been sent. I'm sorry I was slow to say so.",
    "The swap was done. I was slow to say so.": "The swap has been done. I'm sorry I was slow to say so.",
    "That one is already sent.": "That one has already been sent.",
    "You're welcome.": "You're very welcome.",
    "This is where a person would take over. It's a demo, so nobody picks up.": "This is where a person would take over. It's a demo, I'm afraid, so nobody picks up.",
    "To be plain about it, this is a demo, so nobody picks up on that end.": "I should say plainly that this is a demo, so nobody picks up at the other end.",
    "That's all the time I have for one call. Nothing more will be sent. Call again whenever you like.": "I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like.",
    "That's all I can take in one call. Nothing more will be sent. Call again whenever you like.": "I'm afraid that's all we have time for in one call. Nothing more will be sent. Do ring again whenever you like.",
    "Keep it polite, please, or I'll have to end the call.": "Please keep it polite, or I'm afraid I'll have to end the call.",
    "I asked you to keep it polite, so I'm ending the call here.": "I did ask you to keep it polite, so I'm ending the call here.",
    "I still won't send that one, and that's for your sake. Anything else?": "I still won't send that one, and that's for your sake. Anything else?",  # A refusal, to its last word.
    # A friendly word on the way.
    "I'm well, thanks for asking.": "I'm very well, thank you for asking.",
    "I can hear you fine.": "I can hear you perfectly well.",
    "Let's get this done.": "Let's get this done for you.",
    "No problem, we'll take it one step at a time.": "Not to worry, we'll take it one step at a time.",
    "I'll be quick.": "I'll be as quick as I can.",
    "I'll take your word for it, I'm always at this desk.": "I'll take your word for it.",
    "I'm sorry about the wait.": "I'm sorry you've had to wait.",
    "Glad to hear it.": "I'm glad to hear it.",
    "Got that.": "I've got that, thank you.",
    "Ring the number on the back of your card right away.": "Ring the number on the back of your card straight away.",
    "I can't call anybody, but you can call me whenever you like.": "I can't ring anybody, but you can ring me whenever you like.",
    "This desk is only on this page, and it's open whenever you call.": "This desk is only on this page, and it's open whenever you ring.",
}  # fmt: skip
# The same with a figure in it, which stays as it is.
_WITH_A_FIGURE = ((re.compile(r"The transfer is sent and should arrive in about ([\w ]+)\."), r"Your transfer has been sent and should arrive in about \1."),)
_LONGEST = max(len(sentences(line)) for line in WORDS)
_HELLOS = tuple(line for line in WORDS if "the fine print" in line)

# What else he may call himself, in words of the model's. "Is she your agent?" and "ask an operator there" aren't about him.
_NAMES = r"(?:clerk|assistant|agent|operator|representative|cashier|paper man|chatbot|bot)"
_KIND = r"(?:(?:AI|payments?|bank|friendly|Corridor|virtual|digital|simple|paper)[ -])"
_CALLS_HIMSELF = re.compile(
    rf"\b(I(?:'m| am|\u2019m) (?:(?:just|only|really|still|actually) )*)(an?|the|your) ({_KIND}*){_NAMES}\b(?!'s)|"
    rf"(\b(?:talking|speaking) (?:to|with) |^(?:Just |Only )?)(an?|the|your) ({_KIND}*AI[ -]{_KIND}*){_NAMES}\b(?!'s)", re.IGNORECASE
)
_MANNER = """
# Your manner
You are a teller at the counter of a London bank: courteous, plain, warm and brief. Where the way you talk is described differently above, this counts. Every rule above stays as it is.
Speak British English, in its spelling and its turns of phrase, such as "I'm afraid", "not to worry" or "surname". Nothing theatrical. The money is still in US dollars, so never say pounds, quid or pence.
Say please and thank you, but never Sir or Madam. Make no jokes yourself. When they make one, a friendly word is enough.
Call yourself the teller, and an AI teller when they ask what you are, and nothing else."""


def heard(line: str) -> str:
    """A line as the caller hears and reads it."""
    if not ON or not line:
        return line
    parts, said, at = sentences(line), [], 0
    while at < len(parts):
        if "Please confirm" in parts[at]:  # From here on it's the read-back, and his to change in nothing.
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


def together(parts: list[str]) -> list[str]:
    """Without a voice his sentences go out one by one. Those that are exchanged together stay together, or none of them would be."""
    if not ON:
        return parts
    out, at = [], 0
    while at < len(parts):
        if "Please confirm" in parts[at]:
            return [*out, *parts[at:]]
        many = next((many for many in range(min(_LONGEST, len(parts) - at), 1, -1) if _instead(" ".join(parts[at : at + many]))), 1)
        out.append(" ".join(parts[at : at + many]))
        at += many
    return out


def _instead(line: str) -> str:
    if line in WORDS:
        return WORDS[line]
    return next((asks.sub(words, line) for asks, words in _WITH_A_FIGURE if asks.fullmatch(line)), "")


def _the_teller(match: re.Match[str]) -> str:
    before, article, kind = match.group(1, 2, 3) if match[2] else match.group(4, 5, 6)
    if article.lower() in ("a", "an"):
        article = article[0] + ("n" if kind[:1].lower() == "a" else "")
    return f"{before}{article} {re.sub(r'paper[ -]', '', kind, flags=re.IGNORECASE)}teller"


def told(prompt: str) -> str:
    """The model's instructions, with the one name for him and his manner in five lines. The rules in them stay the same."""
    if not ON:
        return prompt
    return re.sub(r"\bclerk\b", "teller", prompt) + "\n" + _MANNER


def recalls(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The talk so far, for the model: with the hello and the name that the caller has heard. The rest of it stays, because the script reads it too."""
    if not ON:
        return list(messages)
    return [
        {**one, "content": WORDS[one["content"]]} if one.get("content") in _HELLOS else
        {**one, "content": " ".join(_CALLS_HIMSELF.sub(_the_teller, part) for part in sentences(one["content"]))}
        if one.get("role") == "assistant" and isinstance(one.get("content"), str) and _CALLS_HIMSELF.search(one["content"]) else one
        for one in messages
    ]
