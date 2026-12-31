import { useEffect, useRef, useState, type ReactNode } from "react";
import { coins, isSwap, money, sentWhen, type QuoteView, type ReadyView, type Receipt } from "../decisions";
import { formatArrival, formatRateLine, rateNote } from "../rates";
import { WORDS_ON_TOP } from "../ui/follow";
import { useCount } from "../ui/motion";
import { RateGraph, useRates } from "./RateGraph";

export type QuoteState = "open" | "ready" | "sent" | "expired" | "held";

/** What looked wrong, in two words. He says the rest. */
const SLIPS: Record<string, string> = {
  zero: "Check the zeros",
  twice: "Sent once today already",
  name: "Check the name",
  place: "Check the country",
};

const firstName = (name: string) => name.split(/\s+/)[0] ?? name;
const figure = (value: number, cents = 2) => value.toLocaleString("en-US", { minimumFractionDigits: cents, maximumFractionDigits: cents });
const round = (text: string) => text.replace(/\.00\b/, "");
const dollars = (value: number) => round(money(value, "USD"));

/** As it stands in a sentence: "in the Philippines". */
const spoken = (country: string) => (/^(Philippines|United)\b/.test(country) ? `the ${country}` : country);

/** A figure that counts up when it changes. Screen readers get the final one at once. */
function Counted({ value, show }: { value: number; show: (value: number) => string }) {
  const shown = useCount(value);
  return (
    <>
      <span aria-hidden="true">{show(shown)}</span>
      <span className="sr-only">{show(value)}</span>
    </>
  );
}

/** The sum in large figures, what comes after it, and what they get for it. */
function sums(quote: QuoteView, ready: ReadyView | null): { sum: ReactNode; to: ReactNode; gets: [string, ReactNode] } {
  const name = ready?.to ?? "";
  const gets = name ? `${firstName(name)} gets` : "They get";
  const coin = coins(quote.coinAmount, quote.coin);
  const all = <Counted value={quote.amount} show={dollars} />;
  switch (quote.kind) {
    case "send_coin":
      return { sum: coin, to: name ? <> to <b>{name}</b></> : null, gets: [gets, <><b>{coin}</b>, worth {money(quote.amount, "USD")}</>] };
    case "buy_coin":
      return { sum: all, to: <> for <b>{coin}</b></>, gets: ["You get", <b>{coin}</b>] };
    case "sell_coin": {
      const received = money(quote.amount - quote.fee, "USD");
      return { sum: coin, to: <> for <b>{received}</b></>, gets: ["You get", <><b>{received}</b> after the fee</>] };
    }
    case "swap_coin":
      return { sum: coins(quote.fromAmount, quote.fromCoin), to: <> for <b>{coin}</b></>, gets: ["You get", <><b>{coin}</b>, worth {money(quote.amount, "USD")}</>] };
  }
  const code = quote.receiveCurrency || quote.currency;
  const cents = quote.receiveAmount >= 100_000 && Number.isInteger(quote.receiveAmount) ? 0 : 2; // "39,018,600", as he says it.
  const place = quote.destination ? spoken(quote.destination) : "";
  return {
    sum: all,
    to: name ? <> to <b>{name}</b>{place ? ` in ${place}` : ""}</> : place ? ` to ${place}` : null,
    gets: [gets, <b><Counted value={quote.receiveAmount} show={(value) => `${figure(value, cents)} ${code}`} /></b>],
  };
}

type Props = {
  quote: QuoteView;
  state: QuoteState;
  ready: ReadyView | null;
  /** Of this one, once it is sent. The server may not send one. */
  receipt: Receipt | null;
  /** The caller wants another amount than this one, in dollars. The slip doesn't change it: only a new quote does. */
  onAmount: (figure: string) => void;
  /** What they have. It stands with the graph, which one tap opens. */
  account: ReactNode;
};

