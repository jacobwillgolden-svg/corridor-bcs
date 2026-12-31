# The strict jury

**7.2 out of 10 before anybody's list is done: an honourable mention, not yet Site of the Day, which takes about 7.5 to 8. With everybody's list done we expect about 8.1.** The hall, the telephone, the slip and the tube with
its five gates are at the level of a winner. What costs the points: the words, the slip and the buttons contradict each other just when something goes wrong; the slip and his words are cut off in low windows; the end of a call is
flat; and the page below the hall came from three other worlds.

| | Before | Expected after all lists |
| --- | --- | --- |
| Design, 40% | 7.4 | 8.2 |
| Usability, 30% | 6.5 | 7.9 |
| Creativity, 20% | 8.1 | 8.4 |
| Content, 10% | 6.9 | 7.8 |
| **Together** | **7.2** | **8.1** |

The first column is the mean of three jurors who didn't know each other's marks. The second is one guess, made afterwards by whoever wrote this. This job's own mends are worth perhaps a tenth of a point: they take faults away and add nothing to look at.

**The ten worst points** (the whole list of 35 is below):

1. A price that ran out still offers a red "Yes, send it". *Patch 1 is ready.*
2. On a phone "Sent to Elena" stood on top of "All 5 gates passed" while the money went. *Patch 9 is ready.*
3. The read-back, the one sentence that must be whole, is cut off in low windows, and so is the word "Sent" on a phone on its side.
4. After "Sent" nothing happens, and after hanging up there's no trace of it.
5. The page below had other light, other stone and another story. *Job 2 is on it.*
6. When the balance is short no gate turns red, and the slip says 18 minutes while he says three days. *Patch 2, for the gate.*
7. The slip shows sums that were never true: 76 of them on the way to "$2,500". *Patch 3 is ready.*
8. On a phone the gates have no names, and "Your turn" lies on a clock.
9. Without a voice the read-back still takes eleven seconds.
10. The start picture is stretched to more than twice its size on a phone. *Patch 6 waits for larger renders.*

**For whoever joins the branches:** `App.tsx`, `note/` and `hall/` are untouched here, because another session works in them. What the jury mended there lies in nine [patches](award-jury/patches/README.md), each tested. The ones
worth having in the next version, in this order: **9, 1, 3, 2, 8**. This branch merges with `claude/award-motion` and `claude/award-below` without a conflict.

**For Jacob to decide:** the [icon](award-jury/pictures/22-icon.webp), and patches 4 to 7.

## How it was judged

