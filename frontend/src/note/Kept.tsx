import { useRef } from "react";
import type { Receipt } from "../decisions";
import type { Note } from "./note";
import { Printed } from "./Printed";

/** `to`: nobody for a swap. `receipt`: the server may not send one. */
export type Sent = { sum: string; to: string; receipt: Receipt | null };

/** The slip of the last transfer, which stays on the counter after the call. */
export function Kept({ sent: { sum, to, receipt }, still }: { sent: Sent; still: boolean }) {
  const paper = useRef<HTMLDivElement>(null), note = useRef<Note>(null);
  return (
    <>
      <div className={to ? "paper kept" : "paper kept swapped"} ref={paper}>
        <p className="quote-sum">
          <strong className="quote-done" aria-hidden="true">{to ? "Sent" : "Swapped"}</strong>
        </p>
        <p className="quote-to">
          {to ? <>You sent <b>{to}</b> <b>{sum}</b>.</> : <>You got <b>{sum}</b>.</>}
        </p>
        {receipt ? (
          <p className="receipt-line">
            <span>Payment number</span> <b>{receipt.number}</b><i>, made up</i>
          </p>
        ) : null}
        <p className="quote-word">Made-up money. Call again, and try to trick him.</p>
      </div>
      <Printed paper={paper} note={note} still={still} sent={false} stands />
    </>
  );
}
