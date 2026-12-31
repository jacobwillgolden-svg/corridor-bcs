# The hall as one scene that moves

**It moves.** On `claude/award-motion`, made on `claude/marble-hall` at `89df38a`. A call is now one story in shots: the light comes up along the hall, the
receiver leaves its cradle while the camera leans over the counter, the notes are dealt, the roll slides into the tube and rises gate by gate, everything
holds its breath while he reads it back, and at "sent" the air lights the brass and the money is gone. All 224 unit tests and 153 browser tests pass, in
Chromium, and the byte limits hold. In WebKitGTK, which has Safari's engine but isn't Safari, I went through one call at two sizes by hand: no error, and the pictures are right. **Not tried:
Safari itself, and a real phone.**

Look first at [the film on a computer](award-motion/computer.mp4) and [the film on a phone](award-motion/phone.mp4), 16 seconds each, from the first paint to "sent". The shots at
1440 x 900, 1280 x 720 and 390 x 844 are in the folders beside them, and with less motion wanted in `computer-still` and `phone-still`.

## The shots

"Leads" is the one thing the eye should follow. Whatever isn't named stands still. Times are from the moment the page learns of it.

| Moment | What moves | How long | The eye follows | What stays still |
| --- | --- | --- | --- | --- |
| **Arriving** | The light comes up along the hall from its far end: vault and floor, the chandeliers one behind the other, the sun, the telephone last. A returning visitor gets a short one. | 1.35 s, again 0.45 s | the light, and it ends on the telephone | The headline and the button. They are there from the first paint. |
| **Lifting the receiver** | The receiver comes off its cradle, and the camera rises and leans over the counter. The two pictures of the hall change places on the way, with the telephone on the same spot in both. | 1.1 s | the receiver | The words |
| **Who's calling** | The first shutter swings open, its lever flicks out. | 0.5 s | gate 1 | Counter, light, camera |
| **The amount** | The notes are dealt on to the marble one by one, then the sun finds them. The roll slides to the foot of the tube and is drawn in. | 0.6 s, 0.8 s, 0.75 s | the notes, then the roll | Hall, receiver |
| **Price holds** | Gates 2 and 3 open in turn, each as the roll comes near, and it rises through them on a cushion of air. While the price runs, it floats: it swings a hair's breadth, as slowly as breath. | 0.4 s, then until he reads it back | the roll | Light, notes |
| **The read-back** | Nothing. The hall steps back into the shade and the roll comes to rest. Only the slip's lines answer his voice. | 0.9 s to get quiet | the slip | everything else, the camera too. Only the pendulums go on, in the shade. |
| **Heard to its end** | Gate 4 opens and the roll goes up one floor. The hall comes back out of the shade. | 0.8 s | the roll | Notes, camera |
| **The yes** | The sun walks from the dollars to the rate. The roll presses up against the last gate, and waits. | 1.9 s, or until the server answers | the light | Gates: nothing opens before the server has said so |
| **The money's way** | Gate 5 opens. The air comes up the tube and lights the brass gate by gate, the roll gives way a little, and then it's gone. | 0.75 s | the light on the brass, then the roll | Light, slip's lines |
| **Sent** | The sun goes on to the other country's money, and as it lands the slip rings out once. | 1.9 s | the light, then the slip | Tube |
| **Hanging up** | The camera goes back to where it was, the receiver comes down on its cradle. | 0.8 s | the receiver | The words |

What goes wrong has its own moments: a **refused** gate shuts red, hard and once, and the roll gets a knock and settles. When the **price runs out**, the air
goes out of the tube: the roll sinks back to below gate 2. A transfer that is **taken back** falls down the tube, slides out at its foot and is gone from the counter.
Whatever is on its way when the next news comes changes course from where it is, with the speed it has.

## What it's made of

Everything is in `frontend/src/scene/`. No library, no WebGL, and no new picture of the hall: the telephone, its receiver and cord, the tube and the marble are
cut in the browser out of the pictures that it has already. The masks and the patches behind them weigh 23 kB for the first screen and 34 kB for the call, and come only when the line has room for the counter.

| File | What it does |
| --- | --- |
| `time.ts` | **The one file for time.** Nine materials, such as brass, paper, air and wood, and a few lengths. In TypeScript a `Spring`, which can turn round at any moment and keeps its speed. In CSS `var(--as-brass)` with `var(--as-brass-ms)`, and so on. |
| `moments.ts` | The moments, with a line on each. `on("gate-open", ({ at, strength }) => ...)`. |
| `shots.ts` | Which shot it is, worked out from `gates.ts` and nothing else. |
| `tube.ts` | The money's way as plain numbers. It runs after the server's word and has no timetable, so it can be interrupted anywhere. |
| `camera.ts` | Where things are for a camera that moves a little, and for a receiver that is so far off its cradle. |
| `stage.ts`, `Way.tsx`, `useShots.ts`, `light.ts` | Put all that on the page. |
| `frame.ts` | One clock for all of it. It stops in a hidden tab, out of view, and with less motion wanted. |
| `arrive.css`, `scene.css` | The light at the start (in the page itself), and the rest (with the counter). |

