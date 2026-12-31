# Gold and silver, as the caller sees them

**The balance weighs.** While `METALS=1` is set, a word about gold or silver brings the banker's balance on to the counter. The metal settles in the left pan and the pan sinks.
With the price the brass weights go into the right pan one by one, until the beam is level. With "yes" the gold is set down on the caller's side; silver that is sold goes to the
teller's side, and old dollar notes lie in the pan where it was. A slip on the same paper says it all in writing, and the account shows gold and silver with what they're worth today.

Look first at [the purchase on a computer](metals-page/computer.mp4) and [on a phone](metals-page/phone.mp4), 14 seconds each: ten grams of gold, from the first word to "Done". The rest of the moments
is in [states.jpg](metals-page/states.jpg) and [sizes.jpg](metals-page/sizes.jpg).

**With `METALS` off the page is the same as before**: 240 pictures of a transfer and a coin trade, at 1440 x 900, 1280 x 720, 390 x 844 and 844 x 390, taken from the joined base and from this branch at the same
moments. None differs. Nothing of this folder is fetched either.

Three things are open:

- **The pictures of the metal and the weights are stand-ins.** They're true to size and carry the right stamps, and the finished ones replace them file by file (list below).
- **Seen in Chromium only**, with made-up calls and the server's script. No real voice, no Safari, no real phone.
- **Nothing here is live.** The branch is `claude/metals-page`. `METALS` stays off until somebody switches it on.

## What is there

| Moment | On the counter | In writing |
| --- | --- | --- |
| **The first word**, "Buy 10 grams of gold" | The balance slides on to the counter, the metal is set down in the left pan, the pan sinks to its stop. Before the ID too: it stays there while he asks who is calling. | "10 grams of gold" under the pan |
| **The price** | The weights, the heaviest first, one by one. The beam swings and comes to rest. For a purchase the notes that it takes lie under the tube, the price is cut into the stone. | The slip, and the running sum under the right pan: "150 g", "155 g", "155.517 g" |
| **A change**, "No wait, silver" | Both pans are cleared and loaded anew, from wherever they are. | A new slip |
| **Refused** | The pan is emptied, the beam comes back level, its gate is red. | "Stopped at gate 2: over the limit" |
| **"Never mind"** | The same, without a red gate. | The slip goes |
| **The price ran out** | Everything stays as it lies. Nothing trembles. | "This price has run out. It still lies on the balance." |
| **Bought** | The metal goes over to the caller's side, the notes are drawn to the teller's, the weights are taken out. The window's light lands on the metal. | "Bought", what was paid, and the account |
| **Sold** | The metal goes to the back of the counter. Notes lie in the pan where it was, and the light comes back to them. | "Sold", and the account |
| **Something else** | The balance goes. On a phone the hall goes back to where it was. | |

**The weights are right.** They come out of one box: 1 kg, 500, 200, 200, 100, 50, 20, 20, 10, 5, 2, 2 and 1 g, and brass plates for the milligrams. What lies in the pan adds up to the milligram, for any weight up to 1,999.999 g.
What is heavier isn't put on the balance; the limits are far below. The kilo and the two hundreds aren't in the set that was asked for, but 10 ounces of silver need them.

**The beam is a real one** (`beam.ts`). It turns because one pan is heavier, and swings until friction has had enough. There's no timetable in it, so news in the middle just changes its course.

**Four sizes, true against each other.** Up to 5 g grains, as many as that weight has. More in grams: bars of 5, 10, 20, 50 and 100 g. In ounces: rounds of 1/10, 1/4, 1/2 and 1 oz, and poured bars of 10 oz.
Whatever no stamp fits lies beside them as grains, so no stamp says more than the truth: 8.64 g is a bar of 5 g and 3.64 g of grains.

**On a phone** the balance takes the place left of the tube, and the camera leans over it in one movement of 0.9 s: a pan is 30% of the window wide. While the metal goes over the slip folds to one line, as it does for a transfer.

