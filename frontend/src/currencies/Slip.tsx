import type { ReactNode } from "react";
import { SLIPS, type QuoteState } from "../call/QuoteCard";
import { money } from "../decisions";
import { formatArrival, formatShortDate } from "../rates";
import { inWords, short, whole } from "./money";
import { holdsAfter, type Held, type Rate, type Trade } from "./trade";

const dollars = (value: number) => money(value, "USD");

function Row({ name, children, className }: { name: string; children: ReactNode; className?: string }) {
  return (
    <div className={className}>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** Where the rate comes from, and of which day it is. */
function Source({ rate }: { rate: Rate }) {
  const day = formatShortDate(rate.asOf);
  if (rate.source === "simulated") return <>Simulated rate, {day}</>;
  return (
    <>
      Rate via <a href="https://frankfurter.dev" target="_blank" rel="noreferrer">Frankfurter<span className="sr-only">, in a new tab</span></a>, {day} · today's moves are simulated
    </>
  );
}

/** An exchange or a send in foreign money in writing, on the same paper as a transfer: what is sold and what is bought, the one rate between them, the fee in
 *  dollars, and what the account holds afterwards. A send says that nothing is exchanged. */
export function Slip({ trade, held, state, usd }: { trade: Trade; held: Held | null; state: QuoteState; usd: number | null }) {
  const { gives, gets, sends, rate, fee, total, to, place, eta } = trade, sent = state === "sent", open = state === "open" || state === "ready", first = to.split(" ")[0] || "They";
  const sells = gets?.code === "USD", main = sent && gets && !sells ? gets : gives, against = main === gives ? gets : gives;
  const named = whole(main.said), then = holdsAfter(held, usd, trade);
  return (
    <div className={`quote money-slip quote-${state}`}>
      <p className="quote-sum">
        {sent ? <strong className="quote-done">{sends ? "Sent" : sells ? "Sold" : "Bought"}</strong> : <span className="quote-amount">{short(main.said)}</span>}
        <span className="quote-to">
          {" "}{sent ? <b>{main.said}</b> : named}
          {sends ? <>{to ? <> to <b>{to}</b></> : null}{place ? ` in ${place}` : ""}</> : sent || !against ? null : <>{named ? ", " : ""}into <b>{state === "expired" ? against.said.split(" ").slice(1).join(" ") || "dollars" : against.said}</b></>}
        </span>
      </p>
      {trade.slips.some((slip) => slip in SLIPS) && state === "ready" ? <p className="quote-slip">{trade.slips.flatMap((slip) => SLIPS[slip] ?? []).join(". ")}</p> : null}
      {state === "held" ? <p className="quote-word">A person has to look at this. Nothing moves until then.</p> : null}
      {state === "expired" ? (
        <p className="quote-word">
          <b>This price has run out.</b> He gets a new one and reads it to you before anything moves.
        </p>
      ) : (
        <dl className="quote-facts">
          {open ? <div className="quote-holds" key={`${trade.until}`} aria-hidden="true" /> : null}
          {sends ? (
            <>
              <Row name="Exchange"><b>None</b>, it goes as it is</Row>
              <Row name={`${first} ${first === "They" ? "get" : "gets"}`}><b>{gives.said}</b></Row>
            </>
          ) : (
            <>
              {sent && against ? <Row name={sells ? "Bought" : "Sold"}><b>{against.said}</b></Row> : null}
              {rate ? <Row name="Rate" className="quote-rate">{rate.said}{state === "ready" ? <span className="quote-lock">Locked</span> : null}</Row> : null}
            </>
          )}
          {sends ? <Row name="Fee, in dollars">{dollars(fee)}</Row>
            : gives.code === "USD" ? <Row name="Fee, on top">{dollars(fee)}, <b>{dollars(Number(total.replace(/[^0-9.]/g, "")))}</b> in all</Row>
            : sells ? <Row name="Fee, taken off">{dollars(fee)}, you {sent ? "got" : "get"} <b>{dollars(Number(total.replace(/[^0-9.]/g, "")))}</b></Row>
            : <Row name="Fee, in dollars">{dollars(fee)}</Row>}
          {sends ? <Row name={sent ? "On its way" : "Arrives"}>{sent ? <b>{formatArrival(eta, false).replace("in about", "about").replace(/min$/, "minutes")}</b> : formatArrival(eta, false)}</Row> : null}
          {open ? <Row name="Then you have">{then.map(inWords).join(", ")}</Row> : null}
        </dl>
      )}
      {rate ? <div className="quote-foot"><p className="quote-note"><Source rate={rate} /></p></div> : null}
    </div>
  );
}
