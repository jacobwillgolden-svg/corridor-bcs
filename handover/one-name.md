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

Not changed, because neither a caller nor his model gets to see it: comments, names in the code, the notes on a trace (`tracing.py`), the
texts for the made-up callers and the judge in `evals`.

## On the page

Done with the marble hall: "Teller" stands over his lines (`App.tsx`, `Acted.tsx`, `CallLedger.tsx`), and "AI teller" where the page says what he
is (`index.html`, the first screen). `Slips.tsx` asks "Why a teller". The picture for links is `og-hall.jpg`. The README calls him the teller too.
The page has this name with the setting off as well, so the two belong together.

The example call (`frontend/src/sections/example.json`) and the test of it have his old lines in them, from before today's greeting: "I'm made of fine print",
"What is your sister's name?". If it's to sound like him, it's best recorded again with the setting on.

`.said-clerk` and the like are names in the code. Nobody sees them, so they can stay.