**With less motion wanted, or after the page's pause button,** each state is there at once and stands still. **A screen reader** hears "In the left pan: 10 grams of gold.", "The balance is level at 10 g." and
"10 grams of gold now lie on your side of the counter.", each once.

**What he offers to tap:** "How much is silver?" before the ID, then "Buy 10 grams of gold" and "Sell half my silver". At the read-back "Yes, buy it", "Make it 5 grams" or "Make it 2 ounces", "Trick him". In a short row they take the place of "Send $4,000 to Elena" and "Send 500 USDT to Maria".

## Hooks in other files

Everything else is in `frontend/src/metals/`, `frontend/test/metals.test.ts`, `frontend/test/page/metals.test.ts` with `metals.json`, `tools/metal_pictures.py` and `tools/film/metals.mjs`. **Nothing was changed in `hall/`, `call/` or `note/`.**

### `frontend/src/App.tsx`, nine places

| Line | Before | After |
| --- | --- | --- |
| 23 | *(nothing)* | `import { asTransfer, isMetal, toSay as metalToSay, useMetals } from "./metals/door";` |
| 226 to 228 | `const toSay = (mode === "live" ? LIVE_TO_SAY : TO_SAY)[row];` | `const metals = useMetals(onCall), Metal = metals.rest, inMetal = isMetal(quote?.coin);`<br>`const usual = (mode === "live" ? LIVE_TO_SAY : TO_SAY)[row];`<br>`const toSay = metals.traded ? metalToSay(row, quote?.coin ?? "", quote?.kind === "sell_coin", mode === "live", usual) : usual;` |
| 304, in `resetCallView` | *(nothing)* | `metals.forget();` |
| 413 to 417 | `tool: (event) => {`<br>`if (event.type === "read_out") return setGates((now) => afterReadOut(now, event.heard === true));` | `tool: (told) => {`<br>`if (told.type === "read_out") return setGates((now) => afterReadOut(now, told.heard === true));`<br>`metals.hears(told);`<br>`if (told.type === "metal") return;`<br>`const event = asTransfer(told);` |
| 445 | `{ ...decisionFromTool(event), at }` | `{ ...decisionFromTool(told), at }` |
| 449, first line of `dropped` | *(nothing)* | `metals.hears({ type: "dropped" });` |
| 592 | `known && balances ? <Wallet balances={balances} bank={bank} /> : null` | `known && balances ? <><Wallet balances={balances} bank={bank} />{Metal ? <Metal.Owned said={metals.said} /> : null}</> : null` |
| 627, 629 | `<Hall … on={onCounter} …>` | `<Hall … on={inMetal ? null : onCounter} …>`, and after `<div className="hero-shade" />`:<br>`{Metal && onCall ? <Metal.Scale said={metals.said} gates={gates} state={quoteState} still={!swings} busy={!!quote && !inMetal} /> : null}` |
| 721 | `{quote ? <QuoteCard …/> : null}` | `{quote && inMetal && Metal ? <Metal.Slip said={metals.said} state={quoteState} usd={balances?.USD ?? null} /> : quote ? <QuoteCard …/> : null}` |

`asTransfer` tells the page a trade in the words of a transfer (`quote_metal` as `get_quote`, and so on). That's why the five gates, the clock of the price and the red button needed no change.

### The others

| File | Before | After |
| --- | --- | --- |
| `frontend/src/live.ts`, 475 | `case "read_out": // Only for the gates.` | the same, and under it<br>`case "metal": // What lies on the balance.`<br>In this order it takes no byte more: what a call needs has 13,000 at most. |
| `frontend/src/decisions.ts`, 140 to 143 | the end of `STEPS` | four names: `price_metal`, `quote_metal`, `prepare_metal`, `confirm_metal` |
| `frontend/src/decisions.ts`, 158 | `moved: name === "confirm_transfer" && allowed` | `moved: /^confirm_/.test(name) && allowed` |
| `frontend/src/scene/moments.ts`, 39 to 44 | `\| "gate-refused";` | `\| "gate-refused"` and four moments for the sounds: `metal-set`, `weight-set`, `beam-level`, `metal-over` |
| `backend/app/session.py`, after the event `ready` | *(nothing)* | `if metals.ON:`<br>`await self.transport.send_event(metals.EMPTY)` |

