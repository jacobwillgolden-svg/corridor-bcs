import { useRef } from "react";
import { CURRENCIES, type Country } from "../countries";
import { formatRateNumber } from "../rates";
import type { StillFiles } from "../ui/Scene";
import { Balance } from "./Balance";
import { Clocks } from "./Clocks";
import { PICTURE } from "./crop";
import { matrixTo } from "./flat";
import { light as lightOf, type Gates, type Light } from "./gates";
import { Folded } from "./Folded";
import { beside, dollarName, fan, OTHERS, PAPER } from "./notes";
import { Piece } from "./Piece";
import { DARK, LIT, LIT_TOP, SUN } from "./pictures";
import { GateNames, Tube } from "./Tube";
import "../scene/scene.css";
import { useLinger, useShots } from "../scene/useShots";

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

const WAVES = Array.from({ length: 9 }, (_, j) =>
  Array.from({ length: 78 }, (_, i) => {
    const x = 20 + i * 8;
    return `${i ? "L" : "M"}${x} ${(135 + (44 + 6 * Math.sin(j)) * Math.sin(x / 58 + (j * Math.PI) / 9) * Math.sin((x / 640) * Math.PI) ** 0.6).toFixed(1)}`;
  }).join(""),
).join("");

/** Our own paper, for a country without a note: the sum itself. No portrait, no arms, nothing that looks like that country's money. */
function Paper({ sum, money }: { sum: string; money: string }) {
  return (
    <svg className="own-paper" data-n="6" width="660" height="270" viewBox="0 0 660 270" style={{ transform: matrixTo(660, 270, PAPER) }}>
      <rect width="660" height="270" fill="#efe6d0" />
      <g fill="none" stroke="#1d4a3c">
        <path d={WAVES} strokeWidth="1.4" opacity=".34" />
        <rect x="14" y="14" width="632" height="242" rx="5" strokeWidth="4" />
        <rect x="24" y="24" width="612" height="222" rx="5" strokeWidth="1.5" />
      </g>
      <g fontFamily="Gloock" fill="#0c2a22" textAnchor="middle">
        <text x="330" y="150" fontSize={Math.min(112, 1000 / sum.length)}>{sum}</text>
        <text x="330" y="212" fontSize="50">{money}</text>
      </g>
    </svg>
  );
}

/** The dollar note beside the balance. In a swap no dollars change hands. */
const besideCoin = (on: OnCounter) => (on.kind && on.kind !== "swap_coin" ? beside(on.dollars) : undefined);

/** Notes for dollars that go abroad, the banker's balance and one note for a coin. */
function Money({ on, sun = false }: { on: OnCounter; sun?: boolean }) {
  if (on.kind) {
    const away = on.kind === "sell_coin" || on.kind === "swap_coin" ? on.fromCoin || on.coin : on.coin;
    const note = besideCoin(on);
    return (
      <>
        <Balance of={{ coin: away, against: on.kind === "swap_coin" ? on.coin : "" }} state={on.state === "sent" ? "gone" : on.state === "ready" ? "level" : "open"} sun={sun} />
        {note ? <Piece key={note.file} name={`notes/${note.file}-right${sun ? "-sun" : ""}`} /> : null}
      </>
    );
  }
  const other = on.country ? OTHERS[on.country] : undefined;
  const lit = sun ? "-sun" : "";
  return (
    <>
      {fan(on.dollars).map(({ file, at }, i) => <Piece key={`${i} ${file}`} name={`notes/${file}${lit}`} at={at} />)}
      {other ? <Piece key={other.file} name={`notes/${other.file}${lit}`} at={other.at} className="theirs" /> : null}
      {!other && on.country ? <Paper sum={Math.floor(on.receives).toLocaleString("en-US")} money={CURRENCIES[on.country]} /> : null}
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

/** What a call sees of the hall: the counter in the shade and in the sun, what lies on it, and the tube. A file of its own, fetched for a call. */
export function Counter({ onCall, here, gates, on, speaks, still, onHere }: {
  onCall: boolean; here: boolean; gates: Gates; on: OnCounter | null; speaks: boolean; still: boolean; onHere: () => void;
}) {
  const inside = useRef<HTMLDivElement>(null);
  useShots({ inside, onCall, here, gates, speaks, still });
  const { shown, leaves } = useLinger(on, 240);
  const light = lightOf(gates);
  const notes = on && !on.kind ? on : null;
  const single = on ? besideCoin(on) : undefined;
  return (
    <>
      <div data-depth="hall" ref={inside}>
        <Layer files={DARK} onHere={onHere} />
        <div className="behind" />
        <div className="hall-clocks"><Clocks where="call" /></div>
        <div className="hush" />
      </div>
      <div data-depth="counter">
        <div className="marble" />
        {onCall ? (
          <>
            {shown ? <div className={`dealt${leaves ? " leaves" : ""}`}><Money on={shown} /></div> : null}
            <Sun light={light} on={on} />
            {on && on.state !== "expired" ? <Rate on={on} light={light} /> : null}
          </>
        ) : null}
      </div>
      <div data-depth="phone" />
      <div data-depth="tube">
        <div className="glass" />
        {onCall ? <Tube gates={gates} coin={on?.kind ? (on.fromCoin || on.coin) : ""} /> : null}
      </div>
      {onCall ? (
        <>
          <Folded on={on} />
          <GateNames gates={gates} />
          {single ? <p className="note-names"><span /><span>{dollarName([single])}</span></p> : null}
          {notes ? (
            <p className="note-names">
              <span>{dollarName(fan(notes.dollars))}</span>
              <span>{(notes.country && OTHERS[notes.country]?.name) || "Our paper, not a note"}</span>
            </p>
          ) : null}
        </>
      ) : null}
    </>
  );
}
