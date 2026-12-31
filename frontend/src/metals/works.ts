/** What happens on the balance, as plain numbers, so that it can be tried without a page (test/metals.test.ts). Scale.tsx draws it.
 *
 *  It's told what ought to lie there, and gets there from wherever it is: what is in the way is taken out first, then the metal is set down, and once it lies
 *  the brass weights follow one by one. The beam (beam.ts) feels each of them as it lands. News in the middle of that changes the course and never waits. */

import { Beam } from "./beam.ts";
import type { Lies } from "./lay.ts";

export type Truth = {
  left: Lies[];
  right: Lies[];
  /** Where the metal goes from the pan: to the caller, to the banker, or it's just taken out. */
  goes: "" | "caller" | "banker";
};
export type Item = Lies & {
  side: "left" | "right";
  /** Seconds until it's let go. It lies once it has landed. */
  waits: number;
  /** Pixels above where it will lie. */
  above: number;
  speed: number;
  seen: number; // 0 to 1.
  state: "waits" | "falls" | "lies" | "leaves";
};
export type Heard = { what: "metal" | "weight" | "level" | "over"; mg: number };

const DROP = 30; // Pixels. It's set down, not thrown.
const FALLS = 2300; // Pixels a second, a second.
const LEAVES = 0.2;
const AFTER_CLEARING = 0.34;
const AFTER_METAL = 0.42; // The pan has sunk, and one sees that it has.
const ALL_WEIGHTS = 1.7; // However many they are, he is through with them by then.
const APART = { most: 0.24, least: 0.075 };
export const TRAVELS = 0.95; // Seconds, over to one of the two sides.

export class Works {
  readonly beam = new Beam();
  items: Item[] = [];
  /** What has left the pan for one of the sides, and how far it is on its way, from 0 to 1. */
  gone: { items: Lies[]; to: "caller" | "banker"; way: number; from: number } | null = null;
  private wants: Truth = { left: [], right: [], goes: "" };
  private told = false; // That the beam is level with what lies there now.
  /** Changes whenever other things are to be drawn, and not for what only moves. */
  turn = 0;
  private readonly hear: (one: Heard) => void;

  constructor(hear: (one: Heard) => void = () => {}) {
    this.hear = hear;
  }

  /** Milligrams that lie in a pan now. */
  lies(side: "left" | "right"): number {
    return this.items.reduce((sum, one) => sum + (one.side === side && one.state === "lies" ? one.mg : 0), 0);
  }

  want(next: Truth) {
    const was = this.wants;
    const key = (all: Lies[]) => all.map((one) => one.key).join();
    if (key(was.left) === key(next.left) && key(was.right) === key(next.right) && was.goes === next.goes) return;
    this.wants = next;
    this.told = false;
    this.turn += 1;
    const left = key(was.left) !== key(next.left), right = left || key(was.right) !== key(next.right);
    let wait = 0;
    if (next.goes && !was.goes) {
      // It goes over in one piece, and the weights are taken out behind it.
      const lies = this.items.filter((one) => one.side === "left" && one.state !== "leaves");
      this.items = this.items.filter((one) => !lies.includes(one));
      if (lies.length) this.gone = { items: lies.map(({ key, name, mg, size, x, y, high }) => ({ key, name, mg, size, x, y, high })), to: next.goes, way: 0, from: this.beam.angle };
      wait = TRAVELS * 0.7;
    } else if (!next.goes && was.goes) this.gone = null;
    for (const one of this.items) {
      if (one.state === "leaves" || (one.side === "left" ? !left : !right)) continue;
      if (one.state === "lies") wait = Math.max(wait, AFTER_CLEARING);
      one.state = one.state === "waits" ? "waits" : "leaves";
    }
    this.items = this.items.filter((one) => one.state !== "waits" || (one.side === "left" ? !left : !right));
    const add = (all: Lies[], side: Item["side"], from: number, apart: number) => {
      all.forEach((one, i) => this.items.push({ ...one, key: `${this.turn}:${one.key}`, side, waits: from + i * apart, above: DROP, speed: 0, seen: 0, state: "waits" }));
      return from + all.length * apart;
    };
    if (left) wait = add(next.left, "left", wait, Math.min(0.09, 0.6 / Math.max(1, next.left.length)));
    if (right && next.right.length) {
      if (left) wait += AFTER_METAL;
      else if (this.items.some((one) => one.side === "left" && one.state !== "lies")) wait = Math.max(wait, ...this.items.filter((one) => one.side === "left").map((one) => one.waits + 0.2)) + AFTER_METAL;
      add(next.right, "right", wait, Math.max(APART.least, Math.min(APART.most, ALL_WEIGHTS / next.right.length)));
    }
    this.load();
  }

  private load() {
    this.beam.left = this.lies("left");
    this.beam.right = this.lies("right");
  }

  /** On by so many seconds. Gives whether anything still moves. */
  step(seconds: number): boolean {
    let moves = false, taken = false;
    for (const one of this.items) {
      let dt = seconds;
      if (one.state === "waits") {
        moves = true;
        one.waits -= dt;
        if (one.waits > 0) continue;
        dt = -one.waits;
        one.state = "falls";
      }
      if (one.state === "falls") {
        moves = true;
        one.speed += FALLS * dt;
        one.above -= one.speed * dt;
        one.seen = Math.min(1, one.seen + dt / 0.07);
        if (one.above > 0) continue;
        [one.above, one.seen, one.state] = [0, 1, "lies"];
        this.load();
        this.beam.knock(one.side === "left" ? 1 : -1, one.mg);
        this.hear({ what: one.side === "left" ? "metal" : "weight", mg: one.mg });
      } else if (one.state === "leaves") {
        moves = true;
        one.seen -= dt / LEAVES;
        one.above += (90 * dt) / LEAVES / 4;
        taken ||= one.seen <= 0;
      }
    }
    if (taken) {
      this.items = this.items.filter((one) => one.state !== "leaves" || one.seen > 0);
      this.turn += 1;
    }
    this.load();
    if (this.gone && this.gone.way < 1) {
      moves = true;
      this.gone.way = Math.min(1, this.gone.way + seconds / TRAVELS);
      if (this.gone.way === 1) this.hear({ what: "over", mg: this.gone.items.reduce((sum, one) => sum + one.mg, 0) });
    }
    moves = this.beam.step(seconds) || moves;
    if (!moves) this.isLevel();
    return moves;
  }

  private isLevel() {
    if (this.told || !this.beam.right || this.beam.left !== this.beam.right) return;
    this.told = true;
    this.hear({ what: "level", mg: this.beam.right });
  }

  /** At once to where it was going: everything lies where it belongs, and the beam hangs still. */
  rest() {
    const moves = this.items.some((one) => one.state !== "lies") || (!!this.gone && this.gone.way < 1);
    this.items = this.items.filter((one) => one.state !== "leaves");
    for (const one of this.items) {
      if (one.state !== "lies") this.hear({ what: one.side === "left" ? "metal" : "weight", mg: one.mg });
      Object.assign(one, { waits: 0, above: 0, speed: 0, seen: 1, state: "lies" });
    }
    if (this.gone && this.gone.way < 1) {
      this.gone.way = 1;
      this.hear({ what: "over", mg: this.gone.items.reduce((sum, one) => sum + one.mg, 0) });
    }
    this.load();
    this.beam.rest();
    if (moves) this.turn += 1; // Or a page that stands still would be drawn again for ever.
    this.isLevel();
  }
}