**Two small additions on the server**, both only with `METALS=1`. Its first word is now `{"type": "metal", "doing": "nothing"}`: without it the page couldn't offer "How much is silver?" before the ID. And
each holding in `metals` has `worth_usd`, the price of that moment (`backend/app/metals/page.py`), because the page mustn't make up a price.

What the balance leans on in the hall, if somebody rebuilds that: `.hall-picture`, `[data-depth="tube"]`, `[data-depth="counter"]`, three `.sun` in the order of `SUN`, `.call-panel`, `.paper`, `.simulated`, `.way` with `.capsule` and `.roll-shadow`, and the pictures `balance/stand`, `beam`, `pan-left`, `pan-right`.

## The renders that are needed

One list: [`frontend/src/metals/manifest.json`](../frontend/src/metals/manifest.json), with name, millimetres, the picture's size, the point it stands on, and the same for its shadow. A render replaces the files of that name in `frontend/src/metals/pictures/`.
If its frame is another one, its `size` and `foot` change in the list. No line of code changes.

- **Camera** (all of them): that of the hall's call picture, 1920 x 1080. Worked out from its lines: 1,343 px focal length (25.2 mm on a 36 mm film), 309 mm above the counter, 12.9° down. Things stand in the middle of the left pan (894, 806) or the right one (1198, 806), 25 mm above the marble, and are seen 25° from above.
- **Size**: 1.97 px of the picture for a millimetre. The files hold twice that. For a phone three times would be better: 5.9 px for a millimetre.
- **Light**: each thing twice. `name` in the shade of the hall, `name-sun` in the light of the great window, which comes from the far end, so shadows fall towards us and a little to the right.
- **Shadow**: `name-shadow` and `name-shadow-sun`, black on nothing, as it falls on the brass of the pan, with its reflection.
- **Files**: AVIF and WebP, no background.

