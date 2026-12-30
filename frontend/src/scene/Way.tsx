import { useEffect, useRef, type ReactNode } from "react";
import { seals as sealsOf, type Gates } from "../hall/gates";
import { Piece } from "../hall/Piece";
import hall from "../hall/places.json";
import { pointAt, type Point } from "../hall/way";
import { move, stop } from "./frame";
import places from "./places.json";
import { on } from "./moments";
import { AT, placeOf, tube, type Tube } from "./tube";

const [DRAWN_X, DRAWN_Y, DRAWN_TURN, DRAWN_SIZE] = pointAt(hall.drawn); // Where the roll was when its picture was made.
const place = ([x, y, turn, size]: Point, tilt = 0) =>
  `translate3d(${(x - DRAWN_X).toFixed(2)}px, ${(y - DRAWN_Y).toFixed(2)}px, 0) rotate(${(turn - DRAWN_TURN + tilt).toFixed(2)}deg) scale(${(size / DRAWN_SIZE).toFixed(4)})`;

const LENSES = places.lenses;
const LEVER = 27; // As far as it goes in behind its ring.
const SWING = 116; // Degrees until a shutter has left the lens.
const PIVOT = 1.52; // Its hinge, so many times the lens's half away from the middle: outside the ring, under the brass.

/** What swings inside the ring of a gate: a disc on a hinge beside the lens. `children`: what is on it, each thing where it is in the whole picture. */
function Shutter({ i, name, side, children }: { i: number; name: string; side: 1 | -1; children?: ReactNode }) {
  const [x, y, across, along, lean] = LENSES[i];
  return (
    <div className={`shutter ${name}`} style={{ transformOrigin: `${across * (1 + side * PIVOT)}px ${along * 1.4}px` }}>
      <div style={{ left: across, top: along, transform: `rotate(${-lean}deg)` }}>
        <div style={{ left: -x, top: -y }}>{children}</div>
      </div>
    </div>
  );
}

/** The tube's gates and the money that goes through them. tube.ts says how everything moves, and this puts it on the page: nothing but transforms and
 *  opacity, sixty times a second, past React. `children`: what stands in front of the roll, and behind the shutters. */
