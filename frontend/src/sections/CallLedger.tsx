import { Fragment, useRef, useState, type CSSProperties } from "react";
import type { Decision } from "../decisions";
import { curly } from "./curly";
import recorded from "./example.json";
import { exampleThread, toTurns, type SaidLine, type SeenStep, type Step, type Turn } from "./exampleThread";
import "./ledger.css";
import { leaves, SPREADS, type Leaf } from "./pages";
import { useMatches, useWay } from "./way";

const EXAMPLE = exampleThread(recorded);
/** What the example sent, from the read-back that the caller said yes to. */
const SENT = EXAMPLE.lines.map(({ text }) => /Please confirm: send (\$[\d,.]*\d)/.exec(text)?.[1]).findLast(Boolean);
const FOR_A_BOOK = "(min-width: 1000px) and (min-height: 600px)";
const FOR_A_POCKET = "(max-width: 899px)"; // As in ledger.css.

const KINDS: { kind: Decision["decided"]; label: string }[] = [
  { kind: "allowed", label: "Allowed" },
  { kind: "refused", label: "Refused" },
  { kind: "needs a person", label: "Needs a person" },
  { kind: "stopped", label: "Stopped" },
];

const kindClass = (kind: Decision["decided"]) => `kind-${kind.replaceAll(" ", "-")}`;

/** The foot of the account. `maybe`: the call ended with a yes on its way. `sum`: what went out, underlined twice as it's done. */
function Tally({ steps, maybe, sum }: { steps: Decision[]; maybe: boolean; sum?: string }) {
  const moved = steps.some((step) => step.moved);
  return (
    <dl className="ledger-tally">
      {KINDS.filter(({ kind }) => kind === "allowed" || steps.some((step) => step.decided === kind)).map(({ kind, label }) => (
        <div key={kind} className={kindClass(kind)}>
          <dt>{label}</dt>
          <dd>{steps.filter((step) => step.decided === kind).length}</dd>
        </div>
      ))}
      <div className="ledger-moved">
        <dt>Money moved</dt>
        <dd>{moved ? "Yes, simulated" : maybe ? "Not known" : "No"}</dd>
      </div>
      {moved && sum ? <div className="ledger-sum"><dt className="sr-only">Sent</dt><dd>{sum}</dd></div> : null}
    </dl>
  );
}

function Said({ turn, caller }: { turn: Turn; caller: string }) {
  if (!turn.said.length) return <p className="ledger-none">Nothing said yet.</p>;
  return (
    <ul className="ledger-said">
      {turn.said.map((line, i) => (
        <li key={i} className={line.role === "agent" ? "said-teller" : "said-caller"}>
          <span className="said-who">
            {line.role === "agent" ? "Teller" : caller}
            <span className="sr-only"> said:</span>
          </span>
          <p>{curly(line.text)}</p>
        </li>
      ))}
    </ul>
  );
}

function Decided({ steps, waits }: { steps: Step[]; waits?: boolean }) {
  if (!steps.length) return <p className="ledger-none">{waits ? "No step yet." : "No step asked for."}</p>;
  return (
    <ul className="ledger-steps">
      {steps.map((step) => (
        <li key={step.number} className={`step ${kindClass(step.decided)}`}>
          <span className="step-number" aria-hidden="true">{step.number}</span>
          <p className="step-asked">{step.asked}</p>
          <p className="step-kind">
            <span className="sr-only">Step {step.number}, our code decided: </span>
            {step.decided}
          </p>
          {step.why ? <p className="step-why">{curly(step.why)}</p> : null}
          {step.spoken ? <p className="step-why step-spoken">Said instead: “{curly(step.spoken)}”</p> : null}
        </li>
      ))}
    </ul>
  );
}

