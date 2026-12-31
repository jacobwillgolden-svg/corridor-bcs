import { useRef } from "react";
import type { Note } from "./note";
import { Printed } from "./Printed";

export type Sent = { sum: string; to: string };

/** The slip of the last transfer, which stays on the counter after the call. */
export function Kept({ sent: { sum, to }, still }: { sent: Sent; still: boolean }) {
  const paper = useRef<HTMLDivElement>(null), note = useRef<Note>(null);
  return (
    <>
      <div className="paper kept" ref={paper}>
        <p className="quote-sum">
          <strong className="quote-done" aria-hidden="true">Sent</strong>
        </p>
        <p className="quote-to">
          You sent <b>{to}</b> <b>{sum}</b>.
        </p>
        <p className="quote-word">Made-up money. Call again, and try to trick him.</p>
      </div>
      <Printed paper={paper} note={note} still={still} sent={false} stands />
    </>
  );
}
