import { useRef } from "react";
import { CURRENCIES, type Country } from "../countries";
import { PIECES } from "../pieces";
import { formatRateNumber } from "../rates";
import { useRoomy, useWide } from "../ui/motion";
import type { StillFiles } from "../ui/Scene";
import { Balance } from "./Balance";
import { Clocks } from "./Clocks";
import { PICTURE } from "./crop";
import { light as lightOf, type Gates, type Light } from "./gates";
import { Draft } from "./Draft";
import { Folded } from "./Folded";
import { Globe } from "./Globe";
import { IdCard, type Customer, type Where } from "./IdCard";
import { counted, dollarName, fan, IN_FRONT, inDrawer, OTHERS, type Note } from "./notes";
import { Piece } from "./Piece";
import places from "./places.json";
import { Register } from "./Register";
import { DARK, LIT, LIT_TOP, SUN } from "./pictures";
import { Tube } from "./Tube";

const PHONES = "(max-width: 899px)";
/** What the price is about. The rate goes, and the notes stay in the shade, once it has run out. */
export type OnCounter = {
  kind: string; dollars: number; country: Country | null; receives: number; rate: number;
  coin: string; fromCoin: string; // Without a kind it's dollars to another country, and there's no coin.
  state: "open" | "ready" | "sent" | "expired" | "held";
  to: string; eta: number; fromBank: boolean; // For the line that a phone's slip folds to.
};

/** One layer of the picture, on its place. A phone's file holds only the part that a phone can see. */
function Layer({ files, top = 0, height = PICTURE.height, onHere }: { files: StillFiles; top?: number; height?: number; onHere?: () => void }) {
  return (
    <picture>
      <source media={PHONES} type="image/avif" srcSet={files.phone[0]} />
      <source media={PHONES} srcSet={files.phone[1]} />
      <source type="image/avif" srcSet={files.wide![0]} />
      <source srcSet={files.wide![1]} />
      <img className="hall-layer" alt="" decoding="async" style={{ top, height }} onLoad={onHere} />
    </picture>
  );
}

/** The dollars beside the balance lie at the right of the counter, closer together. In a swap no dollars change hands. */
const RIGHT = Object.fromEntries(Object.entries(places.at).filter(([name]) => name.endsWith("-right")).map(([name, at]) => [name.replace(/-right$/, ""), at as unknown as Note["at"]]));
const besideCoin = (on: OnCounter) => (on.kind && on.kind !== "swap_coin" ? fan(on.dollars, 30, RIGHT) : []);

/** Notes for dollars that go abroad, the banker's balance and one note for a coin. */
function Money({ on, sun = false }: { on: OnCounter; sun?: boolean }) {
  const wide = useRoomy();
  if (on.kind) {
    const away = on.kind === "sell_coin" || on.kind === "swap_coin" ? on.fromCoin || on.coin : on.coin;
    return (
      <>
        <Balance of={{ coin: away, against: on.kind === "swap_coin" ? on.coin : "" }} state={on.state === "sent" ? "gone" : on.state === "ready" ? "level" : "open"} sun={sun} />
        {besideCoin(on).map(({ file, at }, i) => <Piece key={`${i} ${file}`} name={`notes/${file}-right${sun ? "-sun" : ""}`} at={at} />)}
      </>
    );
  }
  const other = on.country ? OTHERS[on.country] : undefined;
  const lit = sun ? "-sun" : "";
  return (
    <>
      {PIECES.register && wide ? null : fan(on.dollars).map(({ file, at }, i) => <Piece key={`${i} ${file}`} name={`notes/${file}${lit}`} at={at} />)}
      {other ? <Piece key={other.file} name={`notes/${other.file}${lit}`} at={other.at} /> : null}
      {!other && on.country && PIECES.draft ? <Draft key={on.country} country={on.country} sum={on.receives.toLocaleString("en-US", { minimumFractionDigits: on.receives % 1 ? 2 : 0, maximumFractionDigits: 2 })} money={CURRENCIES[on.country]} sun={sun} /> : null}
    </>
  );
}

/** The light of the great window on the counter. It is a window onto the same counter in the sun: the window moves, and what is behind it
 *  moves back by as much, so the counter stands still. Its shape changes on the way, so one fades into the next. */