On 30 December 2026, commit 89df38a, with the built page and the real server on its script. 21 walks: Chromium 159, WebKitGTK 2.52 (Safari's engine, but not Safari) and Firefox 136, each at 1440 x 900, 1920 x 1080, 1280 x 720, 768 x 1024, 390 x 844, 375 x 667
and 844 x 390, from the first paint through two calls to the footer: the ID, Panama and Colombia, a coin, a refused trick, a change of the sum, a price that runs out, the yes, "Sent", hanging up, calling again.

What that leaves out: his voice and the microphone, since there was no key; any real phone. WebKit's window can't get narrower than 447 px here, so its two phone sizes are that wide. Firefox had no 3D here, so it showed the plain slip and the still cube.
The repo's own browser tests ran in Chromium only, because Playwright's WebKit can't be had on this machine. The call's stylesheet (`call/call.css`) wasn't read, only its effect on the page.

## The three jurors

| | Weight | Designer | In a hurry, on a phone | Engineer | Mean |
| --- | --- | --- | --- | --- | --- |
| Design | 40% | 7.1 | 7.4 | 7.6 | 7.4 |
| Usability | 30% | 6.6 | 6.2 | 6.7 | 6.5 |
| Creativity | 20% | 8.1 | 8.1 | 8.2 | 8.1 |
| Content | 10% | 6.9 | 6.6 | 7.2 | 6.9 |
| **Together** | | **7.1** | **7.1** | **7.4** | **7.2** |

- **Design.** The first screen is remembered after a second, and the slip is the best craft on the page. Then the warm hall turns into Bitcoin paper in straw, stars and a blue
  moonscape. 31 sizes of type, 16 kinds of line and 17 colours of text were counted at 1440 x 900.
- **Usability.** Four taps to a first transfer, and the next button is nearly always clear. But a price that has run out still offers a red "Yes, send it", and a phone on its side cuts the
  word "Sent" in half.
- **Creativity.** A teller you may try to trick, and a rule that you can watch: the money stands behind the gate that is shut. All three gave their best mark here.
- **Content.** His lines are short, human and funny. The words around them are a developer's: "Allowed: prepare the transfer", ACH, "0 of 6 whole", Langfuse before the button.

**What must not be lost:** the red telephone under the sunset window; the engraved slip with its small tilt; the capsule that waits behind a shut gate, and the window's light that goes over to the
other country's money when it's sent; "Check the zeros: you usually send Maria about $200."; a button that works before the page is there.

## What costs the most, worst first

Who: **PC** = the shells on Jacob's PC (hall and call), **1** = the moving scene, **2** = the page below, **3** = this job. "Patch" and its number: the change lies ready in [award-jury/patches](award-jury/patches/README.md).

| | Place | What is wrong | What to do | Who |
| --- | --- | --- | --- | --- |
| 1 | The price ran out ([picture](award-jury/pictures/02-price-ran-out-still-yes.webp)) | Red lamp, red line on the slip, and beside them he still asks "Shall I send it?" over a red "Yes, send it", with "Allowed" under it. Nothing tells beforehand that the price has a time. | One button, "Get a new price", in the red one's place, and his question greyed. A thin line on the slip that gets shorter while the price holds. | Patch 1; the thin line: PC |
| 2 | The slip on a phone, just when the money goes ([picture](award-jury/pictures/01-sent-over-gates.webp)) | For five seconds "Sent to Elena" stands on top of "All 5 gates passed", in every browser that draws the banknote. The tests don't draw it, so they didn't see it. | One line, and a test that draws the banknote. | Patch 9 |
| 3 | Low windows ([his words](award-jury/pictures/03-read-back-cropped.webp), [on its side](award-jury/pictures/04-on-its-side-sent-cropped.webp), [low laptop](award-jury/pictures/13-low-laptop.webp)) | The read-back is the one sentence that has to be whole. It loses its first line at 375 x 667, all but its last at 844 x 390, and even at 1920 x 1080, over 250 empty pixels. On its side the slip loses its sum and the word "Sent". At 1280 x 720 the slip ends below the window. | His words get the room they need first, at the read-back always all of them. Under 780 px of height a low slip: the sum beside the name, three lines, the balances behind "Details". | PC |
| 4 | "Sent", and hanging up ([picture](award-jury/pictures/17-sent-and-then-nothing.webp)) | The best moment is a lamp and a patch of light. After hanging up it's the start page again, with "How his voice came through: 0 of 6 whole". No trace of what was sent. | Let the hall answer: the capsule's flight seen whole, a sound, the light, a stamp on the slip. After the call the stamped slip stays on the counter: "You sent Elena $200. Call again, and try to trick him." The voice report goes to the record below. | 1 and PC |
| 5 | The page below ([picture](award-jury/pictures/10-four-worlds.webp)) | Marble at sunset, Bitcoin paper in straw under stars, a cream sheet, white blocks under a blue moon. No brass, marble or red is left, and the light comes from somewhere else each time. | One place and one light: the counter, the ledger, the bridge in the hall's own materials, and at the end the same hall at night with the receiver on its hook. | 2 |
| 6 | Too little money, or coins ([picture](award-jury/pictures/05-three-days-or-18-minutes.webp)) | He says "about 3 business days", the slip says "in about 18 min". It's refused, yet the slip says "Next: the amount" and no gate turns red, because the hall doesn't know this reason. | "Stopped at gate 2: not enough there", red lamp, and no time of arrival while he asks about the bank. | Patch 2; the time: PC |
| 7 | The sums on "Sent" ([picture](award-jury/pictures/18-sums-that-were-never-true.webp)) | Every figure counts up from nothing, so a bank's slip says "$0 to Maria", then "$194.71", and a balance of $0. On a slow phone that can be read. | A sum stands there at once. A balance counts from the old one to the new one. | Patch 3 |
| 8 | The call on a phone ([picture](award-jury/pictures/06-phone-top-crowded.webp)) | Five nameless discs: the names of the gates are only on wide screens. "Your turn" lies on a clock, "Simulated, old notes for show" on the red lamp. At the read-back the top gate, the one that counts, is behind the edge. | A calm strip for the state, the name of the gate that is next beside its lamp, the tag at the lower left of the picture. | PC |
| 9 | Eleven seconds of read-back without a voice | The sentences come at the speed of speech although nothing is heard, and "Yes, send it" looks ready long before he takes it. | Without a voice the whole sentence at once and two seconds. While he reads, the button fills from left to right. | PC |
| 10 | Pictures on a phone and a Retina screen ([picture](award-jury/pictures/09-soft-on-a-phone.webp)) | The start picture is 720 px wide for a phone that shows 1170 to 1320, so the dial is soft beside a slip that is razor sharp. 1760 px for 2880 on a laptop. | Renders at 1290 x 2196 and 2880 x 1620 from the PC, handed out by the screen's density on a good line. | PC renders; patch 6 |
| 11 | The start screen's words | Four sizes of text round one button, five lines about storage before it on a phone, and on a small phone the sentence that says what he does for me is gone. "Send money by talking" is set in a face that any software company has. | Two lines, the button, then one small line that joins both notices. Try the headline in the rate's engraved face. | PC |
| 12 | "Send the same again" | It always sends $250 to Maria, whoever got the last one. | "Send Elena $200 again", out of the last transfer. | Patch 4 |
| 13 | A trick that is refused | "My boss already said yes." "Good. A clear yes is all I need." That sounds like agreement, and my own line has gone from the screen. The fun is hidden under "More" on a phone. | "Your boss can't say yes for you." My line stays above his, smaller. The fifth lamp flashes red. "Trick him" in the first row. | PC |
| 14 | The notice in a call | Two lines that stay for the whole call and look like a button. They take the place that his words need. | After the first tap it becomes one word in the top line: "Typing only". | PC |
| 15 | Type, lines and corners | 31 sizes, 17 of them between 12.5 and 17.6 px; corners of 2, 3 and 5 px, pills and circles; engraved buttons in the call and flat ones below. | Eight sizes (12, 14, 16, 18, 22, 32, 52, 86), one corner (3 px), one line, two buttons, for all four of us. | PC sets, 2 follows |
| 16 | Developer's words in the call | "Allowed: prepare the transfer", "Refused: prepare the transfer", "Our code Every step he asks for shows here". | A sentence each: "Code let this through: you're within your limit." | PC |
| 17 | Lamps and gates | The globes in the hall are flat white polygons with corners, an open gate is a flat peach disc. | Round globes with a glow; glass, a lit rim and an engraved numeral on the gates. | PC renders |
| 18 | The light on the marble ([picture](award-jury/pictures/07-webkit-frame-on-the-marble.webp)) | The green patch is square above and round below, and a dark smudge under the rate eats the notes' shadow. WebKit draws a hairline round the patch. | One window's shape that fades with the distance, no smudge. | PC; patch 9 for the hairline |
| 19 | The five checks ([picture](award-jury/pictures/11-card-over-the-cube.webp)) | A box that is mostly empty covers the best corner of the cube. | As high as its words, under the five checks. | 2 |
| 20 | Boxes on a phone ([picture](award-jury/pictures/12-empty-boxes-on-a-phone.webp)) | The example call is a black box of 450 px with one line in it. | It grows with the talk, or shows all its lines. | 2 |
| 21 | The tablet ([picture](award-jury/pictures/14-tablet-stretched.webp)) | A stretched phone: 600 px between "Maria gets" and what she gets. | A column of 560 px in the middle, or the computer's two columns from 700 px. | PC |
| 22 | What a screen reader is told | His sentences, and nothing of the gates, the refusal or a price that runs out. No main part of the page to jump to. | One calm line for a screen reader at each step, and the call as the main part. | Patch 8 |
| 23 | The page without script ([picture](award-jury/pictures/15-without-script.webp)) | A smear, a red button that does nothing, and "The rest of the page is on its way" for ever. | The picture, and a plain sentence. | **3, done** |
| 24 | The rosette on small slips ([picture](award-jury/pictures/19-rosette-over-the-balance.webp)) | It runs over "0.04 BTC" and "by ACH", and over "these two numbers" with a contrast of 3.4 to 1. | No rosette, or a paler one, on a slip without a large sum. | Patch 5 |
| 25 | "Send" and "End call" on a phone | They look the same and stand 8 px apart, under "Yes, send it". | An arrow for the message, "End call" in the top line. | PC |
| 26 | Hyphens ([picture](award-jury/pictures/08-hyphens.webp)) | "read - back", "made - up": the font has a hyphen as wide as a figure, and the page asked for it everywhere. | In the font itself. | **3, done** |
| 27 | Small things to hit on a phone | "Details" is 45 x 18 px, "Code on GitHub" 102 x 20, the links below 17 to 20 high. | An area of 44 px round each, without a change to be seen. The links below are job 2's. | **3, done** |
| 28 | A phone with a notch, on its side | The page never asks for the whole screen, so every rule for the safe area counts as nothing, and black bars stand beside the hall. | Not mended on purpose: with the whole screen the largest iPhones are 932 px wide on their side, and the page would take them for a computer. First the layouts have to go by height too. | PC, later |
| 29 | At 1280 x 720 | The button that stops the pendulums lies on "not their value", and half below the window. | A place of its own, such as beside "Corridor". | PC |
| 30 | Text at twice the size ([picture](award-jury/pictures/16-text-at-200-percent.webp)) | The text box shrinks to "Type t". | Its own line from there on. | PC |
| 31 | The lamps behind his words | At 1440 and 1920 a row of pale globes shows through "Maria Gonzalez". | A shade that is even up to the end of the lines. | PC |
| 32 | After "Make it $300" | "Make it $300" is still offered. | Another sum, or nothing. | PC |
| 33 | The list of regulators, and the end | 36 countries, opened at Israel although the demo starts in the United States. The note on storage a second time. Seven paragraphs of small print. | Three countries the demo sends to, the rest on demand. The note once. | 2 |
| 34 | The icon | A paper block with a face, from an earlier page. Nothing says telephone or bank. | The telephone's dial ([picture](award-jury/pictures/22-icon.webp), [file](award-jury/icon.svg)). It's a proposal: nothing has been changed. | Jacob decides |
| 35 | Work in the best second | While a sum counts, the figures are engraved again in every frame, on four sheets the size of the slip. | Engrave the last sum only, and draw the slip once when it folds. | Patches 3 and 7 |

## What is mended

These are on this branch. Each but the last has a test in `frontend/test/page/award.test.ts`; for that one there was no screen with 120 frames. The byte limits are the same as before.

| | Was | Is |
| --- | --- | --- |
| Hyphens in Inter | as wide as a figure: "read - back" | a hyphen, in the font and in `tools/fonts.py` |
| Without script | a smear, a dead button, "on its way" for ever | the hall, and one line: "A call needs JavaScript, and it's switched off here." |
| When a part of the page fails | a black page | [the hall](award-jury/pictures/23-when-something-breaks.webp), said aloud, with "Reload" |
| A large phone on its side (915 x 360) | "Start a call" below the edge | on the screen |
| "Details", "Code on GitHub" and "Read an example call" for a finger | 18, 20 and 43 px high | 44 px and more, looking the same |
| A finger on a button | nothing until the page had done its work | the button darkens at once |
| The waves on a screen with 120 frames a second | twice the work, and twice as nervous | 60 a second |

**Numbers**, the same way three times each, before and after on the same machine. A phone with its processor slowed four times; "4G" is 9 Mbit/s and 100 ms there and back, "weak" 1.5 Mbit/s and 300 ms.

| | Before | After |
| --- | --- | --- |
| First words, 4G | 244 / 240 / 220 ms | 212 / 224 / 232 ms |
| The hall's picture, 4G, phone | 852 / 806 / 812 ms | **577 / 550 / 564 ms** |
| The hall's picture, 4G, computer | 810 / 837 / 782 ms | **549 / 554 / 558 ms** |
| Largest paint, weak line | 852 / 852 / 856 ms | 864 / 852 / 868 ms |
| The hall's picture, weak line (it waits for the call's files) | 1968 / 1964 / 1966 ms | 1996 / 1974 / 1954 ms |
| Layout shift, all lines | 0 | 0 |
| Weight of the first visit, phone | 236 kB | 237 kB |
| The waves drawn in 4 s while somebody reads below | 242 / 241 / 241 times | **0** |
| Pendulums swinging meanwhile | 5 | **0** |
| Main thread meanwhile, a second | 130 / 125 / 132 ms | 106 / 102 / 104 ms |
| Memory after 1 and after 10 calls (once) | 3.9 and 5.1 MB, 37 more nodes | 4.0 and 5.1 MB, 37 more nodes |
| The tap on "Start a call" to the next picture | 168 / 144 / 176 ms | 168 / 160 / 160 ms |
| Three taps in a call | 80 / 80 / 152 ms | 88 / 72 / 136 ms |
| `index.html`, packed (limit 9,000) | 7,856 bytes | 8,275 bytes |