`tools/depth_pictures.py` makes the masks and patches out of the finished pictures. `tools/film/` films the page frame by frame, and measures it.

## Hooks for what comes later

The hall carries the shot as `data-shot`, so styles can go by it, and every moment is also an event on the document. `strength` runs from 0 to 1.

| For | Wait for | Note |
| --- | --- | --- |
| Customer card | `who`: it's laid down. `known`: it's pushed across | Material `paper`. `gate-open` with `at` 0 follows by itself. |
| Cash register | `amount`: the tabs come up. `sent`, or better `roll-out`: the drawer | Materials `brass` and `wood`. `amount` is told also when the price and its lock come in one breath. |
| Globe | `amount` | Material `wood`. The country is in `on.country` (`hall/Counter.tsx`). |
| Sounds | `receiver-off`, `receiver-on`, `note-dealt`, `roll-off`, `roll-in`, `gate-open`, `gate-passed`, `gate-refused`, `gate-shut`, `roll-stops`, `roll-out`, `roll-back`, `light-lands` | Each comes at the instant when the eye sees it, once. `gate-refused` is the hardest. Nothing may begin during `read-back`. |
| New clocks | nothing | They stand in `.far` and in `data-depth="hall"`, and move with the hall. |

A new thing on the counter goes inside `data-depth="counter"` if it lies flat, or gets a `data-depth` of its own with `upright()` in `camera.ts` if it stands.

## Changes in files of others

| File | What |
| --- | --- |
| `App.tsx` | One word more for the hall: `speaks`. |
| `first.ts`, `first.css` | `arrive.css` comes along. The words of the first screen no longer slide in: they are there from the first paint. `.late` had nothing left to do. |
| `hall/Hall.tsx` | Three boxes round what was there (`first-view`, `far`, `call-view`), the four shades, `--x`, and what it hands on. |
| `hall/Counter.tsx` | The layers stand in four boxes (`data-depth`): hall, counter, telephone, tube. `useShots` and `useLinger`. |
| `hall/Tube.tsx` | The gates and the roll moved to `scene/Way.tsx`. The names are a list of their own, since small print stands still. |
| `note/Printed.tsx` | The slip's wave waits until the light has landed. |
| `README.md` | One paragraph. |

### Line by line, where another session works too

As a patch against `89df38a`, for these five files alone: [shared-files.patch](award-motion/shared-files.patch). It applies to `claude/marble-hall` as that is now. The scene needs
all of it, and `frontend/src/scene/` beside it. If one of these files has changed on the other side, take the other side's version and put these in by hand:

| File | Lines here | Change |
| --- | --- | --- |
| `App.tsx` | 604 | `speaks={callState === "speaking"}` for `<Hall>` |
| `note/Printed.tsx` | 5, 32, 34 to 35 | The import of `once`; `wave()` runs with `once("light-lands", 2, ...)`. |
| `hall/Hall.tsx` | 9, 44, 84 | `useLight`, and its class names on `.hall` |
| | 27, 98 | `speaks` comes in. `<Inside>` gets `here`, `speaks` and `still` besides. |
| | 70 | `--x` beside `--scale` |
| | 85 to 93 | `.first-view` and `.far` round the shadow, the first picture and the clocks. After them `.near` and `.lights`, both empty. |
| | 96 | `.call-view` round `.hall-picture` |
| `hall/Counter.tsx` | 14 to 16 | Imports |
| | 85 | `className="theirs"` on the other country's note |
| | 125 to 130 | The new properties, `useShots` and `useLinger` |
| | 136 to 156 | **The larger one.** The same layers, in four boxes with `data-depth`. The order is new: money, sun and rate now lie under the telephone and the tube. |
| | 160 | `<GateNames>` stands outside the boxes. |
| `hall/Tube.tsx` | all | **The larger one.** The gates and the capsule went to `scene/Way.tsx`, the names to `GateNames`. A new gate or lamp drawn in the old file has to be put into `Way.tsx`, or nobody sees it. |

Nothing was changed in `call/`, in `hall/hall.css`, in the other files of `hall/` and `note/`, or in `tools/hall_pictures.py`. The small print over the waves is left alone.

The hall as it stands still after a call has no trace of what was sent. The jury asks for a stamp on the slip and for the slip to stay on the counter (its point 4): the moment for it is `sent`,
and the place is the slip's own file.

`shareFor` and `between` in `hall/way.ts` and the red gate pictures are no longer used by the page, only by a test. They can go.

## Joining, in this order

