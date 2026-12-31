/** Where each thing lies in its pan. In millimetres on the pan, seen from the hall's camera: things at the back stand higher in the picture. */

import listed from "./manifest.json" with { type: "json" };
import { brass, dollarNotes, pieces, type Metal, type Weight } from "./weights.ts";

/** One thing of the manifest: its file, its size on the counter in millimetres, its picture's size and the point in it that stands on the ground, both in
 *  the measure of the hall's picture, and the same for its shadow, which has a file of its own. */
export type Thing = {
  kind: string; mm: [long: number, wide: number, high: number]; size: [number, number]; foot: [number, number];
  shadow: { size: [number, number]; foot: [number, number] };
};
export const THINGS = listed.things as unknown as Record<string, Thing>;
/** Metal and weights are true to size against each other. All of them are shown a little larger than the pans would have it, or 10 grams would be a crumb. */
const SHOWN = listed.shown;
const PER_MM = listed.perMm * SHOWN; // Pixels of the picture for a millimetre, in the pans of the balance.
const FLAT = 0.424, UP = 0.906; // How much is left of a depth and of a height, looking 25 degrees down.
const ROOM = 40 / SHOWN; // As far from the middle as something can reach in the pan, in millimetres.

/** Something in a pan. `x` and `y`: pixels from the pan's middle. `high`: how far up it lies on what is below it. */
export type Lies = { key: string; name: string; mg: number; size: number; x: number; y: number; high: number };

type Spot = { x: number; back: number };
/** Finds a place for one thing after the other, the largest first, as near as it gets to where it would like to stand. */
function places(all: { reach: number; likes: Spot }[]): Spot[] {
  const taken: (Spot & { reach: number })[] = [];
  return all.map(({ reach, likes }) => {
    let best: Spot = likes, least = Infinity;
    const far = Math.max(0, ROOM - reach);
    for (let ring = 0; ring <= 12; ring++) for (let i = 0; i < (ring ? 36 : 1); i++) {
      const a = (i / 36) * 2 * Math.PI, r = (far * ring) / 12, spot = { x: r * Math.cos(a), back: r * Math.sin(a) };
      const over = taken.reduce((sum, one) => sum + Math.max(0, one.reach + reach + 0.6 - Math.hypot(one.x - spot.x, one.back - spot.back)), 0);
      const cost = over * 40 + Math.hypot(spot.x - likes.x, spot.back - likes.back);
      if (cost < least - 1e-6) [best, least] = [spot, cost];
    }
    taken.push({ ...best, reach });
    return best;
  });
}
const pixels = ({ x, back }: Spot) => ({ x: x * PER_MM, y: -back * PER_MM * FLAT });
/** The same every time, or the pile would change under the caller's eyes. */
const nudge = (i: number, by: number) => Math.sin(i * 12.9898 + 4.1) * by;

/** The brass weights for so much, in the order in which they are set down. */
export function inTheRightPan(mg: number): Lies[] {
  const all = brass(mg);
  const names = all.map((one) => (one >= 1000 ? `weight-${one / 1000}g` : `plate-${one}mg`));
  const reach = names.map((name) => THINGS[name].mm[0] / 2);
  // The tall ones at the back, or nobody would see what stands behind them.
  const spots = places(all.map((one, i) => ({ reach: reach[i], likes: one >= 50_000 ? { x: i % 2 ? 14 : -12, back: 14 } : one >= 1000 ? { x: i % 2 ? 10 : -10, back: -6 } : { x: i % 2 ? 8 : -8, back: -24 } })));
  return all.map((one, i) => ({ key: `${i}:${one}`, name: names[i], mg: one, size: SHOWN, ...pixels(spots[i]), high: 0 }));
}

const HIGHEST: Record<string, number> = { loaf: 3, round: 10, bar: 5, grains: 1 };

/** The metal for so much. Pieces of a kind lie on each other, and grains beside them. */
export function inTheLeftPan(metal: Metal, weight: Weight): Lies[] {
  const lumps = pieces(metal, weight), piles: { name: string; lumps: { lump: (typeof lumps)[number]; i: number }[] }[] = [];
  lumps.forEach((lump, i) => {
    const pile = piles.findLast((one) => one.name === lump.name);
    if (pile && pile.lumps.length < (HIGHEST[THINGS[lump.name].kind] ?? 1)) pile.lumps.push({ lump, i });
    else piles.push({ name: lump.name, lumps: [{ lump, i }] });
  });
  const alone = piles.length === 1;
  const spots = places(piles.map(({ name, lumps: [{ lump }] }, i) => {
    const [long, wide] = THINGS[name].mm, kind = THINGS[name].kind;
    return { reach: ((kind === "bar" || kind === "loaf" ? (long + wide) / 4 : long / 2) * lump.size), likes: alone ? { x: 0, back: 2 } : i === 0 ? { x: -10, back: 8 } : { x: 10, back: kind === "grains" ? -16 : 0 } };
  }));
  return piles.flatMap(({ name, lumps }, p) => lumps.map(({ lump, i }, on) => {
    const at = pixels(spots[p]);
    return { key: `${i}:${name}`, name, mg: lump.mg, size: lump.size * SHOWN, x: at.x + (on ? nudge(i, 0.9) : 0), y: at.y + (on ? nudge(i + 7, 0.4) : 0), high: on * THINGS[name].mm[2] * PER_MM * UP };
  }));
}

const NOTE_MG = 1_050; // One of the old large notes.
/** What they got for it: dollar notes, folded once, in the pan where the metal lay. */
export function dollarsInThePan(sum: number): Lies[] {
  const notes = dollarNotes(sum);
  if (!notes.length) return [];
  const many = notes.length > 9 ? "many" : notes.length > 2 ? "some" : "few";
  const name = [`wad-${notes[0]}-${many}`, `wad-${notes[0]}-some`, `wad-${notes[0]}-few`].find((one) => one in THINGS);
  return name ? [{ key: `0:${name}`, name, mg: notes.length * NOTE_MG, size: 1, x: 0, y: 0, high: 0 }] : [];
}
