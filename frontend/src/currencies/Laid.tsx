import type { ReactNode } from "react";
import type { QuoteState } from "../call/QuoteCard";
import type { OnCounter } from "../hall/Counter";
import { Draft, DRAFT_AT } from "../hall/Draft";
import { dollarName, fan, OTHERS } from "../hall/notes";
import { Piece } from "../hall/Piece";
import places from "../hall/places.json";
import { countryFromName } from "../countries";
import { PIECES } from "../pieces";
import { bothSides, HOMES, short, type Sum } from "./money";
import type { Trade } from "./trade";

type At = readonly [left: number, top: number, width: number, height: number];
type Side = "left" | "right";

/** Dollars that come in lie at the right, closer together, as they do beside the balance. */
const RIGHT = Object.fromEntries(Object.entries(places.at).filter(([name]) => name.endsWith("-right")).map(([name, at]) => [name.slice(0, -"-right".length), at as unknown as [number, number, number, number]]));
const dollars = (sum: number, side: Side) => (side === "left" ? fan(sum) : fan(sum, 30, RIGHT));

const HORIZON = 232; // Of the picture: there all lines on the marble meet.
const ACROSS = -607 / (796 - HORIZON); // From the place at the right to the one at the left, for each pixel below the horizon.
/** The pictures of the old notes were made for the place at the right. On the same marble further to the left, what is nearer to us moves more: a shear, and no
 *  other change, since the paper stays as far away as it was. */
const atLeft = ([, top]: readonly number[]) => ({ transform: `matrix(1, 0, ${ACROSS.toFixed(4)}, 1, ${(ACROSS * (top - HORIZON)).toFixed(1)}, 0)`, transformOrigin: "0 0" });
const atRight = { transform: "matrix(1, 0, 0, 1, 0, 0)", transformOrigin: "0 0" };

/** One side of the counter: dollar notes that make the sum, one old note that stands for its currency, or a banker's draft where there's none. */
function Pile({ sum, side, sun, slides }: { sum: Sum; side: Side; sun: boolean; slides?: boolean }) {
  const lit = sun ? "-sun" : "";
  if (sum.code === "USD") {
    const end = side === "left" ? "" : "-right";
    return dollars(sum.amount, side).map(({ file, at }, i) => <Piece key={`${i} ${file}`} name={`notes/${file}${end}${lit}`} at={at} paper={`${i} ${file}${end}`} />);
  }
  const home = HOMES[sum.code], note = home === "Mexico" ? undefined : OTHERS[home];
  // The name of its class stays the same all the while: written anew, it would lose the mark that its picture is here.
  if (note) return <Piece name={`notes/${note.file}${lit}`} at={note.at} className={slides ? "slides" : side === "left" ? "" : "theirs"} style={side === "left" ? atLeft(note.at) : slides ? atRight : undefined} paper={side === "left" ? undefined : note.file} />;
  return PIECES.draft ? <Draft country={home} sum={sum.amount.toLocaleString("en-US", { maximumFractionDigits: 2 })} money={short(sum.said).split(" ").at(-1)!} sun={sun} className={slides ? "slides" : ""} style={side === "left" ? atLeft([0, DRAFT_AT[1]]) : slides ? atRight : undefined} /> : null;
}

/** Where the paper lies that a hand can bend. What was made for the place at the right doesn't bend at the left. */
function papers(sum: Sum | null, side: Side): At[] {
  if (!sum) return [];
  if (sum.code === "USD") return dollars(sum.amount, side).map(({ at }) => at);
  if (side === "left") return [];
  const home = HOMES[sum.code], note = home === "Mexico" ? undefined : OTHERS[home];
  return note ? [note.at] : PIECES.draft ? [DRAFT_AT as unknown as At] : [];
}

/** What the paper is: the years of the dollars, the value and the year of an old note. */
function paperOf(sum: Sum, side: Side): string {
  if (sum.code === "USD") return dollarName(dollars(sum.amount, side));
  const home = HOMES[sum.code], note = home === "Mexico" ? undefined : OTHERS[home];
  return note ? `Old note: ${note.name}` : (PIECES.draft ? "Banker's draft, made up" : "");
}

function Name({ words, paper }: { words: (string | undefined)[]; paper: string }) {
  const all = words.filter(Boolean).join(" ");
  return <span className={all.length > 14 ? "long" : undefined}><b>{all}</b> <span className="years">{paper}</span></span>;
}

/** Foreign money on the marble, for hall/Counter.tsx: what they sell at the left and what they buy at the right, with the one price between them. A send has one
 *  note and no price: it lies at the left, and slides over to the right when it has gone out. */
export function onTheCounter(trade: Trade | null, state: QuoteState): OnCounter | null {
  if (!trade) return null;
  const { gives, gets, sends, to, place, eta, usd } = trade, sent = state === "sent", ranOut = state === "expired", first = to.split(" ")[0] || "They";
  const other = sends ? null : gets, lies: Side = sends && sent ? "right" : "left";
  const lay = (sun: boolean): ReactNode => (
    <>
      <Pile key={`${sends ? "sends" : "gives"} ${gives.code}`} sum={gives} side={lies} sun={sun} slides={sends} />
      {other ? <Pile key={`gets ${other.code}`} sum={other} side="right" sun={sun} /> : null}
    </>
  );
  const names = sends ? (
    <>
      {sent ? <span /> : <Name words={["You send", gives.said]} paper={paperOf(gives, "left")} />}
      <Name words={[first, first === "They" ? "get" : "gets", gives.said]} paper={sent ? paperOf(gives, "right") : ""} />
    </>
  ) : (
    <>
      <Name words={[sent ? "Sold" : ranOut ? "" : "You sell", gives.said]} paper={paperOf(gives, "left")} />
      {/* What it would bring now, nobody knows before there's a new price. */}
      {other ? <Name words={[sent ? "Bought" : ranOut ? "" : "You buy", ranOut ? short(other.said).split(" ").at(-1) : other.said]} paper={paperOf(other, "right")} /> : null}
    </>
  );
  const abroad = other && other.code !== "USD" ? other : gives;
  return {
    kind: sends ? "send_money" : "change_money", dollars: Math.max(1, usd), country: null, receives: 0, rate: 0, coin: "", fromCoin: "", state, to, eta, fromBank: false,
    own: {
      lay, names,
      papers: [...papers(gives, lies), ...papers(other, "right")],
      rate: sends ? ["no exchange"] : trade.rate ? bothSides(trade.rate.said) : null,
      place: sends ? countryFromName(place) : abroad.code === "USD" ? null : HOMES[abroad.code],
      done: sends ? null : `${gets?.code === "USD" ? "Sold" : "Bought"}: ${gets?.code === "USD" ? gives.said : gets?.said}`,
    },
  };
}
