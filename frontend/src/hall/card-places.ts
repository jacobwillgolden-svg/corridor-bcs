/** Where the customer card lies on the counter, in the counter's own measure, and where that is in the picture of 1920 x 1080. */
export type Place = { x: number; y: number; wide: number; turned: number };
export type Lean = readonly [across: number, along: number]; // From -.5 to .5: where on the card the cursor is.
export const LIES = {
  wide: { yours: { x: -0.02, y: -1.7, wide: 1.92, turned: -6 }, his: { x: 0.8, y: -1.47, wide: 1.92, turned: 6 }, gone: { x: 4.4, y: -1.9, wide: 1.92, turned: 24 } },
  phone: { yours: { x: -0.16, y: -1.74, wide: 2.16, turned: -4 }, his: { x: 0.03, y: -1.52, wide: 2.16, turned: 5 }, gone: { x: 3.4, y: -1.9, wide: 2.16, turned: 22 } },
} satisfies Record<string, Record<"yours" | "his" | "gone", Place>>;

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
