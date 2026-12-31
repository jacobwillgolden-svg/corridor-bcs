import { Way } from "../scene/Way";
import { seals as sealsOf, type Gates } from "./gates";
import { drawn, Piece } from "./Piece";
import places from "./places.json";
import { GATES } from "./way";

/** Their names end just left of the leftmost gate. */
const BESIDE = 1920 + 12 - Math.min(...Object.entries(places.at).filter(([name]) => name.startsWith("gate")).map(([, [left]]) => left));
const RULES = ["Who's calling", "The amount", "Price holds", "Read back", "Your clear yes"];

/** The five rules as five gates of a pneumatic tube. Each lights up when the server has let the caller through it, a refusal stops at its
 *  own, and the capsule with the money goes when the server says "sent". How they move is the scene's (scene/Way.tsx). */
export function Tube({ gates, coin }: { gates: Gates; coin: string }) {
  const capsule = `tube/capsule-${coin.toLowerCase() || "usd"}`;
  return (
    <Way gates={gates} picture={drawn(capsule) ? capsule : "tube/capsule-usd"}>
      <Piece name="tube/tube-front" />
    </Way>
  );
}

/** They stand still when the tube moves a little with the camera: small print never moves. */
export function GateNames({ gates }: { gates: Gates }) {
  const seals = sealsOf(gates);
  return (
    <ol className="gate-names">
      {/* The fifth stands a little lower, or it would cover the name of Sydney on its clock. */}
      {RULES.map((rule, i) => (
        <li key={rule} className={seals[i]} style={{ top: GATES[i] + (i === 4 ? 24 : 0), right: BESIDE }}>
          {seals[i] === "no" ? (gates.ranOut ? "price ran out" : gates.stopped?.why) : rule}
        </li>
      ))}
    </ol>
  );
}
