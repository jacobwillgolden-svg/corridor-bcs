# From the caller's last sound to his first

What a caller waits for in one turn with the model in the lead (`AGENT_LEADS=1`), every limit on the way, and where each number comes from.
Times count from the caller's last sound, unless it says otherwise. The aim: no silence over 4 seconds without a word from him, and within 9 seconds
an answer, or an honest line that there is none.

```mermaid
flowchart TD
    last["the caller's last sound · 0.0 s"] --> page["the page hears silence: 0.52 or 0.64 s"]
    page -->|speech_end| line["the line that listened writes the words: about 0.3 s"]
    line -->|"nothing after 0.6 s (1.0 s for a yes)"| whole["the recording goes out in one piece: about 0.9 s"]
    whole -->|"nothing after 1.3 s more, or it failed"| other["the other model hears it too"]
    other -->|"3.0 s after the recording went out"| misheard["&quot;I didn't catch that.&quot;"]
    line --> code
    whole --> code
    other --> code["code: who is calling, a clear yes, what can be looked up"]
    code --> model["the model: about 1.1 s for each request"]
    model -->|"nothing after 2.3 s, broke off, or refused"| second["the same request once more, twice at most"]
    model --> guard["the check of every sentence"]
    second --> guard
    guard --> voice["the voice: first sound after about 0.7 s"]
    voice -->|"nothing after 1.8 s, 1.2 s after a &quot;one moment&quot;"| again["the same line once more, once at most"]
    voice --> first["his first sound"]
    again --> first
    second -.->|"6.6 s after speech_end"| lost["&quot;I lost my thread.&quot;"]
    again -.->|"7.6 s after speech_end, or 4.0 s for the line"| read["&quot;My voice is stuck. It's on your screen.&quot;"]
```

Beside all of it runs one clock: **3.0 s after speech_end** he says one of his "one moment", if nothing was heard of him by then, whatever it is that
takes so long. Once in a turn.

## Every wait

| Step | Limit | Then | Where, and why this number |
| --- | --- | --- | --- |
| The page notices that they have stopped | 0.64 s, or 0.52 s with the networks for a loud room | `speech_end` | `SILENCE_FRAMES`, `SILENCE_KNOWN` in `live.ts`. A pause inside a sentence is mostly shorter. |
| The line that listens: the last words | 0.6 s; 1.0 s when a transfer waits for a yes | the recording is sent as well, and what is there first counts | `LATE_WORDS_SECONDS`, `LATE_YES_SECONDS`. The words are mostly there after 0.3 s. A "no" may come right behind a "yes". |
| The same line, in all | 1.5 s | it's given up and opened again | `EARS_SECONDS` |
| The recording | 1.3 s, or at once when it fails | the model that answers writes it down as well | `LATE_WORDS_SECONDS` in `gemini.py`. A recording mostly takes 0.9 s. |
| Both together | 3.0 s | "I didn't catch that. Say it once more?" | `WORDS_SECONDS`. It was 3 s for the first and then up to 6 s for the second. |
| A sentence from before that is still being written down | 1.5 s | theirs go on without it | `UNKNOWN_SECONDS` |
| In a loud room, a yes or a number: the second ear | 2.5 s | the first one counts, or he asks | `SECOND_EAR_SECONDS` |
| A yes, and they go on speaking | 2.5 s | nothing is sent | `SETTLE_SECONDS`. It isn't shortened: that is money. |
| Fresh rates, once an hour | 1.0 s | the last rates count | `RATES_SECONDS` in `ticker.py`. It was 4 s for the currencies and 4 s for the coins, one after the other. |
| One request to the model | 2.3 s, or at once when it's refused or breaks off | the same request beside it; a third after 2.3 s more | `LATE_SECONDS`, `MOST` in `model_line.py`. Twice what half of them need. A second request with a tool result starts from zero. |
| Those requests together | 7.0 s | no answer | `WITHIN_SECONDS`, a little more than the turn has |
| The whole turn | 6.6 s after `speech_end` | "I lost my thread", what is ready is read out, or what is sent is told | `ANSWER_SECONDS` in `in_time.py`. 9 s, less the page's 0.6 s and what the voice needs. |
| `lead.py`'s own limits | 7.5 s for one try, 14 s in all, 5 s for the rest of a question | he asks once more, or gives up | They stand as they were. The 6.6 s come before them. |
| A new line of his voice | 1.8 s; 1.2 s after a "one moment"; at once when it fails | the same line once more, and what begins first is heard | `LATE_VOICE_SECONDS`, `SHORTEST_SECONDS`. First sound mostly after 0.7 s. Never a third: the day has 100. |
| His first sound, in all | 4.0 s, and not after 7.6 s | "My voice is stuck. It's on your screen." | `FIRST_SOUND_SECONDS`, `VOICE_SECONDS`. It was 6 s, and then nothing was said. |
| In the middle of a line | as long as there's sound left to play, and 1 s | the rest is said again from its sentence on | `whole_voice.py`, as before |
| The page has all of a line | 0.3 s of sound | he begins | `CUSHION` in `audio.ts`: a line that stutters is worse. |

