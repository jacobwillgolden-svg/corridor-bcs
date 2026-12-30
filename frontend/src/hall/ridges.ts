import type { Calm, Ink, Line } from "../note/field";

/** The lines on the customer card, worked out from a formula: a large fingerprint that belongs to nobody, and waves that part round it as
 *  water does round a stone. The card is 428 x 270 px, five to a millimetre. */

export const CARD = { width: 428, height: 270 };
export const HOLE = { x: 374, y: 192, width: 38, height: 56, corner: 8 }; // The clear window.
const { sin, PI, max, min, abs, hypot, floor, round, atan2 } = Math;
type Spot = [x: number, y: number];
const CORE: Spot = [309, 149];

/** Lines along which `height` is a whole number and a half. It may jump by whole numbers, so a ridge can end or fork. NaN: nothing there. */
function contours(from: Spot, to: Spot, step: number, height: (x: number, y: number) => number): Spot[][] {
  const cols = round((to[0] - from[0]) / step) + 1, rows = round((to[1] - from[1]) / step) + 1;
  const high = Array.from({ length: cols * rows }, (_, n) => height(from[0] + (n % cols) * step, from[1] + floor(n / cols) * step));
  const next = new Map<number, number[]>(), spot = new Map<number, Spot>();
  const crossing = (n: number, down: 0 | 1) => { // Between this corner and the one to its right, or below.
    const edge = n * 2 + down, a = high[n] - floor(high[n]);
    let rise = high[n + (down ? cols : 1)] - high[n];
    rise -= round(rise);
    if (!((a - 0.5) * (a + rise - 0.5) < 0)) return -1;
    const t = (0.5 - a) / rise;
    spot.set(edge, [from[0] + ((n % cols) + (down ? 0 : t)) * step, from[1] + (floor(n / cols) + (down ? t : 0)) * step]);
    return edge;
  };
  for (let j = 0; j < rows - 1; j++) for (let i = 0; i < cols - 1; i++) {
    const n = j * cols + i, met = [crossing(n, 0), crossing(n, 1), crossing(n + cols, 0), crossing(n + 1, 1)].filter((edge) => edge >= 0);
    for (let k = 0; k + 1 < met.length; k += 2) for (const [a, b] of [[met[k], met[k + 1]], [met[k + 1], met[k]]]) next.set(a, [...(next.get(a) ?? []), b]);
  }
  const lines: Spot[][] = [], done = new Set<number>();
  for (const ends of [true, false]) for (const [start, near] of next) { // First the lines with an end, then the rings.
    if (done.has(start) || (ends && near.length > 1)) continue;
    const line: Spot[] = [];
    for (let at: number | undefined = start; at !== undefined; at = next.get(at)!.find((edge) => !done.has(edge))) done.add(at), line.push(spot.get(at)!);
    if (!ends) line.push(line[0]);
    lines.push(line);
  }
  return lines;
}

/** Rounds off the grid's corners, and keeps every other point. */
function smooth(line: Spot[]): Spot[] {
  const ring = line[0] === line[line.length - 1], last = line.length - 1;
  for (let k = 0; k < 3; k++) line = line.map(([x, y], i) => {
    if (!ring && (!i || i === last)) return [x, y];
    const [a, b] = line[i ? i - 1 : last - 1], [c, d] = line[i < last ? i + 1 : 1];
    return [(a + 2 * x + c) / 4, (b + 2 * y + d) / 4];
  });
  return line.filter((_, i) => i % 2 === 0 || i === last);
}

const turn = (x: number, y: number) => atan2(y, x) / (2 * PI);
/** How far out in the print a place is: 1 is its edge. It is an egg, a little askew, not a circle. */
function out(x: number, y: number): number {
  const v = y - CORE[1], u = x - CORE[0] + 0.1 * v + 4 * sin(v / 35 + 0.6), low = 1 + 0.16 * min(1, max(0, (v + 30) / 75));
  return hypot((u + 1.6 * sin(v / 16 + u / 29)) / 62, (v + 1.6 * sin(u / 19 - v / 31)) / (84 * low));
}
/** Where a ridge ends or forks: the marks an examiner counts. Each pair is one ridge more between two places. */
const MARKS = [[-23, -31, -29, 9], [26, -44, 33, -10], [15, 29, -12, 52], [-42, 33, 38, 56], [-6, -59, 4, -17], [-14, 70, 20, 78], [44, 12, 36, 34]];
const print = (x: number, y: number, rings: number) =>
  MARKS.reduce((sum, [a, b, c, d]) => sum + turn(x - CORE[0] - a, y - CORE[1] - b) - turn(x - CORE[0] - c, y - CORE[1] - d), 0.3 - rings * hypot(out(x, y), 0.045));
