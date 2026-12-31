/** The moments of a call that something can hang on to: the sounds, the cash register, the globe and the customer card that come later. The scene says
 *  when each happens, at the very instant when the eye sees it, and never before the server has said so.
 *
 *      import { on } from "../scene/moments";
 *      const off = on("gate-open", ({ at, strength }) => ...); // `at`: which gate
 *
 *  `strength` runs from 0 to 1: how hard a thing lands, so how loud it would be. */

export type Moment =
  // The shots, as handover/award-motion.md has them. Each holds until the next one begins.
  | "arriving" // The light begins to come up along the hall.
  | "waiting" // The hall is lit, and nobody is calling.
  | "lifting" // The button is pressed: the receiver comes off its cradle.
  | "who" // He asks who is calling. For the customer card: it's laid down here.
  | "known" // They are known. For the customer card: it's pushed across, and its fingerprint is what opens gate 1.
  | "amount" // There's a price. For the cash register: its tabs come up with the sum. For the globe: it turns to the country.
  | "holds" // The price is locked, and its time runs.
  | "read-back" // He reads it out. The calmest moment: nothing may begin here.
  | "heard" // They have heard it to its end.
  | "yes" // They said something like a yes, and the server hasn't answered.
  | "sent" // The server has sent it. For the cash register: its drawer.
  | "refused" // A rule said no.
  | "ran-out" // The price has run out.
  | "held" // A person has to look at it first.
  | "hanging-up" // The call is over: the receiver goes back.
  // What can be heard, one by one.
  | "receiver-off" // The receiver leaves its cradle.
  | "receiver-on" // The receiver lands on its cradle.
  | "note-dealt" // A note lands on the marble. `at`: which one.
  | "light-lands" // The sun has come to rest. `at`: 0 dollars, 1 the rate, 2 the other money.
  | "roll-off" // The roll leaves the notes and slides over the marble.
  | "roll-in" // The tube draws the roll in at its foot.
  | "roll-stops" // The roll comes to rest under a gate, on its cushion of air. `at`: the gate it waits for.
  | "roll-out" // The roll leaves the tube at the top.
  | "roll-back" // The roll has fallen all the way back.
  | "gate-open" // A shutter hits its stop as it opens. `at`: which gate, from 0.
  | "gate-passed" // The roll goes through a gate. `at`: which one.
  | "gate-shut" // A shutter falls shut, softly.
  | "gate-refused" // The red shutter slams. The hardest sound in the hall.
  // The balance, while metal is traded (metals/works.ts).
  | "metal-set" // A piece of gold or silver, or some grains, lands in the left pan.
  | "weight-set" // A brass weight lands in the right pan. `at`: how many milligrams it has.
  | "beam-level" // The beam has come to rest, and is level.
  | "metal-over"; // The metal is set down on the marble, on the caller's side or the banker's.
export type Told = { moment: Moment; at: number; strength: number };

const listening = new Map<Moment | "*", Set<(told: Told) => void>>();

/** Hears of a moment, or of all of them with "*". Gives what ends it. */
export function on(moment: Moment | "*", run: (told: Told) => void): () => void {
  const all = listening.get(moment) ?? new Set();
  listening.set(moment, all.add(run));
  return () => void all.delete(run);
}

/** Runs once at that moment, and after `ms` at the latest: the hall may not be there, or stand still. Gives what takes it back. */
export function once(moment: Moment, at: number, ms: number, run: () => void): () => void {
  const now = () => (end(), run());
  const timer = setTimeout(now, ms), off = on(moment, (told) => told.at === at && now());
  const end = () => (clearTimeout(timer), off());
  return end;
}

/** It's also an event on the document, "moment", for what isn't part of the page's own code, such as the tests. */
export function tell(moment: Moment, at = 0, strength = 0.5) {
  const told: Told = { moment, at, strength: Math.max(0, Math.min(1, strength)) };
  if (typeof document !== "undefined") document.dispatchEvent(new CustomEvent("moment", { detail: told }));
  for (const run of [...(listening.get(moment) ?? []), ...(listening.get("*") ?? [])]) {
    try {
      run(told);
    } catch (cause) {
      console.warn(`Something that waits for "${moment}" went wrong.`, cause); // Never the call's business.
    }
  }
}
