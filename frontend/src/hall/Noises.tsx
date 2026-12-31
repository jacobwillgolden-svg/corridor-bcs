import "./noises.css";
import { useEffect, useRef, useState } from "react";
import { isStill } from "../ui/motion";
import type { OnCounter } from "./Counter";
import { inDrawer } from "./notes";
import { hallSounds, type Sound, type Sounds } from "./sounds/sounds";

const FILES = Object.fromEntries(
  Object.entries(import.meta.glob<string>("./sounds/*.mp3", { query: "?no-inline", import: "default", eager: true })).map(([path, file]) => [path.replace(/^.*\/|\.mp3$/g, ""), file]),
);

/** What is heard while the register rings up a sum, and when it's paid: the same times as in Register.tsx, less the moment before each blow. */
function noises(paid: boolean, sum: number): [Sound, number][] {
  const opens = !!inDrawer(sum);
  if (paid) return [["crank", 0], ...(opens ? [["notes-up", 0.25], ["drawer-shut", 0.865]] as [Sound, number][] : []), ["bell", 0.69], ["tube", 0.95]];
  const keys = [...String(Math.floor(sum))].filter((figure) => figure !== "0").slice(0, 4), tabs = [...`$${sum.toLocaleString("en-US")}`];
  return [
    ...keys.map((_, i): [Sound, number] => [`key-${(i % 3) + 1}` as Sound, 0.2 + i * 0.2]),
    ...tabs.map((_, i): [Sound, number] => [`tab-${(i % 2) + 1}` as Sound, 1.1 + i * 0.045]),
    ...(opens ? [["drawer-out", 1.4] as [Sound, number]] : []),
  ];
}

/** The noises of the cash register, and the button for them. It's here only while the microphone is closed: on a loudspeaker a bell could
 *  pass for the caller. So they have a sound card of their own, and his voice never waits for them. `voices`: he can be heard now. */
export function Noises({ on, still, voices }: { on: OnCounter | null; still: boolean; voices: () => boolean }) {
  const player = useRef<Sounds | null>(null), now = useRef({ still, voices });
  const [wanted, setWanted] = useState(false);
  now.current = { still, voices };
  const sum = on && !on.kind ? on.dollars : 0, paid = on?.state === "sent";
  const was = useRef(`${paid} ${sum}`);

  useEffect(() => {
    const context = new AudioContext(), wake = () => void context.resume().catch(() => undefined);
    const sounds = (player.current = hallSounds(context, FILES, { voices: () => now.current.voices(), still: () => now.current.still || isStill(), open: () => false }));
    setWanted(sounds.on());
    window.addEventListener("pointerdown", wake); // Safari may start it only in a tap.
    window.addEventListener("keydown", wake);
    return () => {
      window.removeEventListener("pointerdown", wake);
      window.removeEventListener("keydown", wake);
      sounds.stop();
      void context.close();
    };
  }, []);

  useEffect(() => {
    const next = `${paid} ${sum}`;
    if (next === was.current) return;
    was.current = next;
    player.current?.hush();
    if (sum && document.querySelector(".till:not(.away)")) for (const [sound, at] of noises(paid, sum)) player.current?.play(sound, at);
  }, [paid, sum]);

  const words = wanted ? "Turn the sounds off" : "Turn the sounds on";
  return (
    <button type="button" className="stop-clocks turn-sounds" aria-label={words} title={words} onClick={() => (player.current?.turn(!wanted), setWanted(!wanted))}>
      <svg viewBox="0 0 14 14" aria-hidden="true"><path d="M1 5h2.6L7 2v10L3.6 9H1z" /><path className="waves" d={wanted ? "M9 4.6a3.4 3.4 0 0 1 0 4.8M10.8 2.8a6 6 0 0 1 0 8.4" : "M9.2 5l3.8 4M13 5L9.2 9"} /></svg>
    </button>
  );
}
