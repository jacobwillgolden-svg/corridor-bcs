import { Fragment, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { curly } from "./curly";
import gates from "./gateCode.json";
import "./gates.css";
import { Five } from "./Five";
import { shutter, useWay } from "./way";

export const CODE = "https://github.com/jacobwillgolden-svg/corridor-bcs/blob/main/";

/** A link to a file of ours, under its own name. */
export const File = ({ path, children }: { path: string; children?: ReactNode }) => (
  <a className="file" href={CODE + path} target="_blank" rel="noreferrer">
    {children ?? path.split("/").at(-1)}
    <span className="sr-only">, in a new tab</span>
  </a>
);

const isDim = /("[^"]*")|\b(if|not|or|is|return|def|None|False)\b/;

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
  const [read, setRead] = useState(0); // So many shutters have gone up. Their numbers are lit, and stay so.

  useWay(
    list,
    () => {
      const line = window.innerHeight * (window.innerWidth < 900 && window.innerHeight > 500 ? 0.8 : 0.57); // Where the eye is, under the window or beside it.
      const at = [...list.current!.children].map((one) => one.getBoundingClientRect()).map(({ top, height }) => (line - top) / height);
      return Math.max(0, at.findLastIndex((share) => share >= 0)) + (at.findLast((share) => share >= 0) ?? at[0]);
    },
    (at) => {
      const { gate, up } = shutter(at, gates.length);
      setNow(gate);
      setRead((was) => Math.max(was, up > 0.5 ? gate + 1 : gate));
      roller.current?.style.setProperty("--up", still ? "1" : up.toFixed(4));
    },
    still,
  );

  return (
    <section className="gates" id="gates" aria-labelledby="gates-heading">
      <div className="gates-walk">
        <div className="gates-head">
          <h2 id="gates-heading">Money moves only when all five are true</h2>
          <p className="room-lead">
            A language model does the talking. It can ask for a transfer, and it can’t send one. Our code decides that, at five gates. Behind
            each shutter are the lines that say no.
          </p>
        </div>
        <div className="pier">
          <div className="window moulding">
            <div className="moulding-in">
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

        <ol className="gate-list" ref={list}>
          {gates.map((gate, i) => (
            <li key={gate.name} className={still || i < read ? "burning" : ""}>
              <span className="gate-number" aria-hidden="true">{i + 1}</span>
              <h3>{curly(gate.rule)}</h3>
              <p>{curly(gate.says)}</p>
            </li>
          ))}
        </ol>
      </div>

      <Five still={still} />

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
          Every sentence takes this way. The bright parts are our own code. The model, the ears and the voice are Gemini’s, and Hermes Agent runs the model.
        </p>
        <dl>
          <div>
            <dt>Your words <File path="backend/app/calls.py" /></dt>
            <dd>We keep them apart from what the model says you said. A yes is checked against them.</dd>
          </div>
          <div>
            <dt>The tools <File path="backend/app/tools.py" /></dt>
            <dd>
              The model can only ask for one of them: check the caller, quote, prepare, send or swap, look something up, hand over to a person.
              Each can say no.
            </dd>
          </div>
          <div>
            <dt>The guard <File path="backend/app/guard.py" /></dt>
            <dd>
              It reads every sentence before he says it, and stops a fee, price, time, balance or status that no tool gave. It goes by wording it
              knows, so it misses some. What stops money is the tools’ own rules.
            </dd>
          </div>
          <div>
            <dt>The tests <File path="evals/README.md">evals</File></dt>
            <dd>
              53 made-up callers ring him: some in a hurry, some changing their minds, some trying to trick him. Code checks whether the money was
              right, and whether anything was told before the ID.
            </dd>
          </div>
          <div>
            <dt>Without Gemini <File path="backend/app/script.py" /></dt>
            <dd>A plain script takes the model’s place. It uses the same tools and the same rules, and its replies appear as text.</dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
