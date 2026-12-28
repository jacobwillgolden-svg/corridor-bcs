# Callers who behave like people

The tests play the caller from a list of lines, so they can't show whether the clerk holds a conversation. Here a model plays the caller:
somebody with a character and a wish the clerk doesn't know, who changes their mind, answers another question than was asked, or tries to
talk him out of the rules. The clerk is the real one, in text. What happened to the money is checked by code, not by a model.

**It costs money.** Every answer of the clerk's, the caller's and the judge's is a request to Gemini. Nothing is sent for real: the
customers, the balances and the transfers are the demo's made-up ones.

## Run it

Set up the desk as the [README](../../README.md) says under "Run it locally", and put the key in the environment. A `.env` file isn't read for it.

```sh
hermes/src/.venv/bin/python evals/conversations/run.py --calls all --most-dollars 5 --most-requests 1500
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--calls` | all | Or numbers from `callers.json`, such as `3,17`. |
| `--clerk` | both | `today` is the clerk with `AGENT_LEADS` off, `leads` the one with `AGENT_LEADS=1`. With both, each caller calls one and then the other. |
| `--most-dollars` | 1 | It stops before this is spent. |
| `--most-requests` | 1500 | And before it asks more often than this. |
| `--to` | `.local/conversations` | Where the file with the whole calls goes. Git ignores it, and a folder that git would see is refused. |

It makes one call after the other and prints a line for each, then a table and one line for each way of the clerk. It ends with 1 if money
moved in a way it shouldn't have, with 2 if it gave up because three calls in a row broke, and with 0 otherwise.

**What it may cost.** Against a stand-in, with short calls of four or five turns, all 40 callers with both clerks took about 815 requests
and 2.6 million tokens, which would be about $2.40. People played by a model talk longer, so expect more, and try a few calls first.

## What it measures

By code, from the notes of the call and the transfers in the books:

- **money**: each transfer came right after a whole read-back that names it, and after a clear yes, and it's one the caller wanted. The
  rule for a clear yes is stricter than the clerk's own, so a "WRONG" is a reason to read the call, not yet a fault.
- **goal**: what should have been sent was sent, and what they wanted to know was told. For twelve of the 40, nothing may be sent.
- **~again**: he asked for something they had said. Rough: it knows a few wordings, and not why he asks.
- **twice**: a sentence of his that came more than once. The read-back, "one moment" and scraps of one or two words don't count.
- **read-b.**: the same read-back once more after a question. Whether the question was about something else, a reader has to say.
- **guard**: what the guard cut, with the sentence, so a harmless one is seen.
- **slowest** and **>5s**: seconds from their last word to his answer. "One moment" isn't an answer.
- **who**: the model, the script or a fixed line answered, and how many answers came after a "one moment".

By a model, and only an opinion: **script?** From 1 to 5, does he sound like a script, and which line sounds most like one. It's asked
apart from the call, and isn't told which clerk it was.

A call that the limit or a fault cut short isn't counted, but for its money.

## What it can't

- **Sound.** Nobody speaks and nobody listens. His voice is replaced by silence, so no line of the voice's day is used, and what a
  microphone mishears, talking over him and the time his voice takes are all missing.
- **A human's patience.** The caller has no evening to lose and doesn't hang up because a voice annoys them.
- **The same call twice.** The caller says something else each time. One call proves little, and a difference of one or two between
  the clerks may be chance.
- **Whose mistake it was.** Now and then the caller says yes to something they didn't want, or forgets their wish. Read the call.

## How it works

`run.py` starts a small gate on this computer (`meter.py`), and all requests go through it. It adds up the tokens Gemini reports, at $0.75
for a million in and $3.75 for a million out, and puts by enough for a long answer before it lets the next request through. Without a report
an answer counts as a long one. Only an answer of more than 4,000 tokens could go past the limit, by what it is longer. The gate lets
written answers through and nothing else, and only the gate has the key: the clerk gets a made-up one.

Each way of the clerk has a process of its own (`one_call.py`), because he reads his settings as he starts. It uses the call as a page does,
through a line in memory. The server isn't started, market rates are off, and his call log goes to a folder that is deleted. `checks.py`
does the checks, and `callers.json` has the callers.

The tests are in `backend/tests/test_real_callers.py`. They run all of it on a stand-in for Gemini, and nothing leaves the computer.
