import "./id-card.css";
import { useEffect, useLayoutEffect, useRef } from "react";
import { waveField, type Field } from "../note/field";
import { isStill } from "../ui/motion";
import { matrixTo } from "./flat";
import { between, corners, LIES, type Lean } from "./card-places";
import { CALM, CARD, ridges } from "./ridges";

export type Customer = { name: string; id: string; last4: string };
/** In front of the caller, across the counter with the teller, or out of the picture once money lies there. */
export type Where = "yours" | "his" | "gone";
const PUSH_MS = 750;
const SHADOW = -0.004;

/** The made-up customer's card, lying on the counter. Its ridges and waves are one field, and they part round the cursor. */
export function IdCard({ who, where, phone, still, onPush }: { who: Customer; where: Where; phone: boolean; still: boolean; onPush?: () => void }) {
  const card = useRef<HTMLDivElement>(null), shadow = useRef<HTMLDivElement>(null), edge = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null);
  const field = useRef<Field | null>(null), was = useRef(where);
  const lies = LIES[phone ? "phone" : "wide"];

  useEffect(() => {
    const drawn = (field.current = waveField(canvas.current!, { ...CARD, lines: ridges() }));
    drawn?.set({ calm: CALM });
    return () => drawn?.dispose();
  }, []);
  useEffect(() => field.current?.set({ still: still || isStill() || where === "gone" }), [still, where]);

  const parts = () => [
    [card.current!, (lean?: Lean) => lean, 0.012, 0, 0], [edge.current!, (lean?: Lean) => lean, 0.012, 0.6, 3.2], [shadow.current!, () => undefined, SHADOW, 8, 9],
  ] as const;
  const lay = (place: (typeof lies)[Where], lean?: Lean) => parts().map(([, leans, up, right, down]) => matrixTo(CARD.width, CARD.height, corners(place, leans(lean), up).map(([x, y]) => [x + right, y + down])));

  useLayoutEffect(() => {
    const from = lies[was.current], to = lies[where], moved = was.current !== where;
    was.current = where;
    const rest = lay(to);
    parts().forEach(([part], i) => (part.style.transform = rest[i]));
    if (!moved || still || isStill()) return;
    const steps = Array.from({ length: 17 }, (_, i) => lay(between(from, to, 1 - (1 - i / 16) ** 3)));
    parts().forEach(([part], i) => part.animate(steps.map((step) => ({ transform: step[i] })), { duration: PUSH_MS }));
  }, [where, phone]);

  const lean = (x: number, y: number) => {
    card.current!.style.setProperty("--across", x.toFixed(3));
    card.current!.style.setProperty("--along", y.toFixed(3));
    if (still || isStill()) return;
    const now = lay(lies[where], [x, y]);
    parts().forEach(([part], i) => (part.style.transform = now[i]));
  };
  const leave = () => (field.current?.leave(), lean(0, 0));
  return (
    <div className={`id-card-place${phone ? " phone" : ""}`} data-where={where}>
      <div className="id-card-shadow" ref={shadow} />
      <div className="id-card-edge" ref={edge} />
      <div
        className="id-card" ref={card} onClick={where === "yours" ? onPush : undefined}
        onPointerMove={({ nativeEvent: { offsetX, offsetY } }) => (field.current?.touch(offsetX, offsetY), lean(offsetX / CARD.width - 0.5, offsetY / CARD.height - 0.5))}
        onPointerDown={({ nativeEvent: { offsetX, offsetY } }) => field.current?.tap(offsetX, offsetY)}
        onPointerLeave={leave} onPointerCancel={leave}
      >
        <div className="id-card-paper" />
        <canvas ref={canvas} />
        <div className="id-card-shine" />
        <div className="id-card-window" />
        <Chip />
        <div className="id-card-seal"><span>{who.last4}</span></div>
        <p className="id-card-bank">Corridor <small>Customer card</small></p>
        <p className="id-card-specimen"><b>SPECIMEN</b> made-up customer</p>
        <p className="id-card-name">{who.name}</p>
        <dl>
          <div><dt>Customer ID</dt><dd>{who.id}</dd></div>
          <div><dt>Phone ends in</dt><dd>{who.last4}</dd></div>
        </dl>
        <p className="id-card-foot">{"Made up for a demo.\nNot an identity document."}</p>
      </div>
    </div>
  );
}

function Chip() {
  return (
    <svg className="id-card-chip" viewBox="0 0 104 80" aria-hidden="true">
      <linearGradient id="chip-gold" x2="1" y2="1"><stop stopColor="#f7e2a4" /><stop offset=".38" stopColor="#d9ac4e" /><stop offset=".55" stopColor="#f3d78e" /><stop offset="1" stopColor="#a87726" /></linearGradient>
      <rect x="1" y="1" width="102" height="78" rx="13" fill="url(#chip-gold)" stroke="#7d5a1d" />
      <path d="M1 27H34M1 53H34M70 27H103M70 53H103M34 1V22Q34 27 38 30V50Q34 53 34 58V79M70 1V22Q70 27 66 30V50Q70 53 70 58V79M38 40H66" fill="none" stroke="#7a571c" strokeWidth="2" />
    </svg>
  );
}
