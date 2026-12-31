/** Where the customer card lies on the counter, in the counter's own measure, and where that is in the picture of 1920 x 1080. */
export type Place = { x: number; y: number; wide: number; turned: number };
export type Lean = readonly [across: number, along: number]; // From -.5 to .5: where on the card the cursor is.
export type Lying = "alone" | "under" | "over"; // By itself; or the two together, the bank card under the identity card.
type Places = Record<Lying, Record<"yours" | "his" | "gone", Place>>;
export const LIES: Record<"wide" | "phone", Places> = {
  wide: {
    alone: { yours: { x: -0.02, y: -1.7, wide: 1.92, turned: -6 }, his: { x: 0.8, y: -1.47, wide: 1.92, turned: 6 }, gone: { x: 4.4, y: -1.9, wide: 1.92, turned: 24 } },
    under: { yours: { x: 0.88, y: -1.45, wide: 1.92, turned: 9 }, his: { x: 1.08, y: -1.15, wide: 1.92, turned: 13 }, gone: { x: 4.9, y: -1.6, wide: 1.92, turned: 30 } },
    over: { yours: { x: -0.44, y: -1.75, wide: 1.92, turned: -6 }, his: { x: 0.02, y: -1.4, wide: 1.92, turned: 3 }, gone: { x: 4.4, y: -1.9, wide: 1.92, turned: 24 } },
  },
  phone: {
    alone: { yours: { x: -0.16, y: -1.74, wide: 2.16, turned: -4 }, his: { x: 0.03, y: -1.52, wide: 2.16, turned: 5 }, gone: { x: 3.4, y: -1.9, wide: 2.16, turned: 22 } },
    under: { yours: { x: 0.3, y: -0.82, wide: 2.16, turned: 6 }, his: { x: 0.2, y: -0.9, wide: 2.16, turned: 9 }, gone: { x: 3.4, y: -1.2, wide: 2.16, turned: 22 } },
    over: { yours: { x: -0.2, y: -1.76, wide: 2.16, turned: -4 }, his: { x: 0.03, y: -1.8, wide: 2.16, turned: 4 }, gone: { x: 3.4, y: -1.9, wide: 2.16, turned: 22 } },
  },
};

/** With a hand on the bank card, it rises and grows a little, and the identity card makes way for it. */
const OUT: Record<"wide" | "phone", Record<Lying, { x: number; y: number; wide: number; up: number }>> = {
  wide: { alone: { x: 0, y: 0, wide: 0, up: 0 }, under: { x: 0.03, y: -0.04, wide: 0.13, up: 0.05 }, over: { x: -0.3, y: -0.03, wide: 0, up: 0 } },
  phone: { alone: { x: 0, y: 0, wide: 0, up: 0 }, under: { x: 0, y: -0.02, wide: 0.16, up: 0.04 }, over: { x: -0.05, y: -0.08, wide: 0, up: 0 } },
};
/** The same place, that far out. */
export function outOf(place: Place, size: "wide" | "phone", lying: Lying, much: number): [place: Place, up: number] {
  const { x, y, wide, up } = OUT[size][lying];
  return [{ x: place.x + x * much, y: place.y + y * much, wide: place.wide + wide * much, turned: place.turned }, up * much];
}

const DOWN = (15.6 * Math.PI) / 180, FAR = (22.9 / 36) * 1920;
/** The call's camera: a point on the counter, or `up` above it, in the picture. */
function seen(x: number, y: number, up: number): [number, number] {
  const dx = x + 0.55, dy = y + 5.55, dz = up - 2.35;
  const deep = dy * Math.cos(DOWN) - dz * Math.sin(DOWN), high = dy * Math.sin(DOWN) + dz * Math.cos(DOWN);
  return [1123.2 + (FAR * dx) / deep, 540 - (FAR * high) / deep];
}
/** Its four corners, clockwise from the top left. The side under the cursor goes down, so the other one comes up. */
export function corners({ x, y, wide, turned }: Place, [across, along]: Lean = [0, 0], up = 0.012): [number, number][] {
  const a = (turned * Math.PI) / 180, high = (wide * 270) / 428;
  return [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([side, end]) => {
    const u = (side * wide) / 2, v = (end * high) / 2, lift = Math.max(0, -side * across) * 0.34 + Math.max(0, end * along) * 0.24;
    return seen(x + u * Math.cos(a) - v * Math.sin(a), y + u * Math.sin(a) + v * Math.cos(a), up + lift);
  });
}
export const between = (a: Place, b: Place, t: number): Place => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, wide: a.wide, turned: a.turned + (b.turned - a.turned) * t });
