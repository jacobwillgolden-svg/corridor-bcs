// What bends and tilts under the cursor looks the same on every screen, however many pictures it shows in a second and however uneven they come.
import assert from "node:assert/strict";
import { test } from "node:test";
import { turning } from "../src/hall/turning.ts";
import { skinOf, stroke } from "../src/note/field.ts";
import { handOn, inSteps } from "../src/note/steps.ts";

const LASTS = 2.4;
const even = (rate: number) => [1 / rate];
/** The seconds between two pictures. The uneven ones were measured on a screen with 200 pictures a second. */
const SCREENS: Record<string, number[]> = {
  "30 a second": even(30), "60 a second": even(60), "120 a second": even(120), "165 a second": even(165), "200 a second": even(200),
  "200 a second, unevenly": [5, 5, 20, 5, 10, 5, 15, 5, 5, 25, 5, 20].map((ms) => ms / 1000),
};
/** When each picture is shown, up to the same end for all. */
function pictures(gaps: number[], lasts = LASTS) {
  const all: number[] = [];
  for (let now = 0, i = 0; now < lasts - 1e-9; i++) all.push((now = Math.min(lasts, now + gaps[i % gaps.length])));
  return all;
}
const cursor = (at: number) => [214 + 150 * Math.sin(at * 2.6), 135 + 70 * Math.sin(at * 3.7)] as const;
const size = (all: ArrayLike<number>) => Math.sqrt(Array.from(all).reduce((sum, one) => sum + one * one, 0) / all.length);

/** The skin of a card after the cursor has gone over it, told where the cursor is only once for each picture. */
function skinAfter(gaps: number[]) {
  const skin = skinOf(428, 270), hand = handOn();
  let last = 0;
  hand.touch(...cursor(0));
  for (const now of pictures(gaps)) {
    hand.touch(...cursor(now));
    inSteps(now - last, (dt, share) => {
      stroke(skin, hand, dt, share);
      skin.run(dt);
    });
    last = now;
  }
  return skin.up;
}

test("the waves under the cursor are the same at every rate of pictures", () => {
  const exact = skinAfter(even(2000));
  assert.ok(size(exact) > 1, "nothing was moved");
  for (const [screen, gaps] of Object.entries(SCREENS)) {
    const off = size(skinAfter(gaps).map((one, i) => one - exact[i])) / size(exact);
    console.log(`  waves, ${screen}: ${(off * 100).toFixed(1)} % off`);
    assert.ok(off < 0.12, `${screen}: ${(off * 100).toFixed(0)} % off`);
  }
});

/** How a card tilts when a hand comes. `early`: the first picture is told a time so many seconds before the hand came. */
function tiltAt(gaps: number[], early = 0) {
  const real = { now: performance.now, ask: globalThis.requestAnimationFrame, drop: globalThis.cancelAnimationFrame };
  let now = early * 1000, next: ((now: number) => void) | null = null, at = 0;
  const seen: [number, number][] = [];
  try {
    performance.now = () => now;
    globalThis.requestAnimationFrame = (run) => ((next = run), 1);
    globalThis.cancelAnimationFrame = () => (next = null);
    const card = turning((across) => void (at = across));
    card.to(0.5, 0);
    for (const time of [0, ...pictures(gaps, 1)]) {
      now = Math.max(now, time * 1000);
      const run = next as ((now: number) => void) | null;
      next = null;
      run?.(time * 1000);
      seen.push([time, at]);
    }
  } finally {
    performance.now = real.now;
    [globalThis.requestAnimationFrame, globalThis.cancelAnimationFrame] = [real.ask, real.drop];
  }
  return Object.assign((when: number) => {
    const i = Math.max(1, seen.findIndex(([time]) => time >= when - 1e-9)), [a, x] = seen[i - 1], [b, y] = seen[i];
    return x + ((y - x) * (when - a)) / (b - a);
  }, { first: seen[0][1] });
}

test("a card tilts the same at every rate of pictures, and never the wrong way first", () => {
  const exact = tiltAt(even(2000));
  for (const [screen, gaps] of Object.entries(SCREENS)) {
    const tilt = tiltAt(gaps);
    for (const when of [0.1, 0.2, 0.35, 0.6, 0.95]) assert.ok(Math.abs(tilt(when) - exact(when)) < 0.02, `${screen}, after ${when} s: ${tilt(when).toFixed(3)}, not ${exact(when).toFixed(3)}`);
  }
  assert.equal(tiltAt(even(200), 0.04).first, 0, "it leaps in the first picture, before any time has gone by");
});
