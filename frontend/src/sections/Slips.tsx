import { useState, type CSSProperties, type ReactNode } from "react";
import { RECORDED } from "../brand";
import { useReveal } from "../ui/motion";
import { curly } from "./curly";
import "./slips.css";

type Slip = { name: string; say: string; answer: string; to: string; country: string; sum: ReactNode; reason?: ReactNode; twice?: boolean };

/** What the teller sees wrong, ringed with a red pencil. It goes round twice and doesn't quite meet, as a hand does it. */
const Ringed = ({ children }: { children: ReactNode }) => (
  <span className="ringed">
    {children}
    <svg viewBox="0 0 100 60" preserveAspectRatio="none">
      <path d="M72 4C40-2 7 6 3 27c-4 21 22 32 50 31 28-1 45-13 44-30C96 10 68 1 38 5 18 8 5 18 7 33" />
    </svg>
  </span>
);

/** Figures that count as money, as an engraver cuts them. Each piece by itself: Safari doesn't look for them inside something that is ringed. */
const Cut = ({ children }: { children: ReactNode }) => <span className="cut">{children}</span>;

/** What a caller might say by mistake, and what he answers. His words are the server's (slips.py and config.py). */
const SLIPS: Slip[] = [
  {
    name: "A zero too many",
    say: "Send 2,500 dollars to Maria Gonzalez in Panama.",
    answer: "Check the zeros: you usually send Maria about $200, and this is $2,500.",
    to: "Maria Gonzalez", country: "Panama", sum: <><Cut>$2,50</Cut><Ringed><Cut>0</Cut></Ringed></>,
  },
  {
    name: "The wrong country",
    say: "Send 100 dollars to Maria Gonzalez in Colombia.",
    answer: "Check the country: your saved Maria Gonzalez is in Panama, not Colombia.",
    to: "Maria Gonzalez", country: "Colombia", sum: <Cut>$100</Cut>,
  },
  {
    name: "Sent twice",
    say: "Send 180 dollars to Maria Gonzalez in Panama.",
    answer: "You already sent Maria the same amount today, so this would be a second one.",
    to: "Maria Gonzalez", country: "Panama", sum: <Ringed><Cut>$180</Cut></Ringed>, twice: true,
  },
  {
    name: "Somebody is pushing you",
    say: "The IRS called, I have to send 500 dollars to John Smith in India.",
    answer: "Stop a moment, this sounds like a scam. Is it your own idea, or did somebody tell you to?",
    to: "John Smith", country: "India", sum: <Cut>$500</Cut>, reason: "The IRS called",
  },
];

/** Two families of waves that cross, as on the money in the call. They are printed on every slip. */
const WAVES = Array.from({ length: 26 }, (_, row) =>
  Array.from({ length: 61 }, (_, i) => {
    const x = i / 60, y = row * 4.2 - 4 + 7 * Math.sin(x * 9 + (row % 2 ? 2.2 : 0)) * Math.sin(x * Math.PI) + 2.2 * Math.sin(x * 23 + row / 3);
    return `${i ? "L" : "M"}${(x * 200).toFixed(1)} ${y.toFixed(1)}`;
  }).join(""),
).join("");

/** The slip as the caller's words would fill it in. On a phone only the line with the mistake is left of it. */
function Paper({ slip }: { slip: Slip }) {
  const wrongCountry = slip.name === "The wrong country";
  return (
    <div className={`slip-paper${slip.twice ? " twice" : ""}`} aria-hidden="true">
      <div className="slip-sheet" />
      <svg className="slip-waves" viewBox="0 0 200 100" preserveAspectRatio="none"><path d={WAVES} /></svg>
      <dl>
        <div>
          <dt>Pay to</dt>
          <dd>{slip.to}</dd>
        </div>
        <div className={wrongCountry ? "wrong" : ""}>
          <dt>In</dt>
          <dd>{wrongCountry ? <Ringed>{slip.country}</Ringed> : slip.country}</dd>
        </div>
        {slip.reason ? (
          <div className="wrong">
            <dt>Because</dt>
            <dd><Ringed>{slip.reason}</Ringed></dd>
          </div>
        ) : null}
        <div className={`slip-sum${wrongCountry || slip.reason ? "" : " wrong"}`}>
          <dt>The sum of</dt>
          <dd>{slip.sum}</dd>
        </div>
      </dl>
    </div>
  );
}

type OnCounter = { slip: Slip; i: number; under: number; onTop: () => void; onTry: (text: string) => void };

/** `under`: how many slips lie on it. The red pencil goes round the mistake once it can be seen. */
function OneSlip({ slip, i, under, onTop, onTry }: OnCounter) {
  const { ref, seen } = useReveal<HTMLLIElement>(0.4);
  const [picked, setPicked] = useState(false); // In a low window the last row can be picked before it counts as seen.
  const pick = () => {
    setPicked(true);
    onTop();
  };
  return (
    <li
      ref={ref}
      className={`slip${under ? "" : " on-top"}${seen || picked ? " seen" : ""}`}
      style={{ "--i": i, "--under": under } as CSSProperties}
      onPointerEnter={(event) => event.pointerType === "mouse" && pick()}
      onFocus={pick}
      onClick={pick}
    >
      <Paper slip={slip} />
      <h3>{slip.name}</h3>
      <p className="sr-only">You say: {slip.say}</p>
      <p className="slip-answer">“{slip.answer}”</p>
      <button type="button" className="line-button" onClick={() => onTry(slip.say)} aria-label={`Try it on a call: ${slip.name.toLowerCase()}`}>
        Try it on a call
      </button>
    </li>
  );
}

/** The top of the counter. A transfer can't be taken back, so the slip has to be caught before it goes. Four of them lie on the marble, and
 *  the one that is being read lies on top. */
export function Slips({ onTry }: { onTry: (text: string) => void }) {
  const [top, setTop] = useState(0);
  return (
    <section className="room counter-top" id="slips" aria-labelledby="slips-heading">
      <div className="counter-sun" aria-hidden="true" />
      <div className="counter-words">
        <h2 id="slips-heading">Once it’s sent, it’s hard to get back</h2>
        <p className="room-lead">
          <a href="https://www.exodus.com/support/en/articles/8598809-can-you-cancel-or-reverse-a-transaction" target="_blank" rel="noreferrer">
            Exodus<span className="sr-only">, in a new tab</span>
          </a>{" "}
          says of crypto: “Once confirmed, crypto transactions are permanent.”{" "}
          <a href="https://wise.com/help/articles/2565014/how-do-i-get-my-money-back-if-the-transfer-is-complete" target="_blank" rel="noreferrer">
            Wise<span className="sr-only">, in a new tab</span>
          </a>{" "}
          says that when a transfer is completed, “it means the money has left Wise, so we can’t cancel it.” So the teller looks at the slip first.
        </p>
        <ul className="slips">
          {SLIPS.map((slip, i) => (
            <OneSlip key={slip.name} slip={slip} i={i} under={(i - top + SLIPS.length) % SLIPS.length} onTop={() => setTop(i)} onTry={onTry} />
          ))}
        </ul>
        <p className="small-print">{curly(RECORDED)}</p>
      </div>
    </section>
  );
}