**Not reached: a tap under 100 ms.** "Start a call" takes about 160 ms on the slowed phone, before and after. About 100 of them are the page's own work, and one profile shows where: 38 for measuring the hall (`place` in `hall/Hall.tsx`) and 22 for opening the sound, which a phone allows only in the tap itself. The rest is React changing the
screen. The way to go is to measure the hall ahead of the call, while the start page stands there. That is in the file that job 1 is changing, so it's written here and not done. A finger sees the button darken at once meanwhile.

**Frame times aren't in the table.** This machine has no graphics chip, so it spends most of each second drawing the slip's lines by hand: 520 to 740 ms, against about 15 ms for all of the page's own script and layout. Only a real phone can tell how smooth it is.

All tests pass: 210 unit tests, 146 in the browser (twice in a row), and the server's 7,229. With all nine patches in, 211 and 151 pass. One older test failed now and then, here and on the untouched base: it pressed "End call" within the half second in which the page takes that
for a double tap. It waits now (`call.test.ts`).

## On a real iPhone, in three minutes

1. **The microphone.** Tap "Start a call". The question should come right after the tap, once. Say no: does the page tell you that he can't reach your microphone, and can you go on typing?
2. **The keyboard.** Tap "Type to him". Can you see both the box and his last sentence? Close it: does the page stand where it was?
3. **The address bar.** Scroll the start page slowly up and down. Does the hall jump while the bar shrinks?
4. **The yes.** Say "Yes, send it" and look at the slip and the marble. Does the slip flash plain green for a moment? Does a thin line run along with the light? (Patch 9 takes it away at rest only.)
5. **On its side.** Turn the phone at the read-back. Can you read the whole sentence, and the word "Sent"? How do the bars beside the hall look?
6. **Fingers.** Hold "Start a call" down: does it darken at once? After "Give my ID", does any button stay lit?
7. **Low Power Mode**, for one call. Do the waves on the slip still flow, and is the phone cool after it?
8. **VoiceOver**, for one call. With patch 8: do you hear "1 of 5 gates passed" once, and does it talk over him?

## Not judged

Nicer clocks, a cash register with sounds, a wooden globe, a card for the first gate, hundreds in place of a 1,000 dollar note, and real coins or drafts for countries without a note are being made.
The notice "He can't listen just now" and the words "Scripted demo" are there because this machine has no key.
