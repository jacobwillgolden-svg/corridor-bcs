import "./bank.css";
import { useReducedMotion } from "../ui/motion";
import { CallLedger } from "./CallLedger";
import type { SaidLine, SeenStep } from "./exampleThread";
import { Footer } from "./Footer";
import { Gates } from "./Gates";
import { Regulators } from "./Regulators";
import { Slips } from "./Slips";

/** `still`: the visitor has stopped what moves on the page, with the button in the hall. */
export type RestProps = { lines: SaidLine[]; decisions: SeenStep[]; maybeMoved: boolean; onCall: boolean; still: boolean; onTry: (text: string) => void };

/** The page below the call: the walk through the bank goes on. The top of the counter, its window, the account book, the wall of drawers and
 *  the way out. It is a file of its own, which Below.tsx fetches. */
export function Rest({ lines, decisions, maybeMoved, onCall, still, onTry }: RestProps) {
  const less = useReducedMotion();
  const rests = still || less;
  return (
    <div className={`walk${rests ? " at-peace" : ""}`}>
      <Slips onTry={onTry} />
      <Gates still={rests} />
      <CallLedger lines={lines} decisions={decisions} maybeMoved={maybeMoved} onCall={onCall} still={rests} />
      <Regulators still={rests} />
      <Footer still={rests} />
    </div>
  );
}
