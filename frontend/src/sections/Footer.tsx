import { useEffect, useRef, type CSSProperties, type ReactNode } from "react";
import bridge from "../../../design/break/bridge-lit.webp?url";
import { css, LIGHT } from "../light";
import small from "../stills/bridge.webp";
import { useNear, useReveal } from "../ui/motion";
import { fetched, line } from "../ui/room";
import type { Arch } from "./arch";
import "./door.css";
import { File } from "./Gates";
import { eased, useWay } from "./way";

/** Where the blocks of the bridge meet, and how wide the light there is, in percent of the picture. */
const JOINTS = [
  [22.3, 53.8, 11], [31.4, 47.6, 12], [39.8, 42.6, 11], [47.7, 39.6, 10.5], [55.3, 38.4, 10],
  [62.7, 39.1, 10], [69.8, 41.4, 9.5], [76.5, 45.4, 9], [82.7, 50.5, 8.5], [88.7, 56.6, 8],
] as const;

type Lines = [what: string, how: ReactNode][];
const REAL: Lines = [
  ["The conversation", "A language model finds the words, as long as there are live minutes left for the day. After that a script does."],
  ["The rules", "The checks, the tools and the guard run as they stand in the code."],
  ["The market rates", "Quotes go by a real rate where there is one, a new one each day. USDT and USDC have a made-up price."],
  ["The regulators", "Each fact on the cards has its source beside it."],
  ["The old banknotes", (
    <>
      They are in the public domain. Most of the scans are from the Smithsonian’s National Museum of American History, by way of Wikimedia
      Commons. <File path="design/notes.md">Where each one comes from</File>
    </>
  )],
];
const MADE_UP: Lines = [
  ["The money", "No real money or crypto moves. What the ledger calls sent is a note in the server’s memory."],
  ["The company and its customers", "With their numbers, their balances and the names they have saved."],
  ["The ways to send", "Their fees, their times and how reliable they are."],
  ["The person he hands you to", "Nobody picks up. He only says it."],
];

const Side = ({ name, lines }: { name: string; lines: Lines }) => (
  <div>
    <h3>{name}</h3>
    <dl>
      {lines.map(([what, how]) => (
        <div key={what}>
          <dt>{what}</dt>
          <dd>{how}</dd>
        </div>
      ))}
    </dl>
  </div>
);

/** The way out: the account of what is real, and then the door of the bank. It opens on the chain of blocks, and a light goes over it from
 *  one side to the other and stays on. */
export function Footer({ still }: { still: boolean }) {
  const stage = useRef<HTMLDivElement>(null);
  const door = useRef<HTMLDivElement>(null);
  const { ref: sky, seen } = useReveal<HTMLDivElement>(0.6);
  const { ref: scene, near } = useNear<HTMLDivElement>("60%");
  const canvas = useRef<HTMLCanvasElement>(null), arch = useRef<Arch | null>(null), rests = useRef(still);
  rests.current = still;

  // The blocks answer the cursor. That comes when the end of the page does, and not over a poor line: there the picture stands as it is.
  useEffect(() => {
    if (!near || line() === "poor") return;
    let gone = false;
    fetched(() => import("./arch")).then(({ standArch }) => {
      const box = scene.current;
      if (gone || !box || !canvas.current || !door.current) return;
      arch.current = standArch(canvas.current, box, door.current, [...box.querySelectorAll("i")], rests.current);
    }, () => {});
    return () => {
      gone = true;
      arch.current?.dispose();
      arch.current = null;
    };
  }, [near]);
  useEffect(() => arch.current?.still(still), [still]);
  useEffect(() => {
    if (seen && !still) arch.current?.pass();
  }, [seen]);

  useWay(
    stage,
    ({ top, height }) => (height > window.innerHeight * 1.1 ? -top / (height - window.innerHeight) : 1),
    (at) => door.current?.style.setProperty("--open", still ? "1" : eased(at, -0.35, 0.86).toFixed(4)),
    still,
  );

  return (
    <>
      <section className="room balance-sheet" aria-labelledby="real-heading">
        <h2 id="real-heading">What’s real, and what’s made up</h2>
        <div className="account">
          <Side name="Real" lines={REAL} />
          <Side name="Made up" lines={MADE_UP} />
        </div>
      </section>
      <footer className="foot">
        <div className="door-stage" ref={stage}>
          <div className={`door${seen ? " crossed" : ""}`} ref={door}>
            <div className="outside" aria-hidden="true">
              <div className="foot-scene" ref={scene} style={{ "--core": css(LIGHT.core), "--glow": css(LIGHT.glow) } as CSSProperties}>
                <img src={bridge} srcSet={`${small} 1200w, ${bridge} 1792w`} sizes="(max-width: 899px) 215vw, 142vh" alt="" width={1792} height={1008} loading="lazy" decoding="async" />
                {near ? <canvas ref={canvas} /> : null}
                {JOINTS.map(([x, y, size], i) => (
                  <i key={x} style={{ left: `${x}%`, top: `${y}%`, width: `${size}%`, "--i": i } as CSSProperties} />
                ))}
              </div>
            </div>
            <div className="architrave" aria-hidden="true" />
            <div className="farewell" ref={sky}>
              <p className="foot-name"><span>Made by</span> <span>Jacob Golden</span></p>
              <p className="foot-links">
                <a href="https://github.com/jacobwillgolden-svg/corridor-bcs" target="_blank" rel="noreferrer">
                  The code is on GitHub<span className="sr-only">, in a new tab</span>
                </a>
                <a href="#call">Back to the call</a>
              </p>
              <div className="foot-print">
                <p>The company, customers, routes, balances and transfers are simulated. Demo quotes may use market rates. No real money or crypto moves.</p>
                <p>
                  With thanks to{" "}
                  <a href="https://thesovereignchain.com/" target="_blank" rel="noreferrer">
                    The Sovereign Chain
                    <span className="sr-only">, in a new tab</span>
                  </a>
                  , whose work on cross-border payments inspired this page. The lines that bend round your cursor are inspired by CorgiMix’s{" "}
                  <a href="https://digitalhealthnow.app" target="_blank" rel="noopener">
                    digitalhealthnow.app
                    <span className="sr-only">, in a new tab</span>
                  </a>
                  .
                </p>
              </div>
            </div>
          </div>
        </div>
      </footer>
    </>
  );
}
