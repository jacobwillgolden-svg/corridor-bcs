import { money } from "../decisions";
import { formatShortDate } from "../rates";
import type { QuoteState } from "../call/QuoteCard";
import { Fold } from "./Fold";
import { A_UNIT, deskAfter, holdsAfter, short, type Price, type Said } from "./trade";
import { inGrams, milligrams } from "./weights";

const dollars = (value: number) => money(value, "USD");

/** Where the price comes from, and of which day it is. */
function Source({ price }: { price: Price }) {
  const day = formatShortDate(price.asOf);
  if (price.source === "simulated") return <>Simulated price, {day}</>;
  return (
    <>
      Price via <a href="https://frankfurter.dev" target="_blank" rel="noreferrer">Frankfurter<span className="sr-only">, in a new tab</span></a>, {day} · today's moves are simulated
    </>
  );
}

/** A trade in metal in writing, on the same paper as a transfer: the weight as they said it and in grams, the price of a gram or an ounce, the fee, the sum,
 *  and what the account holds afterwards. */
export function Slip({ said, state, usd, until }: { said: Said[]; state: QuoteState; usd: number | null; until: number | null }) {
  const { slip: trade, held } = deskAfter(said);
  if (!trade?.weight || !trade.metal) return null;
  const { metal, weight, buys, price, amount, fee, total } = trade, done = state === "sent";
  const then = holdsAfter(held, trade), left = usd === null ? null : usd + (buys ? -total : total);
  const exact = inGrams(milligrams(weight.grams));
  // Large what can be read at a glance. As they said it stands right under it, if that was longer.
  const large = weight.unit === "gram" && weight.said.length < 10 ? weight.said : short(weight), told = large === weight.said ? "" : weight.said;
  return (
    <div className={`quote metal-slip quote-${state}`}>
      <p className="quote-sum">
        {done ? <strong className="quote-done">{buys ? "Bought" : "Sold"}</strong> : null}
        {done ? null : <span className="quote-amount">{large}</span>}
        <span className="quote-to">
          {" "}{done ? <b>{weight.said} </b> : told ? `${told} ` : ""}of <b>{metal}</b>{done ? (weight.unit === "gram" ? "" : `, ${exact}`) : buys ? ", to buy" : ", to sell"}
        </span>
      </p>
      {trade.far && state === "ready" ? <p className="quote-slip">Check the weight</p> : null}
      {state === "held" ? <p className="quote-word">A person has to look at this. Nothing moves until then.</p> : null}
      {state === "expired" ? (
        <p className="quote-word">
          <b>This price has run out.</b> It still lies on the balance. He gets a new price and reads it to you before anything moves.
        </p>
      ) : (
        <dl className="quote-facts">
          {state === "open" || state === "ready" ? <div className="quote-holds" key={`${until}`} aria-hidden="true" /> : null}
          {weight.unit === "gram" || done ? null : <div><dt>In grams</dt><dd>{exact}</dd></div>}
          {price ? (
            <div className="quote-rate">
              <dt>Price</dt>
              <dd>
                {dollars(price.usd)} {A_UNIT[price.a]}
                {state === "ready" ? <span className="quote-lock">Locked</span> : null}
              </dd>
            </div>
          ) : null}
          {done ? null : <div><dt>{metal === "gold" ? "The gold" : "The silver"}</dt><dd>{dollars(amount)}</dd></div>}
          <div><dt>{buys ? "Fee, on top" : "Fee, taken off"}</dt><dd>{dollars(fee)}</dd></div>
          <div><dt>{buys ? (done ? "You paid" : "You pay") : done ? "You got" : "You get"}</dt><dd><b>{dollars(total)}</b></dd></div>
          {then && left !== null && !done ? <div><dt>Then you have</dt><dd>{short(then)} of {metal}, {dollars(left)}</dd></div> : null}
        </dl>
      )}
      {price ? <div className="quote-foot"><p className="quote-note"><Source price={price} /></p></div> : null}
      <Fold done={done} words={`${buys ? "Bought" : "Sold"}: ${weight.said} of ${metal}`} />
    </div>
  );
}
