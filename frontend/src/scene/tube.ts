/** How the money goes: over the marble, in at the foot of the tube, up through its gates and out. Only the movement is here, as plain numbers, so it can
 *  be tried out without a page (test/scene.test.ts). Way.tsx draws it.
 *
 *  What the server has said is the `truth`, and this runs after it: a shutter opens only once its gate has been passed for real, the roll waits under
 *  the first shutter that is shut in the picture, and leaves only after "sent". It has no timetable. Each thing looks at each moment where it ought to
 *  go, so news that comes in the middle of a movement bends it, and a fast caller never waits for it. */

import type { Seal } from "../hall/gates.ts";
import { GATES, pointAt, WAY, type Point } from "../hall/way.ts";
import { tell } from "./moments.ts";
import { MATERIALS, Spring } from "./time.ts";

export type Truth = {
  seals: Seal[];
  priced: boolean; // There's money on the counter.
  sent: boolean;
  calm: boolean; // He reads it back.
  pressed: boolean; // They have said something like a yes.
};

/** The way over the marble, from the notes to the foot of the tube, in the picture's own measure: where the middle of the roll goes, in four points. */
const PILE: [number, number][] = [[1052, 838], [1250, 846], [1490, 770], [WAY[0][0], WAY[0][1]]];
const PILE_SIZE = 1.22; // It's nearer to us there.
/** How long both parts are, in the picture's pixels. The roll's place is one number: below zero it's on the counter, above it in the tube. */
export const COUNTER = 575;
const HEIGHT = WAY[0][1] - WAY.at(-1)![1];
export const TOP = HEIGHT;

const shareAt = (y: number) => {
  const above = Math.max(1, WAY.findIndex((point) => point[1] <= y)), [from, to] = [WAY[above - 1], WAY[above]];
  return from[4] + ((to[4] - from[4]) * (from[1] - y)) / (from[1] - to[1]);
};
/** How far up each gate is, and where the roll waits below it: half-way from the last one, as the picture has room for it there. */
export const AT = GATES.map((y) => WAY[0][1] - y);
export const WAITS = AT.map((at, i) => (i ? (AT[i - 1] + at) / 2 : 0));
const HALF = 53; // Half the roll's height.

const bezier = (t: number, i: 0 | 1) => {
  const [a, b, c, d] = PILE.map((point) => point[i]), u = 1 - t;
  return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d;
};

/** Where the roll is drawn: x, y, turn and size. */
export function placeOf(at: number): Point {
  if (at >= 0) return pointAt(shareAt(WAY[0][1] - Math.min(at, TOP)));
  const t = Math.min(1, 1 + at / COUNTER), size = WAY[0][3] * (PILE_SIZE + (1 - PILE_SIZE) * t ** 1.6);
  return [bezier(t, 0), bezier(t, 1), WAY[0][2] * t ** 3, size, 0];
}

const UP = 5200; // The most that the air pushes with, and the most that things fall with, in pixels a second, a second.
const DOWN = 3400;
const OUT = 3600; // All five open: nothing holds it any more.
const BLOWS = 1500; // How fast the air comes up the tube before it takes the roll along, in pixels a second. The brass lights up where it is.
const SINKS = 300; // And how the roll gives way before it goes.
const SLIDES = 5.2; // What brakes it.
const AIR = MATERIALS.air;
const W = (2 * Math.PI) / AIR.response;
const OPENS = 0.5; // As far as a shutter has to be open for the next to begin, and for the roll to go on.
const AHEAD = 190; // Pixels. A gate opens for the roll when it comes near, so the two go up together.
const FLOATS = { by: 2.6, every: 4.4 }; // Pixels, and seconds: as slowly as breath.
const AFTER = 0.62; // Seconds. First the notes are dealt, then the roll leaves them.
const PRESSES = 9;
const KNOCK = 210; // What a slammed gate does to what waits below it, in pixels a second.

export type Tube = {
  /** How far each shutter is open, how far each red one is shut, and how far each lever is out. 0 to 1, and a little beyond. */
  readonly shutters: readonly { open: number; red: number; lever: number }[];
  /** The roll, or null when there's none. */
  readonly roll: { at: number; speed: number; seen: number; tilt: number } | null;
  /** How much light each gate's brass has from the roll that goes by. */
  readonly lit: readonly number[];
  want: (truth: Truth) => void;
  step: (seconds: number) => boolean;
  rest: () => void;
};

