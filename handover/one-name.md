# One name for him: the teller

With `TELLER_WORDS=1` a caller never hears another name, and the model is told no other. Without it everything stays as it is.

## In the server

| Where | Today | With the setting |
| --- | --- | --- |
| `script.py`, three places: asked who or what he is | "I'm an AI clerk in a demo, and the money is simulated." | "I'm an AI teller in a demo, and the money is simulated." |
| `lead_prompt.py`, the first line of the model's instructions | "You are the clerk at Corridor" | "You are the teller at Corridor" |
| `hermes_runtime.py`, the instructions when the rules lead | "You are the clerk at the Corridor payments desk", "say you are an AI clerk in a demo" | "teller" in both |
| Whatever the model makes up: "I'm an AI assistant", "I'm your payments agent" | said as it is | "I'm an AI teller", "I'm your payments teller" |
| `stranger.py`, what may be said before the ID | "I'm an AI clerk" | "I'm an AI teller" as well |
| `guard.py`, he mustn't pass for a person | "I'm a regular clerk" is stopped | "I'm a regular teller" and "I'm a real teller" too |

The descriptions of the tools and the notes the model gets during a call have no name for him. "Desk" is the place and not him, so it stays.

Not changed, because neither a caller nor his model gets to see it: comments, names in the code, the notes on a trace (`tracing.py`), the README, the
texts for the made-up callers and the judge in `evals`.

## On the page, for whoever builds it

Nothing here is changed yet. The page shows what the server says word for word, and doesn't go by any of his words, so new ones break nothing.

| File | Line | What it says |
| --- | --- | --- |
| `frontend/index.html` | 8, 14 | "Talk to an AI payments clerk, by voice or by typing" |
| `frontend/index.html` | 20 | "A paper-headed clerk in a dark suit stands on shredded paper" |
| `frontend/src/App.tsx` | 228 | "Clerk", over what he says during a call |
| `frontend/src/App.tsx` | 386 | "Clerk: …", which a screen reader reads out |
| `frontend/src/App.tsx` | 628 | "Talk or type to an AI payments clerk." |
| `frontend/src/sections/Acted.tsx` | 6, 23, 33 | "Clerk", over his lines in the example |
| `frontend/src/sections/CallLedger.tsx` | 47 | "Clerk", over his lines in the record of the call |
| `frontend/src/sections/CallLedger.tsx` | 155 | "each step the clerk asked for" |
| `frontend/src/sections/Slips.tsx` | 72 | "Why a clerk" |
| `frontend/public/og.jpg` | | The picture for links shows the man of paper |

Also American on the page, beside a London teller: "call center" (`App.tsx`, line 140).

The example call (`frontend/src/sections/example.json`) and the test of it have his old lines in them, from before today's greeting: "I'm made of fine print",
"What is your sister's name?". If it's to sound like him, it's best recorded again with the setting on.

`frontend/src/clerk`, `createClerk`, `.said-clerk` and the like are names in the code. Nobody sees them, so they can stay.
