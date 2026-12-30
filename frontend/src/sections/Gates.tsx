import { Fragment, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { curly } from "./curly";
import gates from "./gateCode.json";
import "./gates.css";
import { eased, useWay } from "./way";

export const CODE = "https://github.com/jacobwillgolden-svg/corridor-bcs/blob/main/";

/** A link to a file of ours, under its own name. */
export const File = ({ path, children }: { path: string; children?: ReactNode }) => (
  <a className="file" href={CODE + path} target="_blank" rel="noreferrer">
    {children ?? path.split("/").at(-1)}
    <span className="sr-only">, in a new tab</span>
  </a>
);

/** How far the shutter is up, by how far the page is through a gate: up over its first third, and down again just before the next. */
export function shutter(at: number): { gate: number; up: number } {
  const gate = Math.min(gates.length - 1, Math.max(0, Math.floor(at)));
  const here = at - gate;
  return { gate, up: eased(here, 0.06, 0.36) * (gate < gates.length - 1 ? 1 - eased(here, 0.88, 1) : 1) };
}

const isDim = /("[^"]*")|\b(if|not|or|return|def|None|False)\b/;

/** One line as it stands in the file, a little coloured: what is refused is what counts. */
function Line({ line }: { line: string }) {
  const text = line.trimStart();
  return (
    <span className="code-line" style={{ "--in": line.length - text.length - 4 } as CSSProperties}>
      {text.split(new RegExp(isDim, "g")).map((part, i) => (!part ? null : part.startsWith('"') ? <b key={i}>{part}</b> : isDim.test(part) ? <i key={i}>{part}</i> : part))}
    </span>
  );
}

/** One sentence, from the caller's voice to his. */
const WAY: [what: string, ours?: boolean][] = [
  ["Your voice"], ["speech to text"], ["your words", true], ["the model"], ["the tools", true], ["the guard", true], ["text to speech"], ["his voice"],
];

/** The five gates. What each one asks scrolls by as text. Beside it stands the counter's window, and its shutter goes up on the lines of
 *  policy.py that say no. */
export function Gates({ still }: { still: boolean }) {
  const list = useRef<HTMLOListElement>(null);
  const roller = useRef<HTMLDivElement>(null);
  const [now, setNow] = useState(0);

  useWay(
    list,
    ({ top, height }) => ((window.innerHeight * (window.innerWidth < 900 ? 0.8 : 0.66) - top) / height) * gates.length,
    (at) => {
      const { gate, up } = shutter(at);
      setNow(gate);
      roller.current?.style.setProperty("--up", still ? "1" : up.toFixed(4));
    },
    still,
  );

  return (
    <section className="gates" id="gates" aria-labelledby="gates-heading">
      <div className="gates-walk">
        <div className="pier">
          <div className="window brass">
            <div className="brass-in">
              <div className="window-inside">
                {gates.map((gate, i) => (
                  <figure key={gate.name} className={i === now ? "here" : ""}>
                    <figcaption>
                      <File path="backend/app/policy.py" />
                    </figcaption>
                    <pre tabIndex={-1}>
                      <code>
                        <Line line={`    ${gate.within}${gate.within.endsWith("(") ? "…)" : ""}:`} />
                        <span className="code-line code-gap">…</span>
                        {gate.code.map((line) => <Line key={line} line={line} />)}
                      </code>
                    </pre>
                    <p>
                      Then the record of the call says: “{curly(gate.record)}”
                    </p>
                  </figure>
                ))}
              </div>
              <div className="roller" ref={roller} aria-hidden="true">
                <div className="slats" />
                <div className="name-plate">
                  <b>{now + 1}</b>
                  <span>{curly(gates[now].name)}</span>
                </div>
                <div className="roller-bar" />
              </div>
            </div>
          </div>
        </div>

        <div className="gates-words">
          <div className="gates-head">
            <h2 id="gates-heading">Money moves only when all five are true</h2>
            <p className="room-lead">
              A language model does the talking. It can ask for a transfer, and it can’t send one. Our code decides that, at five gates. Behind
              each shutter are the lines that say no.
            </p>
          </div>
          <ol className="gate-list" ref={list}>
          {gates.map((gate, i) => (
            <li key={gate.name} className={i === now ? "now" : ""}>
              <span className="gate-number" aria-hidden="true">{i + 1}</span>
              <h3>{curly(gate.rule)}</h3>
              <p>{curly(gate.says)}</p>
            </li>
          ))}
          </ol>
        </div>
      </div>

      <div className="room works" id="how">
        <p className="works-way">
          {WAY.map(([what, ours], i) => (
            <Fragment key={what}>
              <span>
                {i ? <i aria-hidden="true">→ </i> : null}
                {ours ? <strong>{what}</strong> : what}
              </span>{" "}
            </Fragment>
          ))}
        </p>
        <p className="works-key">
          Every sentence takes this way. The bright parts are our own code. The model, the ears and the voice are Gemini’s, run by Hermes Agent.
        </p>
        <dl>
          <div>
            <dt>Your words</dt>
            <dd>
              We keep them apart from what the model says you said. A yes is checked against them. <File path="backend/app/calls.py" />
            </dd>
          </div>
          <div>
            <dt>The tools</dt>
            <dd>
              The model can ask for nothing else: check the caller, quote, prepare, send or swap, look up a payment, hand over to a person. Each
              can say no. <File path="backend/app/tools.py" />
            </dd>
          </div>
          <div>
            <dt>The guard</dt>
            <dd>
              It reads every sentence before he says it, and stops a fee, price, time, balance or status that no tool gave. It goes by wording it
              knows, so it misses some. What stops money is the tools’ own rules. <File path="backend/app/guard.py" />
            </dd>
          </div>
        </dl>
        <p className="works-more">
          53 made-up callers ring him in the <File path="evals/README.md">tests of his conversations</File>: some in a hurry, some changing their
          minds, some trying to trick him. If Gemini can’t be reached, a plain script takes the model’s place, with the same tools and rules.
        </p>
      </div>
    </section>
  );
}
