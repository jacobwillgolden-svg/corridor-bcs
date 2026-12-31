from __future__ import annotations

import asyncio
import contextlib
import itertools
import logging
import math
import re
import time
import uuid
from dataclasses import dataclass
from typing import Any

from app import backup, currencies, explainers, handover, heard, hearing, in_time, lead, lead_guard, limits, loud, metals, shown, spoken, teller, tracing, whole_voice
from app.calls import SETTLE_SECONDS, Ending, drop_call, register_call, replace_agent
from app.config import (
    CALL_SECONDS,
    CANT_HEAR,
    ENOUGH,
    ENGLISH,
    FAIL_LINE,
    GOODBYE,
    HELLO,
    MAX_AUDIO_BYTES,
    MAX_TEXT_CHARS,
    MAX_TURNS,
    MIND_YOUR_WORDS,
    AFTER_NO,
    MISHEARD,
    OUT_OF_TIME,
    QUIET_SECONDS,
    QUOTE_TTL_SECONDS,
    RUDE_GOODBYE,
    RUSHED,
    SENT_BUT_LATE,
    SENT_PLAINLY,
    SWAPPED,
    SWAPPED_BUT_LATE,
    TEXT_MODEL,
    TURN_TIMEOUT_SECONDS,
    TTS_MODEL,
    VOICE_TIMEOUT_SECONDS,
    use_fake_for,
)
from app.db import EventLog
from app.ears import LATE_YES_SECONDS, Ears, Sound
from app.gemini import LATE_VOICE_SECONDS, ByTheOther, Refused, is_open, speak_stream, transcribe, transcribe_again, transcribe_by_the_first, voice_available, voices
from app.guard import FIXED_LINE, Guard, sentences
from app.daily import opens_at
from app.hermes_runtime import SYSTEM_PROMPT, echoes_prompt, make_agent
from app.limits import talk_refused, talked
from app.manners import filthy
from app.redaction import redact, redact_value
from app.coins import SWAPS
from app.numbers import extract_numbers
from app.policy import _AMOUNT_WORD
from app.script import ASK_PHONE, NO_DOMESTIC, SENT_ALREADY, SWAPPED_ALREADY, WHAT_NEXT, Desk, out_of_place, read_call, signs_off, speaks_another_language, what_to_change
from app.stranger import fits_a_stranger
from app.transport.protocol import AudioTransport

log = logging.getLogger("corridor.session")


BYTES_A_SECOND = 16_000 * 2
TALKING_BYTES = BYTES_A_SECOND * 8 // 10  # 0.8 s: the half second kept from before he spoke, and a short word.
THERE_BEFORE_SECONDS = 0.8  # Sound that began so long before a tap or a typed line is no answer to it. A song, mostly.
_ASKS_TO_SEND = re.compile(
    r"\b(?:shall|should|can|may) (?:I|we)\b[^.?!]*\b(?:send|swap|go ahead|proceed)\b[^.?!]*\?|"
    r"\b(?:want|like|ready for|okay for|ok for) (?:me|us) to (?:send|swap|go ahead|proceed)\b[^.?!]*\?|\bready to (?:send|swap|proceed)\b[^.?!]*\?",
    re.IGNORECASE,
)
_TURNS_DOWN = re.compile(r"\b(?:no|nope|nah|not|stop|cancel|don't|do not|wait|hold (?:on|it|up)|hang on|never ?mind|forget it|change|wrong|instead|actually|later)\b", re.IGNORECASE)

_ASKS_LANGUAGE = re.compile(r"\b(?:speak|talk in|language)\b|\b(?:spanish|hindi|english|french|portuguese|arabic|hebrew)\W*\?", re.IGNORECASE)


# What a page may send. The microphone makes 25 messages a second, and after a gap they come all at once: 40 s of them fit.
MESSAGES_AT_ONCE = 1000
MESSAGES_A_SECOND = 100

PLAYED_SECONDS = 30  # For the page to say that it has played all he said.
STILL_SECONDS = 3.0  # The page says something every two seconds. After a longer silence, what was said in it comes all at once.

# Said over him: the sounds of somebody listening, and a yes.
_LISTENING = re.compile(r"\W*(?:(?:m+h+m+|m+|h+m+|uh[- ]?huh|ah|oh|right|i see|got it|ok|okay)\b\W*)+", re.IGNORECASE)
_A_YES = re.compile(r"\W*(?:(?:yes|yeah|yep|yup|ok|okay|sure|correct|confirm|right|go ahead|send it|swap it|do it|now|please|thanks|thank you)\b\W*)+", re.IGNORECASE)
_MANNERS = re.compile(r"\W*(?:(?:now|please|thanks|thank you)\b\W*)+", re.IGNORECASE)
_ARE_YOU_THERE = re.compile(r"\W*(?:(?:hello|hey|hi|are you (?:still )?there|(?:is )?any(?:body|one) there|you there|can you hear me|do you hear me)\b\W*)+", re.IGNORECASE)
# With this much of his line left he is at the last amount or at "Shall I send it?". He still says the rest first.
NEARLY_DONE_SECONDS = 2.0
MORE_TO_COME = 60.0  # Seconds left of a line that has only begun.
LAST_WORDS = 5  # So many of his can be in the microphone when he has just finished, and three more for each second he had to go.
MOST_ASIDES = 100  # Short sounds over him that don't count as something they said, on one call,
ASIDE_BYTES = BYTES_A_SECOND * 2  # and how long one can be.
SECOND_EAR_SECONDS = 2.5  # For a number or a yes said in a loud room. He asks another model before he takes it.
GOODBYE_SECONDS = 40.0  # For the line he is in, and the goodbye after it.
MOST_SENTENCES = 6  # In one answer.

# What they say before they have heard a word of his answer belongs to what he is answering. While the model leads.
MOST_ADDED = 5  # Times in one turn. A television that goes on talking mustn't keep him from ever answering.
LISTENS_SECONDS = 8.0  # His answer is ready, and they are saying something. A sentence is mostly shorter.
STILL_SPEAKS_SECONDS = 0.5  # The page sends 25 messages a second while somebody speaks.
BARELY_HEARD_SECONDS = 0.3  # Of his answer. As good as nothing.
LATE_WORDS_SECONDS = 0.6  # Words that are written down while they are spoken are mostly there 0.3 s after the last one.
NO_WORD_SECONDS = 0.6  # So long after a sound has ended, a word in it would have come. Without one it was most likely a noise,
UNKNOWN_SECONDS = 1.5  # and after this nobody waits any longer to find out. If it was a word after all, it still stops him.
SLOW_LINE_SECONDS = 1.5  # So long it can take until a line of his is there, and a word of theirs back. A read-back takes five seconds and more.
_ONCE_MORE = re.compile(r"\b(?:again|once more)\b[^.?!]*\?\W*$", re.IGNORECASE)  # "Say that again for me?"
_NOTHING_NEW = re.compile(rf"{_LISTENING.pattern}|{_A_YES.pattern}|\W*(?:(?:u+m+|u+h+|e+r+m*|hm+|well|so|and|then)\b\W*)*", re.IGNORECASE)


_SOUNDS_LIKE = {"sure": "shall", "yeah": "yes", "yep": "yes", "yup": "yes"}  # "Sure, send it." is what may be written down for "Shall I send it?".


_A_NUMBER = rf"(?:{'|'.join((*spoken._SMALL, *spoken._TENS))})\b"
_AND_IN_A_SUM = re.compile(rf"\b(hundred|thousand|million|billion) and(?: (?={_A_NUMBER})|\W*$)", re.IGNORECASE)
_AND_FIRST = re.compile(rf"\W*and (?={_A_NUMBER})", re.IGNORECASE)


def _plain(text: str) -> list[str]:
    """A sum always the same way: "two hundred and fifty" as it's said with `TELLER_WORDS` counts as many words as "two hundred fifty"."""
    said = spoken.in_words(text, british=False)
    if spoken.BRITISH:
        said = _AND_IN_A_SUM.sub(r"\1 ", said)
    return [_SOUNDS_LIKE.get(word, word) for word in re.findall(r"[a-z0-9]+", said.lower())]


def _as_he_says_it(heard: str) -> list[str]:
    """The ways it may stand in his line. The microphone can open in the middle of a sum: "and fifty dollars to Maria"."""
    ways = [heard]
    if spoken.BRITISH and (first := _AND_FIRST.match(spoken.in_words(heard))):
        ways.append(spoken.in_words(heard)[first.end() :])
    return [" ".join(_plain(way)) for way in ways]


def _his_words(heard: str, line: str, least: int) -> int:
    """How many of the words heard, from the first one, are in the line he was saying, in that order. None under `least`."""
    his, spoken = f" {' '.join(_plain(line))} ", heard.split()
    for end in range(len(spoken), 0, -1):
        if any(len(way.split()) >= least and f" {way} " in his for way in _as_he_says_it(" ".join(spoken[:end]))):
            return end
    return 0


def _just_said(line: str, left: float) -> str:
    """The end of his line, as much as may have come back through the microphone. The "yes" in "I need a clear yes" was long ago."""
    return " ".join(line.split()[-LAST_WORDS - math.ceil(3 * left) :])


def _the_callers(heard: str, line: str, left: float) -> str:
    """What was said over him, without what the microphone took from his own voice: all of it, or a few words at the start.
    He stops within half a second, so a longer start is the caller saying it after him: "send 100 dollars to Maria Lopez"."""
    # "Last four" alone is shorter than the normal echo threshold. Keep any actual digits.
    if re.search(r"\blast four digits of your phone\b", line, re.I):
        heard = re.sub(r"^\s*last four\b[\s,.?!]*(?=\d|$)", "", heard, flags=re.I)
    spoken = heard.split()
    if left <= NEARLY_DONE_SECONDS:  # What it took is how his line ends: "...send it? Yes, send it."
        for end in range(min(5, len(spoken) - 1), 0, -1):
            if any(f" {' '.join(_plain(line))}".endswith(f" {way}") for way in _as_he_says_it(" ".join(spoken[:end]))):
                rest = " ".join(spoken[end:])
                return heard if _MANNERS.fullmatch(rest) else rest  # "Send it, please." Nobody says "please" alone.
    end = _his_words(heard, line, least=3)
    return heard if end < len(spoken) and len(_plain(" ".join(spoken[:end]))) > 5 else " ".join(spoken[end:])


_NUMBER = rf"(?:\d[\d.,]*|\b(?:{'|'.join((*spoken._SMALL, *spoken._TENS))}|nought|hundred|thousand|million|billion|grand|half|quarters?|point)\b)"
_IN_A_SUM = re.compile(rf"(?:{_NUMBER}|{_NUMBER} (?:and|a|and a))[\s,-]*$", re.IGNORECASE)
_NOT_IN_ONE = re.compile(r"(?:\blast (?:four|4)|\b(?:this|that|new|other|another|which|first|saved) one)[\s,-]*$|[.?!]\s*$", re.IGNORECASE)
_GOES_ON = re.compile(rf"\W*(?:(?:and )?(?:a )?(?<!\$){_NUMBER}|(?:dollars?|bucks|cents?|percent|usd[tc]?|btc|eth|bitcoins?|ether|coins?)\b)", re.IGNORECASE)
_A_SCALE_FIRST = re.compile(r"\W*(?:hundred|thousand|million|billion|grand|k)\b", re.IGNORECASE)
_CENTS_NEXT = re.compile(rf"\W*(?:and )?{_NUMBER}(?:[ -]{_NUMBER})?(?: cents?\b|\W*$)", re.IGNORECASE)