| Name | Size of the picture, 1x | Thing | mm |
| --- | --- | --- | --- |
| `weight-1000g`, `weight-500g`, `weight-200g`, `weight-100g`, `weight-50g` | 133 x 193, 107 x 154, 80 x 115, 64 x 93, 52 x 74 | Brass weights with a knob, stamped on the side. Diameter twice, height with the knob | 48.2 x 48.2 x 78.1, 38.3 x 38.3 x 62, 28.2 x 28.2 x 45.7, 22.4 x 22.4 x 36.2, 17.8 x 17.8 x 28.8 |
| `weight-20g`, `weight-10g`, `weight-5g`, `weight-2g`, `weight-1g` | 40 x 56, 32 x 45, 27 x 37, 21 x 29, 17 x 24 | The same. 2 g and 1 g without a stamp | 13.1 x 13.1 x 21.2, 10.4 x 10.4 x 16.8, 8.2 x 8.2 x 13.3, 6.1 x 6.1 x 9.8, 4.8 x 4.8 x 7.8 |
| `plate-500mg`, `plate-200mg`, `plate-100mg`, `plate-50mg`, `plate-20mg` | 39 x 23, 28 x 16, 24 x 14, 20 x 12, 18 x 11 | Square brass plates, one corner bent up, stamped 500 to 20 | 13.6 x 13.6 x 2.7, 8.9 x 8.9 x 1.8, 7.4 x 7.4 x 1.5, 6.1 x 6.1 x 1.2, 4.9 x 4.9 x 1 |
| `plate-10mg`, `plate-5mg`, `plate-2mg`, `plate-1mg` | 16 x 10, 14 x 9, 12 x 8, 10 x 7 | The same, without a stamp | 4.1 x 4.1 x 0.8, 3.5 x 3.5 x 0.7, 2.4 x 2.4 x 0.5, 2 x 2 x 0.4 |
| `gold-bar-100g`, `gold-bar-50g`, `gold-bar-20g`, `gold-bar-10g`, `gold-bar-5g` | 117 x 57, 95 x 46, 71 x 35, 57 x 29, 46 x 24 | Struck bars with a rim: the weight, FINE GOLD | 50.3 x 29.3 x 3.8, 39.9 x 23.3 x 3, 29.4 x 17.1 x 2.2, 23.4 x 13.6 x 1.8, 18.5 x 10.8 x 1.4 |
| `gold-round-1oz`, `gold-round-1-2oz`, `gold-round-1-4oz`, `gold-round-1-10oz` | 71 x 36, 57 x 29, 47 x 25, 36 x 20 | Rounds with a ring of beads: 1 oz, 1/2 oz, 1/4 oz, 1/10 oz. No head, no crest, no country | 29.7 x 29.7 x 2.5, 23.6 x 23.6 x 1.9, 18.7 x 18.7 x 1.5, 13.8 x 13.8 x 1.1 |
| `gold-loaf-10oz` | 121 x 72 | A poured bar, stamped 10 oz | 51.4 x 30.9 x 12.1 |
| `gold-grains-0_2g`, `gold-grains-0_5g`, `gold-grains-1g`, `gold-grains-2g`, `gold-grains-3g`, `gold-grains-4g`, `gold-grains-5g` | 18 x 15, 22 x 16, 31 x 20, 35 x 24, 40 x 25, 42 x 27, 45 x 29 | Poured grains, 1.7 to 2.5 mm each, as many as the weight has. In between, the page scales the nearest one | 5.4 x 5.4 x 2.5, 7.6 x 7.6 x 2.3, 11.6 x 11.6 x 2.4, 13.6 x 13.6 x 3.4, 15.5 x 15.5 x 3.8, 16.5 x 16.5 x 3.9, 18 x 18 x 4.2 |
| `silver-bar-100g`, `silver-bar-50g`, `silver-bar-20g`, `silver-bar-10g`, `silver-bar-5g` | 143 x 68, 114 x 55, 86 x 42, 69 x 34, 55 x 29 | Struck bars with a rim: the weight, FINE SILVER | 61.7 x 36 x 4.6, 48.9 x 28.5 x 3.7, 36.1 x 21 x 2.7, 28.6 x 16.7 x 2.1, 22.7 x 13.2 x 1.7 |
| `silver-round-1oz`, `silver-round-1-2oz`, `silver-round-1-4oz`, `silver-round-1-10oz` | 86 x 43, 69 x 35, 57 x 29, 43 x 22 | Rounds with a ring of beads: 1 oz, 1/2 oz, 1/4 oz, 1/10 oz. No head, no crest, no country | 36.4 x 36.4 x 3, 28.9 x 28.9 x 2.4, 22.9 x 22.9 x 1.9, 16.9 x 16.9 x 1.4 |
| `silver-loaf-10oz` | 147 x 88 | A poured bar, stamped 10 oz | 63 x 37.8 x 14.8 |
| `silver-grains-0_2g`, `silver-grains-0_5g`, `silver-grains-1g`, `silver-grains-2g`, `silver-grains-3g`, `silver-grains-4g`, `silver-grains-5g` | 23 x 17, 30 x 20, 34 x 22, 43 x 27, 47 x 29, 51 x 31, 55 x 33 | Poured grains, 1.7 to 2.5 mm each, as many as the weight has. In between, the page scales the nearest one | 8.1 x 8.1 x 2.4, 11.1 x 11.1 x 3.1, 12.7 x 12.7 x 3.3, 17.2 x 17.2 x 3.5, 18.7 x 18.7 x 4, 20.9 x 20.9 x 4.2, 22 x 22 x 4.6 |
| `wad-100-few`, `wad-100-some`, `wad-100-many` | 174 x 78, 174 x 80, 174 x 87 | 1, 5 and 14 notes folded once, the hundred of 1890 on top. The left pan only | 67.3 x 56.9 x 3.3, 67.3 x 56.9 x 4.8, 67.3 x 56.9 x 8.3 |
| `wad-50-few`, `wad-50-some`, `wad-20-few`, `wad-20-some`, `wad-10-few`, `wad-10-some`, `wad-1-few`, `wad-1-some` | 174 x 78, 174 x 80, 174 x 78, 174 x 80, 174 x 78, 174 x 80, 174 x 77, 174 x 81 | The same with a fifty, a twenty, a ten and a one on top | 67.3 x 56.9 x 3.5, 67.3 x 56.9 x 4.8, 67.3 x 56.9 x 3.5, 67.3 x 56.9 x 4.9, 67.3 x 56.9 x 3.5, 67.3 x 56.9 x 4.8, 67.3 x 56.9 x 3.2, 67.3 x 56.9 x 5.1 |

