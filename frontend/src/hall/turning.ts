import { inSteps } from "../note/steps.ts";

/** Holding a card at an angle: it follows the cursor, a finger or the telephone itself on a spring, and swings a little past its place. */
export type Turning = {
  /** Where the hand is on the card, from -.5 to .5 each way. */
  to: (across: number, along: number) => void;
  /** How far it has come out from the other card, or made way for it: from 0 to 1. */
  out: (much: number) => void;
  /** Once to one side, to the other and back, slowly, unless a hand takes over. */
  sway: () => void;
  stop: () => void;
};
const PULL = 150, LOSS = 12.5, SWAY = 3.4;

export function turning(show: (across: number, along: number, out: number) => void): Turning {
  const at = [0, 0, 0], speed = [0, 0, 0], goal = [0, 0, 0], ALL = [0, 1, 2];
  let frame = 0, last = 0, swayed = Infinity;
  const step = (now: number) => {
    const passed = Math.max(0, Math.min(0.05, (now - last) / 1000)); // The first picture can be told a time from before it was set going.
    last = now;
    if (swayed < SWAY) {
      swayed += passed;
      const t = Math.min(1, swayed / SWAY);
      goal[0] = 0.5 * Math.sin(2 * Math.PI * t) * Math.min(1, 4 * (1 - t));
    }
    inSteps(passed, (dt) => {
      for (const i of ALL) {
        speed[i] += (PULL * (goal[i] - at[i]) - LOSS * speed[i]) * dt;
        at[i] += speed[i] * dt;
      }
    });
    const rests = swayed >= SWAY && ALL.every((i) => Math.abs(goal[i] - at[i]) < 0.002 && Math.abs(speed[i]) < 0.01);
    if (rests) ALL.forEach((i) => ([at[i], speed[i]] = [goal[i], 0]));
    show(at[0], at[1], at[2]);
    frame = rests ? 0 : requestAnimationFrame(step);
  };
  const go = () => {
    if (frame) return;
    last = performance.now();
    frame = requestAnimationFrame(step);
  };
  return {
    to(across, along) {
      swayed = Infinity;
      if (goal[0] === across && goal[1] === along && !frame) return;
      [goal[0], goal[1]] = [across, along];
      go();
    },
    out(much) {
      if (goal[2] === much) return;
      goal[2] = much;
      go();
    },
    sway() {
      swayed = 0;
      go();
    },
    stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      swayed = Infinity;
      ALL.forEach((i) => (at[i] = speed[i] = goal[i] = 0));
    },
  };
}

/** The telephone's own sensor. It is only listened to and never asked for: where it needs a permission, as on an iPhone, nothing comes, and no
 *  question comes in the middle of a call either. */
export function held(turn: (across: number) => void): () => void {
  if (!window.matchMedia("(pointer: coarse)").matches) return () => undefined;
  let level: number | null = null, told = 0;
  const hears = ({ gamma }: DeviceOrientationEvent) => {
    if (gamma === null) return;
    level = level === null ? gamma : level + (gamma - level) * 0.01; // However it is held, after a while that is level.
    const now = Math.max(-0.5, Math.min(0.5, (gamma - level) / 36));
    if (Math.abs(now - told) < 0.012) return;
    turn((told = now));
  };
  window.addEventListener("deviceorientation", hears);
  return () => window.removeEventListener("deviceorientation", hears);
}
