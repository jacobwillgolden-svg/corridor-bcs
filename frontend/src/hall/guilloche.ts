import type { Calm, FieldLook, Ink, Line, Waves, When } from "../note/field";

/** The lines on the caller's two cards, each worked out from a formula: twisted ribbons on the bank card, and on the identity card a
 *  web that closes round the portrait field. As a card is turned, its lines become others. The cards are 428 x 270 px, five to a millimetre. Nothing comes from a real card. */

export const CARD = { width: 428, height: 270 };
const { sin, cos, PI, max, min, hypot, atan2 } = Math;
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
type RGB = readonly [number, number, number];
const between = (a: RGB, b: RGB, t: number, alpha: number): Ink => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t), alpha];
const ends = (t: number) => min(1, max(0, t));

/** A ribbon of silk, seen as threads: they run from one edge to the other, and where the edges cross it turns over. */
function ribbon(many: number, top: (x: number) => number, bottom: (x: number) => number, ink: (x: number, k: number) => Ink, width = 0.75, when?: When): Line[] {
  return Array.from({ length: many }, (_, k) => {
    const points: Line["points"] = [];
    for (let x = -8; x <= CARD.width + 8; x += 5) points.push([x, mix(top(x), bottom(x), k / (many - 1)), width, ink(x, k / (many - 1))]);
    return { points, ink: [0, 0, 0, 1], bend: 1.5, drift: 0.5, when };
  });
}

/** The three pictures on the foil: held level, turned to the left and turned to the right. */
export const LEVEL: When = [0, 0.8], LEFT: When = [-1, 0.8], RIGHT: When = [1, 0.8];

export type Tone = "green" | "cream";
const BRASS: Record<Tone, RGB> = { green: [0.9, 0.74, 0.42], cream: [0.6, 0.41, 0.12] };
const LEAF: Record<Tone, RGB> = { green: [0.5, 0.8, 0.62], cream: [0.03, 0.31, 0.21] };
/** Green to gold and back, along the lines. */
const METAL: Record<Tone, RGB[]> = { green: [[0.42, 0.78, 0.58], [0.72, 0.82, 0.5], [0.98, 0.8, 0.42], [0.8, 0.62, 0.3]], cream: [[0.02, 0.3, 0.2], [0.25, 0.36, 0.14], [0.62, 0.42, 0.1], [0.42, 0.28, 0.08]] };

export function bankLines(tone: Tone): FieldLook {
  const brass = BRASS[tone], leaf = LEAF[tone], much = tone === "green" ? 1 : 1.05;
  const waves: [Waves, Waves] = [
    { every: 6.6, width: 0.6, ink: [...leaf, 0.3 * much], tilt: 0.16, sways: [[13, 82, 60, 0.3], [5, 33, 90, -0.45], [2, 140, 21, 0.35]] },
    { every: 6.6, width: 0.6, ink: [...leaf, 0.34 * much], tilt: -0.1, sways: [[12, 76, -64, 0.36], [5, 37, -47, -0.5], [3, 140, 21, 0.3]] },
  ];
  const lines = [
    ...ribbon(30, (x) => 176 - 0.2 * x + 62 * sin(x / 88 + 0.4), (x) => 118 - 0.1 * x + 74 * sin(x / 71 + 2.7), (x, k) => between(brass, leaf, ends(0.15 + 0.7 * k * (1 - x / 520)), 0.86 * much), 0.75, LEVEL),
    ...ribbon(26, (x) => 262 - 0.22 * x + 44 * sin(x / 64 + 4.1), (x) => 232 - 0.3 * x + 58 * sin(x / 97 + 1.2), (x, k) => between(leaf, brass, ends(0.75 * k * (x / 428)), 0.72 * much), 0.75, LEVEL),
    // Turned to the right: two ribbons that cross like a plait.
    ...ribbon(22, (x) => 40 + 0.36 * x + 34 * sin(x / 41 + 0.6), (x) => 86 + 0.3 * x + 40 * sin(x / 53 + 3.4), (_, k) => between(leaf, brass, ends(0.2 + 0.8 * k), 0.8 * much), 0.8, RIGHT),
    ...ribbon(22, (x) => 226 - 0.36 * x + 34 * sin(x / 43 + 2.2), (x) => 262 - 0.32 * x + 42 * sin(x / 55 + 5.2), (_, k) => between(brass, leaf, ends(0.9 * k), 0.8 * much), 0.8, RIGHT),
    // Turned to the left: a sheaf that is tied three times.
    ...ribbon(34, (x) => 135 - 128 * sin(x / 68 + 0.5), (x) => 135 + 128 * sin(x / 68 + 0.5), (_, k) => between(brass, leaf, ends(2 * Math.abs(k - 0.5)), 0.78 * much), 0.75, LEFT),
  ];
  const net: [Waves, Waves] = [
    { every: 9, width: 0.7, ink: [...leaf, 0.4 * much], tilt: 0.8, sways: [[11, 48, 70, 0.4], [5, 25, -60, -0.5], [3, 120, 21, 0.3]] },
    { every: 9, width: 0.7, ink: [...brass, 0.34 * much], tilt: -0.8, sways: [[11, 52, -66, 0.36], [5, 27, 54, -0.45], [3, 120, 21, 0.3]] },
  ];
  const swell: [Waves, Waves] = [
    { every: 5, width: 0.6, ink: [...brass, 0.36 * much], tilt: 0.05, sways: [[9, 90, 40, 0.3], [6, 36, 30, -0.4], [2, 140, 21, 0.3]] },
    { every: 11, width: 0.8, ink: [...leaf, 0.4 * much], tilt: -0.35, sways: [[14, 66, 52, 0.3], [4, 31, -44, -0.45], [2, 140, 21, 0.3]] },
  ];
  return { ...CARD, turned: [{ waves, when: LEVEL }, { waves: net, when: RIGHT }, { waves: swell, when: LEFT }], lines, hues: METAL[tone], foil: 0.45, gleam: tone === "green" ? 1 : 0.55 };
}