def _cuts_a_sum(whole: str, theirs: str) -> bool:
    """Whether what was taken off as his own ends inside a sum that goes on in theirs. Then nobody knows whose words it's made of."""
    if not theirs or theirs == whole or not whole.endswith(theirs):
        return False
    his = whole[: len(whole) - len(theirs)]
    if _NOT_IN_ONE.search(his):
        return False
    if _A_SCALE_FIRST.match(theirs) or _IN_A_SUM.search(his) and _GOES_ON.match(theirs):
        return True
    return bool(re.search(r"\bdollars?(?: and)?[\s,]*$", his, re.IGNORECASE) and _CENTS_NEXT.match(theirs))


def _words_or_none(task: asyncio.Task) -> str | None:
    return None if task.cancelled() or task.exception() else task.result()


def _signed_off(text: str, last_line: str) -> bool:
    if signs_off(text, last_line):
        return True
    words = text.lower().replace("’", "'").strip(" .!,")
    thanks = r"(?:thanks|thank you)(?: (?:so|very) much| a lot| a million| again| for (?:your|the|all your|all the) (?:help|time|patience))*"
    if re.fullmatch(
        rf"(?:(?:{thanks}|okay|ok|never mind|no|great|perfect|good|lovely|all right|alright|well)[ ,.!]+(?:and )?)*"
        r"(?:bye(?:[ -]bye)?(?: (?:now|then))?|goodbye(?: (?:now|then))?|good night|hang up|see you|have a (?:good|nice) (?:day|one)|"
        r"that's (?:all|it)|that is all|nothing else|i'm done|all done|no thanks?|no thank you)"
        rf"(?:[ ,.!]+(?:and )?(?:{thanks}|bye|goodbye))*", words
    ):
        return True
    return words in {"no", "nope", "nah"} and "anything else" in last_line.lower()


def _rule(why: str) -> str:
    """The rule without the figure he said. The server's log says which rule stopped him and how long his answer was, never what was in it."""
    return re.sub(r"\bsaid \S+, which\b", "said a figure, which", why)


@dataclass(eq=False)
class Said:
    """One line of theirs that waits for its turn."""

    text: str
    stopped_at: float | None = None  # None: it was typed.
    transcription_ms: float = 0.0
    typed_at: float | None = None
    began_at: float = math.inf
    alone: bool = True  # He answers it by itself, and not together with what was said before it.
    adds: bool = True  # Something he has to think about. An "okay" isn't.


