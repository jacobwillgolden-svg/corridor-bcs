import { useEffect, useRef, useState, type RefObject } from "react";
import { useReducedMotion } from "../ui/motion";
import { fetched, line } from "../ui/room";
import { once } from "../scene/moments";
import type { Note } from "./note";

/** Safari has no word for it, so there it's a moment later. */
const idle = () => new Promise<void>((done) => (window.requestIdleCallback ? window.requestIdleCallback(() => done(), { timeout: 2_000 }) : window.setTimeout(done, 300)));

const ASK_MS = 1500; // The connection may be better than its first files made it look.

/** Prints the slip as a banknote: at once on a good line, and on a weak one as soon as the call `stands`. It is 8 KB, so it doesn't wait until
 *  nobody is on the phone, as the scenes do: the slip is there only in a call. Until then, and on a poor line, it is plain green paper. */
export function Printed({ paper, note, still, sent, stands }: { paper: RefObject<HTMLElement | null>; note: RefObject<Note | null>; still: boolean; sent: boolean; stands: boolean }) {
  const [here, setHere] = useState(false);
  const [draw, setDraw] = useState(false);
  const less = useReducedMotion();
  const was = useRef(sent);

  useEffect(() => {
    if (draw) return;
    const ask = () => {
      const now = line(true);
      if (now === "good" || (now === "weak" && stands)) setDraw(true);
    };
    ask();
    const timer = window.setInterval(ask, ASK_MS);
    return () => window.clearInterval(timer);
  }, [draw, stands]);

  useEffect(() => {
    if (!draw) return;
    let gone = false;
    fetched(() => import("./note")).then(async ({ banknote }) => {
      await idle(); // Its lines are long work, and a call has just begun.
      if (gone || !paper.current) return;
      note.current = banknote(paper.current);
      setHere(true);
    }, (cause) => console.warn("The slip stays plain.", cause));
    return () => {
      gone = true;
      note.current?.dispose();
      note.current = null;
    };
  }, [draw, note, paper]);

  useEffect(() => note.current?.set({ still: still || less }), [still, less, here, note]);
  useEffect(() => {
    const now = sent && !was.current;
    was.current = sent;
    // It rings out as the sun lands on the other money. Without the hall, at once.
    if (now) return once("light-lands", 2, document.querySelector("[data-deep]") ? 3500 : 0, () => note.current?.wave());
  }, [sent, note]);
  return null;
}
