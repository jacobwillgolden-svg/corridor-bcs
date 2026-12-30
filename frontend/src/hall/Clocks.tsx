import { useEffect, useState, type CSSProperties } from "react";
import "./clocks.css";
import { CLOCKS, hands, onTheWall, untilNextMinute, type Point } from "./cities";
import places from "./clocks.json";
import { PICTURE } from "./crop";

/** Where a clock stands in a picture. Without a pendulum where something stands in front of all of it. */
type Dial = { centre: Point; twelve: Point; three: Point };
type Case = { pivot: Point; swing: number; at: readonly [left: number, top: number, width: number, height: number]; clip: Point[] };
type Place = Dial & (Case | { clip?: undefined });
const PLACES = places as unknown as Record<"first" | "call", Record<string, Place>>;
const FILES = import.meta.glob<string>("./pictures/clocks/*.webp", { import: "default", eager: true });

/** As on the drawn clocks, on a dial that is 100 from its centre to its edge. A brass knob holds them. */
const HOUR = "M-3.6 15.5L3.6 15.5L6 -7L4.5 -44.8L0 -56L-4.5 -44.8L-6 -7Z";
const MINUTE = "M-2.3 15.5L2.3 15.5L3.9 -7L2.9 -68.8L0 -86L-2.9 -68.8L-3.9 -7Z";
const share = (part: number, of: number) => `${(part / of) * 100}%`;

/** The window of a clock's case, and the pendulum in it. No two clocks in the hall swing together. */
function Pendulum({ file, i, place: { pivot, swing, at, clip } }: { file: string; i: number; place: Case }) {
  const xs = clip.map(([x]) => x), ys = clip.map(([, y]) => y);
  const [left, top] = [Math.min(...xs), Math.min(...ys)], width = Math.max(...xs) - left, height = Math.max(...ys) - top;
  const box: CSSProperties = {
    left: share(left, PICTURE.width), top: share(top, PICTURE.height), width: share(width, PICTURE.width), height: share(height, PICTURE.height),
    clipPath: `polygon(${clip.map(([x, y]) => `${share(x - left, width)} ${share(y - top, height)}`).join(", ")})`,
  };
  const hangs = {
    left: share(at[0] - left, width), top: share(at[1] - top, height), width: share(at[2], width), height: share(at[3], height),
    transformOrigin: `${share(pivot[0] - at[0], at[2])} ${share(pivot[1] - at[1], at[3])}`,
    "--swing": `${swing}deg`, animationDelay: `${-0.37 * i}s`,
  } as CSSProperties;
  return <div className="clock-case" style={box}><img className="pendulum" src={file} alt="" style={hangs} /></div>;
}

/** The hands and the pendulums of the five clocks, over the picture that has their cases. It fills a box with the picture's shape. */
export function Clocks({ where }: { where: "first" | "call" }) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    let timer = 0;
    const show = () => {
      window.clearTimeout(timer);
      const time = new Date();
      setNow(time);
      timer = window.setTimeout(show, untilNextMinute(time) + 20);
    };
    show();
    document.addEventListener("visibilitychange", show); // A tab in the background or a laptop asleep misses its minutes.
    return () => {
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", show);
    };
  }, []);

  return (
    <>
      {CLOCKS.map(({ key }, i) => {
        const place = PLACES[where][key], file = FILES[`./pictures/clocks/pendulum-${where}-${key}.webp`];
        return place?.clip && file ? <Pendulum key={key} file={file} i={i} place={place} /> : null;
      })}
      <svg className="clock-hands" viewBox={`0 0 ${PICTURE.width} ${PICTURE.height}`}>
        {CLOCKS.map(({ key, zone }) => {
          const place = PLACES[where][key], turned = hands(zone, now);
          return place && turned ? (
            <g key={key} data-city={key} transform={onTheWall(place.centre, place.twelve, place.three)}>
              <path d={HOUR} transform={`rotate(${turned.hour})`} />
              <path d={MINUTE} transform={`rotate(${turned.minute})`} />
              <circle r="8.5" />
            </g>
          ) : null;
        })}
      </svg>
    </>
  );
}