const wave = (x: number, y: number) => y - 6 * sin(x / 59 + y / 34) - 3 * sin(x / 24 - y / 20) - 1.5 * sin(x / 100 + y / 12);

const INKS = [[0, 0.1, 0.36, 0.26], [0.34, 0.58, 0.41, 0.14], [0.56, 0.7, 0.34, 0.24], [0.8, 0.36, 0.29, 0.55], [1, 0.12, 0.36, 0.42]];
/** Five inks that run into one another across the card, as on printed paper. */
function ink(x: number, y: number, alpha: number, deep = 1): Ink {
  const t = min(0.999, max(0, (x / 428) * 0.86 + (y / 270) * 0.24 - 0.06 + 0.05 * sin(y / 54))), i = INKS.findIndex(([at]) => at > t), a = INKS[i - 1], b = INKS[i];
  const s = (t - a[0]) / (b[0] - a[0]), f = s * s * (3 - 2 * s), one = (k: number) => (a[k] + (b[k] - a[k]) * f) * deep;
  return [one(1), one(2), one(3), alpha];
}
const inHole = (x: number, y: number, by: number) => abs(x - HOLE.x - 19) < 19 + by && abs(y - HOLE.y - 28) < 28 + by;

export function ridges(): Line[] {
  const { width, height } = CARD, whole: [Spot, Spot] = [[-3, -3], [width + 3, height + 3]];
  const lines = (found: Spot[][], bend: number, drift: number, dot: (x: number, y: number, fromEnd: number) => [width: number, ink: Ink]): Line[] =>
    found.filter((line) => line.length > 14).map((line) => {
      const ring = line[0] === line[line.length - 1], points = smooth(line);
      return { ink: [0, 0, 0, 1], bend, drift, points: points.map(([x, y], i) => [x, y, ...dot(x, y, ring ? 99 : min(i, points.length - 1 - i))]) };
    });
  const free = (x: number, y: number) => (inHole(x, y, 1) ? NaN : 1);
  return [
    ...lines(contours(...whole, 3, (x, y) => (out(x, y) < 1.05 ? NaN : free(x, y) * (y + 6.5 * sin(x / 37 - y / 44) + 4 * sin(x / 15 + y / 70))) / 8.6), 1, 0.3, (x, y) => [0.7, ink(x, y, 0.34)]),
    ...lines(contours(...whole, 2, (x, y) => {
      const r = out(x, y);
      return r < 1.05 ? NaN : (free(x, y) * (wave(x, y) - wave(...CORE)) * (1 - 0.92 / (r * r))) / 5.4;
    }), 1, 0.3, (x, y) => [0.78 + 0.34 * min(1, (out(x, y) - 1) / 0.6) + 0.16 * sin(x / 33 + y / 21), ink(x, y, 0.74)]),
    ...lines(contours([CORE[0] - 86, CORE[1] - 98], [CORE[0] + 86, CORE[1] + 114], 1.5, (x, y) => (out(x, y) > 1.01 ? NaN : print(x, y, 12))), 0.5, 0.12, (x, y, end) =>
      [(2.95 + 0.4 * sin(x * 0.62 + y * 0.46) + 0.3 * sin(y * 0.94)) * min(1, 0.35 + end / 4), ink(x, y, 0.95, 0.5)]),
    ...lines(contours([HOLE.x, HOLE.y], [HOLE.x + 38, HOLE.y + 56], 0.75, (x, y) => {
      const u = (x - HOLE.x - 19) * 4.1 + CORE[0], v = (y - HOLE.y - 27) * 4.1 + CORE[1];
      return out(u, v) > 1 ? NaN : 0.3 - 6 * hypot(out(u, v), 0.06);
    }), 0.6, 0, () => [1, [1, 1, 1, 0.8]]),
  ];
}

/** Where words stand on it. */
export const CALM: Calm[] = [
  { x: 14, y: 12, width: 130, height: 46, strength: 0.6 }, { x: 14, y: 138, width: 176, height: 118, strength: 0.6 }, { x: 262, y: 12, width: 152, height: 42, strength: 0.6 },
];