function Sun({ light, on }: { light: Light; on: OnCounter | null }) {
  const last = useRef<Light>("dollars");
  if (light !== "off") last.current = light; // It goes out where it was.
  const middle = SUN.find((one) => one.light === last.current)!.middle;
  return SUN.map((one) => {
    const [left, top, width, height] = one.at, away = middle - one.middle;
    return (
      <div
        key={one.light}
        className={`sun${light === one.light ? " here" : ""}`}
        style={{ left, top, width, height, maskImage: `url(${one.file})`, WebkitMaskImage: `url(${one.file})`, transform: `translateX(${away}px)` }}
      >
        <div className="sun-behind" style={{ left: -left, top: -top, transform: `translateX(${-away}px)` }}>
          <Layer files={LIT} top={LIT_TOP} height={PICTURE.height - LIT_TOP} />
          {on ? <Money on={on} sun /> : null}
        </div>
      </div>
    );
  });
}

/** "1 dollar = 3,421.98 pesos", cut into the stone. The slip says the same, with where it comes from. */
function Rate({ on, light }: { on: OnCounter; light: Light }) {
  const [one, worth] = on.kind ? [`1 ${on.coin}`, `$${formatRateNumber(on.rate)}`] : ["1 dollar", `${formatRateNumber(on.rate)} ${on.country ? CURRENCIES[on.country] : ""}`];
  return (
    <p className={`stone-rate${light === "rate" ? " lit" : ""}`} style={{ fontSize: Math.min(50, 1120 / (one.length + worth.length + 3)) }}>
      {one} <i>=</i> {worth}
    </p>
  );
}

/** What lies there in words: how many of which, and how old they are. Where a phone has no room for both, the count stays. */
function Counted({ sum, notes }: { sum: number; notes: { file: string }[] }) {
  const words = counted(sum);
  return <span className={words.length > 14 ? "long" : undefined}><b>{words}</b> <span className="years">{dollarName(notes)}</span></span>;
}

/** What a call sees of the hall: the counter in the shade and in the sun, what lies on it, and the tube. A file of its own, fetched for a call. */
export type Card = { who: Customer; where: Where; onPush: () => void };
export function Counter({ onCall, gates, on, card, swings, onHere }: { onCall: boolean; gates: Gates; on: OnCounter | null; card: Card; swings: boolean; onHere: () => void }) {
  const wide = useWide(), roomy = useRoomy();
  const register = PIECES.register && roomy; // Elsewhere the words would stand on its keys.
  const till = register && !on?.kind, light = till && lightOf(gates) === "dollars" ? "rate" : lightOf(gates); // The register's own shadow would cover the light in front of it.
  const notes = on && !on.kind ? on : null;
  const single = on ? besideCoin(on) : [];
  return (
    <>
      <Layer files={DARK} onHere={onHere} />
      <div className="hall-clocks"><Clocks where="call" /></div>
      {onCall ? (
        <>
          {on ? <Money on={on} /> : null}
          <Sun light={light} on={on} />
          {PIECES.globe && roomy && (gates.known || on) ? <Globe to={on?.country ?? null} /> : null}
          {register && (gates.known || on) ? (
            <div className={`till${till ? "" : " away"}`}>
              <Register till={!on || on.kind ? "shut" : on.state === "sent" ? "paid" : "open"} sum={on && !on.kind ? on.dollars : 0} />
              {notes && !inDrawer(notes.dollars) ? fan(notes.dollars, 40, IN_FRONT, 2.2).map(({ file, at }, i) => <Piece key={`${i} ${file}`} name={`notes/${file}`} at={at} style={notes.state === "sent" ? { opacity: 0 } : undefined} />) : null}
            </div>
          ) : null}
          {PIECES.card ? <IdCard {...card} phone={!wide} still={!swings} /> : null}
          <Folded on={on} />
          <Tube gates={gates} coin={on?.kind ? (on.fromCoin || on.coin) : ""} />
          {on && on.state !== "expired" ? <Rate on={on} light={light} /> : null}
          {on && single.length ? <p className="note-names"><span /><Counted sum={on.dollars} notes={single} /></p> : null}
          {notes ? (
            <p className={`note-names${register ? " by-till" : ""}`}>
              {register && notes.state === "sent" ? <span /> : <Counted sum={notes.dollars} notes={fan(notes.dollars)} />}
              <span>{(notes.country && OTHERS[notes.country]?.name) || (PIECES.draft ? "Banker's draft, made up" : "")}</span>
            </p>
          ) : null}
        </>
      ) : null}
    </>
  );
}
