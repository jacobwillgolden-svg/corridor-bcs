import { useEffect, useRef, useState, type CSSProperties } from "react";
import type { Place } from "../countries";

/** One flat sheet for the shade and the sun: it's drawn once and laid twice. */
let last: { key: string; sheet: HTMLCanvasElement } | null = null;
/** Its place in the picture, its shadow included, as DRAFT_AT in engraved.ts. That file is fetched only for a country without a note. */
export const DRAFT_AT = [1448, 732, 336, 130];
const [left, top, width, height] = DRAFT_AT;

/** The draft on the counter. `sum` comes with its commas. The words for a screen reader stand on the slip. `style`: for one that lies elsewhere on the marble. */
export function Draft({ country, sum, money, sun = false, className = "", style }: { country: Place; sum: string; money: string; sun?: boolean; className?: string; style?: CSSProperties }) {
  const at = useRef<HTMLCanvasElement>(null);
  const [here, setHere] = useState(false);

  useEffect(() => {
    let gone = false, was = 0, sized: ResizeObserver | null = null;
    // Without its font the figures come out in another one. That's still a draft.
    const font = document.fonts.load("400 60px Gloock").catch(() => []);
    Promise.all([import("./engraved"), font]).then(([{ drawDraft, layDraft }]) => {
      const lay = () => {
        const to = at.current;
        if (gone || !to) return;
        const dots = Math.min(3, Math.max(0.5, Math.ceil((to.getBoundingClientRect().width / width) * devicePixelRatio * 4) / 4));
        if (dots === was) return;
        was = dots;
        const key = `${country} ${sum} ${money}`;
        if (last?.key !== key) last = { key, sheet: drawDraft(country, sum, money) };
        layDraft(to, last.sheet, sun, dots);
        setHere(true);
      };
      if (gone) return;
      sized = new ResizeObserver(lay);
      sized.observe(document.documentElement);
    }).catch((cause) => console.warn("The draft doesn't lie there. The slip says it all the same.", cause));
    return () => {
      gone = true;
      sized?.disconnect();
    };
  }, [country, sum, money, sun]);

  return <canvas ref={at} data-paper={here ? "draft" : undefined} className={`piece ${className}${here ? " here" : ""}`} aria-hidden="true" style={{ left, top, width, height, ...style }} />;
}
