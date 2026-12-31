import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { isStill } from "../ui/motion";

/** A phone held upright: only there does the slip lie over the counter. */
const UPRIGHT = "(max-width: 899px) and (orientation: portrait)";
const STAYS_MS = 5_000;

/** On a phone the slip has the most to say just when the metal goes over. So it folds to one line for a moment, as it does for a transfer (hall/Folded.tsx), and
 *  comes back by itself or at a tap. With less motion wanted there's nothing to watch, and it stays as it is. */
export function Fold({ done, words }: { done: boolean; words: string }) {
  const was = useRef(done), line = useRef<HTMLButtonElement>(null);
  const [folded, setFolded] = useState(false);
  const paper = document.querySelector<HTMLElement>(".paper");

  const unfold = useCallback(() => setFolded(false), []);
  useEffect(() => {
    const now = done && !was.current;
    was.current = done;
    if (!now || isStill() || document.querySelector(".hall.at-rest") || !document.querySelector(".metal-box") || !window.matchMedia(UPRIGHT).matches) return;
    setFolded(true);
    const back = setTimeout(unfold, STAYS_MS);
    return () => (clearTimeout(back), setFolded(false));
  }, [done, unfold]);

  useLayoutEffect(() => {
    if (!paper || paper.classList.contains("folded") === folded) return;
    const from = paper.offsetHeight;
    paper.classList.toggle("folded", folded);
    paper.animate([{ height: `${from}px`, overflow: "clip" }, { height: `${paper.offsetHeight}px`, overflow: "clip" }], { duration: 450, easing: "cubic-bezier(0.4, 0, 0.2, 1)" });
    if (!folded) return;
    const reached = (event: FocusEvent) => event.target !== line.current && unfold();
    paper.addEventListener("focusin", reached);
    return () => paper.removeEventListener("focusin", reached);
  }, [folded, paper, unfold]);
  useEffect(() => () => document.querySelector(".paper")?.classList.remove("folded"), []);

  if (!folded || !paper) return null;
  return createPortal(<button type="button" className="fold-line" aria-expanded={false} ref={line} onClick={unfold}><span>{words}</span></button>, paper);
}