/** The example as a bound book: said on the left page, decided on the right, line by line. Its leaves turn with the scroll. */
function Book({ still }: { still: boolean }) {
  const stage = useRef<HTMLDivElement>(null);
  const pages = useRef<(HTMLDivElement | null)[]>([]);
  const many = SPREADS.length;
  useWay(
    stage,
    ({ top, height }) => Math.min(1, Math.max(0, -top / (height - window.innerHeight))) * (many - 1),
    (at) => SPREADS.forEach((_, spread) => {
      const { left, right } = leaves(spread, many, at);
      ([[left, 0], [right, 1]] as [Leaf, number][]).forEach(([{ angle, over, shade }, side]) => {
        const page = pages.current[spread * 2 + side];
        if (!page) return;
        page.style.transform = angle ? `rotateY(${angle.toFixed(2)}deg)` : "none";
        page.style.zIndex = `${over}`;
        page.style.setProperty("--shade", shade.toFixed(3));
      });
    }),
    still,
  );

  return (
    <div className="book-stage" ref={stage}>
      <div className="book-rest">
        <div className="book">
          {SPREADS.map((spread, s) => {
            const at = leaves(s, many, 0);
            const rows: CSSProperties = { gridTemplateRows: spread.map(({ lines }) => `calc(${lines} * var(--rule))`).join(" ") };
            return (
              <Fragment key={s}>
                <div className="leaf leaf-left" style={{ zIndex: at.left.over }} ref={(page) => void (pages.current[s * 2] = page)}>
                  <p className="leaf-head">Said on the call</p>
                  <ol className="leaf-rows" style={rows}>
                    {spread.map(({ turn }) => <li key={turn}><Said turn={EXAMPLE.turns[turn]} caller="Caller" /></li>)}
                  </ol>
                  <p className="folio" aria-hidden="true">{s * 2 + 1}</p>
                </div>
                <div className={`leaf leaf-right${s === many - 1 ? " leaf-last" : ""}`} style={{ zIndex: at.right.over }} ref={(page) => void (pages.current[s * 2 + 1] = page)}>
                  <p className="leaf-head">What our code decided</p>
                  <ol className="leaf-rows" style={rows}>
                    {spread.map(({ turn }) => <li key={turn}><Decided steps={EXAMPLE.turns[turn].steps} /></li>)}
                  </ol>
                  {s === many - 1 ? <Tally steps={EXAMPLE.steps} maybe={false} sum={SENT} /> : null}
                  <p className="folio" aria-hidden="true">{s * 2 + 2}</p>
                </div>
              </Fragment>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** One turn of the talk with what it led to, side by side or, on a phone, one below the other. */
function Entry({ turn, caller, now = false }: { turn: Turn; caller: string; now?: boolean }) {
  return (
    <li className={`ledger-turn${now ? " ledger-now" : ""}`}>
      <Said turn={turn} caller={caller} />
      <Decided steps={turn.steps} waits={now} />
    </li>
  );
}

/** The example on a phone: the same leaves in a pocket book, to be swiped. */
function PocketBook() {
  return (
    <div className="pocket" role="region" aria-label="The example call, in three pages" tabIndex={0}>
      {SPREADS.map((spread, s) => (
        <div className="pocket-page" key={s}>
          <ol>{spread.map(({ turn }) => <Entry key={turn} turn={EXAMPLE.turns[turn]} caller="Caller" />)}</ol>
          {s === SPREADS.length - 1 ? <Tally steps={EXAMPLE.steps} maybe={false} sum={SENT} /> : null}
          <p className="folio" aria-hidden="true">{s + 1}</p>
        </div>
      ))}
    </div>
  );
}

type Props = { lines: SaidLine[]; decisions: SeenStep[]; maybeMoved: boolean; onCall: boolean; still: boolean };

/** The ledger: an example until the visitor has made a call, and then that call. */
export function CallLedger({ lines, decisions, maybeMoved, onCall, still }: Props) {
  const example = !onCall && lines.length === 0 && decisions.length === 0;
  const steps = example ? EXAMPLE.steps : decisions;
  const turns = example ? EXAMPLE.turns : toTurns(lines, steps);
  const [flat, setFlat] = useState(false);
  const narrow = useMatches(FOR_A_POCKET);
  const bookish = useMatches(FOR_A_BOOK) && example && !still;

  return (
    <section className="desk" id="record" aria-labelledby="record-heading">
      <div className="room desk-head">
        <h2 id="record-heading">What was said, and what code decided</h2>
        <p className="room-lead">
          {example ? (
            <>
              An example. The words are from a call with the live model, where the caller typed.{" "}
              <a href="#call">Make a call yourself</a>, and it’s entered here in its place.
            </>
          ) : (
            "This is your own call: every step the teller asked for, and what our code answered."
          )}
        </p>
        {bookish ? (
          <button type="button" className="line-button" aria-pressed={flat} onClick={() => setFlat(!flat)}>
            {flat ? "Bind the pages again" : "Lay all the pages out"}
          </button>
        ) : null}
      </div>

      {bookish && !flat ? (
        <Book still={still} />
      ) : example && narrow ? (
        <PocketBook />
      ) : (
        <div className="ledger">
          <div className="ledger-heads" aria-hidden="true">
            <p>Said on the call</p>
            <p>What our code decided</p>
          </div>
          {turns.length ? (
            <ol className="ledger-turns">
              {turns.map((turn, i) => <Entry key={i} turn={turn} caller={example ? "Caller" : "You"} now={onCall && i === turns.length - 1} />)}
            </ol>
          ) : (
            <p className="ledger-none ledger-empty">His first words go here.</p>
          )}
          {turns.length ? <Tally steps={steps} maybe={maybeMoved} sum={example ? SENT : undefined} /> : null}
        </div>
      )}
    </section>
  );
}
