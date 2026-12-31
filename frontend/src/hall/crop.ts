/** The call's picture is one for all windows. This finds its size and place, so that what the call is about can be seen beside the words:
 *  the receiver, the money on the counter and the line with the rate. */

export const PICTURE = { width: 1920, height: 1080 };

/** Where those things lie in the picture, with the names of the notes under them. */
export const SEEN = { left: 790, right: 1776, top: 222, bottom: 966 };
/** How far down the customer card reaches on a phone, before there's any money. */
export const CARD_ENDS = 1036;
/** On a phone the names of the notes are larger beside the picture, so they end further down. */
export const PHONE_ENDS = 984;
/** With the cash register on the left and the globe on the right. */
export const WITH_TILL = { left: 655, right: 1888 };

/** What a phone's own, smaller file holds of it, from left to right. As in tools/hall_pictures.py. */
export const PHONE = { from: 660, to: 1880 };
const ALL = { from: 0, to: PICTURE.width };

/** No note is longer than this part of the window. Of the notes on the counter the longest takes 336 px of the picture. */
const NOTE = 336;
export const LONGEST = { wide: 0.18, phone: 0.45 };

export type Room = { left: number; right: number; top: number; bottom: number };
export type Placed = { scale: number; x: number; y: number };

/** `free`: the part of the window that no words cover. The picture reaches from edge to edge and never leaves a gap above. Only behind words
 *  on the left, where it's dark, it may begin a little further in. `top` and `bottom`: the first and the last line of the picture that have to be seen. */
export function crop(window: { width: number; height: number }, free: Room, phone: boolean, top = SEEN.top, bottom = SEEN.bottom, { left, right }: { left: number; right: number } = SEEN): Placed {
  const has = phone ? PHONE : ALL;
  const width = phone ? free.right : window.width; // Beside the words on a phone on its side nothing is seen of it.
  const least = width / (has.to - has.from);
  const fits = Math.min((free.right - free.left) / (right - left), (free.bottom - free.top) / (bottom - top));
  const most = (width * (phone ? LONGEST.phone : LONGEST.wide)) / NOTE;
  const scale = Math.max(least, Math.min(fits, most));
  const middle = (free.left + free.right) / 2 - ((left + right) / 2) * scale;
  const x = Math.max(width - has.to * scale, Math.min(free.left ? window.width * 0.08 : -has.from * scale, middle));
  // The rate stands just above the words. Where the picture ends above the lower edge of the window, dark marble goes on.
  const y = Math.min(0, Math.max(free.bottom - bottom * scale, PICTURE.height * scale > window.height ? window.height - PICTURE.height * scale : -Infinity));
  return { scale, x, y };
}