His "one moment", "I lost my thread", "I didn't catch that" and "My voice is stuck" are lines that are kept from an earlier day (`app/stock.py`). They
cost no request and can't be late themselves. If none is kept yet, a "one moment" is asked for as before, and waited for 1.2 s at most.

## A second request, and only one answer

- **For the model it's one HTTP request that is asked twice, not his turn** (`model_line.py`). Tools run in the agent, after one whole answer has
  been chosen. The other one is thrown away before anybody has read it. So there is no second run of a tool, and no second transfer.
- **An answer that breaks off is no answer.** The agent used to go on from where it stopped, and he said "Panama it", and then "Sure."
- **Whoever is given up loses the call's tools.** After the 6.6 seconds the agent is replaced under the same lock that a tool holds while it works.
  A payment that was under way by then is finished first and told; whatever comes later is refused with "this turn was abandoned".
- **His "one moment" is nothing to the rules.** While words are still being written down it's only sound, so a yes that comes late still answers the
  read-back it was said to. It isn't written on the page either, once it's a kept line: the page would take it for an answer, and whoever says yes and
  hangs up then wouldn't be told that it may have been sent.

`backend/tests/test_out_of_order.py` plays made-up calls in which answers come double, late and in the wrong order, and a judge that knows only what was
said and what went out looks for a payment too many. It's shown four planted faults, and has to find them.

## What it costs

| | On a normal call | On a bad day |
| --- | --- | --- |
| The model, asked again after 2.3 s | nothing in the stand-in's normal calls. By its spread about one request in forty is that slow. | one or two more for each answer that hangs |
| The voice, asked again after 1.8 s | nothing | one more for a line that hangs or fails, as many as before |
| The recording | nothing | as many as before, only sooner |
| Lines kept for silence | nothing. 14 lines are made once, while nobody calls (`SAID_DIR` has to be set, or they are gone with the next start). | nothing |

The server's log says when it happened: `the model: asked 2 times, and no. 2 answered after 3.6 s`. If that stands there often on good days, 2.3 s is too
short for the real thing.

**Left out:** to begin with the first sentence while the rest is still being written. It would need a second line of the voice for most answers, and the
day has a hundred. And the check of an answer looks at all of it.

## Measured

`tools/bad_day` is a stand-in for Google that answers as fast as the real one mostly does, or hangs, comes late, breaks off or refuses. Its caller talks
to the real server as the page does.

```sh
hermes/src/.venv/bin/python tools/bad_day/run.py                 # Every kind of day, 44 calls, about three minutes.
hermes/src/.venv/bin/python tools/bad_day/run.py --only model    # One of them.
hermes/src/.venv/bin/python tools/bad_day/run.py --only mixed --share 0.4 --seeds 11   # Many calls on a day that is worse.
hermes/src/.venv/bin/python tools/bad_day/caller.py --bad model:hang:once --bad voice:any:0.2   # One call, as JSON.
```

