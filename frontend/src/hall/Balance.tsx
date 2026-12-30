import type { CSSProperties } from "react";
import { drawn, Piece } from "./Piece";
import places from "./places.json";

/** What is weighed: the coin on the left, and on the right brass weights, or the coin it's swapped for. */
export type Weighed = { coin: string; against: string };

const [[LEFT], [RIGHT]] = places.hooks;
const FROM_LEFT_TO_RIGHT: CSSProperties = { transform: `translateX(${RIGHT - LEFT}px)` };
const PIVOT = { "--x": `${places.pivot[0]}px`, "--y": `${places.pivot[1]}px`, "--arm": `${places.pivot[0] - LEFT}px` } as CSSProperties;

/** The banker's balance. The beam sways while the price can still move, and is level once it's locked. When the coin has gone, it tips
 *  towards what stayed. */
export function Balance({ of, state, sun = false }: { of: Weighed; state: "open" | "level" | "gone"; sun?: boolean }) {
  const lit = sun ? "-sun" : "";
  const coin = (name: string, style?: CSSProperties) => {
    const picture = `balance/coin-${name.toLowerCase()}`;
    return drawn(picture) ? <Piece name={drawn(picture + lit) ? picture + lit : picture} className="weighed" style={style} /> : null;
  };
  return (
    <div className={`balance ${state}`} style={PIVOT}>
      <Piece name={`balance/stand${lit}`} />
      <div className="beam">
        <Piece name={`balance/beam${lit}`} />
      </div>
      <div className="pan left">
        <Piece name={`balance/pan-left${lit}`} />
        <Piece name={`balance/pan-left-loaded${lit}`} className="weighed" />
        {coin(of.coin)}
      </div>
      <div className="pan right">
        <Piece name={`balance/${of.against ? "pan-right" : "weights"}${lit}`} />
        {of.against ? coin(of.against, FROM_LEFT_TO_RIGHT) : null}
      </div>
    </div>
  );
}