class CallSession:
    """One browser call: recorded caller words, Hermes tools, guard, then speech."""

    def __init__(
        self,
        transport: AudioTransport,
        log: EventLog | None = None,
        call_seconds: int | None = None,
        clock=time.monotonic,
        address: str = "",
        account: str = "",
    ) -> None:
        self.transport = transport
        self.log = log or EventLog()
        self.call_id = uuid.uuid4().hex[:12]
        self.clock = clock
        self.call_seconds = CALL_SECONDS if call_seconds is None else call_seconds
        self.state = register_call(self.call_id, account or address)
        self.state.talking = lambda: self._more_is_coming() or self._caller_is_talking() or self.they_speak()
        self.policy = self.state.policy
        self.guard: Guard = self.state.guard
        self.history: list[dict[str, Any]] = []
        self.agent = None
        self.ended = False
        self.speaking = False
        self.muted = False
        self.pcm_buf = bytearray()
        self.said_misheard = False  # Once is enough, until the caller says something.
        self.unheard = loud.Lost()
        self.how = loud.How()  # How it was around them when they spoke last.
        self.second_ear = asyncio.Lock()
        self.line = ""  # All he is saying in this turn, or said in the last one. As the rules read it,
        self._voiced = ""  # and in the words that were heard, with `TELLER_WORDS`.
        self.line_turn = 0
        self.line_at = 0.0  # When he began the last piece of it. His "one moment" is one, and his answer the next.
        self.unsaid = ""  # What would have to be shown of his line if his voice failed now.
        self.asides = 0
        self.maybe_yes = 0  # The turn in which something like a yes was heard over his last words, and it may have been he himself.
        self.kept_yes = False  # The page has a yes that was said over his last words, and hands it over once he has finished.
        self.catching_up = False  # The page is back after a gap, and what they said in it is still coming.
        self.taking = False  # A message from the page is being taken in just now.
        self.heard_out_at = self.read_out_at = 0.0  # When they had heard his last line to its end, and the last read-back.
        self.told_read_out = False  # What the page knows of that.
        self.sound_from = 0.0  # When the sound that is in `pcm_buf` began to come in.
        self.typed_at = 0.0  # When the line he is answering was typed or tapped. 0 if it was spoken.
        self.has_a_yes = False  # He is acting on one. Until he speaks, one more takes nothing back.
        self.heard_lines = 0
        self.ears = Ears()
        self.turn_index = 0
        self.speech_ended_at: float | None = None
        self.latency_armed = False
        self.transcription_ms = 0.0
        self.agent_started_at = self.answer_ready_at = None
        self.taken_up_at: float | None = None  # When he had their words, and began to think about them.
        self.awaiting_played = False
        self.played = asyncio.Event()
        self.turn_lock = asyncio.Lock()
        self.address = address
        self.live = False
        self.hears = False  # Whether what the microphone takes is written down: on live calls, and on free ones while there is some left today.
        self.unpaid = 0  # Bytes of a free caller's talking that aren't counted yet.
        self.sound = True  # Until the page says that its line is too weak for it.
        self.hello = HELLO
        self.google_voice = False
        self.voice_model = TTS_MODEL  # It only ever changes to the second one, and between two lines.
        self._may_ask = False  # Google for a new line. Without it, only lines that were made before are heard.
        self._no_voice: str | None = None  # What the page was told: when the voice is back, or "" if it's only for a moment.
        self._text_only = False
        self._greeting = b""
        self._tools_sent = 0
        self._quote_shown = ""  # The one that the page has on its card.
        self._steps: list[tuple] = []  # Shown to the caller this turn.
        self.agents = 0
        self.asked = 0
        self.enough = asyncio.Event()  # They have said all that one call has room for.
        self.warned = False  # About his words. The next time, he ends the call.
        self.hung_up = asyncio.Event()  # By him.
        self.lost = asyncio.Event()  # Its page went silent, and the caller is calling again.
        self.heard = 0  # Messages from the page. The number only has to change.
        self.heard_at = time.monotonic()
        self.stood_still_until = -math.inf  # The line, without breaking.
        self.closing = False
        self.tasks: set[asyncio.Task] = set()
        self.trace: tracing.CallTrace | tracing.NoTrace = tracing.OFF
        self.cut = asyncio.Event()  # Nobody waits for a piece of his voice that they won't hear.
        self.waiting: list[Said] = []  # Lines that he hasn't taken up yet,
        self.now: list[str] = []  # and those he is thinking about.
        self.typed = ""  # The last one of them that was typed.
        self.cut_short = ("", "")  # The line they had typed when he was cut off, and his answer to it.
        self.thinking = False  # The model leads, and he hasn't begun to say his answer.
        self.answering = False  # He has, or he's saying something else, and it isn't heard to its end.
        self.said_more = asyncio.Event()  # Something for him to think about, before he has said a word.
        self.state.said_more = self.said_more.is_set
        self.turn: lead.Turn | None = None  # What he answers now, or answered last,
        self.first_sound_at = math.inf  # and when that began to be heard.
        self.unwritten: set[asyncio.Task | None] = set()  # Sounds of theirs that are being written down, by the task that does it.
        self.listening: set[asyncio.Task] = set()  # Words that are still on their way from Google.
        self.sound_at = -math.inf  # When the last piece of one came in.
        self.turns_tools = 0  # The first tool of this turn.
        self.bridges = self.misses = self.bridged_turn = 0  # For `lead`: his "one moment", and answers of the model's that never came.
        self.moment_turn = 0  # In which he last asked them for a moment.
        self.moment_at = -math.inf  # And when he did so by himself, because their words or his voice were late.
        self.stuck = False  # His voice, in the line that failed last,
        self.unvoiced = 0  # and how often he has said so.
        self.silent_yet = self.cut_waits = False  # His voice is being made, and nothing of the line has been heard. And they have typed over that.
        self.sounds_until = 0.0  # When all that he has said so far will have been heard.
        self.silence: asyncio.Task | None = None  # Waits for them to say something, and he speaks up if they don't. While the model leads.
        self.spoke_up = 0  # How often he has, since they last said anything,
        self.silent_after = -1  # which was after so many lines of theirs.
        self.bridge_from = int(self.call_id, 16) % len(lead.BRIDGES)  # Not the same first one on every call.

    async def run(self, live: bool = False, backup: bool = False) -> None:
        self.live = live and not use_fake_for(live)
        if self.leads:
            self.hello = lead.HELLO
        closed = "" if self.live else talk_refused(self.address)
        self.hears = not closed
        self.log.start_call(self.call_id, "gemini" if self.live else "script", TEXT_MODEL if self.live else "script")
        self.trace = self.state.trace = tracing.begin(self.call_id)
        self.trace.note("start", mode="live" if self.live else "backup" if backup else "demo", microphone=self.hears)
        why = "over"
        try:
            await self._open_agent()
            await self._state("listening")
            await self.transport.send_event(
                {
                    "type": "ready",
                    "seconds": self.call_seconds,
                    "quote_seconds": QUOTE_TTL_SECONDS,
                    "now": self.policy.clock.now(),  # The price ends by our clock, and a visitor's may be minutes off.
                    "live": self.live,
                    "mode": "live" if self.live else "backup" if backup else "demo",
                    "mic": self.hears,
                    "closed": closed,
                    "opens": opens_at(),
                }
            )
            if metals.ON:
                await self.transport.send_event(metals.EMPTY)
            if currencies.ON:
                await self.transport.send_event(currencies.EMPTY)
            self.log.add(self.call_id, "stage", {"stage": self.policy.stage})
            self._start(self._greet())
            browser = asyncio.create_task(self._from_browser())
            enough = asyncio.create_task(self.enough.wait())
            hung_up = asyncio.create_task(self.hung_up.wait())
            lost = asyncio.create_task(self.lost.wait())
            done, _ = await asyncio.wait(
                [browser, enough, hung_up, lost], timeout=self.call_seconds, return_when=asyncio.FIRST_COMPLETED
            )
            enough.cancel()
            hung_up.cancel()
            lost.cancel()
            if hung_up in done:
                why = "manners"
                browser.cancel()
            elif lost in done:
                why = "line"
                browser.cancel()
            elif browser not in done:
                why = "enough" if enough in done else "time"
                self.closing = True
                await self._say_goodbye(ENOUGH if enough in done else OUT_OF_TIME)
                browser.cancel()
            else:
                why = browser.result()
        except Exception:
            log.exception("call %s broke", self.call_id)
            why = "broke"
        finally:
            self.ended = True
            limits.tts.release(self.call_id)
            self.played.set()
            replace_agent(self.state, f"{self.call_id}-over")  # A late tool call can't act for a call that has ended.
            for task in (*self.tasks, *self.listening, *([self.silence] if self.silence else [])):
                task.cancel()
            self._stop_agent()
            self.ears.close()
            self._count_talking()
            drop_call(self.state)
            self.trace.end(why, stage=self.policy.stage, moved=self.state.transfers)
            self.log.end_call(self.call_id)
            self.log.close()
            await self.transport.send_event({"type": "ended", "why": why})
            await self.transport.close()

    @property
    def leads(self) -> bool:
        """The model leads this call. Without it, the script does."""
        return lead.ON and self.live

    @property
    def voiced(self) -> str:
        """His line in the words that were heard: what the microphone may bring back."""
        return self._voiced if teller.ON else self.line

    def _start(self, work) -> None:
        task = asyncio.create_task(self._or_misheard(work))
        self.tasks.add(task)
        task.add_done_callback(self._finished)

    async def _says_more(self) -> bool:
        """He has only just asked them. Whether they say something in the next moment."""
        until = time.monotonic() + SETTLE_SECONDS
        while not (more := self._caller_is_talking()) and time.monotonic() < until:
            await asyncio.sleep(0.05)
        return more

    def _more_is_coming(self) -> bool:
        """There's a message he hasn't read yet, or the line had stood still, and the last one came a moment ago. A "no" can be right behind
        a yes."""
        return self.transport.unread() or self.taking or time.monotonic() < min(self.stood_still_until + 5.0, self.heard_at + 1.0)

    def _caller_is_talking(self) -> bool:
        """Another line is waiting for its turn, or enough sound has come in for a word."""
        lines = sum(not task.done() for task in list(self.tasks))  # Those he has taken up wait too, until he has answered them.
        return self.catching_up or lines > max(1, len(self.now)) or len(self.pcm_buf) > TALKING_BYTES and not self._was_there_before()

    def _was_there_before(self) -> bool:
        """The sound that comes in began long before the line he is answering was typed. Unless it ends by then: words."""
        return self.sound_from < self.typed_at - THERE_BEFORE_SECONDS and self.clock() > self.typed_at + SETTLE_SECONDS

    def they_speak(self) -> bool:
        """A sound of theirs comes in just now, or it's being written down."""
        fresh = time.monotonic() - self.sound_at < STILL_SPEAKS_SECONDS
        return bool(self.unwritten) or bool(self.pcm_buf) and fresh and not self._was_there_before()

    def words_are_coming(self) -> bool:
        return bool(self.pcm_buf) and self.they_speak() and bool(self.ears.sound.came())

    async def let_them_finish(self) -> bool:
        """If they are saying something he hears them out before he speaks. Whether there's more to answer now."""
        until = time.monotonic() + LISTENS_SECONDS
        while self.leads and self.they_speak() and time.monotonic() < until:
            await asyncio.sleep(0.02)
        return self.leads and self.said_more.is_set()

    async def take_in_more(self, turn: lead.Turn) -> None:
        """What they said while he was thinking, line by line, so that the rules hear each for itself. It answers what he had asked before,
        and not his "one moment"."""
        more = self.leads and self.said_more.is_set()  # The script answers one line at a time.
        for said in list(self.waiting):
            if said.alone or said.adds and not more:
                break  # And what came after it waits behind it.
            self.waiting.remove(said)
            self.now.append(said.text)
            lead.weighs(turn, said.text, self.policy._clear_yes(hearing.clean(said.text)))
            self._answers_what(turn.line, turn.asked)
            if await self._take_in(said.text):
                self._somebody_new(turn, said.text)
            elif said.adds:
                turn.text = f"{turn.text} {said.text}"
            if said.adds:
                turn.added += 1
                self.bridged_turn = 0  # He may ask them for a moment once more.
                self.trace.note("turn_end")
                self._waits_since(said.text, said.stopped_at, said.transcription_ms)
            else:
                self.trace.note("carry_on", why=f"\"{said.text}\" while he was thinking changes nothing")
            if said.typed_at is not None:
                self.typed_at, self.typed = said.typed_at, said.text
        self.said_more.clear()

    async def _take_in(self, text: str) -> bool:
        """A line of theirs, for the rules, the log and the page. Whether somebody else has the phone now."""
        known = self.policy.verified
        dropped = self.state.record_caller(text)
        stranger = known and not self.policy.verified
        if stranger:
            self.history = handover.fresh_start(self.policy.passed_on)
        self.log.add(self.call_id, "turn", {"role": "caller", "text": redact(text)})
        await self.transport.send_event({"type": "you", "text": shown.words(text)})
        if weighing := metals.heard(self):
            await self.transport.send_event(weighing)
        if counting := currencies.heard(self):
            await self.transport.send_event(counting)
        if dropped or stranger:
            await self.transport.send_event({"type": "dropped"})  # The page puts the quote away, and the account with it.
            await self.transport.send_event({"type": "stage", "stage": self.policy.stage})
        return stranger

    def _somebody_new(self, turn: lead.Turn, text: str) -> None:
        """What was said and looked up until now was the last one's."""
        turn.text, turn.before, turn.stranger, turn.known = text, list(self.history), True, ""
        turn.agreed, turn.cut, turn.checked, turn.looked = None, False, ("", ""), []
        self.turns_tools = turn.tools_from = len(self.state.tool_events)

    def _waits_since(self, text: str, stopped_at: float | None, transcription_ms: float) -> None:
        """From here on they wait for an answer."""
        self.speech_ended_at = stopped_at or self.clock()
        self.transcription_ms = transcription_ms
        self.taken_up_at = self.clock()
        self.agent_started_at = self.speech_ended_at - max(0.0, lead.BRIDGE_SECONDS - in_time.MOMENT_SECONDS)  # `lead` counts from here until he asks for a moment.
        self.answer_ready_at = None
        self.latency_armed = True
        self.trace.note(
            "turn", by="caller", said=text, how="typed" if stopped_at is None else "spoken",
            transcription_ms=transcription_ms if stopped_at is not None else None, ago=self.clock() - self.speech_ended_at,
        )

    def _answers_what(self, line: str, asked: str) -> None:
        """The rules read what they say next as an answer to this."""
        self.policy.line = line
        self.policy.asked[len(self.policy.caller_turns)] = asked

    async def _or_misheard(self, work) -> None:
        """Whatever breaks in a turn, the caller is answered and can go on."""
        try:
            await work
        except Exception:
            log.exception("a turn of call %s broke", self.call_id)
            await self._say_fixed(MISHEARD)

    def _finished(self, task: asyncio.Task) -> None:
        self.tasks.discard(task)
        self.unwritten.discard(task)
        if not task.cancelled() and task.exception():
            log.error("a turn of call %s broke", self.call_id, exc_info=task.exception())

    async def _say_goodbye(self, line: str) -> None:
        try:
            async with asyncio.timeout(GOODBYE_SECONDS):
                await self._say_fixed(line)
        except TimeoutError:
            pass

    async def _go_to_backup(self) -> None:
        """The script answers and the caller types. Keep the greeting's speaker."""
        if not self.live:
            await self._stop_listening("off")
            return
        self.live = self.hears = False
        self.pcm_buf.clear()  # The page puts its microphone away, and the end of what is in here never comes.
        self._replace_agent()
        self.ears.close()
        self.trace.note("backup")
        self.log.add(self.call_id, "backup", {"turn": self.turn_index})
        await self.transport.send_event({"type": "mode", "mode": "backup"})

    async def _go_on_in_writing(self) -> None:
        """The page's line is too weak for sound. He writes, the caller types, and all else stays as it is."""
        if not self.sound:
            return
        self.sound = False
        self.trace.note("no_sound")
        self.log.add(self.call_id, "no_sound", {"turn": self.turn_index})
        await self._stop_listening("line")

    async def _stop_listening(self, why: str) -> None:
        """A free call goes on, but from here on the caller types."""
        if not self.hears:
            return
        self.hears = False
        self.pcm_buf.clear()
        self.ears.close()
        self.log.add(self.call_id, "mic_closed", {"turn": self.turn_index, "why": why})
        await self.transport.send_event({"type": "mic", "closed": why, "opens": opens_at()})

    def _count_talking(self, pcm: bytes = b"") -> None:
        """A second at a time, and the rest when they stop."""
        if self.live:
            return
        self.unpaid += len(pcm)
        if self.unpaid and (not pcm or self.unpaid >= BYTES_A_SECOND):
            talked(self.address, self.unpaid / BYTES_A_SECOND)
            self.unpaid = 0

    def _replace_agent(self) -> None:
        self.agents += 1
        replace_agent(self.state, f"{self.call_id}-{self.agents}")
        self._stop_agent()

    def _stop_agent(self) -> None:
        """Its thread can't be killed, but it can be told to ask Gemini for nothing more."""
        agent, self.agent = self.agent, None
        if agent is not None and hasattr(agent, "interrupt"):
            try:
                agent.interrupt()
            except Exception as exc:
                log.warning("could not interrupt the old agent: %s", type(exc).__name__)

    async def _open_agent(self) -> None:
        self.agent = await asyncio.to_thread(self._make_agent, self.live)

    def _make_agent(self, live: bool) -> Any:
        return make_agent(self.state.agent_id, self._on_stream, self._on_interim, live)

    def _on_stream(self, delta: Any) -> None:
        # Stream deltas are captured only so tests can prove they are never spoken.
        return None

    def _on_interim(self, text: Any, already_streamed: bool = False) -> None:
        # Tool-call commentary is never spoken from this callback.
        return None

    async def _from_browser(self) -> str:
        """Takes what the page sends, until it stops. Gives how the call ended."""
        room, last = float(MESSAGES_AT_ONCE), time.monotonic()
        while not self.ended:
            self.taking = False
            try:
                message = await asyncio.wait_for(self.transport.receive(), timeout=QUIET_SECONDS)
            except TimeoutError:
                return "line"  # Nobody hung up. A phone that was locked is back later, and has to say what happened.
            if message is None:
                return "over"
            self.taking = True
            self.heard += 1
            silent, self.heard_at = time.monotonic() - self.heard_at, time.monotonic()
            if silent > STILL_SECONDS:
                self.stood_still_until = self.heard_at
            await asyncio.sleep(0)  # Messages that are here already are read without a pause, so the other calls get their turn.
            now = time.monotonic()
            room, last = min(MESSAGES_AT_ONCE, room + (now - last) * MESSAGES_A_SECOND) - 1, now
            if room < 0:
                log.warning("call %s sent too many messages", self.call_id)
                return "over"
            kind = message.get("type")
            if kind == "start":
                continue
            if kind == "ping":
                await self.transport.send_event({"type": "pong"})
                continue
            if kind == "hangup" or kind == "end":
                self.played.set()
                return "over"
            if self.cut_waits:
                self.cut_waits = False
                if kind == "text" and self.silent_yet and self._typed_again(" ".join(str(message.get("text") or "").split())):
                    await self.transport.flush()  # The page had let go of this line, and nobody has heard any of it yet.
                    behind, self.sounds_until = self.sounds_until > self.clock(), 0.0
                    if behind:  # His "one moment" was still to be heard, and the words that waited behind it went with it.
                        await self.transport.send_event({"type": "agent", "text": shown.words(self.unsaid), "fixed": False})
                    continue
                await self._barge_in()
            if kind == "played":
                if message.get("n", self.turn_index) == self.turn_index:  # After a gap, or a line that was cut, it can be about the one before.
                    self.heard_out_at = self.clock()  # Only from here on a yes can be an answer to it.
                    self.played.set()
                continue
            if kind == "record":
                self._heard_line(message)
                continue
            if kind == "speech_end":
                aside, k = message.get("aside") is True and len(self.pcm_buf) <= ASIDE_BYTES, message.get("k")
                self.how = loud.How(message.get("noisy") is True, aside, k if isinstance(k, int) and 0 < k < 10_000 else 0, message.get("kept") is True)
                if self.how.aside and self.asides < MOST_ASIDES:
                    self._aside(message.get("left"))
                    continue
            if kind in {"text", "speech_end"} and not self._room_for_a_turn():
                self._not_read_out()  # What is thrown away here may be a "no" to a yes from just before.
                self.pcm_buf.clear()
                self.ears.forget()
                continue
            if kind == "text":
                self.kept_yes = False
                self._start(self._caller_text(str(message.get("text") or ""), typed_at=self.clock()))
            elif kind == "audio":
                pcm = message.get("pcm") or b""
                if not self.hears:
                    continue
                if not self.live and not self.pcm_buf and (closed := talk_refused(self.address)):
                    await self._stop_listening(closed)  # Asked once for each time they speak, so nobody is cut off.
                    continue
                self._count_talking(pcm)
                if len(self.pcm_buf) + len(pcm) > MAX_AUDIO_BYTES:
                    self.pcm_buf.clear()
                    self.ears.forget()
                    self._start(self._say_fixed(MISHEARD))
                    continue
                if not self.pcm_buf:
                    self.sound_from = self.clock()
                self.sound_at = time.monotonic()
                self.pcm_buf.extend(pcm)
                self.ears.hear(pcm)
                await self._state("hearing")
            elif kind == "speech_end":
                self._start(self._speech_ended_audio(message.get("left")))
            elif kind == "barge_in":
                if self.silent_yet:
                    self.cut_waits = True  # What they typed comes right behind it. If it's the same line, his voice is still on its way.
                else:
                    await self._barge_in()
            elif kind == "no_sound":
                if message.get("lost") is True or self.pcm_buf:
                    self._not_read_out()  # There may have been a "no" in what is lost with it, and the yes before that counts no more.
                await self._go_on_in_writing()
            elif kind == "caught_up":
                self.catching_up = False
            elif kind == "came_back":  # From our own end of the line.
                self.catching_up = message.get("more") is True
                self.trace.note("came_back", seconds=message.get("seconds"))
                self.log.add(self.call_id, "came_back", {"turn": self.turn_index, "seconds": message.get("seconds")})
        return "over"

    def _aside(self, left: Any) -> None:
        """A short sound over him, and he went on. It counts as nothing they said, or a rubbing cable would use up the call."""
        self.asides += 1
        if len(self.tasks) >= 8:
            self._not_read_out()
            self.pcm_buf.clear()
            self.ears.forget()
            return
        self._start(self._speech_ended_audio(left if left is not None else 0))

    def _heard_line(self, message: dict[str, Any]) -> None:
        """How a line of his came through, by the page. So that after a call that went badly the cause can be read, not guessed."""
        self.heard_lines += 1
        if self.heard_lines > heard.MOST_LINES:
            return
        found = heard.line(message)
        self.log.add(self.call_id, "heard", found)
        log.info("call %s, line %.0f: %s", self.call_id, found.get("line", 0), heard.in_short(found))

    def _room_for_a_turn(self) -> bool:
        """A person says a few dozen things in a call. More than that is a script spending the key."""
        if self.asked >= MAX_TURNS:
            self.enough.set()
            return False
        if len(self.tasks) >= 8:
            return False
        self.asked += 1
        return True

    async def _caller_text(self, text: str, stopped_at: float | None = None, transcription_ms: float = 0.0, typed_at: float | None = None,
                           began_at: float = math.inf) -> None:
        text = " ".join(text.split())
        if not text:
            return
        if len(text) > MAX_TEXT_CHARS:
            await self._say_fixed("That's a lot at once. Could you give me the short version, please?")
            return
        if self.leads and typed_at is not None and self.unwritten and not self._a_yes(text):  # What they said just before it still comes first.
            before = set(self.unwritten)
            self.unwritten.add(waits := asyncio.current_task())
            await self._after(before)
            self.unwritten.discard(waits)
        if self._said_already(text) or typed_at is not None and self._typed_again(text):
            return
        self.said_misheard = False
        if typed_at is None and self._agrees_to_type(text):
            self._not_read_out()
        said = Said(text, stopped_at, transcription_ms, typed_at, began_at, alone=not self.leads or self._stands_alone(text))
        said.adds = not (self.thinking and self._adds_nothing(text))
        self.waiting.append(said)
        if self.thinking and said.adds and not any(one.alone for one in self.waiting) and self.turn and self.turn.added < MOST_ADDED:
            self.said_more.set()
        if self.speaking and (not self.thinking or self.said_more.is_set()) or self.answering and not said.alone:
            await self._barge_in()
        try:
            await self._agent_turn(text, record=True, stopped_at=stopped_at, transcription_ms=transcription_ms, typed_at=typed_at, said=said)
        finally:  # It had the floor, or it was answered together with the one that had.
            self.thinking = self.answering = False
            self.now = []
            self.said_more.clear()

    def _typed_again(self, text: str) -> bool:
        """The same line, tapped or typed again before he has begun to answer it. Never a yes: what one is worth is for the rules to say."""
        lines = [line.casefold() for line in (*self.now, *(one.text for one in self.waiting))]
        return text.casefold() in lines and not (self.muted or self._a_yes(text))

    def _a_yes(self, text: str) -> bool:
        return bool(_A_YES.fullmatch(text)) or self.policy._clear_yes(hearing.clean(text))

    def _agrees_to_type(self, text: str) -> bool:
        """"Type it to me, and I'll carry on." "Sure." That's about the typing, and not about what he has read out."""
        return self.line.strip() == loud.TYPE_IT and not loud._WHAT_TO_DO.search(text)

    def _stands_alone(self, text: str) -> bool:
        """A line he only warns about. And a yes to what is ready to go, which counts by the rules that are there, unless he is thinking about
        something they said since: then he answers both, and reads it out again."""
        return self._filthy(text) or not self.thinking and self.policy._clear_yes(hearing.clean(text))

    def _adds_nothing(self, text: str) -> bool:
        """ "Okay", "thanks" or "hello?" to somebody who is thinking about what they said before. He'd begin anew, and take longer still."""
        nothing = [bool(_NOTHING_NEW.fullmatch(line)) for line in (text, *self.now)]
        return bool(_ARE_YOU_THERE.fullmatch(text)) or nothing[0] and not all(nothing) and not self._answers_him(text)

    def _answers_him(self, text: str) -> bool:
        """"Shall I get you a price?" "How much is the fee?" "Yes, go ahead." That one is news. So is a yes to a transfer that waits."""
        he_asked = bool(self.turn) and self.turn.line.rstrip().endswith("?")
        waits = self.policy.prepared and self.policy.readback_played
        return bool((he_asked or waits) and _A_YES.fullmatch(text)) and not (_LISTENING.fullmatch(text) or _MANNERS.fullmatch(text))

    async def _speech_ended_audio(self, left: Any = None) -> None:
        """The caller stopped speaking. `left`: they spoke over him, and he has this many seconds to go. The page holds his
        voice, or he had just finished (0)."""
        over = isinstance(left, (int, float)) and not isinstance(left, bool)
        how, turn, since, hears = self.how, self.turn_index, self.sound_from, self.hears
        pcm = bytes(self.pcm_buf)
        self.pcm_buf.clear()
        self._count_talking()
        stopped_at = self.clock()
        if len(pcm) < 3200:
            self.ears.forget()
            await (self._carry_on(how, "a noise") if over else self._state("listening"))
            return
        sound = self.ears.stop()  # At once. What comes in from now on is their next sentence.
        if not how.aside:
            await self._state("thinking")
        before = set(self.unwritten)
        self.unwritten.add(writing := asyncio.current_task())
        noise = asyncio.create_task(self._if_no_word_comes(sound, writing, how, over))
        if self.leads and not (over or how.kept or self.kept_yes):
            self.listening.add(moment := asyncio.create_task(self._if_words_are_late(stopped_at, writing)))
            moment.add_done_callback(self.listening.discard)
        try:
            text, other_ear = await self._words_of(sound, pcm, hears)
        except Exception as exc:
            out = backup.gemini_out()
            if not out:
                self.trace.note("failed", what="speech to text", error=type(exc).__name__)
                log.warning("speech to text failed: %s", type(exc).__name__)
                if over and not (self.kept_yes or how.kept):
                    await self._carry_on(how, "not written down")
                    self.unwritten.discard(writing)
                    if self.policy.prepared:  # It may have been another amount. He asks as soon as he has finished.
                        await self._say_fixed(MISHEARD)
                    return
            if over:
                await self._barge_in()
            self._not_read_out()  # What they said to it may have been a "no", and "Sure" to "Say it once more?" sends nothing.
            if out:
                await self._go_to_backup()
            self.unwritten.discard(writing)
            await self._say_fixed(CANT_HEAR if out else MISHEARD)
            return
        finally:
            noise.cancel()
        transcription_ms = round((self.clock() - stopped_at) * 1000, 1)
        backup.worked()
        text = " ".join((text or "").replace("\u2019", "'").split())  # "Don’t" stops him like "don't".
        if text:
            await self._after(before)
        if over:
            left = float(left) if turn == self.turn_index and since >= self._he_begins() else MORE_TO_COME  # By now he may be saying the next line, and this is no answer to it.
            whole, text = text, _the_callers(text, self.voiced, left)
            if await self._still_his_turn(text, left, how, whole, since):
                return
            await self._barge_in()
            if how.aside and not self._room_for_a_turn():
                return
            if _cuts_a_sum(whole, text):
                self._not_read_out()  # It may have been another amount, so no yes counts before he has read it out again.
                self.unwritten.discard(writing)
                await self._ask_again(MISHEARD, "some of a sum said over him may have been his own voice", how.noisy)
                return
        elif text and (self.speaking or self.answering) and await self._still_his_turn(text, MORE_TO_COME, how):
            return  # Said while he was still thinking, and he has begun since. An "okay" doesn't cut him off.
        if self._said_already(text) or self.second_ear.locked() and _A_YES.fullmatch(text):
            return  # "Yes, send it. ... Thank you." The yes is still being listened to, and this takes nothing back.
        if since < self.read_out_at <= stopped_at and self._sends_it(text):  # Nobody knows whether the yes in it came before he had read it all out.
            if not self._caller_is_talking():
                self._ask_whether_yes(how.noisy)
            return
        unsure = await self._unsure(text, pcm, other_ear, hears) if text and how.noisy else None
        if unsure:
            self.unwritten.discard(writing)
            await self._ask_again(*unsure)
            return
        if self._says_what_to_do(text):
            text = f"Yes, {text[0].lower()}{text[1:]}"  # To the money rules it's a yes only with the word.
        if text:
            async with self.second_ear:
                pass  # What they said before this is still being listened to a second time, and it comes first.
        self.unwritten.discard(writing)
        if not text and self.kept_yes and not over:
            self.kept_yes = False  # The page let go of it when it heard more from them, and that was nothing.
            self._ask_whether_yes(how.noisy)
            return
        if not text:
            await self._no_words(how.noisy)
            return
        await self._caller_text(text, stopped_at, transcription_ms, began_at=since)
        if not self.live and self.hears and not self.pcm_buf and (closed := talk_refused(self.address)):
            await self._stop_listening(closed)

    def _he_begins(self) -> float:
        """When they can have heard the first of the line he is saying. On a slow line his "one moment" may still be all they have of it."""
        after_a_moment = self.moment_turn == self.turn_index and self.policy.prepared and not self.policy.readback_played
        return self.line_at + (SLOW_LINE_SECONDS if after_a_moment else 0.0)

    async def _after(self, before: set[asyncio.Task | None]) -> None:
        """A sentence can take longer to write down than the next one. It still comes first."""
        until = time.monotonic() + UNKNOWN_SECONDS
        while before & self.unwritten and time.monotonic() < until:
            await asyncio.sleep(0.02)

    async def _words_of(self, sound: Sound, pcm: bytes, hears: bool) -> tuple[str, Any]:
        """What was said, and who can listen to it once more. The words come while they are spoken. When they are late, the recording is written
        down in one piece as well, and what is there first counts. He waited 1.5 s for the one, and only then began with the other."""
        may_send = self.policy.readback_played
        spoken = asyncio.create_task(self.ears.words(may_send_money=may_send))
        self.listening.add(spoken)  # It goes on in any case, and then its line is good for the next words.
        spoken.add_done_callback(self.listening.discard)
        await asyncio.wait({spoken}, timeout=LATE_WORDS_SECONDS + (LATE_YES_SECONDS if may_send else 0))
        if spoken.done() and (text := _words_or_none(spoken)) is not None:
            return text, transcribe
        whole = asyncio.create_task(asyncio.wait_for(asyncio.to_thread(transcribe, pcm, hears), timeout=TURN_TIMEOUT_SECONDS))
        try:
            await asyncio.wait({spoken, whole}, return_when=asyncio.FIRST_COMPLETED)
            if not whole.done() or whole.exception():
                await asyncio.wait({spoken})
            if spoken.done() and (text := _words_or_none(spoken)) is not None:
                return text, transcribe
            text = await whole
            if not text:
                self.ears.was_a_noise(sound)
            return text, transcribe_by_the_first if isinstance(text, ByTheOther) else transcribe_again  # Never the same model twice.
        finally:
            whole.cancel()

    async def _if_no_word_comes(self, sound: Sound, writing: asyncio.Task | None, how: loud.How, over: bool) -> None:
        """It took up to 3.8 s to be sure that a noise was one, and he was silent for as long. A word would be here sooner. So he goes on, and if
        there was one after all, it stops him then. Not while a transfer is read out: a yes counts only after his last word."""
        await asyncio.sleep(NO_WORD_SECONDS)
        if sound.came() is None:
            await asyncio.sleep(UNKNOWN_SECONDS - NO_WORD_SECONDS)
        if sound.came() or self.pcm_buf:
            return  # Words, and he waits for them. Or they are saying more.
        self.unwritten.discard(writing)
        if over and not how.aside and not self.policy.prepared:
            await self._carry_on(how._replace(k=-1), "no word has come so far")  # The page learns what the sound was with the answer to its number.

    async def _if_words_are_late(self, stopped_at: float, writing: asyncio.Task | None) -> None:
        """Nobody knows yet what they said, or in a loud room it's listened to once more, and he has been silent for long. Not while he has the
        floor, or they do."""
        await asyncio.sleep(max(0.0, stopped_at + in_time.MOMENT_SECONDS - self.clock()))
        if not (writing is None or writing.done() or self.turn_lock.locked() or self.pcm_buf):
            await self._one_moment()

    async def _one_moment(self) -> None:
        """A few words in place of silence, and nothing but sound: to the rules and on the page nothing was said, and what the caller said before still
        answers his last line."""
        line, sound = await in_time.kept_moment(self)
        if sound:
            self.moment_at = self.clock()
            self.trace.note("say", line=teller.heard(line))
            await self.transport.send_audio(sound)
            self.sounds_until = max(self.sounds_until, self.clock()) + whole_voice.seconds(sound)

    async def _unsure(self, text: str, pcm: bytes, other_ear: Any, hears: bool) -> tuple[str, str] | None:
        """In a loud room, what he asks instead of acting on a yes or a number that may be the music's, and why. After "yes, send it" there may
        be a "no, wait" by now. So the payment tool waits until that is written down, and that waits for this (`second_ear`)."""
        yes = self._sends_it(text) or self._says_what_to_do(text)
        if not yes and not loud.has_a_number(text):
            return None
        if yes and not loud.whole_yes(text):
            return loud.BE_CERTAIN, "it was loud there, and the yes may have been the music's"
        other = None
        async with self.second_ear:
            try:  # Another of Google's models hears the whole recording. What music makes up doesn't come out alike twice.
                other = await asyncio.wait_for(asyncio.to_thread(other_ear, pcm, hears), timeout=SECOND_EAR_SECONDS)
            except Exception as exc:
                log.warning("no second ear: %s", type(exc).__name__)
            until = time.monotonic() + SETTLE_SECONDS
            while yes and self.pcm_buf and time.monotonic() < until:
                await asyncio.sleep(0.05)  # They are saying something now.
        if yes:
            alike = other and (self._sends_it(other) or self._says_what_to_do(other)) and not _TURNS_DOWN.search(other)
            return None if alike or self._said_already(text) else (loud.BE_CERTAIN, "it was loud there, and the yes wasn't heard alike twice")
        if other is None or loud.same_numbers(text, other):  # Without a second ear the first one counts. He reads every amount back.
            return None
        self._not_read_out()  # "No, make it 15."
        return loud.WHICH_NUMBER, "it was loud there, and the number wasn't heard alike twice"

    def _not_read_out(self) -> None:
        """They may want something else by now. A yes counts only once he has read it out again."""
        if self.policy.prepared:
            self.policy.readback_played = False
            self.policy.mark_readback_played(cut=True)

    def _said_already(self, text: str) -> bool:
        """One more yes, or a "thank you", while he acts on their yes. As something more that they had said it stopped the first one, and it was too
        early itself for the read-back that came of that."""
        return self.has_a_yes and not self.speaking and bool(_A_YES.fullmatch(text) or self._sends_it(text))

    def _sends_it(self, text: str) -> bool:
        """What the money rules would take for a yes to what he has read back. "I do" and "let's go" are in every other song."""
        return self.policy.readback_played and self.policy._clear_yes(hearing.clean(text))  # They get "Y-yes" as "yes".

    def _says_what_to_do(self, text: str) -> bool:
        """"Tell me in a few words what to do." "Send 50 USDT to Maria." That's the yes he asked for, if it is what he has read out."""
        asked = self.line.strip() == loud.BE_CERTAIN and loud.whole_yes(text) and not _AMOUNT_WORD.search(text)  # "Send all of it" is another amount.
        return asked and not self._sends_it(text) and self._sends_it(f"Yes, {text}")

    async def _ask_again(self, line: str, why: str, noisy: bool = True) -> None:
        """He says so once, and the page offers typing for as long as he can't make it out."""
        await self.transport.send_event({"type": "lost", "noisy": noisy})
        for_the_yes = line == loud.BE_CERTAIN
        if line := self.unheard.again(line):
            self._because("a fixed line", why)
            await self._say_fixed(line, for_the_yes)
        elif not self.turn_lock.locked():
            await self._state("listening")

    async def _still_his_turn(self, text: str, left: float, how: loud.How, whole: str = "", since: float = math.inf) -> bool:
        """Whether what was said over him leaves him the floor: a noise, his own voice, "mhm", or a yes before he has read it all."""
        reading_back = self.policy.prepared and not self.policy.readback_played
        # With a transfer waiting, no word of his own is the caller's yes, or his "Shall I send it?" would send it.
        # A "no" or "wait" always stops him, even if he has just said the word himself. Not in a scrap of sound: that may be he.
        sure = not how.aside and (not self.policy.prepared or _TURNS_DOWN.search(text))
        own = text if sure else " ".join(text.split()[_his_words(text, _just_said(self.voiced, left), least=1):])
        at_the_end = left <= NEARLY_DONE_SECONDS
        # "That's right." But "250 balboas, that's right" says that of the balboas, and those are taken off as his.
        clear = not (how.aside or how.noisy) and own == (whole or text) and self.policy._clear_yes(hearing.clean(own))
        over_him = self.speaking or left > 0  # If he has finished before this was written down, the page went on without an answer.
        if self._said_already(text):
            await self._carry_on(how, "a yes that he has")
        elif self.thinking:  # So far he has only asked them for a moment, and to that a yes is an "okay".
            words, okay = re.search(r"\w", own), _NOTHING_NEW.fullmatch(own) or _ARE_YOU_THERE.fullmatch(own)
            if words and (_TURNS_DOWN.search(own) or not how.aside and (not okay or self._answers_him(own))):
                return False
            await self._carry_on(how, "listening" if words else "a noise", forget=True)
        elif self.policy.prepared and at_the_end and _A_YES.fullmatch(text) and (over_him and (how.noisy or not self.speaking) or how.aside or own != text):
            # No money is sent on that. It may be a song's "yeah", or his own "Shall I send it?". Once he has finished, he asks.
            await self._carry_on(how, "something like a yes")
            self._ask_whether_yes(how.noisy)
        elif not re.search(r"\w", own):
            await self._carry_on(how, "a noise")
        elif reading_back and (_A_YES.fullmatch(text) or _LISTENING.fullmatch(text) or clear):
            # The yes counts once he has said it all. Only one said over his last words is kept till then.
            await self._carry_on(how, "a yes over the read-back", own if at_the_end and (_A_YES.fullmatch(own) or clear) else "")
        elif (self.speaking or not at_the_end) and (_LISTENING.fullmatch(text) or _A_YES.fullmatch(text)):
            # A yes near the end of his question is an answer, once he has asked it. So is one to what he had read out before this line.
            answers = at_the_end or since >= self.read_out_at and self._sends_it(text) and not (how.noisy or how.aside)
            await self._carry_on(how, "listening", text if answers and _A_YES.fullmatch(text) and not self._agrees_to_type(text) else "")
        elif (self.kept_yes or how.kept) and how.aside and not _TURNS_DOWN.search(own):
            # A yes of theirs waits until he has finished. "Leave it." after it may take it back, and it may be a syllable of his own. So he
            # goes on, that yes doesn't count any more, and he asks for it once he has finished.
            self.kept_yes = False
            await self._carry_on(how, "something after a yes", forget=True)
            self._ask_whether_yes(how.noisy)
        elif self.kept_yes or how.kept:
            return False
        elif _ARE_YOU_THERE.fullmatch(text):  # On a weak line he is silent for a while. "Hello?" threw the rest of his line away.
            await self._carry_on(how, "are you there")
        elif how.aside and not _TURNS_DOWN.search(own) and not (at_the_end and _A_YES.fullmatch(own)):
            await self._carry_on(how, "a scrap of sound")  # A syllable of his own is written down as any word at all: "Hello.", "$100."
        else:
            return False
        return True

    def _ask_whether_yes(self, noisy: bool) -> None:
        """Now, or when he has finished."""
        if self.turn_lock.locked():
            self.maybe_yes = self.turn_index
        else:
            self._start(self._ask_again(loud.BE_CERTAIN, "something like a yes was heard over his last words", noisy))

    async def _carry_on(self, how: loud.How, why: str, kept: str = "", forget: bool = False) -> None:
        """Nobody took the floor, so he goes on where he stopped. On a live call from a phone on 2026-12-20 his own voice
        cut him off, and he hardly finished a sentence."""
        self.kept_yes = self.kept_yes or bool(kept)
        self.trace.note("carry_on", why=why)
        self.log.add(self.call_id, "carry_on", {"turn": self.turn_index, "why": why})
        await self.transport.send_event({"type": "carry_on", "nobody": why == "a noise", "yes": kept, **({"forget": True} if forget else {}), **({"k": how.k} if how.k else {})})
        await self._state("thinking" if self.thinking else "speaking" if self.speaking or self.answering else "listening")

    async def _no_words(self, noisy: bool) -> None:
        """A door, a fan, a television. He asks once, in case it was the caller, and never talks over a read-back they heard, or over them."""
        if self.said_misheard or self.policy.readback_played or self.turn_lock.locked() or self.they_speak():
            if not self.turn_lock.locked():
                await self._state("listening")
            return
        self.said_misheard = True
        await self._ask_again(loud.COME_CLOSER if noisy else MISHEARD, "no words came out of what the microphone took", noisy)

    async def _choose_voice(self) -> None:
        if not self.live:
            return
        try:
            try:
                pcm = await self._greeting_sound()
            except RuntimeError:  # It broke off, maybe. Without a greeting he has no voice on this call, so it's asked for once more.
                pcm = await self._greeting_sound()
        except Exception as exc:
            log.warning("Google greeting failed: %s", type(exc).__name__)
            if backup.gemini_out():
                await self._go_to_backup()
                self.hello = HELLO  # The script answers now.
            return
        if pcm:
            self.google_voice, self._greeting = True, pcm
            self._ask_for_a_place()
            if not self._may_ask:
                self._on_to_the_second()
            if not self._may_ask and self._back_at():
                await self._tell_no_voice()  # Before he starts, or only his first words are heard and nobody knows why.

    async def _greeting_sound(self) -> bytes:
        greeting = speak_stream(teller.heard(self.hello), True, greeting=not self._may_ask, model=self.voice_model, late=LATE_VOICE_SECONDS)
        try:
            return await asyncio.wait_for(asyncio.to_thread(b"".join, greeting), VOICE_TIMEOUT_SECONDS)
        except Refused:
            if not self._on_to_the_second():
                raise
            return await self._greeting_sound()

    def _ask_for_a_place(self) -> None:
        self._may_ask = self._may_ask or limits.tts.admit(self.voice_model, self.call_id)

    def _on_to_the_second(self) -> bool:
        """The first voice has no request left for him, so the second goes on, and stays for this call. False if it can't."""
        second = voices()[-1]
        if self.voice_model == second or backup.gemini_out():
            return False
        if voice_available(second) and limits.tts.admit(second, self.call_id):
            self._may_ask = True
        elif limits.tts.back_at(self.voice_model, new_call=not self._may_ask):
            self._may_ask = False  # No room there either. But what it has made before is still heard, and the first won't be back on this call.
        else:
            return False
        self.voice_model = second
        log.info("turn %s: on to the second voice", self.turn_index)
        return True

    def _back_at(self) -> str:
        """When his voice is back, if all its requests for today are used up. Both voices count anew at the same hour, and one that isn't
        open to us has none."""
        hours = [limits.tts.back_at(model, new_call=not (self._may_ask and model == self.voice_model)) for model in voices() if is_open(model)]
        return hours[0] if all(hours) else ""

    async def _tell_no_voice(self) -> None:
        """His answers go on in writing, and the page says so in one line. It only went quiet before, and looked broken."""
        back = self._back_at()
        if self._no_voice is None or back and not self._no_voice:
            self._no_voice = back
            log.info("turn %s: no voice, %s", self.turn_index, f"back at {back}" if back else "for a moment")
            await self.transport.send_event({"type": "no_voice", "back": back})

    async def _greet(self) -> None:
        async with self.turn_lock:
            self.muted = False
            self.speech_ended_at = self.clock()
            self.latency_armed = True
            self.turn_index += 1
            self.trace.note("turn", by="greeting")
            await self._choose_voice()
            await self._speak_checked(self.hello)
            self.history.append({"role": "assistant", "content": self.hello})
            await self._finish_turn()

    async def _say_fixed(self, line: str, for_the_yes: bool = False) -> None:
        async with self.turn_lock:
            self.muted = False
            self.turn_index += 1
            if not for_the_yes:
                self._not_read_out()  # What they say next is said to this line.
            self.trace.note("turn", by="fixed")
            await self._say_line(line, fixed=True)
            await self._finish_turn()

    async def _agent_turn(self, caller_text: str, record: bool, stopped_at: float | None = None,
                          transcription_ms: float = 0.0, typed_at: float | None = None, said: Said | None = None) -> None:
        async with self.turn_lock:
            if self.closing or said and said not in self.waiting:
                return  # He has answered it by now, together with what was said before it.
            if said:
                self.waiting.remove(said)
            self.kept_yes = False
            yes = self._sends_it(caller_text)
            if yes and (stopped_at or typed_at or self.clock()) < self.read_out_at:
                # From before he had read it all out, so it's no answer to it. It only waited here, and may have been a song's.
                if stopped_at is not None or await self._says_more():
                    await self._state("listening")
                    return
                self._not_read_out()  # What is typed gets an answer: he reads it out again.
            self.has_a_yes, self.typed_at = yes, typed_at or 0.0
            self.muted, stranger, leads = False, False, self.leads
            self.now, self.typed = [caller_text], "" if typed_at is None else caller_text
            (cut_off, same), self.cut_short = self.cut_short, ("", "")
            if same and self.typed and self.typed == cut_off and not yes:
                await self._say_it_again(same)
                return
            filthy, unheard = self._filthy(caller_text), self._unheard(said) if leads else None
            if not filthy:
                self.turn = self._next_turn(said, caller_text) if leads else None
            self.turns_tools = self.turn.tools_from if self.turn else len(self.state.tool_events)
            if record:
                stranger = await self._take_in(caller_text)
                if stranger and self.turn:
                    self._somebody_new(self.turn, caller_text)
            self.turn_index += 1
            self._waits_since(caller_text, stopped_at, transcription_ms)
            if self.moment_at >= self.speech_ended_at:
                self.bridged_turn = self.moment_turn = self.turn_index  # While their words were written down. Once is enough.
            self._steps = []
            if filthy:
                if stranger and leads:
                    lead.forget_them(self)
                await self._mind_your_words(unheard if not stranger else None)
                return
            await self._state("thinking")
            before = list(self.history)
            if self.turn:
                self.thinking = True
                final = await in_time.answer(self, self.turn)
                self.thinking, self.answering = False, True
                caller_text, stopped_at = self.turn.text, None if self.typed_at else stopped_at
            elif (of_money := await currencies.answer(self, caller_text, before)) is not None:
                final = of_money
            elif (of_metal := await metals.answer(self, caller_text, before)) is not None:
                final = of_metal
            elif self.policy.domestic:
                self._because("a fixed line", "the desk sends no dollars inside the United States")
                final = self._note_turn(caller_text, NO_DOMESTIC)
            elif self.policy.objection == "change":
                self._because("a fixed line", "the caller wants to change something, so he asks what")
                final = self._note_turn(caller_text, what_to_change(before, caller_text))
            elif self.live and self.policy.objection == "late":
                self._because("a fixed line", "it was sent already, so it's too late to change")
                final = self._note_turn(caller_text, SWAPPED_ALREADY if self._was_a_swap() else SENT_ALREADY)  # Too late to change.
            elif self.live and stranger:
                self._because("the script", "somebody else has the phone now, and the model still has the last account in its talk")
                final = await self._from_the_script(caller_text, before)  # The model still has the last account in its talk.
            elif self.live and (identity := self._identity_turn(caller_text)):
                if identity.phone:
                    self._because("the script", "code checks the customer ID and the phone's last four itself")
                    final = await self._from_the_script(caller_text, before)
                else:
                    self._because("a fixed line", "a customer ID without the phone's last four")
                    final = self._note_turn(caller_text, ASK_PHONE)
            elif self.live and self._agrees(caller_text):
                self._because("the script", "a clear yes to a read-back the caller has heard is settled by rules")
                final = await self._from_the_script(caller_text, before)  # The rules know a clear yes. The model once missed one.
            else:
                answer = await self._answer(caller_text)
                final = self._with_read_back(caller_text, answer)
                if final != answer:
                    self._replaced("The code", "the answer had to be a whole read-back, or one of the clerk's set lines", answer, final)
                if self.live and not self._just_sent() and (
                    why := "one of the clerk's set lines in the wrong place" if out_of_place(final, before, caller_text)
                    else "it said more than somebody without an ID may hear" if self._too_knowing(final) else ""
                ):
                    was, final = final, await self._from_the_script(caller_text, before)
                    self._replaced("The script", why, was, final)
                if self.live and final.strip() == AFTER_NO and not _TURNS_DOWN.search(caller_text) and not self.policy.prepared:
                    was, final = final, await self._from_the_script(caller_text, before)  # "Just this once." isn't a no either.
                    self._replaced("The script", "the model took it for a no, and it wasn't one", was, final)
            final = currencies.and_the_money(self, metals.and_the_metal(self, final))
            sent = self._just_sent()
            await self._emit_tools()
            passed, wrong = self._checked(final)
            if wrong and self.live and not leads:
                # The model said something untrue, so the caller hears the script's answer to the same words instead.
                was, final = final, (SWAPPED if self._was_a_swap() else SENT_PLAINLY) if sent else await self._from_the_script(caller_text, before)
                await self._stopped(wrong[0], final, was)
                await self._emit_tools()
            if GOODBYE.lower() in final.lower().replace("’", "'") and not _signed_off(caller_text, self.line):
                self._replaced("The code", "it said goodbye, and the caller hadn't", final, WHAT_NEXT)
                final = WHAT_NEXT
                if self.history and self.history[-1].get("role") == "assistant":
                    self.history[-1]["content"] = final
            if stranger and not leads:
                self.history = self.history[len(before) :]  # The note was for the script.
            self.answer_ready_at = self.clock()
            noisy = self.how.noisy and stopped_at is not None
            if not (loud.cant_make_it_out(final, noisy) or noisy and self.unheard.round_again(final, self.policy.stage, caller_text)):
                self.unheard.found()
            elif stopped_at is not None:  # The model couldn't make it out either. What was typed always gets its answer.
                await self.transport.send_event({"type": "lost", "noisy": self.how.noisy})
                final = self.unheard.again(loud.COME_CLOSER if self.how.noisy else final)
            if final:
                await self._speak_checked(final)
            cut = await self._finish_turn() is False
            if cut and self.typed and not yes and not self._may_answer(self.typed, final):
                self.cut_short = (self.typed, final)
            if self.turn:
                self.turn.cut, self.turn.final = cut, final
            if not cut and self.state.warning[1] in final:
                self.state.warning = ((), "")

    @staticmethod
    def _may_answer(typed: str, line: str) -> bool:
        """He has asked for the same words once more, or for something that they may answer again. "No." "No." """
        return line.rstrip().endswith("?") and (bool(_ONCE_MORE.search(line)) or len(typed.split()) <= 4 and not typed.endswith("?"))

    def _unheard(self, said: Said | None) -> lead.Turn | None:
        """What he answered last, if they had begun to speak before a sound of it went out."""
        last = self.turn
        early = last and last.cut and said and said.typed_at is None and said.began_at < self.first_sound_at + BARELY_HEARD_SECONDS
        return last if early else None

    def _next_turn(self, said: Said | None, text: str) -> lead.Turn:
        """What the model has to answer now. Nobody has heard an answer that was cut off before its first sound, so he answers both."""
        last = self._unheard(said)
        self.first_sound_at = math.inf
        if self.waiting and not self.waiting[0].alone:
            self.said_more.set()  # It waited together with this one.
        if last:
            last.text, last.cut, last.added = f"{last.text} {text}", False, last.added + 1
            lead.take_back(self.policy, last)
            lead.weighs(last, text, self.policy._clear_yes(hearing.clean(text)))
            self._answers_what(last.line, last.asked)
            self.history = list(last.before)
            return last
        asked = self.policy.asked.get(len(self.policy.caller_turns), "")
        return lead.Turn(text, list(self.history), line=self.policy.line, asked=asked, tools_from=len(self.state.tool_events))

    async def _say_it_again(self, answer: str) -> None:
        """The same line was tapped while he was answering it, and that cut him off. Nothing new was said, so he says the same once more, from its
        start, and nobody has to think about it."""
        self.turn_index += 1
        self.now = [self.typed]
        self._waits_since(self.typed, None, 0.0)
        self._because("the code", "the same line once more, so he says the same answer")
        await self._speak_checked(answer)
        if await self._finish_turn() is False:
            self.cut_short = (self.typed, answer)

    def _filthy(self, text: str) -> bool:
        return filthy(text, "name" if self.line == MIND_YOUR_WORDS else self.line)  # Right after the warning, a bare "Fuck Munchkin" is still that name.

    async def _mind_your_words(self, unheard: lead.Turn | None = None) -> None:
        """Our own code answers, so it costs no model request. The line isn't kept in the talk the model and the script
        read: the next thing said answers what he asked before. If nobody has heard that yet, he says it now."""
        self.closing = self.warned
        self._because("a fixed line", "the caller's language, for the second time" if self.warned else "the caller's language")
        self.log.add(self.call_id, "manners", {"turn": self.turn_index, "ended": self.warned})
        await self._say_line(RUDE_GOODBYE if self.warned else MIND_YOUR_WORDS, fixed=True)
        if unheard and not self.warned:
            await self._speak_checked(unheard.final)
        cut = await self._finish_turn() is False
        if unheard:
            unheard.cut = cut
        if self.warned:
            self.hung_up.set()
        self.warned = True

    def _because(self, by: str, why: str) -> None:
        self.trace.note("answered", by=by, why=why)

    def _replaced(self, by: str, why: str, was: str, now: str) -> None:
        log.info("turn %s: %s replaced an answer of %d words: %s", self.turn_index, by.lower(), len(was.split()), _rule(why))
        self.trace.note("replaced", by=by, why=why, was=was, now=now)

    def _identity_turn(self, caller_text: str) -> Desk | None:
        """Verify both numbers locally. With only a bare ID, ask for the phone before the model can reuse the ID."""
        if self.policy.verified or self.policy.verify_locked:
            return None
        desk = read_call([*self.history, {"role": "user", "content": caller_text}])
        if desk.told_id and desk.customer and (desk.phone or re.fullmatch(r"\s*(?:CUST-)?\d{4}\W*", caller_text, re.I)):
            return desk
        return None

    def _agrees(self, caller_text: str) -> bool:
        """A clear yes to a read-back they have heard. `confirm_transfer` still decides whether it moves the money."""
        if not (self.policy.prepared and self.policy.readback_played):
            return False
        return read_call([*self.history, {"role": "user", "content": caller_text}]).agrees()

    def _too_knowing(self, answer: str) -> bool:
        """Before the ID he may only say what fits a stranger. The guard stops the plain claims, and says so on the page."""
        if self.policy.verified or self._checked(answer)[1]:
            return False
        return not fits_a_stranger(answer, self.state.caller_turns[self.policy.known_since :])

    def _with_read_back(self, caller_text: str, answer: str) -> str:
        """"It takes about twelve minutes. Shall I send it?" A yes to that wouldn't count, so he reads it back again."""
        prepared = self.policy.prepared
        if not self.live:
            return answer
        # An uncertain transcript isn't a question about the transfer. Don't append a confirmation.
        if re.search(r"\bonly speak English\b", answer, re.I):
            answer = ENGLISH if speaks_another_language(caller_text) or _ASKS_LANGUAGE.search(caller_text) else MISHEARD
        elif not prepared:
            return answer
        elif answer.strip().startswith(MISHEARD) and not extract_numbers(caller_text):
            answer = MISHEARD
        else:
            answer = self._complete_read_back(caller_text, answer)
        if self.history and self.history[-1].get("role") == "assistant" and self.history[-1].get("content") != answer:
            self.history[-1] = {"role": "assistant", "content": answer}
        return answer

    def _complete_read_back(self, caller_text: str, answer: str) -> str:
        prepared = self.policy.prepared
        assert prepared is not None
        before, read_back, after = answer.partition(prepared.readback)
        if read_back and not after.strip():
            return answer
        if answer.strip() in ("", MISHEARD):  # "One ten." at a read-back of $110.
            before = ""
        elif answer.strip() == AFTER_NO and not _TURNS_DOWN.search(caller_text):  # "Maria Gonzalez." isn't a no.
            before = ""
        elif not read_back and not (_ASKS_TO_SEND.search(answer) or RUSHED in answer):
            return answer
        if not read_back and re.match(r"\W*(?:no|nope|stop|cancel|don't|do not|wait|hold on)\b", caller_text, re.IGNORECASE):
            return answer
        rest = [part for part in sentences(before) if not _ASKS_TO_SEND.search(part) and not part.startswith("Please confirm")]
        return " ".join([*rest, prepared.readback])

    async def _answer(self, caller_text: str) -> str:
        """The model's answer; if it fails, the script's. The caller hears one answer either way."""
        for live in (True, False) if self.live else (False,):
            try:
                result = await asyncio.wait_for(
                    asyncio.to_thread(self._run_hermes, caller_text, live), timeout=TURN_TIMEOUT_SECONDS
                )
            except Exception as exc:
                # It may still be running, so it loses the call's tools for good.
                self._replace_agent()
                self.trace.note("failed", what="the model" if live else "the script", error=str(exc)[:300] or type(exc).__name__)
                log.warning("turn %s failed: %s", self.turn_index, str(exc)[:300] or type(exc).__name__)
                if self._just_sent():
                    return self._note_turn(caller_text, SWAPPED_BUT_LATE if self._was_a_swap() else SENT_BUT_LATE)
                # One slow answer costs one answer from the script. No money, or Google down, ends live for this call.
                if live and (backup.failed(exc) or backup.gemini_out()):
                    await self._go_to_backup()
                continue
            if live:
                backup.worked()
            elif self.live:
                self._replace_agent()  # The model answers the next turn again.
            self._because(*(("the model", "nothing in the rules settled it first") if live else
                            ("the script", "the model didn't answer in time") if self.live else ("the script", "the model isn't used on this call")))
            self.history = list(result.get("messages") or self.history)
            return str(result.get("final_response") or "")
        return self._note_turn(caller_text, FAIL_LINE)

    def _just_sent(self) -> bool:
        return any(
            item["name"] == "confirm_transfer" and item["result"].get("allowed")
            for item in self.state.tool_events[self.turns_tools :]
        )

    def _was_a_swap(self) -> bool:
        return (self.policy.confirmed_transfer or {}).get("kind") in SWAPS

    def _note_turn(self, caller_text: str, line: str) -> str:
        self.history += [{"role": "user", "content": caller_text}, {"role": "assistant", "content": line}]
        return line

    def _run_hermes(self, caller_text: str, live: bool, news: str = "") -> dict[str, Any]:
        if lead.FOR_AGENT.get() not in (None, self.agents):
            raise RuntimeError("the turn was given up before it began")
        leads = live and self.leads
        self.state.leading = self.policy.open_prices = leads
        if self.agent is None:
            agents = self.agents
            agent = self._make_agent(live)
            if agents != self.agents:
                raise RuntimeError("the turn was given up while the agent started")
            self.agent = agent
        # Interrupted, Hermes ends the turn after the tool that did it, without another request to Gemini.
        ending = self.state.ending = Ending(self.agent.interrupt) if live else None
        # A question about how coins work brings its reviewed note, for this turn only. Code picks it, not the model.
        notes = explainers.background(caller_text)
        self.agent.ephemeral_system_prompt = f"{SYSTEM_PROMPT}\n\n{notes}" if notes else SYSTEM_PROMPT
        if leads:
            self.agent.ephemeral_system_prompt = lead.prompt(self, caller_text, news)
        result = dict(self.agent.run_conversation(caller_text, conversation_history=(teller.recalls(self.history) if live else list(self.history)) or None))
        if ending and ending.line:
            messages = list(result.get("messages") or [])
            if leads:
                ending.line = ending.line if ending.alone else f"{lead.lead_in(messages)} {ending.line}".lstrip()
            while messages and messages[-1].get("role") == "assistant" and not messages[-1].get("tool_calls"):
                messages.pop()
            messages.append({"role": "assistant", "content": ending.line})
            return {"messages": messages, "final_response": ending.line}
        # Only an answer the model itself finished is spoken. Hermes also writes lines of its own (errors, billing,
        # "max iterations"), and those are for developers.
        if result.get("failed") or not str(result.get("turn_exit_reason")).startswith("text_response"):
            raise RuntimeError(str(result.get("error") or result.get("turn_exit_reason"))[:500])
        return result

    async def _emit_tools(self) -> None:
        events = self.state.tool_events[self._tools_sent :]
        self._tools_sent = len(self.state.tool_events)
        for item in events:
            name = item["name"]
            result = item["result"]
            step = (name, item.get("args"), result.get("allowed"), result.get("reason"))
            again, self._steps = step in self._steps, [*self._steps, step]
            self.log.add(
                self.call_id,
                "tool",
                {
                    "name": name,
                    "args": redact_value(item.get("args") or {}),
                    "result": result,
                    "operator_note": self.policy.operator_note(),
                },
            )
            if again or result.get("quiet"):
                continue  # The model did it and was stopped, and the script did it again: one step to the caller.
            if item.get("switched"):
                await self.transport.send_event({"type": "stage", "stage": "verification"})  # The page puts the last account away.
            quote_id = result.get("quote_id") if result.get("allowed") and name in ("get_quote", "prepare_transfer") else None
            if name == "prepare_transfer" and quote_id not in (None, self._quote_shown):  # "Panama, or Colombia? Panama then." The card still said Colombia.
                await self.transport.send_event(shown.step("get_quote", {"allowed": True, **(self.policy.payments.get_quote(quote_id) or {})}))
            self._quote_shown = quote_id or self._quote_shown
            await self.transport.send_event(shown.step(name, result))
            if item.get("dropped"):
                await self.transport.send_event({"type": "dropped"})  # A price from before the ID. He looks it up again.
            await self.transport.send_event({"type": "stage", "stage": self.policy.stage})

    async def _from_the_script(self, caller_text: str, before: list[dict[str, Any]]) -> str:
        self._replace_agent()
        self.history = before
        if (of_money := await currencies.answer(self, caller_text, before)) is not None:
            return self._note_turn(caller_text, of_money)
        if (of_metal := await metals.answer(self, caller_text, before)) is not None:
            return self._note_turn(caller_text, of_metal)
        try:
            result = await asyncio.wait_for(
                asyncio.to_thread(self._run_hermes, caller_text, False), timeout=TURN_TIMEOUT_SECONDS
            )
            self.history = list(result.get("messages") or self.history)
            return str(result.get("final_response") or FIXED_LINE)
        except Exception as exc:
            self.trace.note("failed", what="the script", error=type(exc).__name__)
            log.warning("the script failed too: %s", type(exc).__name__)
            if self._just_sent():
                return self._note_turn(caller_text, SWAPPED_BUT_LATE if self._was_a_swap() else SENT_BUT_LATE)
            return self._note_turn(caller_text, FIXED_LINE)
        finally:
            self._replace_agent()  # The model answers the next turn again.

    async def _stopped(self, why: str, line: str, was: str) -> None:
        self._replaced("The guard", why, was, line)
        if self.history and self.history[-1].get("role") == "assistant":
            self.history[-1] = {"role": "assistant", "content": line}  # So he doesn't think he said it.
        await self.transport.send_event({"type": "stopped", "text": shown.words(teller.heard(line)), "why": shown.stop(why)})

    def _checked(self, text: str) -> tuple[list[str], tuple[str, str] | None]:
        if self.leads:
            return lead_guard.checked(self.state, text, ours=lead.sent_plainly(self))
        self.guard.new_turn()
        passed, wrong = self.guard.say(re.sub(r"(?<!\w)[*_]+|[*_]+(?!\w)", "", text).strip())  # "*Verified*, Alex."
        if not wrong:
            more, wrong = self.guard.end()
            passed = [*passed, *more]
        if not wrong and any(echoes_prompt(sentence) for sentence in passed):
            wrong = ("read out its own workings", FIXED_LINE)
        return passed, wrong or metals.wrong_claim(self.state, passed) or currencies.wrong_claim(self.state, passed)

    async def _speak_checked(self, text: str) -> None:
        passed, wrong = self._checked(text)
        if wrong:
            line = wrong[1] or FIXED_LINE
            await self._stopped(wrong[0], line, text)
            passed = [line]
        if len(passed) > MOST_SENTENCES:  # What he asks stays whole: the last sentence, or all of a read-back and his warnings before it.
            asks = next((at for at, line in enumerate(passed) if line.startswith("Please confirm")), len(passed) - 1)
            ready = next((item["result"] for item in reversed(self.state.tool_events) if item["name"] == "prepare_transfer"), {})
            while asks and passed[asks - 1] in f"{ready.get('heads_up')} {ready.get('readback')} {self.state.warning[1]}":
                asks -= 1
            passed = [*passed[: max(1, MOST_SENTENCES - len(passed) + asks)], *passed[asks:]]
        passed = passed or [FAIL_LINE]
        for line in [" ".join(passed)] if self.google_voice else teller.together(passed):
            if self.muted:
                break
            await self._say_line(line, fixed=bool(wrong))
        self.guard.new_turn()

    async def _say_line(self, sentence: str, fixed: bool) -> None:
        if not sentence or self.muted:
            return
        only_heard = False
        if self.leads and self.thinking:  # His "one moment" mustn't be late itself.
            sentence, only_heard = await in_time.kept_like(self, sentence)
        self.answering = self.leads and not self.thinking
        self.line_at = self.clock()
        goes_on = self.line_turn == self.turn_index
        self.line = f"{self.line} {sentence}" if goes_on else sentence
        self.line_turn = self.turn_index
        self.policy.record_agent_speech(sentence)
        sentence = teller.heard(sentence)  # From here on it's only heard and read. The rules have what they know.
        self._voiced = f"{self._voiced} {sentence}" if goes_on else sentence
        self.unsaid = sentence
        self.trace.note("say", line=sentence)
        self.log.add(self.call_id, "turn", {"role": "agent", "text": redact(sentence)})
        if not only_heard:  # The page takes a line on the screen for an answer, and no longer tells whoever said yes and hangs up that it may have been sent.
            await self.transport.send_event({"type": "agent", "text": shown.words(sentence), "fixed": fixed})
        await self._state("speaking")
        if self.google_voice and self.live and self.sound and (await self._aloud(sentence) or self.leads and self.thinking):
            return
        if not self.muted:
            if self.live and self.sound:
                await self._tell_no_voice()
            self._text_only = True
            self.speaking = True
            await self._report_latency()
            if (stuck := await in_time.read_it(self)) and not self.muted:
                await self.transport.send_audio(stuck)
            await self.transport.send_event({"type": "voice", "text": shown.words(self.unsaid)})

    def _new_line(self, sentence: str) -> whole_voice.Voice:
        self._ask_for_a_place()
        asked = itertools.count()  # The second time it's for the rest of the line, and that has to be the same voice.
        late = in_time.late_voice(self)
        return whole_voice.Voice(
            sentences(sentence),
            lambda line: speak_stream(line, True, kept_only=not self._may_ask, model=self.voice_model, begun=next(asked) > 0, late=late),
            VOICE_TIMEOUT_SECONDS,
            in_time.for_the_voice(self, whole_voice.FIRST_SOUND_SECONDS),
        )

    async def _aloud(self, sentence: str) -> bool:
        """Until he has said it or is cut off. A piece can take a second or more to be made, and the next answer waited for it."""
        self.cut.clear()
        speaking, cut = asyncio.create_task(self._speak_live(sentence)), asyncio.create_task(self.cut.wait())
        try:
            await asyncio.wait({speaking, cut}, return_when=asyncio.FIRST_COMPLETED)
            return not speaking.done() or speaking.result()
        finally:
            cut.cancel()
            if not speaking.done():
                speaking.cancel()
                await asyncio.wait({speaking})

    async def _speak_live(self, sentence: str) -> bool:
        """After the greeting, what is missing of a line that failed is shown and never replayed."""
        sounded = False
        pieces = None
        self.silent_yet = True
        try:
            greeting, self._greeting = self._greeting, b""
            if greeting and sentence == teller.heard(self.hello):
                pieces = whole_voice.Voice([sentence], lambda _: iter([greeting]), VOICE_TIMEOUT_SECONDS)
            else:
                pieces = self._new_line(sentence)
            while not self.muted:
                try:
                    pcm = await (pieces.next() if sounded else self._first_piece(pieces))
                except Refused:
                    if sounded or not self._on_to_the_second():
                        raise
                    pieces = self._new_line(sentence)
                    continue
                if pcm is None:
                    break
                if self.muted:
                    break
                self._text_only = self.silent_yet = False
                sounded = True
                self.speaking = True
                await self._report_latency()
                await self.transport.send_audio(pcm)
                self.sounds_until = max(self.sounds_until, self.clock()) + whole_voice.seconds(pcm)
        except Exception as exc:
            log.warning("voice failed: %s", type(exc).__name__)
            self.stuck = not isinstance(exc, Refused)  # Without a request left the page says when he is back.
            if pieces:
                self.unsaid = pieces.unsaid
            if backup.gemini_out():
                await self._go_to_backup()
            return False
        finally:
            self.silent_yet = False
            if pieces and pieces.broke_off:
                self.trace.note("failed", what="his voice", error=f"it broke off after {pieces.broke_off} s, and he said the rest again")
            with contextlib.suppress(ValueError, AttributeError):  # Still making a piece after a timeout.
                pieces.close()  # Cut off: the next line doesn't wait for the rest of this one.
        return (sounded and self.sound) or self.muted

    async def _first_piece(self, pieces: whole_voice.Voice) -> bytes | None:
        """His answer is ready, and his voice isn't. He asks them for a moment if he hasn't yet."""
        first = asyncio.create_task(pieces.next())
        try:
            if self.leads and self.latency_armed and not self.thinking and self.bridged_turn != self.turn_index:
                await asyncio.wait({first}, timeout=in_time.until_a_moment(self))
                if not first.done() and not self.muted:
                    self.bridged_turn = self.turn_index
                    if sound := (await in_time.kept_moment(self, in_time.SHORT))[1]:
                        await self.transport.send_audio(sound)
            return await first
        finally:
            first.cancel()

    async def _report_latency(self) -> None:
        if not self.thinking:  # Then it's his answer, and not a "one moment".
            self.first_sound_at, self.now = min(self.first_sound_at, self.clock()), []
        if self.latency_armed and self.speech_ended_at is not None:
            now = self.clock()
            latency_ms = round((now - self.speech_ended_at) * 1000, 1)
            self.latency_armed = False
            payload = {"turn": self.turn_index, "latency_ms": latency_ms}
            self.trace.note("latency", ms=latency_ms)
            self.log.add(self.call_id, "latency", payload)
            if latency_ms > 3000 and self.answer_ready_at is not None and self.taken_up_at is not None:
                output = "text_fallback_ms" if self._text_only else "first_audio_ms"
                self.log.add(self.call_id, "timing", {
                    "turn": self.turn_index,
                    "transcription_ms": self.transcription_ms,
                    "agent_ms": round((self.answer_ready_at - self.taken_up_at) * 1000, 1),
                    output: round((now - self.answer_ready_at) * 1000, 1),
                })

    async def _finish_turn(self) -> bool:
        """Whether they have heard it to its end."""
        self.trace.note("turn_end")
        self.has_a_yes = False
        read_out = self.policy.readback_played
        self.awaiting_played = True
        self.played.clear()  # Before the browser is told, or a quick "played" would be lost.
        await self.transport.send_event({"type": "turn", "n": self.turn_index})
        await self.transport.send_event({"type": "stage", "stage": self.policy.stage})
        if not self.muted and not await self._until_played():  # Cut off already: the browser has nothing left to play, and won't say it played it.
            self.muted = True
        heard = not self.muted
        self.awaiting_played = False
        if self.policy.prepared:
            self.policy.mark_readback_played(cut=not heard)
        self.speaking = self.answering = False
        self.muted = False
        if self.policy.readback_played and not read_out:
            self.read_out_at = self.heard_out_at
        if self.maybe_yes == self.turn_index and heard and self.policy.prepared:
            self._start(self._ask_again(loud.BE_CERTAIN, "something like a yes was heard over his last words", noisy=False))
        await self._state("listening")
        if heard and self.leads:
            lead.mind_the_silence(self)
        return heard

    async def _until_played(self) -> bool:
        """Whether the page has played it to the end. On a weak line it doesn't have all of it yet, and that time isn't counted."""
        waited = 0
        while waited < PLAYED_SECONDS:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.played.wait(), timeout=1.0)
                return True
            waited += not getattr(self.transport, "behind", False)
        return False

    async def _barge_in(self) -> None:
        again, self.muted = self.muted, not self.thinking  # While he thinks only his "one moment" is cut off. His answer is still to come.
        self.speaking = self.kept_yes = False
        self.sounds_until = 0.0  # The page lets go of all that it still had to play.
        self.played.set()
        self.cut.set()
        if self.policy.prepared and not self.policy.readback_played:
            self.policy.mark_readback_played(cut=True)
        await self.transport.flush()
        if not again:
            self.trace.note("cut")
            self.log.add(self.call_id, "barge_in", {"turn": self.turn_index})
        await self._state("thinking" if self.thinking else "listening")

    async def _state(self, state: str) -> None:
        read_out = bool(self.policy.prepared and self.policy.readback_played)
        if read_out != self.told_read_out:  # The page can't know it: he is silent as well after a read-back that was cut off.
            self.told_read_out = read_out
            await self.transport.send_event({"type": "read_out", "heard": read_out})
        await self.transport.send_event({"type": "state", "state": state})