Four more that aren't in the list yet, because they belong to the hall:

| Name | Size, 1x | Why |
| --- | --- | --- |
| `balance/stand`, `beam`, `pan-left`, `pan-right`, each with `-sun` | 1.5 times of today | The balance stands nearer to us now and is shown 1.3 times as large, so it's a little soft on a sharp screen. |
| `tube/capsule-gold`, `tube/capsule-silver` | 99 x 106 | The capsule in the tube has a dollar on it during a trade. |
| The weights' wooden box, open | about 300 x 170 | The weights come from nowhere and go nowhere. With a box left of the balance they'd have a home. |
| `usd-100-1890-back-right` and the smaller ones as a bundle | 330 x 100 | The pile of notes for a purchase is made of single ones. |

`tools/metal_pictures.py` made the stand-ins, with models of its own and Blender as a Python module. It's a measure for the finished ones, not a wish.

## Joining

1. **`claude/marble-hall` first**, with `award-motion`, `award-below`, `award-jury` and its patches 9, 1, 3, 2, 8, then `gold-and-silver`. That is what this branch was made of, so merging this branch brings all of it. The last of them had five small conflicts, all of two lines side by side: `.env.example`, `README.md`, and one import each in `lead.py`, `session.py` and `stock.py`. Both sides were kept.
2. **The register, the globe, the card, the new clocks, the drafts, the sounds.** Take their side of `hall/`, `call/` and `note/` whole, and put the nine hooks above into their `App.tsx`. Then look at three things:
   - **The register, left of the telephone.** The balance stands at x 800 to 1447 of the picture and y 690 to 985, before the telephone. A register behind it shows above the beam. `WIDE.foot` in `place.ts` moves the whole balance.
   - **The globe, right of the tube.** On a phone the window ends at x 1766 while metal is spoken of (`SHOWN` in `place.ts`).
   - **Notes above a hundred.** They're already unknown in here (`dollarNotes` in `weights.ts`).
3. **Sounds** wait for `metal-set`, `weight-set` (with the weight in `at`), `beam-level` and `metal-over`, as for the other moments.
4. **Then `METALS=1`**, one restart, and the trial call from [gold-and-silver.md](gold-and-silver.md).

## Proof

**Where this started.** The joined base, before a line of mine:

| Run | Result |
| --- | --- |
| Unit tests of the page | 230 of 230 |
| Browser tests, Chromium | 179 of 181. "A link further down…" (`start.test.ts`) and "on a good line the hall's picture…" (`award.test.ts`) failed. Alone both pass, three times out of three |
| Server, `METALS` off | 7,584 passed |
| Server, `METALS=1` | 7,580 passed, 4 failed. Three count the teller's fixed lines, which are more with metal: `test_teller_words.py` now asks for `METALS` off by itself. The fourth, one of the random calls in `test_metals_calls.py`, failed once while pictures were being rendered beside it, and passed alone twice |

