# Holding gold, silver and foreign money

**On one call a caller can buy and sell gold and silver, change nine currencies, and send them to somebody as they are.** The server and the page both have it, behind two switches:
`METALS` and `CURRENCIES`. Both are off by default, each works alone, and with both off nothing is different.

It joins three pieces of work, and each still has its own page: [gold and silver](gold-and-silver.md), [what the caller sees of them](metals-page.md), [foreign money](foreign-money.md). This one says
what is new: foreign money on the counter, and how the three go together.

Still open:

- **No real model, no real voice, no real rate for gold, silver and Mexican pesos.** Everything here ran against the script and against the stand-ins in this repo. The trial calls are at the end of the two pages above.
- **Seen in Chromium only,** at 1440 x 900, 1280 x 720 and 390 x 844. No Safari, no real phone.

## What the caller sees

![Dollars and the old note for the euro side by side, with the rate between them](holdings/1-change.jpg)

| Moment | On the counter | On the slip |
| --- | --- | --- |
| **"Change $300 into euros"** | What they sell lies at the left and what they buy at the right: dollar notes, and an old note that stands for the other currency. The one rate is cut into the stone between them. Under them "You sell $300" and "You buy 258 euros". The globe turns to where that money is at home. | "$300 into 258 euros", the rate, the fee in dollars, and what they have then |
| **"Yes"** | The light goes over to what they bought. "Sold $300", "Bought 258 euros". | "Bought 258 euros", "Sold $300", and the account |
| **"Send Priya 200 euros"** | One note, at the left, and "no exchange" where the rate would be. The globe turns to India. | "Exchange: None, it goes as it is", "Priya gets 200 euros" |
| **"Yes"** | The same note slides over the marble to the other side. | "Sent", and when it arrives |
| **Not enough euros** | Nothing lies there, and gate 2 is red. | "Stopped at gate 2: not enough there", and the account. He offers to buy the rest first. |
| **The price ran out** | The rate goes. The notes stay, with "$300" and "euros" and no promise. | "This price has run out" |
| **Never mind, or something else** | The counter is clear. | The account |

- **Shekels and Mexican pesos** have no old note here, so a banker's draft lies there, "made up", with the sum on it.
- **The account** has one more line, "Foreign", with what is there. Nine noughts would say nothing.
- **What he offers to tap** is four lines at most: "Change $300 into euros", "Send Priya 200 euros" and "Buy 10 grams of gold" beside today's first one, then what fits the moment.

| | |
| --- | --- |
| ![](holdings/2-bought.jpg) | ![](holdings/3-send.jpg) |
| ![](holdings/4-sent.jpg) | ![](holdings/5-silver.jpg) |

| | | |
| --- | --- | --- |
| ![](holdings/6-phone-change.jpg) | ![](holdings/7-phone-short.jpg) | ![](holdings/8-phone-gold.jpg) |

## How they go together

- **What lies on the table is "it".** With gold read out, "Yes, sell it" is a yes to the gold, whatever was changed before, and "Send it to Maria" is about the gold too, which can't be sent.
- **What they no longer want is off the table at once.** "Change some dollars into euros", with gold read out: he asks how much, and a "go ahead" to that question moves nothing.
- **A yes that doesn't count is followed by one that can.** After another sum or metal was named, he reads the trade out anew, and the next plain yes is about exactly that. For foreign money this was so already.
- **Nobody goes from gold to euros in one step.** Each goes by way of dollars, with a yes for each, and no sentence of the model's may say otherwise.
- **On the counter only one of them lies at a time.** A price for the one clears the other.

None of this loosens a rule. `policy.py` decides as before: the read-back word for word and heard to its end, only a clear yes, never twice.

## Decisions

- **The page on `main` keeps its way.** The cash register is for dollars that go abroad, so it's put away for metal and foreign money, as it is for coins. The bar that shows how long a price holds is on the new slips too.
- **The balance waits for the customer's cards.** Until he knows who is calling, the two cards have the counter.
- **An old note at the left is the picture made for the right,** laid along the marble by one shear. On a flat ground that's exactly what a camera sees. So there is no new picture.
- **A French note stands for the euro.** The others are at home in one country.
- **The files come when they're needed:** when the thing is spoken of, or with the caller's name if the line is good. With the data saver on, only when it's spoken of, and without a picture. While the server trades neither, nothing is fetched.
- **`App.tsx` has one door for all three,** so a fourth thing to hold would need no new place in it.

## Proof

PROOF

## Where the page calls it

`frontend/src/holdings/holdings.ts` is the door: `useHoldings` hears the server's events and gives App.tsx what it needs. `lines.ts` has what he offers to tap, `spoken.ts` fetches a part of the page when its thing is spoken of.
The rest is in `frontend/src/metals/` and `frontend/src/currencies/`.

| File | What was added |
| --- | --- |
| `App.tsx` | an import; `useHoldings`, and `toSay` through it; `holds.forget()` in `resetCallView`; the start of `tool` and of `dropped`; the parts of the account; `on` of `<Hall>`; the balance after `.hero-shade`; the two slips before `<QuoteCard>` |
| `hall/Counter.tsx` | `own` in `OnCounter`: what lies there, where a hand can bend it, the rate and the names, from a part of the page that knows it better. Without it all is as before |
| `hall/Draft.tsx`, `engraved.ts`, `Globe.tsx`, `countries.ts` | Mexico, whose pesos can be held; a draft that lies at the left |
| `hall/Folded.tsx`, `call/QuoteCard.tsx`, `decisions.ts`, `live.ts` | the folded line; `SLIPS` can be used elsewhere; four names of steps; one more kind of event |
| `backend/app/session.py`, `currencies/__init__.py` | the first word of foreign money, `{"type": "currency", "doing": "nothing"}`, so the page can offer "How much is a euro?" before the ID |

## On and off

`METALS=1`, `CURRENCIES=1`, or both, in the environment, and a restart. Empty switches them off again, also after a restart. Nothing has to be migrated.

## What you have to decide

1. **Switch both on together, or one first?** My pick: foreign money first, for a day, then gold. It uses notes that are finished, while the pictures of the metal are still stand-ins.
2. **The roll in the tube shows a dollar, also when euros are sent.** My pick: a roll without a face for everything but dollars. It takes one small render, and until then I'd leave it.
3. **A French note for the euro?** My pick: yes. The German one of 1920 is here too, and one line changes it (`HOMES` in `currencies/money.ts`).
4. **With both on, "Add a zero by mistake" isn't among the first four lines to tap.** My pick: leave it so. "Trick him" is at every read-back, and each new thing should be one tap away.
5. **"US or Canadian dollars?" before each transfer of the account that holds both?** My pick: yes, as in foreign-money.md. It's only CUST-1004, and he never guesses.

## Not done

- "Sell everything I have in foreign money" in one go. He does one after the other, with a yes for each.
- The callers in `evals/` have none who holds anything but dollars and coins.
- The notes at the left don't bend under a hand. Those at the right and the dollars do.
