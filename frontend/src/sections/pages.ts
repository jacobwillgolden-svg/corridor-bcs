import { eased } from "./way.ts";

/** Which turns of the example stand on which pages, and how many ruled lines each takes there, on both pages alike. */
export const SPREADS: { turn: number; lines: number }[][] = [
  [{ turn: 0, lines: 3 }, { turn: 1, lines: 5 }, { turn: 2, lines: 7 }],
  [{ turn: 3, lines: 5 }, { turn: 4, lines: 7 }],
  [{ turn: 5, lines: 8 }, { turn: 6, lines: 4 }],
];

export type Leaf = { angle: number; over: number; shade: number };
const UNDER: Leaf = { angle: 0, over: 0, shade: 0 };

/** How the two pages of a spread lie when the book has been leafed through as far as `at`: 0 is the first spread, 1.5 the second leaf standing
 *  upright. A right page turns to the left about the back of the book, and the next left page is its other side. Pages that can't be seen lie
 *  flat under the others, where a search in the page still finds them. */
export function leaves(spread: number, many: number, at: number): { left: Leaf; right: Leaf } {
  const turned = (leaf: number) => 180 * eased(at - leaf, 0.22, 0.78);
  const out = spread < many - 1 ? turned(spread) : 0, back = spread ? turned(spread - 1) : 180;
  const steep = (angle: number) => 0.5 * Math.sin((angle * Math.PI) / 180);
  return {
    right: out >= 90 ? UNDER : { angle: 0 - out, over: out > 0 ? 50 : many - spread, shade: steep(out) },
    left: back <= 90 ? UNDER : { angle: 180 - back, over: back < 180 ? 50 : spread + 1, shade: steep(back) },
  };
}