**Now**, on the final code:

| Run | Result |
| --- | --- |
| Unit tests of the page | 243 of 243, 13 of them new |
| Browser tests, Chromium | 195 of 196, 15 of them new. "A link further down…" fails as on the base, only while other files run beside it on this small computer. Its own file passes 33 of 33 |
| Server, `METALS` off | 7,584 passed, none failed |
| Server, `METALS=1` | 7,584 passed, none failed |
| A call that the model leads (`AGENT_LEADS=1`), `METALS` off and on | 1,010 and 1,057 passed, none failed. The second has the 47 for metal |
| The page's bytes | the page itself 8,519 of 9,000, a call 12,955 of 13,000, the first screen 84,594 of 90,000, the page below 21,455 of 25,000. All of this folder together, without pictures: 17,700, once metal is spoken of, or quietly four seconds after a call has begun where metal is traded |
| `METALS` off, picture by picture | 240 pictures, 0 differ |

What the new tests hold: the weights add up for 200 random weights, out of one box; so does the metal, and no stamp lies; the beam falls to the heavier side, swings less each time and is level only when both weigh the same; a change at five different moments; "never mind"; a refusal;
a price that runs out, and nothing on the balance moves for 1.2 s after; sell all; stillness both ways, with two equal pictures of every state; what a screen reader hears; three phones; what is fetched when; and that the page is as before without metal.

**How the picture comparison works.** `node tools/film/metals.mjs same OLD NEW` plays the same call in both builds with a clock that stands still between two frames. A pixel counts as different from 8 levels of 256 on. Each call is played twice: in motion without the waves on the slip, whose place depends on when their file came,
and standing still with everything. A picture may be taken three times, since a file that comes a frame later moves a movement by that frame. The base against itself: 60 pictures at 390 x 844, 0 differ.

**What was looked at by eye**: the purchase, the change, the sale, the refusal and the price that ran out at the four sizes, the read-back also at 1024 x 768, 900 x 1200, 1920 x 960 and 768 x 1024, plus whole calls with the real server on its script.

## What looked cheap, and was mended

**First look.** Gold was ivory in the sun. The bar was a crumb in its pan. The notes for a purchase flew over the telephone. The large weights were black. "5 troy ounces" was engraved into the rosette. A long price touched the pan.
**Second look**, with a change, a refusal and a price that ran out. A long label was cut off at the phone's edge. "Never mind" left the gold lying there. The hall swayed on a phone when the slip folded. An ounce isn't a whole number of milligrams, so the beam wasn't quite level.
**Third look**, frame by frame. The roll for the tube slid out from under the balance, through the pan's bow: now it's seen from the foot of the tube on. When the slip grew on a phone, it covered the balance just as the weights went in. On a low phone the small print slid under the slip.
The balance vanished when they hung up. "$209.15 for you" stood there before the notes did. With no motion wanted the page drew itself again and again, until it gave up.

What still isn't good:

- More than a kilo of brass is a crowd in that pan, and hides the end of the beam.
- Gold and silver make the account two lines longer. At 1280 x 720 the last one ends at the edge of the window after a sale, and on a phone on its side the word "Sold" is cut off. The page has that with "Sent" too (the jury's point 3).
- The rosette runs behind the lines of the account (the jury's patch 5 mends it), and at 1280 x 720 the pause button lies on the line about the old notes (its point 29).

## For the owner

1. **Dollars folded once, in the pan where the silver was?** My pick: yes. It says "this became that" without a word. The other way is a fan on the marble, as for a transfer, but then the eye has to look elsewhere.
2. **Should coins be weighed in the same place, as large as metal?** My pick: yes, once the new page is live. Today the coin's balance is smaller and stands further back.
3. **A capsule with gold or silver in the tube, in place of the dollar?** My pick: yes, two small renders.