export function tube(): Tube {
  const { brass, slam, hand } = MATERIALS;
  const gates = GATES.map(() => ({ open: new Spring(0, brass), red: new Spring(0, slam), lever: new Spring(0, { response: 0.24, damping: 0.42 }), hit: false, slammed: false }));
  const tilt = new Spring(0, hand), breath = new Spring(0, { response: 1.4, damping: 1 }), lit = GATES.map(() => 0);
  let truth: Truth = { seals: GATES.map(() => "pale"), priced: false, sent: false, calm: false, pressed: false };
  let roll: { at: number; speed: number; seen: number; tilt: number } | null = null;
  let gone = false; // It has left at the top. There's no second one for the same money.
  let time = 0;
  let air = -1; // How far up the tube the air is that takes it out. Below zero there's none yet.
  let lies = 0; // For so much longer it lies with the notes.
  let waits = -1; // The gate it was last said to have stopped at.

  /** The first gate that is still shut in the picture. */
  const shut = () => {
    const first = gates.findIndex(({ open, red }) => open.value < OPENS || red.target > 0);
    return first < 0 ? gates.length : first;
  };

  /** The gate that the roll has to stay below: the first that isn't passed, or whose shutter isn't out of its way yet. */
  const stops = () => {
    const first = truth.seals.findIndex((seal) => seal !== "yes");
    return Math.min(shut(), first < 0 ? gates.length : first);
  };

  /** The server is far ahead of the picture: then everything hurries. */
  const late = () => truth.sent && !!roll && roll.at < WAITS[4] - 40;

  const turnGates = () => {
    gates.forEach((gate, i) => {
      const passed = truth.seals[i] === "yes", no = truth.seals[i] === "no";
      if (gate.red.target !== (no ? 1 : 0)) [gate.red.target, gate.slammed] = [no ? 1 : 0, false];
      const turn = (!i || gates[i - 1].open.value >= OPENS) && (!i || !roll || late() || roll.at > AT[i] - AHEAD);
      const wants = passed ? (turn ? 1 : gate.open.target) : 0;
      if (wants === gate.open.target) return;
      gate.hit = false;
      // It shuts once the roll has fallen past it. A red one doesn't wait.
      if (!wants && !no && roll && !gone && roll.at > AT[i] - HALF) return;
      gate.open.target = wants;
      if (wants) gate.open.speed -= 1.9; // It gives a little before it goes.
      else tell("gate-shut", i, 0.3);
    });
  };

  const target = () => {
    if (!truth.priced) return -COUNTER;
    const next = stops();
    if (truth.sent && next === gates.length && roll && (air < 0 || air >= roll.at)) return TOP + 400; // Somebody very fast: it goes on without a stop.
    const floats = next > 1 ? breath.value * FLOATS.by * Math.sin((time * 2 * Math.PI) / FLOATS.every) : 0;
    const at = WAITS[Math.min(next, gates.length - 1)];
    return at + (truth.pressed && next === gates.length - 1 ? PRESSES : 0) + floats;
  };

  /** Money for a new transfer lies on the counter. */
  const begins = () => {
    [gone, waits, lies, air] = [false, -1, AFTER, -1];
    roll = { at: -COUNTER, speed: 0, seen: 0, tilt: 0 };
  };

  const shines = () =>
    AT.forEach((at, i) => {
      const passes = roll ? Math.exp(-(((roll.at - at) / 46) ** 2)) * Math.min(1, Math.abs(roll.speed) / 420) : 0;
      lit[i] = Math.max(passes, air < 0 ? 0 : 0.85 * Math.exp(-(((air - at) / (air > at ? 170 : 45)) ** 2))); // It dies away slower than it comes.
    });

  const goes = (dt: number) => {
    if (!roll) return;
    if ((lies -= dt) > 0 && !truth.sent) return;
    if (roll.at === -COUNTER && !roll.speed && truth.priced) tell("roll-off", 0, 0.4);
    if (late()) dt *= 1.9;
    const to = target(), free = to > TOP, before = roll.at, was = roll.speed, on = roll.at < 0;
    const pull = free ? OUT : Math.max(-DOWN, Math.min(on ? UP * 0.86 : UP, W * W * (to - roll.at)));
    // On the marble it slides, and comes to rest without swinging. In the tube it's held by air.
    const brake = free ? 1.2 : on ? SLIDES - 1 + (Math.abs(to - roll.at) < 90 ? 14 : 0) : Math.abs(to - roll.at) > 60 ? SLIDES + 2 : 2 * AIR.damping * W;
    roll.speed += (pull - brake * roll.speed) * dt;
    roll.at += roll.speed * dt;
    // Never through a gate that is shut in the picture.
    const lid = shut();
    if (lid < gates.length && roll.at > AT[lid] - HALF * 0.55 && before <= AT[lid] - HALF * 0.55 + 1) {
      roll.at = AT[lid] - HALF * 0.55;
      roll.speed = -0.3 * Math.abs(roll.speed);
    }
    if (before < 0 && roll.at >= 0) tell("roll-in", 0, 0.5);
    AT.forEach((at, i) => before < at && roll!.at >= at && tell("gate-passed", i, Math.abs(roll!.speed) / 1400));
    tilt.target = on ? Math.max(-7, Math.min(7, -roll.speed * 0.009)) : 0;
    tilt.step(dt);
    roll.tilt = tilt.value;
    roll.seen = truth.priced ? Math.min(1, roll.seen + dt / 0.18) : on ? Math.max(0, Math.min(roll.seen, (roll.at + COUNTER) / 130)) : roll.seen;
    const next = stops();
    if (next !== waits && next < gates.length && truth.priced && was > 0 && roll.speed <= 0 && roll.at > 0) tell("roll-stops", (waits = next), 0.3);
    if (roll.at >= TOP) {
      gone = true;
      roll = null;
      tell("roll-out", 0, 1);
      if (truth.priced && !truth.sent) begins(); // The next one was asked for while this one was on its way out.
    } else if (!truth.priced && (roll.seen <= 0.01 || roll.at <= -COUNTER + 2)) {
      roll = null;
      lit.fill(0);
      tell("roll-back", 0, 0.3);
    }
  };

  const small = (dt: number) => {
    let moves = false;
    turnGates();
    gates.forEach(({ open, red, lever }, i) => {
      const was = open.value;
      lever.target = Math.max(0, Math.min(1, (open.value - 0.18) / 0.7)); // The lever lags behind its shutter.
      const now = [open.step(dt), red.step(dt), lever.step(dt)].some(Boolean);
      moves ||= now;
      if (!gates[i].hit && was < 1 && open.value >= 1 && open.target === 1) tell("gate-open", i, open.speed / 11), (gates[i].hit = true);
      if (!gates[i].slammed && red.value >= 1 && red.target === 1) {
        gates[i].slammed = true;
        tell("gate-refused", i, 1);
        if (roll && roll.at > 0 && roll.at < AT[i]) roll.speed -= KNOCK;
      }
    });
    breath.target = truth.calm || !truth.priced || truth.sent ? 0 : 1;
    const breathes = breath.step(dt) || breath.value > 0.01;
    time = breathes ? time + dt : 0;
    if (air >= 0 && (air += BLOWS * dt) > TOP + 900) air = -1;
    goes(dt);
    shines();
    if (air >= 0) moves = true;
    if (roll) {
      const floats = breath.value > 0.01 && stops() > 1;
      if (floats || Math.abs(target() - roll.at) > 0.05 || Math.abs(roll.speed) > 0.4 || roll.seen < 1) moves = true;
      else [roll.at, roll.speed, roll.tilt] = [target(), 0, 0];
    }
    return moves || (breathes && !!roll);
  };

  const one: Tube = {
    get shutters() {
      return gates.map(({ open, red, lever }) => ({ open: open.value, red: red.value, lever: lever.value }));
    },
    get roll() {
      return roll;
    },
    lit,
    want(next) {
      // What is still falling back from the last one turns round, and is this one's.
      if (next.priced && !roll && (!truth.priced || (truth.sent && !next.sent))) begins();
      if (next.priced && !next.sent) gone = false;
      if (next.sent && !truth.sent && roll && roll.at > 0) {
        air = 0;
        roll.speed -= SINKS;
      }
      truth = next;
    },
    step(seconds) {
      let moves = false;
      for (let left = seconds; left > 1e-6; left -= 1 / 240) moves = small(Math.min(left, 1 / 240));
      return moves;
    },
    rest() {
      gates.forEach(({ open, red, lever }, i) => {
        open.target = lever.target = truth.seals[i] === "yes" ? 1 : 0;
        red.target = truth.seals[i] === "no" ? 1 : 0;
        for (const spring of [open, red, lever]) spring.rest();
      });
      air = -1;
      breath.rest();
      tilt.target = 0;
      tilt.rest();
      lit.fill(0);
      time = 0;
      if (truth.sent) gone = true;
      if (truth.sent || !truth.priced) roll = null;
      else roll = { at: WAITS[Math.min(stops(), gates.length - 1)], speed: 0, seen: 1, tilt: 0 };
    },
  };
  return one;
}
