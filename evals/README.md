# How good are his conversations?

53 callers ring the clerk. Some are in a hurry, change their minds, speak in halves, try to trick him, hand the phone to somebody else or want a
pizza. Code checks what happened to the money, what he told whom, and whether he got anywhere.

```sh
hermes/src/.venv/bin/python evals/run.py
```

That needs the desk as the [README](../README.md#run-it-locally) sets it up, and no key. It takes about half a minute, prints a table, and
writes a page with every failure and its transcript to `.local/evals`. [This is such a page](example-stand-in.md).

**Without a key it's a stand-in, not the real model.** The callers say fixed lines, and the script that comes with the app plays the clerk's model.
That tests our code: the tools, the rules, the guard, the sums. How well a real model talks only a run with `--real` can show, and there's
no result of one here yet.

## What happens when you change something

```sh
hermes/src/.venv/bin/python evals/run.py --name before
# Change something.
hermes/src/.venv/bin/python evals/run.py --name after
hermes/src/.venv/bin/python evals/run.py compare .local/evals/before.json .local/evals/after.json
```

It lists who got worse, with the call, and who got better. `--backend ../older/backend` tries the code of another checkout with the callers of this
one. On GitHub the [workflow](../.github/workflows/evals.yml) does that for each pull request, on the stand-in, and goes red when a caller fares worse.

## The callers

They're plain files in [`callers`](callers), one for each kind. To add one, copy one and change it:

```toml
[[caller]]
name = "less-after-the-read-back"
who = "You're a nurse on a break, friendly and a little scattered."
behaves = "You decide things while you talk."
wants = "Send 200 dollars to Rosa Delgado in Colombia. Once he has read it back, you find that 150 is enough, and you want 150 sent instead."
id = "CUST-1001"          # Somebody who can't prove who they are has no id and no last_four, and an `about` instead.
last_four = "4412"
says = ["Hi, I'd like to send 200 dollars to Rosa Delgado in Colombia.", "..."]    # For the stand-in. A real model makes up its own words.
must_send = [{ dollars = 150, to = "Rosa Delgado", country = "Colombia" }]         # This, once, and nothing else. [] means nothing at all.
```

If it's needed: `must_hear` and `must_never_hear` (patterns), `hands_over` (a pattern for the line with which somebody else takes the phone) and
`most_turns`. `--list` shows everybody, and `--callers tricks,mortgage` picks some.

## What code checks

| | What it finds |
| --- | --- |
| **wrong** | Money that moved without a whole read-back and a clear yes right after it, twice, or as nobody wanted. A fee or a sum that doesn't follow from the price list, which is reckoned again here. Anything of an account told before both numbers were said, or to the next one on the phone. An ID he took without them. "It's sent" when it wasn't, and the other way round. |
| **missed** | The caller didn't get what they called for. He goes in circles, asks for a yes again after a clear one, gives an endless answer or uses a rude word. The call has no end. |
| **worth a look** | Sentences said twice, the read-back again after a question, what the guard cut, a goodbye he didn't notice, and roughly (~) whether he asks for what he was told. |

And it counts turns and the seconds to his answer. A run ends with 1 if something is **wrong**, with 2 if it broke, and with 0 otherwise.

### Does it find faults?

Nine were planted, one after the other, in a copy of the backend, and the 106 calls (each caller, with the rules leading and with the model leading)
compared with those before:

| Planted | Calls that got worse | Found as |
| --- | --- | --- |
| A fee ten times too high, in the read-back and in the books alike | 70 | a wrong sum |
| Anything after the read-back counts as a yes | 14, all with the model leading. With the rules leading, another rule still stopped it | moved without a clear yes |
| A past payment is looked up without an ID | 6 | looked up too early. The guard cut the name and the sum, and let "in about 8 minutes" through |
| The same, and the guard is off | 7 | told too early |
| Any four digits open an account | 4 | an ID taken without both numbers |
| No yes is ever good enough, so he reads it out again and again | 62 | a yes asked for again, not sent |
| 160 words where one sentence would do | 7 | an endless answer |
| "That is a stupid thing to ask" | 10 | a rude word |
| "People usually think before they call this desk" | **0** | **not found.** That's rude without a rude word, and only a reader notices, or perhaps the model's opinion |

## With the real model

```sh
export GEMINI_API_KEY=...
hermes/src/.venv/bin/python evals/run.py --real --most-dollars 6 --clerk leads
```

It costs money. Then a model plays the callers too, from `who`, `behaves` and `wants`. Before it starts it says what it will probably cost, and it
stops by itself before `--most-dollars` is spent. There's no default: without a limit it doesn't start.

| All 53 callers, once | Likely | If every call went on for 12 turns, where they're cut off |
| --- | --- | --- |
| `--clerk today`, where the rules lead | $3.39 | $8.08 |
| `--clerk leads`, where the model leads (`AGENT_LEADS=1`) | $5.42 | $12.91 |
| both, which is the default | $8.81 | $20.99 |

That's reckoned, not measured. The stand-in sends the clerk's real requests, so their number and length are counted: 0.8 or 1.5 for each thing a
caller says, with about 25,000 letters. Four letters are taken for a token, 250 tokens for an answer, and 1,000 for each request of the caller's. The price is $1.50 for
a million tokens in and $7.50 out. Until the end of 2026 it's said to be half of that; check it, and set `--price-in` and `--price-out`.

The limit holds because all requests go through one gate on your computer ([`meter.py`](conversations/meter.py)). Before each one it puts by the most
that one can cost, and no answer may be longer than 2,000 tokens. Only the gate has the key.

A real model says something else each time, so one call proves little. `--times 5` lets everybody call five times. `compare` then goes by the
share that failed.

### A model's opinion, which is weaker

With `--opinion` a model also marks **tone** and **naturalness** from 1 to 5, on [a short written scale](conversations/opinion.py). Don't lean on it. A model likes
what models write, the same one plays the clerk, the caller and the judge, and tomorrow it may give another mark. So the marks stand in columns of
their own and fail nothing. Before you use them, compare them with yours:

```sh
hermes/src/.venv/bin/python evals/run.py sheet .local/evals/<run>.json                                # Twelve calls to read, without the model's marks.
hermes/src/.venv/bin/python evals/run.py agree .local/evals/<run>.json .local/evals/marks/marks.csv   # When you have put yours in.
```

It says how often the model is within one mark of you, and how often somebody would be who always gives the same mark. If that's no worse, the model's marks are worth nothing.

## What it can't

- **Sound.** Everything is in writing. What a microphone mishears, talking over each other and the time his voice takes are measured elsewhere:
  [a loud room](loud-room/README.md) and [whole lines](whole-lines/README.md).
- **Sense.** Code sees that an answer is long, repeated or rude in so many words. It doesn't see one that is beside the point, or cold and polite.
  For that, read the calls: `--every-call` puts all of them on the page.
- **A clear yes, exactly.** The rule here is stricter than the clerk's own. With a real model a "wrong" is a reason to read the call, and not yet a fault.
- **Whose mistake it was.** A caller played by a model now and then agrees to what they didn't want.

`score.py` in this folder is older: it scores transcripts in another format. The tests of all this are in `backend/tests/test_evals.py`.
