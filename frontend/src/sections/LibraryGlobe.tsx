import "./library-globe.css";
import { useEffect, useRef, useState } from "react";
import { useNear } from "../ui/motion";
import { fetched, line, onceFree } from "../ui/room";
import scene from "./globe/globe.json";
import avif from "./globe/stand.avif";
import webp from "./globe/stand.webp";
import type { Turning } from "./globe/turning";

const [WIDTH, HEIGHT] = scene.size, [left, top, width, height] = scene.box;
const share = (part: number, of: number) => `${(part / of) * 100}%`;

/** The library globe beside the drawers. It turns to the country whose drawer is open, a hand can spin it, and a tap on a country opens its
 *  drawer. The drawers do all of that as well, so for a screen reader it isn't there. Nothing of it is fetched before the section comes near,
 *  and on a poor line only its picture. */
export function LibraryGlobe({ iso, still, onPick }: { iso: string; still: boolean; onPick: (iso: string) => void }) {
  const { ref, near } = useNear<HTMLDivElement>("700px");
  const canvas = useRef<HTMLCanvasElement>(null), pin = useRef<HTMLSpanElement>(null), pick = useRef(onPick);
  const [wanted, setWanted] = useState(false), [turns, setTurns] = useState<Turning | null>(null);
  pick.current = onPick;
  useEffect(() => (near ? setWanted(true) : undefined), [near]); // Once it's there, it stays.
  useEffect(() => {
    if (!wanted || line(true) === "poor") return;
    let gone = false, made: Turning | undefined;
    const forget = onceFree(async () => {
      try {
        const { turning } = await fetched(() => import("./globe/turning"));
        if (gone) return;
        made = await turning(canvas.current!, pin.current!, (to) => pick.current(to));
        if (gone) made.stop();
        else setTurns(made);
      } catch (cause) {
        console.warn("The large globe doesn't turn.", cause); // Its picture is there.
      }
    });
    return () => {
      gone = true;
      forget();
      made?.stop();
    };
  }, [wanted]);
  useEffect(() => turns?.show(iso, still), [turns, iso, still]);
  return (
    <div className="library-globe" ref={ref} aria-hidden="true">
      {wanted ? (
        <picture>
          <source type="image/avif" srcSet={avif} />
          <img src={webp} alt="" width={WIDTH} height={HEIGHT} decoding="async" draggable={false} onLoad={({ currentTarget }) => currentTarget.classList.add("here")} />
        </picture>
      ) : null}
      <canvas ref={canvas} className={turns ? "turns" : ""} style={{ left: share(left, WIDTH), top: share(top, HEIGHT), width: share(width, WIDTH), height: share(height, HEIGHT) }} />
      <span className="library-pin" ref={pin} />
    </div>
  );
}
