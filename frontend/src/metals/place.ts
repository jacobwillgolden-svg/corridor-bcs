/** Where the balance stands, and how the camera leans over it on a phone. The measure is that of the hall's picture during a call, 1920 by 1080. */

import hall from "../hall/places.json" with { type: "json" };

type Pair = [x: number, y: number];
export type Place = {
  foot: Pair; // The middle of its foot on the marble.
  size: number; // Against the size it has in the pictures. It stands nearer to us than there.
  caller: Pair; // Where metal is set down for the caller, at the front.
  banker: Pair; // And for the banker, at the back.
  dollars: Pair | null; // How far the notes for a purchase lie from their place under the tube. On a phone the pan is there.
  rate: Pair | null; // The price, cut into the stone. A phone has only the slip for it.
  names: number; // How high the small print under the pans stands,
  left?: number; // and where the one under the left pan begins, if it isn't in the middle.
};
/** Its foot in the pictures, and the pans hanging from it. */
export const FOOT: Pair = [1045, 825];
export const PIVOT = hall.pivot as Pair;
export const ARM = hall.pivot[0] - hall.hooks[0][0];
export const LEFT: Pair = [894, 806], RIGHT: Pair = [1198, 806];
const HORIZON = 232;

export const WIDE: Place = { foot: [1121, 915], size: 1.3, caller: [1612, 872], banker: [985, 668], dollars: [0, 0], rate: [1618, 907], names: 957 };
export const PHONE: Place = { foot: [1262, 915], size: 1.3, caller: [1690, 846], banker: [1040, 672], dollars: null, rate: null, names: 957, left: 942 };
/** What a phone shows meanwhile: the balance, and the tube as its neighbour. */
const SHOWN = { left: 930, right: 1766, names: PHONE.names + 14 }; // The camera is a little nearer in a call, and what stands so far to the front goes down by as much.
const WORDS = 21; // Pixels of the window for the small print, which keeps its size.

/** How large something looks that stands at this height in the picture, against the pictures of it. */
export const sizeAt = ({ size, foot }: Place, y: number) => (size * (y - HORIZON)) / (foot[1] - 25 - HORIZON);

export type Lean = { scale: number; x: number; y: number };
/** From the hall's own place in the window to one that is nearer to the balance: what comes on top of it. */
export function lean(now: { scale: number; x: number; y: number }, room: { width: number; height: number }): Lean {
  const scale = room.width / (SHOWN.right - SHOWN.left), more = scale / now.scale;
  const x = -SHOWN.left * scale, y = Math.min(0, room.height - SHOWN.names * scale - WORDS);
  return { scale: more, x: x - now.x * more, y: y - now.y * more };
}
