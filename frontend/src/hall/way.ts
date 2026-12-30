/** The way of the capsule through the pneumatic tube, and how far it may go. It leaves only when the server has said "sent". */
import type { Seal } from "./gates.ts";
import places from "./places.json" with { type: "json" };

export type Point = [x: number, y: number, turn: number, size: number, share: number];

/** From the foot of the tube to where it leaves the picture. `share`: how much of the way is done. */
export const WAY = places.way as Point[];
/** How high each gate sits. */
export const GATES = places.gates;

export function pointAt(share: number): Point {
  const next = Math.max(1, WAY.findIndex((point) => point[4] >= share));
  const [from, to] = [WAY[next - 1], WAY[next]];
  const part = (share - from[4]) / (to[4] - from[4]);
  return from.map((one, i) => one + (to[i] - one) * part) as Point;
}

/** It waits half-way to the first gate that hasn't let it through. With all five open it goes. */
export function shareFor(seals: Seal[]): number {
  const next = seals.findIndex((seal) => seal !== "yes");
  if (next < 0) return 1;
  if (!next) return 0;
  const y = (GATES[next - 1] + GATES[next]) / 2;
  const above = WAY.findIndex((point) => point[1] <= y), [from, to] = [WAY[above - 1], WAY[above]];
  return from[4] + ((to[4] - from[4]) * (from[1] - y)) / (from[1] - to[1]);
}

/** The points to go through from one share to another, up or back down. */
export function between(from: number, to: number): Point[] {
  const [low, high] = [Math.min(from, to), Math.max(from, to)];
  const points = [pointAt(low), ...WAY.filter((point) => point[4] > low && point[4] < high), pointAt(high)];
  return from > to ? points.reverse() : points;
}
