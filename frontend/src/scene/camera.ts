/** Where everything in the hall is, for a camera that moves a little. Only numbers: stage.ts puts them on the page, and test/scene.test.ts holds them to
 *  what a real camera would do. The measure is the whole picture's, 1920 by 1080, or 720 by 1226 for a phone's first screen. */
import places from "./places.json" with { type: "json" };

export type Pair = readonly [number, number];
export type Eye = { x: number; y: number; push: number }; // To the side and up, in pixels at the front edge of the counter, and towards the counter, 0 to 1.
type Points = Record<"dial" | "foot" | "toe" | "left" | "right" | "plug" | "socket", Pair>;
export const POINTS = places.telephone as unknown as Record<"wide" | "tall" | "call", Points>;

/** The call's picture: where its lines meet, and how far below that the front edge of the counter is. */
const MEET: Pair = [1127, 232];
const FRONT = 1080 - MEET[1];
export const EDGE = 611; // Where the counter begins.
/** Where each thing stands on the marble. The hall is as far away as the middle of its floor. */
const STANDS = { hall: MEET[1] + 105, phone: 700, tube: 716, globe: 730, till: 800 } as const;
const ROOM = 0.008; // The hall is drawn larger by this, so that no edge of it is seen when the camera moves.

/** Something flat on the counter keeps to the marble: what is nearer to us moves more. A shear, since on a flat ground depth goes with the height in the picture. */
export function onMarble({ x, y, push }: Eye): string {
  const k = x / FRONT, up = 1 + y / FRONT, size = 1 + ROOM * push + 0.012 * push;
  return `matrix(${size.toFixed(5)}, 0, ${(-k * size).toFixed(5)}, ${(up * size).toFixed(5)}, ${(MEET[0] * (1 - size) + k * size * MEET[1]).toFixed(2)}, ${(MEET[1] * (1 - up * size)).toFixed(2)})`;
}
/** Something that stands upright moves all of a piece, as its foot does. */
export function upright(what: keyof typeof STANDS, { x, y, push }: Eye): string {
  const foot = STANDS[what] - MEET[1], size = 1 + ROOM * push + (what === "hall" ? 0.002 : 0.012) * push;
  const at = [MEET[0] * (1 - size) - (x / FRONT) * size * foot, MEET[1] * (1 - size) + (y / FRONT) * size * foot];
  return `matrix(${size.toFixed(5)}, 0, 0, ${size.toFixed(5)}, ${at[0].toFixed(2)}, ${at[1].toFixed(2)})`;
}
export const project = (matrix: string, [x, y]: Pair): Pair => {
  const [a, b, c, d, e, f] = matrix.slice(7, -1).split(",").map(Number);
  return [a * x + c * y + e, b * x + d * y + f];
};

/** The same for a thing that has its own corner in the picture, since the styles turn it about that. */
export function seated(matrix: string, [left, top]: readonly number[]): string {
  const [x, y] = project(matrix, [left, top]), [a, b, c, d] = matrix.slice(7, -1).split(",").map(Number);
  return `matrix(${a}, ${b}, ${c}, ${d}, ${(x - left).toFixed(2)}, ${(y - top).toFixed(2)})`;
}

/** Where the telephone is in the window, and how large. */
export type Seen = { x: number; y: number; size: number };
export const seen = (which: keyof typeof POINTS, scale: number, left: number, top: number): Seen => {
  const { dial, foot, toe } = POINTS[which];
  return { x: left + dial[0] * scale, y: top + dial[1] * scale, size: (toe[0] - foot[0]) * scale };
};

/** The way from one picture of the hall to the other. Both have the same telephone, so on the way it stands on the same spot in both, and the eye takes the
 *  two for one room. The spot that stays put is the same all the way: that's what makes it a camera, and not a slide. */
export function between(from: Seen, to: Seen, share: number): Seen {
  const size = from.size ** (1 - share) * to.size ** share;
  const way = Math.abs(to.size - from.size) < 0.01 ? share : (size - from.size) / (to.size - from.size);
  return { x: from.x + (to.x - from.x) * way, y: from.y + (to.y - from.y) * way, size };
}
/** Puts a picture so that its telephone, which is at `own`, is seen at `at`. */
export function laid(own: Seen, at: Seen): string {
  const size = at.size / own.size;
  return `translate3d(${(at.x - own.x * size).toFixed(2)}px, ${(at.y - own.y * size).toFixed(2)}px, 0) scale(${size.toFixed(5)})`;
}

/** The receiver in one of the pictures: the middle between its cups, how it's turned, and how long it is, all told by the telephone it belongs to. */
type Pose = { x: number; y: number; turn: number; long: number };
function pose(which: keyof typeof POINTS): Pose {
  const { dial, foot, toe, left, right } = POINTS[which], one = toe[0] - foot[0];
  return {
    x: ((left[0] + right[0]) / 2 - dial[0]) / one, y: ((left[1] + right[1]) / 2 - dial[1]) / one,
    turn: Math.atan2(right[1] - left[1], right[0] - left[0]), long: Math.hypot(right[0] - left[0], right[1] - left[1]) / one,
  };
}
/** The receiver and its cord in the picture `inside`, when it's so far off its cradle: 0 lies on it, 1 is in the hand. `cradle`: the picture that it was lifted in. */
export function lifted(inside: "wide" | "tall" | "call", cradle: "wide" | "tall", off: number): { receiver: string; cord: string } {
  const down = pose(cradle), up = pose("call"), own = pose(inside), { dial, foot, toe, plug, socket } = POINTS[inside], one = toe[0] - foot[0];
  // A hand turns it first, and then lifts it.
  const turned = off <= 0 || off >= 1 ? off : off ** 0.82;
  const x = down.x + (up.x - down.x) * off, y = down.y + (up.y - down.y) * off;
  const turn = down.turn + (up.turn - down.turn) * turned - own.turn, long = (down.long * (up.long / down.long) ** off) / own.long;
  const from: Pair = [dial[0] + own.x * one, dial[1] + own.y * one], to: Pair = [dial[0] + x * one, dial[1] + y * one];
  const cos = Math.cos(turn) * long, sin = Math.sin(turn) * long;
  const matrix = (a: number, b: number, c: number, d: number, [fx, fy]: Pair, [tx, ty]: Pair) =>
    `matrix(${[a, b, c, d].map((n) => n.toFixed(5)).join(", ")}, ${(tx - a * fx - c * fy).toFixed(2)}, ${(ty - b * fx - d * fy).toFixed(2)})`;
  const receiver = matrix(cos, sin, -sin, cos, from, to);
  // The cord stays in its socket, and goes along with the cup that it hangs from.
  const end = project(receiver, plug), was = [plug[0] - socket[0], plug[1] - socket[1]], is = [end[0] - socket[0], end[1] - socket[1]];
  const longer = Math.hypot(is[0], is[1]) / Math.hypot(was[0], was[1]), thinner = Math.max(0.75, longer ** -0.35);
  const a0 = Math.atan2(was[1], was[0]), a1 = Math.atan2(is[1], is[0]), [c0, s0, c1, s1] = [Math.cos(a0), Math.sin(a0), Math.cos(a1), Math.sin(a1)];
  const cord = matrix(c1 * longer * c0 + s1 * thinner * s0, s1 * longer * c0 - c1 * thinner * s0, c1 * longer * s0 - s1 * thinner * c0, s1 * longer * s0 + c1 * thinner * c0, socket, socket);
  return { receiver, cord };
}
