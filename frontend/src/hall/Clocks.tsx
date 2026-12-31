import { useEffect, useState, type CSSProperties } from "react";
import "./clocks.css";
import { CLOCKS, hands, onTheWall, untilNextMinute, type Point } from "./cities";
import places from "./clocks.json";
import { PICTURE } from "./crop";

/** Where a clock stands in a picture. The window of its case is in parts where something stands in front of it. Without a pendulum where
 *  that hides all of it. */
type Dial = { centre: Point; twelve: Point; three: Point };
type Case = { pivot: Point; swing: number; at: readonly [left: number, top: number, width: number, height: number]; clip: Point[][] };
type Place = Dial & (Case | { clip?: undefined });
const PLACES = places as unknown as Record<"first" | "call", Record<string, Place>>;
const FILES = import.meta.glob<string>("./pictures/clocks/*.webp", { import: "default", eager: true });

/** As on the drawn clocks, on a dial that is 100 from its centre to its twelve. A brass knob holds them. */
const [HOUR, MINUTE] = [places.hands.hour, places.hands.minute].map((outline) => `M${outline.map(([x, y]) => `${+(x * 100).toFixed(1)} ${-(y * 100).toFixed(1)}`).join("L")}Z`);
const share = (part: number, of: number) => `${(part / of) * 100}%`;

/** The window of a clock's case, and the pendulum in it. No two clocks in the hall swing together. */
function Pendulum({ file, i, place: { pivot, swing, at, clip } }: { file: string; i: number; place: Case }) {
  const xs = clip.flat().map(([x]) => x), ys = clip.flat().map(([, y]) => y);
  // One polygon can hold all the parts: it goes from one to the next and back again on the same line.
  const around = [...clip.flatMap((part) => [...part, part[0]]), ...clip.slice(0, -1).reverse().map((part) => part[0])];
  const [left, top] = [Math.min(...xs), Math.min(...ys)], width = Math.max(...xs) - left, height = Math.max(...ys) - top;
  const box: CSSProperties = {
    left: share(left, PICTURE.width), top: share(top, PICTURE.height), width: share(width, PICTURE.width), height: share(height, PICTURE.height),
    clipPath: `polygon(${around.map(([x, y]) => `${share(x - left, width)} ${share(y - top, height)}`).join(", ")})`,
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
              {/* Their shadow falls to the right and down, whatever the time. */}
              <g className="shade" transform="translate(2 3.5)">
                <path d={HOUR} transform={`rotate(${turned.hour})`} />
                <path d={MINUTE} transform={`rotate(${turned.minute})`} />
              </g>
              <path d={HOUR} transform={`rotate(${turned.hour})`} />
              <path d={MINUTE} transform={`rotate(${turned.minute})`} />
              <circle r={places.hands.knob * 100} />
            </g>
          ) : null;
        })}
      </svg>
    </>
  );
}
