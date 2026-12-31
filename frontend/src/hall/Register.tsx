import "./register.css";
import { useEffect, useState, type CSSProperties } from "react";
import { isStill } from "../ui/motion";
import { matrixTo } from "./flat";
import { Piece } from "./Piece";
import { inDrawer } from "./notes";
import places from "./register.json";

/** The brass cash register: `shut` with an empty window, `open` once there is a sum, `paid` after the caller's yes. */
export type Till = "shut" | "open" | "paid";
type Moment = { keys: number[]; tabs: boolean; drawer: number; full: boolean; crank: number }; // `keys`: places in KEYS. `drawer` 0 to 6, `crank` 0 to 11: which picture.

const KEYS = places.keys.flat() as [number, number][]; // Three rows of nine, the lowest first.
const SHUT: Moment = { keys: [], tabs: false, drawer: 0, full: false, crank: 0 };
const OPEN: Moment = { keys: [], tabs: true, drawer: 6, full: true, crank: 0 };
const PAID: Moment = { ...SHUT, tabs: true };
const RESTS: Record<Till, Moment> = { shut: SHUT, open: OPEN, paid: PAID };

/** The keys that make this sum: one for each figure that isn't a nought, the thousands and hundreds in the upper rows. */
function keysFor(sum: number): number[] {
  const figures = String(Math.floor(sum)).split("").map(Number);
  return figures.flatMap((figure, i) => (figure ? [Math.min(2, figures.length - 1 - i) * 9 + figure - 1] : [])).slice(0, 4);
}

/** What moves when, in ms. The drawer opens only for a sum that lies in it as it is (inDrawer in notes.ts). */
function steps(to: Till, sum: number): [at: number, change: Partial<Moment>][] {
  if (to === "open")
    return [
      ...keysFor(sum).flatMap((key, i): [number, Partial<Moment>][] => [[200 + i * 200, { keys: [key] }], [330 + i * 200, { keys: [] }]]),
      [1100, { tabs: true }], ...(inDrawer(sum) ? [1435, 1475, 1515, 1550, 1600, 1730] : []).map((at, i): [number, Partial<Moment>] => [at, { drawer: i + 1, full: true }]),
    ];
  if (to === "paid")
    return [
      ...Array.from({ length: 11 }, (_, i): [number, Partial<Moment>] => [800 * (0.5 - Math.sin(Math.asin(1 - (2 * (i + 1)) / 12) / 3)), { crank: i + 1 }]), [800, { crank: 0 }],
      [300, { full: false }], ...(inDrawer(sum) ? [950, 1010, 1060, 1105, 1150, 1200] : []).map((at, i): [number, Partial<Moment>] => [at, { drawer: 5 - i }]),
    ];
  return [[0, SHUT]];
}

function useTill(till: Till, sum: number, still: boolean): Moment {
  const rest = till === "open" && !inDrawer(sum) ? PAID : RESTS[till];
  const [now, setNow] = useState(isStill() ? rest : SHUT);
  useEffect(() => {
    if (still || isStill()) return setNow(rest);
    if (till !== "paid") setNow((was) => ({ ...was, drawer: 0 })); // Another sum: it opens again, with other notes in it.
    const timers = steps(till, sum).map(([at, change]) => setTimeout(() => setNow((was) => ({ ...was, ...change })), at));
    return () => timers.forEach(clearTimeout);
  }, [till, sum, still]);
  return now;
}

const [LEFT, TOP] = places.at.keys;
const RING = KEYS.map(([x, y]) => `M${(x - LEFT - 18).toFixed(1)} ${(y - TOP).toFixed(1)}a18 15 0 1 0 36 0a18 15 0 1 0 -36 0`);

/** It stands left of the telephone in a transfer to another country. The light of the window passes it by: it starts at the rate, because
 *  the register's own shadow would cover the light in front of it. The slip says the same, so a screen reader needs nothing here. */
export function Register({ till, sum, still }: { till: Till; sum: number; still: boolean }) {
  const now = useTill(till, sum, still);
  const shown = (on: boolean): CSSProperties => ({ visibility: on ? "visible" : "hidden", transition: "none" });
  return (
    <div className="register" aria-hidden="true">
      <Piece name="register/body" at={places.at.body} />
      {(inDrawer(sum) ? [inDrawer(sum), "none"] : []).flatMap((what, empty) => [1, 2, 3, 4, 5, 6].map((i) => (
        <Piece key={`${what}-${i}`} name={`register/${what}-${i}`} at={places.at.drawer} paper={i === 6 && !empty ? `register/${what}-6` : undefined} style={shown(now.drawer === i && now.full === !empty)} />
      )))}
      {Array.from({ length: 11 }, (_, i) => <Piece key={i} name={`register/crank-${i + 1}`} at={places.at.crank} style={shown(now.crank === i + 1)} />)}
      <Piece name="register/keys" at={places.at.keys} style={{ ...shown(now.keys.length > 0), clipPath: `path("${now.keys.map((key) => RING[key]).join("")}")` }} />
      <Tabs sum={sum} up={now.tabs} />
    </div>
  );
}

/** The sum on its tabs, behind the glass. Each figure is a plate of enamel that pops up by itself. */
function Tabs({ sum, up }: { sum: number; up: boolean }) {
  const [left, top, right, bottom] = places.glass;
  const words = `$${sum.toLocaleString("en-US", sum % 1 ? { minimumFractionDigits: 2, maximumFractionDigits: 2 } : undefined)}`;
  const outline = places.window.map(([x, y]) => `${(x - left).toFixed(1)}px ${(y - top).toFixed(1)}px`).join();
  const corners = places.tabs_plane.map(([x, y]) => [x - left, y - top]) as [number, number][];
  return (
    <div className="register-glass" style={{ left, top, width: right - left, height: bottom - top, clipPath: `polygon(${outline})` }}>
      <div className={`register-tabs${up ? " up" : ""}`} style={{ transform: matrixTo(528, 104, corners), ["--narrow" as string]: Math.min(1, 6.6 / words.length) }}>
        {[...words].map((figure, i) => <span key={i} className={/[,.]/.test(figure) ? "point" : ""} style={{ transitionDelay: up ? `${i * 45}ms` : "0ms" }}>{figure}</span>)}
      </div>
    </div>
  );
}