/** The portrait field, and the pale oval that repeats it. */
export const FACE = { x: 20, y: 58, width: 116, height: 142 };
export const GHOST = { x: 352, y: 222, wide: 58, high: 33 };
const SKY: RGB = [0.27, 0.43, 0.6], LILAC: RGB = [0.45, 0.35, 0.58], PEACH: RGB = [0.68, 0.42, 0.32], DEEP: RGB = [0.16, 0.24, 0.4];
const PASTEL: RGB[] = [[0.22, 0.36, 0.62], [0.46, 0.32, 0.62], [0.76, 0.4, 0.27], [0.07, 0.47, 0.39]];
const across = (x: number, y: number, alpha: number): Ink => {
  const t = ends(x / 428 + 0.12 * sin(y / 50)) * 3;
  return t < 1 ? between(PEACH, SKY, t, alpha) : t < 2 ? between(SKY, LILAC, t - 1, alpha) : between(LILAC, PEACH, t - 2, alpha);
};

/** Petals round a middle, woven: half of the curves turn left and the other half right. */
function rosette(x: number, y: number, wide: number, high: number, from: number, to: number, petals: number, many: number, deep: number, ink: (x: number, y: number) => Ink, width = 0.7, when?: When): Line[] {
  const lines: Line[] = [];
  for (const way of [1, -1]) for (let j = 0; j < many; j++) {
    const q = j / (many - 1), points: Line["points"] = [], steps = max(72, petals * 12);
    for (let i = 0; i <= steps; i++) {
      const t = (i / steps) * 2 * PI, r = mix(from, to, q) * (1 + deep * (0.3 + 0.7 * q) * cos(petals * t + way * 3.1 * q));
      const at = [x + wide * r * cos(t), y + high * r * sin(t)] as const;
      points.push([...at, width, ink(...at)]);
    }
    lines.push({ points, ink: [0, 0, 0, 1], bend: 0.9, drift: 0.12, when });
  }
  return lines;
}

/** How well one of them is seen at a place. The same sum as in the shader (note/field.ts). */
export function seenAt([middle, reach]: When, turn: number, x: number) {
  const t = min(1, Math.abs(turn + (x / CARD.width - 0.5) * 0.5 - middle) / reach);
  return 1 - t * t * (3 - 2 * t);
}

/** CORRIDOR in tiny letters, one stroke each, along the waves. */
const curve = (from: number, to: number, x = 0.5, r = 0.5): [number, number][] => Array.from({ length: 7 }, (_, i) => [x + r * cos(mix(from, to, i / 6) * PI), 0.5 - 0.5 * sin(mix(from, to, i / 6) * PI)]);
const LETTERS: Record<string, [number, number][][]> = {
  C: [curve(0.28, 1.72)], O: [curve(0, 2)], I: [[[0.5, 0], [0.5, 1]]], D: [[[0.1, 1], [0.1, 0], [0.4, 0], [0.8, 0.2], [0.92, 0.5], [0.8, 0.8], [0.4, 1], [0.1, 1]]],
  R: [[[0.1, 1], [0.1, 0], [0.6, 0], [0.88, 0.13], [0.88, 0.4], [0.6, 0.53], [0.1, 0.53]], [[0.5, 0.53], [0.92, 1]]],
};
function words(): Line[] {
  const lines: Line[] = [], runs = (x: number, y: number) => y + 7 * sin(x / 62 + y / 40) + 3 * sin(x / 29 - y / 30);
  for (let row = 0, y = 4; y < CARD.height + 8; y += 13.5, row++) for (let x = -8 - (row % 3) * 21, n = 0; x < CARD.width; n++) {
    const letter = "CORRIDOR "[n % 9], wide = letter === " " ? 6 : letter === "I" ? 3.2 : 5;
    for (const stroke of LETTERS[letter] ?? []) {
      const points: Line["points"] = stroke.map(([u, v]) => { const a = x + u * 4.2 * (letter === "I" ? 0.5 : 1); return [a, runs(a, y) + v * 5.8, 0.9, across(a, y, 0.95)]; });
      lines.push({ points, ink: [0, 0, 0, 1], bend: 1, drift: 0.3, when: LEFT });
    }
    x += wide + 1.4;
  }
  return lines;
}

