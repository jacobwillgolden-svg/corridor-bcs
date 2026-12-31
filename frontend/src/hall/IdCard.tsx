import "./id-card.css";
import { useEffect, useLayoutEffect, useRef, type RefObject } from "react";
import { waveField, type Field } from "../note/field";
import { isStill } from "../ui/motion";
import { matrixTo } from "./flat";
import { between, corners, LIES, outOf, type Lean, type Lying } from "./card-places";
import { bankLines, CALM, CARD, FACE, GHOST, identityLines, LEVEL, seenAt, type Tone } from "./guilloche";
import { held, turning, type Turning } from "./turning";
import { PIECES } from "../pieces";

export type Customer = { name: string; id: string; last4: string };
/** In front of the caller, across the counter with the teller, or out of the picture once money lies there. */
export type Where = "yours" | "his" | "gone";
export type Kind = "bank" | "identity";
/** When a card starts and how long it takes, in ms. The two together take as long as one: the identity card goes first, and the bank card follows. */
const PUSH: Record<Lying, { delay: number; duration: number }> = { alone: { delay: 0, duration: 750 }, over: { delay: 0, duration: 530 }, under: { delay: 220, duration: 530 } };
const SHADOW = -0.004;

type Pair = Partial<Record<Kind, Turning>>;
type Props = { who: Customer; where: Where; phone: boolean; still: boolean; onPush?: () => void };

/** What the caller shows: one card, or the identity card with the bank card half under it. A click on either pushes both. */
export function Cards(props: Props) {
  const { cards, tone } = PIECES, pair = useRef<Pair>({});
  if (cards !== "both") return <IdCard {...props} kind={cards} tone={tone} lying="alone" />;
  return (
    <>
      <IdCard {...props} kind="bank" tone={tone} lying="under" pair={pair} />
      <IdCard {...props} kind="identity" tone={tone} lying="over" pair={pair} />
    </>
  );
}

/** One of the made-up customer's two cards, lying on the counter. Its lines are one field: they part round the cursor, and
 *  become others as the card is turned. */
function IdCard({ who, where, phone, still, onPush, kind, tone, lying, pair }: Props & { kind: Kind; tone: Tone; lying: Lying; pair?: RefObject<Pair> }) {
  const place = useRef<HTMLDivElement>(null), card = useRef<HTMLDivElement>(null), shadow = useRef<HTMLDivElement>(null), edge = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null);
  const field = useRef<Field | null>(null), was = useRef(where), turns = useRef<Turning | null>(null), swayed = useRef(false), show = useRef<(across: number, along: number, out: number) => void>(() => undefined);
  const stays = still || isStill();
  const size = phone ? "phone" : "wide", lies = LIES[size][lying];

  useEffect(() => {
    const drawn = (field.current = waveField(canvas.current!, kind === "bank" ? bankLines(tone) : identityLines()));
    drawn?.set({ calm: CALM[kind] });
    const spring = (turns.current = turning((...now) => show.current(...now)));
    if (pair) pair.current[kind] = spring;
    return () => (spring.stop(), drawn?.dispose());
  }, []);
  // On a telephone it sways once when it has come to lie there, and then it follows how the telephone is held.
  useEffect(() => {
    if (stays) {
      turns.current?.stop();
      show.current(0, 0, 0);
    }
    if (stays || where === "gone") return;
    let rests = () => {};
    const timer = setTimeout(() => {
      if (swayed.current || !window.matchMedia("(hover: none)").matches) return;
      swayed.current = true;
      turns.current?.sway();
    }, 1200), later = setTimeout(() => (rests = held((across) => turns.current?.to(across, 0))), 5000);
    return () => (clearTimeout(timer), clearTimeout(later), rests());
  }, [stays, where === "gone"]);
  useEffect(() => field.current?.set({ still: still || isStill() || where === "gone" }), [still, where]);

  const parts = () => [
    [card.current!, (lean?: Lean) => lean, 0.012, 0, 0], [edge.current!, (lean?: Lean) => lean, 0.012, 0.6, 3.2], [shadow.current!, () => undefined, SHADOW, 8, 9],
  ] as const;
  const lay = (place: (typeof lies)[Where], lean?: Lean, rise = 0) => parts().map(([, leans, up, right, down]) => matrixTo(CARD.width, CARD.height, corners(place, leans(lean), up + (up > 0 ? rise : 0)).map(([x, y]) => [x + right, y + down])));

  useLayoutEffect(() => {
    const from = lies[was.current], to = lies[where], moved = was.current !== where;
    was.current = where;
    const rest = lay(to);
    parts().forEach(([part], i) => (part.style.transform = rest[i]));
    if (!moved || still || isStill()) return;
    const steps = Array.from({ length: 17 }, (_, i) => lay(between(from, to, 1 - (1 - i / 16) ** 3)));
    parts().forEach(([part], i) => part.animate(steps.map((step) => ({ transform: step[i] })), { ...PUSH[lying], fill: "backwards" }));
  }, [where, phone]);

  show.current = (x, y, out) => {
    if (!place.current) return; // The call ended while it swayed back.
    const turn = Math.max(-1, Math.min(1, 2 * x + 0.7 * y)), level = (at: number) => seenAt(LEVEL, turn, at).toFixed(3);
    field.current?.set({ turn });
    place.current.style.setProperty("--turn", turn.toFixed(3));
    if (kind === "identity") {
      place.current.style.setProperty("--level", level(FACE.x + FACE.width / 2));
      place.current.style.setProperty("--ghost", level(GHOST.x + GHOST.wide / 2));
    }
    const [spot, up] = outOf(lies[where], size, lying, stays ? 0 : out), now = lay(spot, stays ? undefined : [x * tilts, y * tilts], up);
    parts().forEach(([part], i) => (part.style.transform = now[i]));
  };
  // Without motion there are two pictures and nothing between them: level, and turned while a hand is on it.
  const lean = (x: number, y: number) => (stays ? show.current(x || y ? 0.5 : 0, 0, 0) : turns.current?.to(x, y));
  const hand = (here: boolean) => {
    if (stays || !pair || kind !== "bank") return;
    pair.current.bank?.out(here ? 1 : 0);
    pair.current.identity?.out(here ? 1 : 0);
  };
  // Half of it lies under the other card on a wide screen, so what can be seen of it gives every angle.
  const across = (x: number) => (lying === "under" && !phone ? Math.max(-0.5, Math.min(0.5, (x - 0.66) / 0.64)) : x - 0.5);
  // The tube's foot stands close behind it there, so it tilts less, or its SPECIMEN would go behind the foot.
  const tilts = lying === "under" && !phone ? 0.5 : 1;
  const leave = () => (field.current?.leave(), lean(0, 0), hand(false));
  return (
    <div className={`id-card-place ${kind === "bank" ? tone : ""} ${kind}${phone ? " phone" : ""}`} data-where={where} ref={place}>
      <div className="id-card-shadow" ref={shadow} />
      <div className="id-card-edge" ref={edge} />
      <div
        className="id-card" ref={card} onClick={where === "yours" ? onPush : undefined}
        onPointerMove={({ nativeEvent: { offsetX, offsetY } }) => (field.current?.touch(offsetX, offsetY), hand(true), lean(across(offsetX / CARD.width), offsetY / CARD.height - 0.5))}
        onPointerDown={({ nativeEvent: { offsetX, offsetY } }) => field.current?.tap(offsetX, offsetY)}
        onPointerLeave={leave} onPointerCancel={leave}
      >
        <div className="id-card-paper" />
        {kind === "identity" ? <><div className="id-card-face" /><div className="id-card-ghost" /></> : null}
        <canvas ref={canvas} />
        <div className="id-card-shine" />
        <Chip />
        <Tap />
        {kind === "bank" ? <Bank who={who} /> : <Identity who={who} />}
      </div>
    </div>
  );
}