/** The price in writing, on the paper slip: the sum, who gets how much, the fee, the time, the rate and where that comes from. */
export function QuoteCard({ quote: quoted, state, ready, receipt, onAmount, account }: Props) {
  const [more, setMore] = useState(false);
  const all = useRef<HTMLDivElement>(null);
  // On a computer the slip can end below the window. On a phone the window follows the call to its end by itself.
  useEffect(() => {
    if (more && window.matchMedia(WORDS_ON_TOP).matches) all.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [more]);
  const quote: QuoteView = ready?.on ? { ...quoted, ...ready.on } : quoted;
  const network = quote.kind === "send_coin", swap = isSwap(quote.kind);
  const code = (quote.kind ? quote.coin : quote.receiveCurrency || quote.currency).toUpperCase();
  const open = state === "open" || state === "ready", sent = state === "sent";
  const detail = useRates(code, open);
  const rate = formatRateLine(quote.currency, quote.receiveCurrency, quote.rate, quote.kind, quote.coin);
  const note = rateNote(quote, detail ?? null);
  const { sum, to, gets } = sums(quote, ready);
  const slips = state === "ready" && ready ? ready.slips.filter((slip) => slip in SLIPS) : [];
  // Only where the caller names dollars. Once it's sent, or with a person, there's nothing left to change.
  const changes = (!quote.kind || quote.kind === "buy_coin") && (open || state === "expired");
  const extra = network || quote.kind === "swap_coin"; // It goes on top of coins, so there's no sum with it.
  const withFee = quote.kind === "sell_coin" || extra ? "" : figure(quote.amount + quote.fee);

  return (
    <div className={`quote quote-${state}`}>
      <p className="quote-sum">
        {sent ? <strong className="quote-done">{swap ? "Swapped" : "Sent"}</strong> : null}
        {changes ? (
          <button type="button" className="quote-change" aria-label={`Change the amount, ${dollars(quote.amount)}`} onClick={() => onAmount(round(figure(quote.amount)))}>
            <span className="quote-amount">{sum}</span>
          </button>
        ) : (
          <span className="quote-amount">{sum}</span>
        )}
        <span className="quote-to">{to}</span>
      </p>

      {slips.length ? <p className="quote-slip">{slips.map((slip) => SLIPS[slip]).join(". ")}</p> : null}
      {state === "held" ? <p className="quote-word">A person has to look at this. Nothing moves until then.</p> : null}
      {state === "expired" ? (
        <p className="quote-word">
          <b>This price has run out.</b> He gets a new one and reads it to you before anything moves.
        </p>
      ) : (
        <dl className="quote-facts">
          {open ? <div className="quote-holds" key={`${quoted.expiresAt} ${quoted.amount}`} aria-hidden="true" /> : null}
          {sent && !swap ? (
            <div>
              <dt>On its way</dt>
              <dd><b>{formatArrival(quote.etaMinutes, quote.fromBank).replace("in about", "about").replace(/min$/, "minutes")}</b></dd>
            </div>
          ) : null}
          <div>
            <dt>{gets[0]}</dt>
            <dd>{gets[1]}</dd>
          </div>
          {network && ready?.addressEnd ? (
            <div>
              <dt>Goes to</dt>
              <dd>{ready.newAddress ? "new made-up" : "saved"} wallet ending <b>{ready.addressEnd}</b></dd>
            </div>
          ) : null}
          <div>
            <dt>{quote.kind === "sell_coin" ? "Fee" : "Fee, on top"}</dt>
            <dd>
              {figure(quote.fee)} {quote.currency || "USD"}
              {withFee ? `, ${withFee} with the fee` : network && quote.route ? `, ${quote.route}` : ""}
            </dd>
          </div>
          {open ? (
            <div>
              <dt>Arrives</dt>
              <dd>{formatArrival(quote.etaMinutes, quote.fromBank)}</dd>
            </div>
          ) : null}
          {sent && receipt ? (
            <div>
              <dt>Payment number</dt>
              <dd>{receipt.at ? <span className="sent-at"><span>{sentWhen(receipt.at).replace(/[^,]*$/, "")} </span>{sentWhen(receipt.at).replace(/.*, /, "")}, </span> : null}<b className="receipt-number">{receipt.number}</b></dd>
            </div>
          ) : null}
          {rate && !sent ? (
            <div className="quote-rate">
              <dt>Rate</dt>
              <dd>
                {rate}
                {/* Any earlier it may be looked up again: once he knows who calls, or when the money comes from the bank. */}
                {state === "ready" ? (
                  <span className="quote-lock">Locked</span>
                ) : null}
              </dd>
            </div>
          ) : null}
        </dl>
      )}

      <div className="quote-foot">
        {note ? (
          <p className="quote-note">
            {sent && receipt ? "Made-up money. " : ""}
            {note.source ? (
              <>
                Rate {note.source.by}
                <a href={note.source.link} target="_blank" rel="noreferrer">
                  {note.source.name}
                  <span className="sr-only">, in a new tab</span>
                </a>
                {note.asOf ? `, ${note.asOf}` : ""} ·{" "}
              </>
            ) : null}
            {note.words}
          </p>
        ) : null}
        <button type="button" className="quote-more" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? "Less" : <><span className="on-paper-wide">Rate, way and account</span><span className="on-paper-narrow">Details</span></>}
        </button>
      </div>

      {more ? (
        <div className="quote-all" ref={all}>
          {code && code !== "USD" ? <RateGraph key={code} code={code} detail={detail} /> : null}
          {quote.route ? (
            <p className="quote-way">
              {network && (quote.asked || quote.ways === 1) ? "Goes on: " : "Picked for you: "}
              <b>{quote.route}</b>
              {network && quote.asked ? ", as you asked" : network && quote.ways === 1 ? ", the only one that fits" : `, most reliable of ${quote.ways || 3} ${network ? "networks" : "ways"}`}
            </p>
          ) : null}
          {account}
        </div>
      ) : null}
    </div>
  );
}
