import { useEffect, useRef, useState, type RefObject } from "react";
import { SHUT, type Gates } from "../hall/gates";
import { useReducedMotion } from "../ui/motion";
import { stillness } from "./frame";
import { tell } from "./moments";
import { isCalm, newsOf, shotOf, type Seen } from "./shots";
import { stage, type Stage } from "./stage";

/** Tells the scene what the call has come to. The hall's file for a call uses it (hall/Counter.tsx), so all of the scene comes with that file, and a page
 *  that has no room for the one goes without the other. `inside`: something in the hall. */
export function useShots({ inside, onCall, here, gates, speaks, still }: { inside: RefObject<HTMLElement | null>; onCall: boolean; here: boolean; gates: Gates; speaks: boolean; still: boolean }) {
  const made = useRef<Stage | null>(null);
  const less = useReducedMotion();
  const shot = shotOf({ onCall, gates, speaks });
  const was = useRef<Seen>({ onCall: false, gates: SHUT, speaks: false });

  useEffect(() => stillness(still || less), [still, less]);
  useEffect(() => {
    const hall = inside.current?.closest<HTMLElement>(".hall");
    if (!hall) return;
    const one = (made.current = stage(hall));
    return () => {
      one.dispose();
      made.current = null;
    };
  }, [inside]);
  useEffect(() => {
    const hall = inside.current?.closest<HTMLElement>(".hall");
    if (hall) hall.dataset.shot = shot;
    newsOf(was.current, { onCall, gates, speaks }).forEach((one) => tell(one));
    was.current = { onCall, gates, speaks };
  }, [inside, shot, onCall, gates, speaks]);
  useEffect(() => made.current?.set({ onCall, here, calm: isCalm(shot) }), [onCall, here, shot]);
}

/** Keeps the last thing for a moment after it has been taken away, so that it can go and doesn't vanish. */
export function useLinger<T>(one: T | null, ms: number): { shown: T | null; leaves: boolean } {
  const last = useRef(one);
  const [, again] = useState(0);
  if (one) last.current = one;
  useEffect(() => {
    if (one || !last.current) return;
    const timer = window.setTimeout(() => {
      last.current = null;
      again((n) => n + 1);
    }, ms);
    return () => window.clearTimeout(timer);
  }, [one, ms]);
  return { shown: one ?? last.current, leaves: !one && !!last.current };
}