1. **This branch into `claude/marble-hall`.** It fits as it is: nothing new was there when this was written.
2. **`claude/award-below`, then `claude/award-jury`.** I joined all three in a scratch copy, with `award-below` at `f12cadd` and `award-jury` at `9b5908d`. This branch had no conflict with
   either. They have one between themselves, at the end of `App.css`: take the one from below, and put the jury's new `.page-broken` rules in. Then 229 unit tests and the 98 browser tests that I ran on it passed.
3. **New clocks, or any new render of the hall.** Then run `python tools/depth_pictures.py`, or the old clocks shine through behind the receiver. A unit test goes red until that's done.
   It holds as long as the cameras and the telephone stay where they are. A mask of the telephone and of the tube straight from Blender would be better still than my outlines.
4. Card, register, globe, and the sounds last, when everything they belong to is in its place.

## Measured

On this computer, without a graphics chip, against the base. The middle of three runs, of nine for the first paint. The base was measured an hour earlier. "4x" is a processor slowed four times.

| | Base | Now |
| --- | --- | --- |
| First paint, phone, 4x, slow line | 384 ms | 388 ms |
| First words | 436 ms | 464 ms |
| The largest text | 1,176 ms | 464 ms |
| The page itself, limit 9,000 bytes | 7,856 | 8,068 |
| What a call needs, limit 13,000 | 12,961 | 12,961 |
| The rest of the first screen, limit 90,000 | 85,277 | 85,712 |

The page's own work for one frame, in milliseconds, and how many frames came in that time:

| Moment | Phone 4x, base | now | Phone 6x, base | now | Computer 4x, base | now |
| --- | --- | --- | --- | --- | --- | --- |
| Lifting | 6.6, 76 frames | 9.5, 74 | 11.4, 70 | 14.9, 68 | 11.6, 51 | 17.5, 48 |
| The amount, price holds | 6.3, 126 | 7.4, 127 | 9.9, 117 | 11.7, 121 | 10.9, 124 | 13.9, 89 |
| Read-back | 2.6, 73 | 4.0, 72 | 2.8, 72 | 6.1, 72 | 5.8, 72 | 8.9, 53 |
| Sent | 7.6, 154 | 7.3, 152 | 10.7, 143 | 10.2, 136 | 10.6, 147 | 11.0, 106 |
| Hanging up | 5.4, 78 | 5.2, 78 | 7.5, 79 | 7.2, 78 | 11.2, 57 | 10.9, 50 |

On a slowed phone it costs about half as much again while the camera travels, and hardly more after that. The longest single frame there is the tap itself: 0.18 s at 4x and 0.33 s at
6x, and it was 0.17 and 0.23. On the computer there are fewer frames than before. Most of that is the drawing, which a graphics chip would do, but nobody has seen it on one yet. The first
words come some 30 ms later, because all of them come at once now, and the largest 0.7 s earlier.

Two things in the hall aren't only transform and opacity: a soft edge on the picture while a phone's camera travels, and the shape that a lens cuts out of its shutter. Neither changes while it
moves.

## What looked cheap, and was mended

1. Two telephones over each other when the pictures changed. A black gap at the edge as the camera went back. A white smudge where the cord had been. The hands of the clocks over the bare shadow.
2. All gates opening at once, long before the roll. The brass red-hot. The roll there before the notes. On a phone a black band above the picture, and two texts on the folded slip.
3. A pale film on the shut lenses. The money's exit over in a blink: now the air comes first.
4. In WebKit the telephone lost its shoulders and its cradle at the first tap: the engine drops what is on a canvas when its layers change. The pieces are pictures now, and a test keeps it so.

The tests found four faults that nobody would have seen on a film: the roll and gate 2 waiting for each other when the price ran out, a first frame that was forgotten, the moment
`amount` left out, and a receiver that landed without a word every other time.

## What only a real phone can show

- Whether the lift runs smoothly on an iPhone and on an Android phone of a few years ago, and whether the hall comes back sharp after it.
- Safari itself: whether the telephone stays whole, also after a few calls in a row, and whether the soft upper edge holds while the camera travels.
  A Safari older than 17.2 gets simpler curves.
- How deep the hall feels when a finger scrolls it, and whether the roll can be seen well enough at that size.
- Battery and warmth in a long call. The roll floats as long as a price holds and he isn't reading it back.

## For Jacob

1. **Should the hall go after the cursor during a call as well?** My pick: yes, as it is now, by up to 15 pixels at the front edge, and not at all while he reads back. If it draws the eye from the slip, `GLANCE` in `stage.ts` is the one number.
2. **Should the roll sink as a price runs out, like sand in a glass?** My pick: yes, later, once the clocks and the register are in. The page knows the time that's left, and the tube only has to be told.
3. **The button that stops everything isn't on a phone.** My pick: put it there as well, small, since the roll now floats for longer than five seconds. I left it alone because it belongs to the jury for phones.
