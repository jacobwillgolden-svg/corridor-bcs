# Everything below the hall, and the type

**Done, on `claude/award-below`, from `claude/marble-hall` at `89df38a`. One goes on walking through the bank now, in five places, and each has one moment.
All tests pass, and the first screen is 2.8 kB lighter than before.** Nothing was deployed, `main` wasn't touched, no key and no real voice was used.

**Tried together with the other two award branches** as they stood on 31 December (`933a08f` and `62ac531`): no conflict in the text, and in the joined page all 229 unit tests and the
browser tests for the page below, the bytes, the hall and the start pass (one of the start's needed a second go on the busy machine). The first try had shown that the moving scene and I
both had classes called `sheet` and `brass`, so I renamed mine, and a test now finds any class that two parts share. The call's own browser tests weren't run on the joined page.

To look at: [the film of the scroll](award-below/scroll.mp4), 15.6 seconds, and the whole page [before](award-below/before/) and [after](award-below/after/) at 1440 x 900, 1280 x 720 and 390 x 844.

## The walk

| Place | The thing itself | Its one moment | On a phone |
| --- | --- | --- | --- |
| The top of the counter (`Slips.tsx`) | Four slips on the hall's marble, in the light of its window | A red pencil goes round the zero that is too many | Four strips torn from the slips |
| The counter's window (`Gates.tsx`) | A brass window with a roller shutter, one name plate for each gate of the tube | The shutter goes up, and behind it stand the lines of `policy.py` that say no | The window stands, and the words come up from under it |
| The account book (`CallLedger.tsx`) | Said on the left page, decided on the right, the refusal in red ink, the sum underlined twice | Its leaves turn with the scroll | A pocket book to swipe |
| The wall of drawers (`Regulators.tsx`) | 36 drawers of mahogany. The 27 he sends to have a brass knob | One slides out, and its card lies in front of it | One large drawer. Its label is the phone's own list |
| The way out (`Footer.tsx`) | What's real and what's made up, set into the wall beside the door | The door opens on the chain in amber light, and the light goes over it once | The same, with taller sky |

Three things follow the scroll: the shutters, the leaves and the door. Everything else stands still. The scroll itself is never touched, Back and links to a part work,
and a search in the page finds the covered leaves too. The wall of drawers is one stop for the keyboard, and the arrow keys go through it.

**The type** has three hands. Inter is the page's voice, Gloock is only what is engraved or printed on a thing (as on the hall's clocks) and sums, and the typewriter face is only
real code. There is one scale, 17 px and a quarter more for each step, and one corner of 3 px. Lines have about 65 letters. None of the fonts here has small capitals or old-style figures, so there are none.

**One minute for somebody who hires engineers:** the headline, the five plates, the lines behind them, then one sentence, "Your voice → speech to text → **your words** → the model → **the tools** → **the guard** → …",
with a link to the file at each part that is ours.

## What was cut, and why

- **The paper cube, its stars and the call that played beside it.** The five checks were told there a second and a third time, and never with the thing itself. With it goes the 3D library: nothing on the page asks for it any more.
- **The path with eight round numbers.** It is one sentence now, and an index with five entries.
- **The depth of the picture at the end** (another 3D shader). The picture itself and its light stay. The light goes over once and stays on, where it used to go round for ever.
- **The example that played by itself**, and the row of counters over it.
- **The third quote**, about lost transfers. The first two say it.
- **The live mark on the path** during a call. Nobody is down there while they talk.
- **Small labels over the headlines**, pills, boxes, and two thirds of the small print.

## Hooks in files that aren't mine

| File | What |
| --- | --- |
| `App.tsx` | One property on `<Below>`: `still={!swings}` in place of `callState`, so that the button in the hall stops this part too |
| `App.css` | 758 lines taken out: the old sections' rules. Nothing added |
| `tools/fonts.py` | One more cut of Gloock, `plates.woff2`, 8 kB, fetched only with the page below |
| `README.md` | One paragraph, one sentence shorter |

The one line in `App.tsx`, where `<Below>` is drawn:

```diff
-      <Below lines={lines} decisions={decisions} maybeMoved={maybeMoved} onCall={onCall} callState={callState} onTry={trySlip} />
+      <Below lines={lines} decisions={decisions} maybeMoved={maybeMoved} onCall={onCall} still={!swings} onTry={trySlip} />
```

Nothing was changed in `src/note/`, `src/hall/`, `src/call/` or `tools/hall_pictures.py`.

