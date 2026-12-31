/** Where the balance stands, and how the camera leans over it on a phone. The measure is that of the hall's picture during a call, 1920 by 1080. */

import hall from "../hall/places.json" with { type: "json" };

type Pair = [x: number, y: number];
export type Place = {
  foot: Pair; // The middle of its foot on the marble.
  size: number; // Against the size it has in the pictures. It stands nearer to us than there.
  caller: Pair; // Where metal is set down for the caller, at the front.
  banker: Pair; // And for the banker, at the back.
  dollars: Pair | null; // How far the notes for a purchase lie from their place under the tube. On a phone the pan is there.
  rate: Pair;
  names: number; // How high the small print under the pans stands.
};
/** Its foot in the pictures, and the pans hanging from it. */
export const FOOT: Pair = [1045, 825];
export const PIVOT = hall.pivot as Pair;
export const ARM = hall.pivot[0] - hall.hooks[0][0];
export const LEFT: Pair = [894, 806], RIGHT: Pair = [1198, 806];
const HORIZON = 232;

export const WIDE: Place = { foot: [1121, 915], size: 1.3, caller: [1612, 850], banker: [985, 668], dollars: [0, 0], rate: [1612, 907], names: 968 };
export const PHONE: Place = { foot: [1262, 915], size: 1.3, caller: [1478, 1026], banker: [1040, 672], dollars: null, rate: [1470, 1016], names: 968 };
/** What a phone shows meanwhile: the balance, and the tube as its neighbour. */
const SHOWN = { left: 930, right: 1766, bottom: 1046 };

/** How large something looks that stands at this height in the picture, against the pictures of it. */
export const sizeAt = ({ size, foot }: Place, y: number) => (size * (y - HORIZON)) / (foot[1] - 25 - HORIZON);

export type Lean = { scale: number; x: number; y: number };
/** From the hall's own place in the window to one that is nearer to the balance: what comes on top of it. */
export function lean(now: { scale: number; x: number; y: number }, room: { width: number; height: number }): Lean {
  const scale = room.width / (SHOWN.right - SHOWN.left), more = scale / now.scale;
  const x = -SHOWN.left * scale, y = Math.min(0, room.height - SHOWN.bottom * scale);
  return { scale: more, x: x - now.x * more, y: y - now.y * more };
}