/** Arcs of dots that open away from the portrait. */
function dots(x: number, y: number): Line[] {
  const lines: Line[] = [];
  for (let r = 128; r < 420; r += 17) for (let t = -0.95; t < 0.95; t += 6.4 / r) {
    const a = x + r * cos(t), b = y + r * sin(t);
    if (a > 432 || b < -4 || b > 274) continue;
    const ink = across(a, b, 0.72);
    lines.push({ points: [[a, b - 0.8, 1.7, ink], [a, b + 0.8, 1.7, ink]], ink, bend: 1, drift: 0.3, when: LEVEL });
  }
  return lines;
}

export function identityLines(): FieldLook {
  const x = FACE.x + FACE.width / 2, y = FACE.y + FACE.height / 2;
  const waves: [Waves, Waves] = [ // Held level.
    { every: 5.6, width: 0.7, ink: [...SKY, 0.74], tilt: 0.12, sways: [[10, 70, 52, 0.36], [4, 29, 80, -0.5], [2, 140, 21, 0.35]] },
    { every: 7.8, width: 0.6, ink: [...LILAC, 0.66], tilt: -0.2, sways: [[12, 84, -60, 0.32], [5, 33, -40, -0.45], [3, 120, 21, 0.3]] },
  ];
  const seen = (alpha: number) => (a: number, b: number): Ink => between(SKY, LILAC, ends(0.5 + atan2(b - y, a - x) / PI / 2 + 0.2 * sin(hypot(a - x, b - y) / 30)), alpha);
  const woven: [Waves, Waves] = [ // Turned to the right: a net of steep waves.
    { every: 8.6, width: 0.85, ink: [...SKY, 0.6], tilt: 0.95, sways: [[13, 46, 70, 0.4], [5, 25, -60, -0.5], [3, 120, 21, 0.3]] },
    { every: 8.6, width: 0.85, ink: [...LILAC, 0.6], tilt: -0.95, sways: [[13, 50, -66, 0.36], [5, 27, 54, -0.45], [3, 120, 21, 0.3]] },
  ];
  const long: [Waves, Waves] = [ // Turned to the left: long swells between the rows of words.
    { every: 15, width: 0.8, ink: [...SKY, 0.6], tilt: 0, sways: [[7, 62, 40, 0], [3, 29, -30, 0], [0, 120, 21, 0]] },
    { every: 5.2, width: 0.5, ink: [...LILAC, 0.3], tilt: 0.3, sways: [[15, 88, 52, 0.3], [4, 41, -70, -0.4], [2, 120, 21, 0.3]] },
  ];
  return {
    ...CARD, hues: PASTEL, foil: 0.55, gleam: 0.3, turned: [{ waves, when: LEVEL }, { waves: woven, when: RIGHT }, { waves: long, when: LEFT }],
    lines: [
      ...dots(x, y),
      ...words(),
      ...ribbon(24, (x) => 250 - 0.5 * x + 40 * sin(x / 60 + 1), (x) => 30 + 0.42 * x + 46 * sin(x / 70 + 3), (x, k) => across(x, 270 * k, 0.6), 0.8, RIGHT),
      ...rosette(x, y, 1, 1.12, 78, 116, 20, 9, 0.07, seen(0.66), 0.7, LEVEL),
      ...rosette(x, y, 1, 1.12, 80, 118, 9, 8, 0.12, seen(0.62), 0.75, RIGHT),
      ...rosette(x, y, 1, 1.18, 36, 53, 14, 8, 0.07, () => [...DEEP, 0.72], 0.7, [0, 1.15]),
      ...rosette(x, y, 1, 1.18, 6, 34, 10, 7, 0.16, () => [...DEEP, 0.62], 0.7, LEVEL),
      ...rosette(x, y, 1, 1.18, 40, 53, 8, 7, 0.1, () => [...DEEP, 0.7], 0.8, LEFT),
      ...rosette(x, y, 1, 1.18, 45, 54, 22, 5, 0.05, () => [...DEEP, 0.75], 0.75, RIGHT),
      ...rosette(GHOST.x + GHOST.wide / 2, GHOST.y + GHOST.high / 2, 1, 0.6, 13, 25, 12, 4, 0.08, () => [...DEEP, 0.34], 0.55),
    ],
  };
}

/** Where words stand on them: the lines are paler there. */
export const CALM: Record<"bank" | "identity", Calm[]> = {
  bank: [{ x: 20, y: 160, width: 290, height: 88, strength: 0.42 }, { x: 18, y: 16, width: 140, height: 34, strength: 0.42 }, { x: 292, y: 18, width: 118, height: 36, strength: 0.6 }],
  identity: [
    { x: 18, y: 12, width: 196, height: 32, strength: 0.5 }, { x: 156, y: 66, width: 142, height: 98, strength: 0.52 }, { x: 18, y: 208, width: 158, height: 48, strength: 0.6 }, { x: 292, y: 14, width: 118, height: 40, strength: 0.6 },
    { x: 250, y: 224, width: 92, height: 32, strength: 0.72 },
  ],
};
