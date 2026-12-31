import "./globe.css";
import { useEffect, useRef } from "react";
import type { Place } from "../countries";
import { fetched } from "../ui/room";
import { isStill } from "../ui/motion";
import { globe, type Ball } from "./ball";
import ball from "./globe.json";
import { Piece } from "./Piece";
import land from "./pictures/globe/map.avif";
import light from "./pictures/globe/light.webp";
import shine from "./pictures/globe/shine.webp";

/** Where the pin goes: a place well inside the country, east and north. */
const PINS: Record<Place, [east: number, north: number]> = {
  Panama: [-80.2, 8.5], Colombia: [-73.2, 3.9], Nigeria: [8.1, 9.6], India: [79.2, 22.5], Argentina: [-65.3, -34.5], Australia: [134.5, -25.5], Bhutan: [90.4, 27.4],
  Brazil: [-53.1, -10.8], Canada: [-101, 57], France: [2.4, 46.6], Georgia: [43.5, 42.2], Germany: [10.4, 51.1], Indonesia: [113.9, -0.9], Israel: [34.9, 31], Japan: [138.2, 36.2],
  Pakistan: [69.3, 29.9], Philippines: [121.3, 16.6], Poland: [19.3, 52], Rwanda: [29.9, -2], Singapore: [103.8, 1.35], "South Africa": [23.5, -29.5],
  "South Korea": [127.8, 36.4], Switzerland: [8.2, 46.8], Turkey: [34.6, 39.1], Ukraine: [31.2, 49], "United Kingdom": [-1.6, 52.6], Vietnam: [108.2, 14.2], Mexico: [-102.4, 23.8],
};
const HOME = -30; // Before a country is named, the Atlantic with both its shores.
const TURN_MS = 1700;
const soft = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);

async function pixels(file: string): Promise<ImageData> {
  const image = Object.assign(new Image(), { src: file });
  await image.decode();
  const { naturalWidth: width, naturalHeight: height } = image, to = Object.assign(document.createElement("canvas"), { width, height }).getContext("2d", { willReadFrequently: true })!;
  to.drawImage(image, 0, 0);
  return to.getImageData(0, 0, width, height);
}

/** The globe beside the tube. It turns to the country the money goes to, and a brass pin marks it. The slip names the country as well. */
export function Globe({ to, still }: { to: Place | null; still: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null), pin = useRef<HTMLSpanElement>(null), turned = useRef(HOME), made = useRef<Promise<ReturnType<typeof globe>>>(undefined);
  useEffect(() => {
    let frame = 0, gone = false;
    made.current ??= fetched(() => Promise.all([pixels(land), pixels(light), pixels(shine)])).then(([map, lit, gloss]) => globe(canvas.current!, ball as unknown as Ball, map, lit, gloss));
    pin.current!.classList.remove("here");
    made.current.then(({ turnTo, seen }) => {
      if (gone) return;
      const [east, north] = to ? PINS[to] : [HOME, 0], from = turned.current, way = ((east - from + 540) % 360) - 180, start = performance.now();
      const step = (now: number) => {
        const t = still || isStill() || !way ? 1 : Math.min(1, (now - start) / TURN_MS);
        turnTo((turned.current = from + way * soft(t)));
        if (t < 1) return void (frame = requestAnimationFrame(step));
        const [left, top] = seen(east, north, east);
        Object.assign(pin.current!.style, { left: `${left}px`, top: `${top}px` });
        pin.current!.classList.toggle("here", !!to);
      };
      frame = requestAnimationFrame(step);
    }, (cause) => console.warn("The globe stays away.", cause));
    return () => {
      gone = true;
      cancelAnimationFrame(frame);
    };
  }, [to, still]);
  const [left, top, width, height] = ball.box;
  return (
    <div className="globe" aria-hidden="true">
      <Piece name="globe/foot" at={ball.at} />
      <canvas ref={canvas} style={{ position: "absolute", left, top, width, height }} />
      <span className="globe-pin" ref={pin} />
    </div>
  );
}
