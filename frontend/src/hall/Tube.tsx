import { useEffect, useRef } from "react";
import { isStill } from "../ui/motion";
import { seals as sealsOf, type Gates } from "./gates";
import { drawn, Piece } from "./Piece";
import places from "./places.json";
import { between, GATES, pointAt, shareFor, type Point } from "./way";

/** Their names end just left of the leftmost gate. */
const BESIDE = 1920 + 12 - Math.min(...Object.entries(places.at).filter(([name]) => name.startsWith("gate")).map(([, [left]]) => left));
const RULES = ["Who's calling", "The amount", "Price holds", "Read back", "Your clear yes"];

const [DRAWN_X, DRAWN_Y, DRAWN_TURN, DRAWN_SIZE] = pointAt(places.drawn); // Where it was when its picture was made.
const place = ([x, y, turn, size]: Point) => `translate(${x - DRAWN_X}px, ${y - DRAWN_Y}px) rotate(${turn - DRAWN_TURN}deg) scale(${size / DRAWN_SIZE})`;

function Capsule({ name, share }: { name: string; share: number }) {
  const box = useRef<HTMLDivElement>(null);
  const was = useRef(share);
  const gone = share === 1;

  useEffect(() => {
    const from = was.current;
    was.current = share;
    if (from === share || !box.current || isStill()) return;
    const way = Math.abs(share - from);
    const moving = box.current.animate(
      between(from, share).map((point) => ({ transform: place(point), offset: Math.abs(point[4] - from) / way, opacity: gone && point[4] > 0.9 ? 0 : 1 })),
      { duration: gone ? 1300 : 500 + 900 * way, delay: gone ? 850 : 0, fill: "backwards", easing: gone ? "cubic-bezier(0.6, 0, 0.8, 0.6)" : "cubic-bezier(0.4, 0, 0.2, 1)" },
    );
    return () => moving.cancel();
  }, [share, gone]);

  return (
    <div className="capsule" ref={box} style={{ transform: place(pointAt(share)), transformOrigin: `${DRAWN_X}px ${DRAWN_Y}px`, opacity: gone ? 0 : 1 }}>
      <Piece name={name} />
    </div>
  );
}

/** The five rules as five gates of a pneumatic tube. Each lights up when the server has let the caller through it, a refusal stops at its
 *  own, and the capsule with the money goes when the server says "sent". */
export function Tube({ gates, coin }: { gates: Gates; coin: string }) {
  const seals = sealsOf(gates);
  const capsule = `tube/capsule-${coin.toLowerCase() || "usd"}`;
  return (
    <>
      {gates.priced && drawn(capsule) ? <Capsule name={capsule} share={shareFor(seals)} /> : null}
      <Piece name="tube/tube-front" />
      {/* Open they are cream, with the lever out, and shut red, with the lever in. Dark they are in the picture of the hall itself. */}
      {seals.map((_, i) => (
        <div key={i} className={`gate${seals[i] === "yes" ? " open" : ""}`} style={{ transitionDelay: gates.sent ? `${(i - 3) * 0.35}s` : "0s" }}>
          <Piece name={`tube/gate-${i + 1}`} />
        </div>
      ))}
      {seals.map((seal, i) => (seal === "no" ? <Piece key={i} name={`tube/gate-${i + 1}-red`} /> : null))}
      {/* The fifth stands a little lower, or it would cover the name of Sydney on its clock. */}
      <ol className="gate-names">
        {RULES.map((rule, i) => (
          <li key={rule} className={seals[i]} style={{ top: GATES[i] + (i === 4 ? 24 : 0), right: BESIDE }}>
            {seals[i] === "no" ? (gates.ranOut ? "price ran out" : gates.stopped?.why) : rule}
          </li>
        ))}
      </ol>
    </>
  );
}