export function Way({ gates, picture, children }: { gates: Gates; picture: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const model = useRef<Tube | null>(null);
  const calm = useRef(false);
  const seals = sealsOf(gates);
  const now = useRef({ gates, seals });
  now.current = { gates, seals };
  const last = useRef(picture);
  if (gates.priced) last.current = picture; // What falls back is what went up.

  useEffect(() => {
    const it = (model.current = tube()), root = box.current!;
    const all = (what: string) => [...root.querySelectorAll<HTMLElement>(what)];
    const [open, levers, greens, reds, brass] = [all(".gate"), all(".lever"), all(".green"), all(".red"), all(".brass")];
    const [roll, shadow] = [root.querySelector<HTMLElement>(".capsule")!, root.querySelector<HTMLElement>(".roll-shadow")!];
    const was = new Map<HTMLElement, string>();
    const set = (one: HTMLElement, transform: string, opacity: number) => {
      const next = `${transform}|${opacity.toFixed(3)}`;
      if (was.get(one) === next) return;
      was.set(one, next);
      if (transform) one.style.transform = transform;
      one.style.opacity = opacity < 0.004 ? "0" : opacity > 0.996 ? "1" : opacity.toFixed(3);
      one.style.visibility = opacity < 0.004 ? "hidden" : ""; // What nobody sees takes no layer.
    };
    const draw = () => {
      it.shutters.forEach(({ open: far, red, lever }, i) => {
        set(open[i], "", Math.max(0, Math.min(1, (far + 0.02) * 6)));
        set(levers[i], `translate3d(${(-LEVER * (1 - lever)).toFixed(2)}px, ${(LEVER * 0.12 * (1 - lever)).toFixed(2)}px, 0)`, lever < 0.02 ? 0 : 1);
        set(greens[i], `rotate(${(-SWING * Math.max(-0.05, far)).toFixed(2)}deg)`, far > 0.98 || Math.abs(far) < 0.004 ? 0 : 1); // Shut, it's in the picture of the tube as well.
        set(reds[i], `rotate(${(SWING * (1 - red)).toFixed(2)}deg)`, red > 0.01 ? 1 : 0);
        set(brass[i], "", Math.min(0.9, it.lit[i]));
      });
      const { at, seen, tilt } = it.roll ?? { at: 0, seen: 0, tilt: 0 }, [x, y, , size] = placeOf(at);
      set(roll, place(placeOf(at), tilt), seen);
      set(shadow, `translate3d(${x.toFixed(1)}px, ${(y + 52 * size).toFixed(1)}px, 0) scale(${size.toFixed(3)})`, at < 0 ? seen * Math.min(1, -at / 90) : 0);
    };
    const mover = {
      step(seconds: number) {
        const goes = it.step(seconds);
        draw();
        return goes;
      },
      rest() {
        it.rest();
        draw();
      },
    };
    const news = () => {
      const { gates, seals } = now.current;
      it.want({ seals, priced: gates.priced, sent: gates.sent, calm: calm.current, pressed: gates.yes });
      move(mover);
    };
    root.addEventListener("news", news);
    const off = on("*", ({ moment }) => {
      const quiet = moment === "read-back";
      if (quiet === calm.current || (!quiet && !["heard", "holds", "yes", "sent", "refused", "amount", "known", "who"].includes(moment))) return;
      calm.current = quiet;
      news();
    });
    it.want({ seals: now.current.seals, priced: now.current.gates.priced, sent: now.current.gates.sent, calm: false, pressed: now.current.gates.yes });
    mover.rest(); // Whoever comes later finds it as it is.
    return () => {
      off();
      stop(mover);
      root.removeEventListener("news", news);
    };
  }, []);

  const key = `${seals.join()} ${gates.priced} ${gates.sent} ${gates.yes}`;
  useEffect(() => void box.current?.dispatchEvent(new Event("news")), [key]);

  return (
    <div className="way" ref={box}>
      {seals.map((_, i) => <div key={i} className="lever"><Piece name={`tube/gate-${i + 1}`} style={{ clipPath: `inset(0 0 0 ${beyond(i)}px)` }} /></div>)}
      <div className="roll-shadow" />
      <div className="capsule" style={{ transformOrigin: `${DRAWN_X}px ${DRAWN_Y}px` }}>
        <Piece key={last.current} name={last.current} />
      </div>
      {children}
      {AT.map((_, i) => <div key={i} className="brass"><Piece name="tube/tube-front" style={{ clipPath: collar(i) }} /></div>)}
      {/* Open they are cream, with the lever out, and shut red, with the lever in. Dark they are in the picture of the hall itself. */}
      {seals.map((seal, i) => (
        <div key={i}>
          <div className={`gate${seal === "yes" ? " open" : ""}`}><Piece name={`tube/gate-${i + 1}`} style={{ clipPath: `inset(0 calc(100% - ${beyond(i)}px) 0 0)` }} /></div>
          <div className="lens" style={lens(i)}>
            <Shutter i={i} name="green" side={-1}><Piece name="tube/tube-front" /></Shutter>
            <Shutter i={i} name="red" side={1} />
          </div>
        </div>
      ))}
    </div>
  );
}

const lens = (i: number) => {
  const [x, y, across, along, lean] = LENSES[i];
  return { left: x - across, top: y - along, width: across * 2, height: along * 2, transform: `rotate(${lean}deg)` };
};
/** Where the ring of a gate ends on the right and its lever begins, from the left of the gate's own picture. */
const beyond = (i: number) => LENSES[i][0] + LENSES[i][2] + 1.5 - (hall.at as Record<string, number[]>)[`gate-${i + 1}`][0];
/** The brass round the tube at a gate, out of the picture of the tube's front. */
function collar(i: number) {
  const [left, top, width, height] = hall.at["tube-front"], [x, y, across, along] = LENSES[i];
  const inset = [y - along - 14 - top, left + width - (x + across + 8), top + height - (y + along + 12), Math.max(0, x - 118 - left)].map((one) => Math.max(0, one).toFixed(0));
  return `inset(${inset.map((one) => `${one}px`).join(" ")})`;
}
