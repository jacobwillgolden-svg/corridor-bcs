import { useEffect, useRef, useState, type RefObject } from "react";
import { useReducedMotion } from "../ui/motion";
import { fetched } from "../ui/room";
import { useScene } from "../ui/Scene";
import type { Note } from "./note";

/** Safari has no word for it, so there it's a moment later. */
const idle = () => new Promise<void>((done) => (window.requestIdleCallback ? window.requestIdleCallback(() => done(), { timeout: 2_000 }) : window.setTimeout(done, 300)));

/** Prints the slip as a banknote once the connection has room for it. Until then, and without it, the slip is plain green paper. */
export function Printed({ paper, note, still, sent }: { paper: RefObject<HTMLElement | null>; note: RefObject<Note | null>; still: boolean; sent: boolean }) {
  const [here, setHere] = useState(false);
  const { draw } = useScene(true, here);
  const less = useReducedMotion();
  const was = useRef(sent);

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
    if (sent && !was.current) note.current?.wave();
    was.current = sent;
  }, [sent, note]);
  return null;
}
