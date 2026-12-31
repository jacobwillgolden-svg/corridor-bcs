import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { formatArrival } from "../rates";
import { isStill } from "../ui/motion";
import type { OnCounter } from "./Counter";

/** A phone held upright: only there does the slip lie over the tube. */
const UPRIGHT = "(max-width: 899px) and (orientation: portrait)";
/** The gates open, the capsule goes, and there's a moment to look after it. */
const STAYS_MS = 5_000;

/** The money goes just when the slip has the most to say, and on a phone it lies in front of the tube then. So it folds to one line, and
 *  comes back by itself, or at a tap. What it says stays in the page all the while, for a screen reader too. Without the hall's pictures
 *  this file isn't here, and with less motion wanted there's nothing to watch: the slip then stays as it is. */
export function Folded({ on }: { on: OnCounter | null }) {
  const sent = on?.state === "sent";
  const was = useRef(sent);
  const line = useRef<HTMLButtonElement>(null);
  const [folded, setFolded] = useState(false);
  const paper = document.querySelector<HTMLElement>(".paper");

  const unfold = useCallback(() => {
    // Whoever is on this line with the keyboard goes on from the slip.
    if (document.activeElement === line.current) document.querySelector<HTMLElement>(".quote-more")?.focus({ preventScroll: true });
    setFolded(false);
  }, []);

  useEffect(() => {
    const now = sent && !was.current;
    was.current = sent;
    if (!now || isStill() || !window.matchMedia(UPRIGHT).matches) return;
    setFolded(true);
    const back = setTimeout(unfold, STAYS_MS);
    return () => {
      clearTimeout(back);
      setFolded(false);
    };
  }, [sent, unfold]);

  useLayoutEffect(() => {
    if (!paper || paper.classList.contains("folded") === folded) return;
    const from = paper.offsetHeight;
    paper.classList.toggle("folded", folded);
    paper.animate([{ height: `${from}px`, overflow: "clip" }, { height: `${paper.offsetHeight}px`, overflow: "clip" }], { duration: 450, easing: "cubic-bezier(0.4, 0, 0.2, 1)" });
    if (!folded) return;
    const reached = (event: FocusEvent) => event.target !== line.current && unfold(); // A link under the fold.
    paper.addEventListener("focusin", reached);
    return () => {
      paper.removeEventListener("focusin", reached);
    };
  }, [folded, paper, unfold]);

  useEffect(() => () => document.querySelector(".paper")?.classList.remove("folded"), []);

  if (!folded || !paper || !on) return null;
  const swapped = on.kind && on.kind !== "send_coin" && !on.own;
  return createPortal(
    <button type="button" className="fold-line" aria-expanded={false} ref={line} onClick={unfold}>
      <span>
        {on.own?.done ?? (swapped ? "Swapped" : <><b>Sent</b>{on.to ? ` to ${on.to.split(/\s+/)[0]}` : ""}, on its way, {formatArrival(on.eta, on.fromBank).replace("in about", "about").replace(/min$/, "minutes")}</>)}
      </span>
    </button>,
    paper,
  );
}
