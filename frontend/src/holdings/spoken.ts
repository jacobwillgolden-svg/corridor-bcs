import { useCallback, useEffect, useRef, useState } from "react";
import { fetched, line } from "../ui/room";

export type Said = Record<string, unknown>;

const QUIET_MS = 4000; // Once he has said hello.

/** What the server has said of one thing in this call, such as gold and silver, and the part of the page that shows it, which is fetched when the thing is
 *  spoken of. The server's first word of it says that it's traded here. Without that word there's nothing of it on the page and nothing is fetched.
 *  `kind`: the type of its own events. `steps`: the tools it has to know of. `spoken`: this one needs the rest at once. */
export function useSpoken<Rest>(onCall: boolean, load: () => Promise<Rest>, kind: string, steps: RegExp, spoken: (event: Said) => boolean) {
  const [said, setSaid] = useState<Said[]>([]);
  const [rest, setRest] = useState<Rest | null>(null);
  const asked = useRef(false), here = useRef(false), own = useRef({ load, kind, steps, spoken });
  const traded = said.length > 0;
  const get = useCallback(() => {
    if (asked.current) return;
    asked.current = true;
    fetched(own.current.load).then(setRest, (cause) => ((asked.current = false), console.warn(`The page goes without its part for ${own.current.kind}.`, cause)));
  }, []);
  // It's traded here, so it will be asked for: quietly, and only where the line has room beside his voice.
  useEffect(() => {
    if (!traded || !onCall) return;
    const timer = setTimeout(() => line(true) === "good" && get(), QUIET_MS);
    return () => clearTimeout(timer);
  }, [traded, onCall, get]);
  const hears = useCallback((event: Said) => {
    const { kind, steps, spoken } = own.current;
    if (event.type !== kind && event.type !== "dropped" && !steps.test(`${event.name}`)) return;
    if (!(here.current ||= event.type === kind)) return; // Not without the server's first word.
    // The account shows what they hold of it, so it comes with their name too, where that costs his voice nothing.
    if (spoken(event) || (event.name === "verify_caller" && line(true) === "good")) get();
    setSaid((before) => [...before, event]);
  }, [get]);
  return { said, traded, rest, hears, forget: useCallback(() => ((here.current = false), setSaid([])), []) };
}