New besides `sections/`: `tools/veins.py`, which draws the marble (13 kB, 5 on the wire).

## Tests

- **215 unit tests and 154 in the browser pass**, all of them in Chromium. New are `walk.test.ts` (7) and `page/below.test.ts` (16).
- **The words are held to the code.** `walk.test.ts` fails when a line behind a shutter is no longer in `policy.py`, when the server doesn't say what the page quotes, or when "53 callers" or "90 seconds" stop being true.
- **Contrast** is measured against what is really painted, in the worst place of each of some 300 lines. The palest is 4.87 to 1 on a phone, and 5.89 on a computer.
- **Stillness** with less motion and with the button in the hall: no movement runs, and everything is to be read.
- **Changed, because that part of the page is gone:** `example-thread.test.ts` loses its two tests of the example that played by itself. `budget.test.ts` looks at the picture at the end in place of the cube's.
- **Bytes:** the page below is 21.4 kB of the 25 it may have (15.7 before). The first screen: 7.8, 13.0 and 82.6 kB (7.9, 13.0 and 85.3 before).
- **Looked at by eye**, besides the three sizes: 320, 750 on its side, 820, 1024, 1366, 1920 and 2560 px, text at twice its size, and WebKitGTK, which has Safari's engine.

**On a busy machine** two browser tests failed once each and passed alone every time after: the shutters and leaves (they have more patience now), and "on a weak line the scenes wait" in `budget.test.ts`, which I didn't touch.

**Not seen:** a real iPhone or Safari itself, and how smoothly the leaves turn on an old phone or laptop. This machine draws without a graphics chip.

## Three rounds with a stern eye

1. The gates' words didn't line up with the headline, the window was half empty, the veins ran through the text, an open drawer hid its neighbour's name, every hyphen was as wide as a figure, and the small print stood under the closing picture. All mended.
2. The marble looked like a map of coasts, so it's drawn anew with veins that run one way. The pencil's ring didn't close. The first shutter was up before anybody came. "How it works" was three columns from anywhere, and is an index now.
3. The film, the odd windows, Safari's engine and large text: closing words over the bridge in low windows, a last slip without its ring, words cut off at twice their size. Three sentences were a shade broader than the README and are exact now.

**What is still not perfect:** the page is longer than it was, 11,600 px at 1440 x 900 against 8,200, because the shutters and the leaves need room to move. The left half beside the shutters is plain black on purpose. The note about Langfuse stands here a second
time, because calls start here too and `brand.ts` wants it said before each of them.

## Three questions for Jacob

1. **May the paper cube's files go too?** Nothing uses `src/cube`, `src/hero`, `stills/cube-*`, `tools/models.ts`, `models.test.ts` and the package `three` now. My pick: yes, with the merge. I left them because they aren't in my part.
2. **Shall the example call be recorded again?** The ledger opens with his old words, "I'm made of fine print". My pick: yes, one call with the live model and today's teller. `example.json` is the only file, and `SPREADS` in `pages.ts` says what stands on which page.
3. **Do the headlines stay in Inter?** The jury would like to see the first one in the engraved face. My pick: keep Inter for what the page says and Gloock for what is cut into things, or the plates lose what makes them special.

## What looked ordinary, before a line was changed

Seen at 1440 x 900, 1280 x 720 and 390 x 844 (`award-below/before/`):

1. **It isn't the bank any more.** After the telephone and the marble comes a black page. Nothing on it is a thing from that bank.
2. **Every part begins the same way:** a small brass label in capitals, a headline of the same size, a grey line. Six times.
3. **It's told four times** that code decides: the five checks beside the paper cube, the call that plays beside them, the path with eight round
   numbers, and the example call. None of the four shows any code.
4. **The path** is a row of numbered circles with a dot that runs along a line, like a product page from anywhere.
5. **The slips** are a table with four equal buttons. The mistake itself, one zero too many, isn't to be seen.
6. **The countries** are pills in a list, with a card beside them.
7. **The example call** is a chat with green boxes and a row of counters. Six of its seven turns are out of sight, and it plays by itself.
8. **The paper cube on straw** belongs to an earlier page. It costs 130 kB of a 3D library, and the words lie over it.
9. **The type:** nine sizes that follow no scale, three greys, monospaced capitals for labels that aren't code.
10. **The end** is six lines of small print above a beautiful picture that they have nothing to do with.
11. **On a phone** it's the same page, narrower: half of the slips are cut off at the edge, and empty dark boxes wait for words.
