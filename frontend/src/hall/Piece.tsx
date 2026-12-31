import type { CSSProperties } from "react";
import places from "./places.json";

type At = readonly number[]; // Left, top, width and height in the picture.
const PLACES: Record<string, At> = places.at;

const FILES = import.meta.glob<string>("./pictures/{notes,tube,balance,register,globe}/*", { query: "?no-inline", import: "default", eager: true });
const file = (name: string, kind: "avif" | "webp") => FILES[`./pictures/${name}.${kind}`];
/** Whether there is a picture of it: the page goes without the ones that nobody has drawn. */
export const drawn = (name: string) => !!file(name, "webp");

/** One thing on its place in the picture: `at`, or the one that came with the renders. One that gets lost leaves its place empty, and the slip says it all the same.
 *  `paper`: a hand can bend it (bend.ts), and this is its name there. */
export function Piece({ name, at, className = "", style, paper }: { name: string; at?: At; className?: string; style?: CSSProperties; paper?: string }) {
  const [left, top, width, height] = at ?? PLACES[name.replace(/^\w+\/|-sun$/g, "")];
  return (
    <picture>
      <source type="image/avif" srcSet={file(name, "avif")} />
      <source srcSet={file(name, "webp")} />
      <img data-paper={paper} className={`piece ${className}`} alt="" decoding="async" style={{ left, top, width, height, ...style }} onLoad={({ currentTarget }) => currentTarget.classList.add("here")} />
    </picture>
  );
}
