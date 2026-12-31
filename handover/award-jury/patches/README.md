# Nine patches from the jury

They change files that others are working on tonight, so they lie here and not on the branch. Each applies by itself, and all nine one after the other, on `claude/award-jury`, on `claude/award-motion` and on `claude/award-below` as they stood on 31 December at 00:40 UTC.
From the top of the repo: `git apply handover/award-jury/patches/9-*.patch`. If a file has moved on, `git apply --3way`. 1, 2, 3, 4, 8 and 9 bring a test that fails without them.

**Worth having in the next version, in this order: 9, 1, 3, 2, 8.** The rest is a matter of taste or waits for renders. [1, 2 and 5 as they look](../pictures/20-with-patches-1-2-5.webp).

**1. A price that ran out** (`App.tsx`). The slip says "This price has run out" while a red button beside it still says "Yes, send it". The server is right: it refuses, and reads a new price out. Only the page asks for something
that can't happen. With this the red button becomes "Get a new price", beside "Never mind". The words that the buttons say were tried on the teller's script, and he does the right thing. Not in it: his question should go grey, and a line on the slip
should show how long the price still holds.

**2. Too little money stops at gate two** (`hall/gates.ts`). When the balance is short he offers the bank, or another coin. The hall doesn't know those three reasons, so nothing turns red and the slip says "Next: the amount" as if all were well. With this
it says "Stopped at gate 2: not enough there", with a red lamp. Not in it: the slip still says "in about 18 min" while he speaks of three business days.

**3. No sum that was never true** (`ui/motion.ts`). Each figure counts up from nothing when it first comes. On the way to "$2,500 sent" the slip showed 76 other sums, "$0" first. With this the first sum stands there at once, and only a change counts, from the old
sum to the new one. It also takes work out of the best moment, since each step of the count had the figures engraved again.

**4. The same again** (`App.tsx`). "Send the same again" sends $250 to Maria, also after $200 to Elena. With this it's called "Send Elena $200 again" and means it. After a swap it isn't offered.

**5. No rosette over small print** (`note/note.ts`). The rosette belongs beside the large sum. On the slip with the balances, and on the one with the customer's numbers, it runs across the words, and their contrast falls to 3.4 to 1. With this it's drawn only where there is a large sum. [Before and after](../pictures/21-rosette-before-and-after.webp).

**6. Sharper pictures** (`ui/Scene.tsx`, `hall/first.ts`, `tools/hall_pictures.py`). A phone with three dots to a pixel shows the start picture at more than twice its size, and the slip beside it is razor sharp. This lets the browser choose a large file on a good line. It does nothing until there are
renders that are large enough: 2880 px wide for a computer, 1290 px for a phone, both in the shape they have now. Then `tools/hall_pictures.py` makes `first-wide-large.avif` and `first-phone-large.avif` by itself. The renders aren't in the repo, so this one was built but not seen.

**7. The slip is drawn once when it folds** (`note/note.ts`). While the slip folds on a phone its height changes in every frame, and each time all its lines were worked out again. With this they are squeezed along with it for half a second, and drawn once when it lies still. Together with patch 3 the script's
work from the yes to the folded slip falls from 718 to 404 ms on a phone slowed four times (the middle of three). How the squeezed lines look is a matter of taste, so look first.

**8. The gates for a screen reader** (`App.tsx`). It reads his sentences and nothing else: no gate that is passed, no price that ran out, no refusal. With this one polite line says "1 of 5 gates passed. Next: the amount" and so on, each once, and the call is the main part of the page (`<main>` in place of
`<section>`; nothing looks different).

**9. One line on the folded slip** (`note/note.css`, `note/Printed.tsx`, `hall/hall.css`). Three small ones. While the money goes on a phone, the folded slip prints "Sent to Elena" over "All 5 gates passed" for five seconds, because the fold lost its paper when the slip became a banknote: what is folded away is out of
sight now, and a screen reader still has it. The banknote is printed when the phone has a moment, and not in the tap that begins the call. And the mask of the window's light doesn't repeat, or WebKit draws a hairline round the light. [As it was](../pictures/01-sent-over-gates.webp).