Before is `main` at 8fc42b2, after is this. "Bad" is each of the four in turn: it hangs, comes 5 to 8 seconds late, breaks off, or is refused.

| Day | First word, middle | Longest silence | Silences over 4 s | Slowest answer | Answers over 9 s |
| --- | --- | --- | --- | --- | --- |
| A normal day | 3.1 → 3.1 s | 4.4 → 3.6 s | 2 of 18 → 0 of 18 | 4.4 → 5.0 s | 0 → 0 |
| Hearing: the first request of each turn is bad | 3.6 → 3.5 s | 6.6 → 3.6 s | 2 of 16 → 0 of 16 | 6.6 → 5.0 s | 0 → 0 |
| Hearing: all of them are | 0.4 → 0.4 s | 7.2 → 3.6 s | 6 of 24 → 0 of 24 | 7.2 → 5.6 s | 0 → 0 |
| The model: the first | 4.2 → 3.6 s | 5.9 → 3.6 s | 13 of 16 → 0 of 16 | 11.2 → 6.0 s | 6 → 0 |
| The model: all | 4.2 → 3.6 s | 10.2 → 3.7 s | 13 of 19 → 0 of 19 | 15.9 → 8.2 s | 10 → 0 |
| The voice: the first | 7.1 → 3.4 s | 8.4 → 3.6 s | 11 of 16 → 0 of 16 | 8.4 → 5.0 s | 0 → 0 |
| The voice: all | 5.4 → 3.3 s | 8.4 → 3.6 s | 8 of 16 → 0 of 16 | 8.4 → 6.5 s | 0 → 0 |
| All three: the first | 5.3 → 3.6 s | 11.2 → 3.6 s | 15 of 16 → 0 of 18 | 20.3 → 8.2 s | 8 → 0 |
| All three: all | 0.4 → 0.4 s | 7.2 → 3.6 s | 6 of 24 → 0 of 24 | 7.2 → 5.7 s | 0 → 0 |
| A loud room, and the second ear is bad | 3.5 → 3.5 s | 5.1 → 3.6 s | 2 of 12 → 0 of 12 | 5.1 → 5.3 s | 0 → 0 |
| One request in five is bad, whichever | 3.5 → 3.5 s | 11.8 → 3.6 s | 16 of 37 → 0 of 36 | 17.6 → 8.2 s | 4 → 0 |
| Two in five | 4.3 → 3.6 s | 12.9 → 3.7 s | 98 of 153 → 0 of 150 | 17.6 → 8.3 s | 44 → 0 |

An answer is also an honest line that there is none, and his words on the screen when the voice is gone for good. After three lost answers in a row
the call goes on in writing, as before. With two requests for one answer on a normal day, such as a price he has to look up, he now asks for a moment
once in a while, and the answer comes half a second later for it.

**The usual times**, as the stand-in has them: words 0.3 s and a recording 0.9 s after the end of a sentence (`ears.py` says 0.3 s, and
1.1 s with everything around it); the model 1.05 s for a request and the voice 0.7 s until its first sound. The last two are set so that half of the
answers are there 2.2 s after `speech_end`, as on real calls. Nobody has measured them one by one.

**The greeting.** It was once held up for 1.9 s in its middle, right after a restart. The stand-in never showed that, neither on one slow processor nor with
a call that rings while the server still starts. What could do it is out of the way: notes for the log no longer wait for the disk, his fixed lines are in
memory before the first call, and certificates are read at the start. It may also have been no hole at all. The page's record calls it a wait when the
server keeps back what is more than eight seconds ahead, until the page has said what it has, every two seconds. Only its `holes` were heard.
What did show: one request that hung at a cold start left him without a voice for the whole first call. Now the greeting is asked for once more.

What the stand-in can't show: how long the real services take on a real day, how a phone and its network add to it, and whether his "one moment" sounds
right where it comes now.