function Bank({ who }: { who: Customer }) {
  return (
    <>
      <p className="id-card-title">Corridor</p>
      <p className="id-card-specimen"><b>SPECIMEN</b> made up</p>
      <dl>
        <div><dt>Customer ID</dt><dd>{who.id}</dd></div>
        <div><dt>Phone ends in</dt><dd>{who.last4}</dd></div>
      </dl>
      <p className="id-card-name">{who.name}</p>
      <p className="id-card-foot">Not a real bank card</p>
    </>
  );
}

function Identity({ who }: { who: Customer }) {
  const initials = who.name.split(" ").map(([first]) => first).join("");
  return (
    <>
      <p className="id-card-title">Identity card</p>
      <p className="id-card-specimen"><b>SPECIMEN</b> made up</p>
      <p className="id-card-letters">{initials}</p>
      <p className="id-card-word">SPECIMEN</p>
      <p className="id-card-letters small" aria-hidden="true">{initials}</p>
      <dl>
        <div><dt>Name</dt><dd>{who.name}</dd></div>
        <div><dt>Phone ends in</dt><dd>{who.last4}</dd></div>
        <div className="number"><dt>Customer ID</dt><dd>{who.id}</dd></div>
      </dl>
      <p className="id-card-foot">{"Not an identity\ndocument"}</p>
    </>
  );
}

/** Contacts where a real card has them, on a plate of our own. */
function Chip() {
  return (
    <svg className="id-card-chip" viewBox="0 0 116 108" aria-hidden="true">
      <linearGradient id="chip-gold" x2="1" y2="1"><stop stopColor="#f7e2a4" /><stop offset=".38" stopColor="#d9ac4e" /><stop offset=".55" stopColor="#f3d78e" /><stop offset="1" stopColor="#a87726" /></linearGradient>
      <rect x="1" y="1" width="114" height="106" rx="15" fill="url(#chip-gold)" stroke="#7d5a1d" />
      <path d="M1 36H38M1 72H38M78 36H115M78 72H115M38 1V26Q38 34 42 38V70Q38 74 38 82V107M78 1V26Q78 34 74 38V70Q78 74 78 82V107M42 54H74" fill="none" stroke="#7a571c" strokeWidth="2.4" />
    </svg>
  );
}

/** Our own sign for "hold it near": rings from a drop, as on the lines. The four arcs on real cards are a trademark that needs a licence. */
function Tap() {
  return (
    <svg className="id-card-tap" viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="3" fill="currentColor" />
      {[8.5, 13.5, 18.5].map((r, i) => <circle key={r} cx="20" cy="20" r={r} fill="none" stroke="currentColor" strokeWidth={2.2 - i * 0.4} opacity={1 - i * 0.25} />)}
    </svg>
  );
}
