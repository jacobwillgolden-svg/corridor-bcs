/** The hall's one clock. Whatever moves by script moves here, so there's one frame for all of it, and none at all when everything is still, when the tab
 *  is in the background, when the hall is out of view, or when somebody wants no motion. */

export type Mover = {
  /** On by so many seconds. Gives whether it still moves. */
  step: (seconds: number) => boolean;
  /** At once to where it was going. */
  rest: () => void;
};

const LONGEST = 0.05; // Seconds. After a hiccup things go on from where they were, and don't leap.
const FIRST = 0.002;
const moving = new Set<Mover>();
let frame = 0;
let last = 0;
let still = false;
let away = false;
let told = (_: boolean) => {};
let was = false;
const say = () => moving.size > 0 !== was && told((was = !was));

const stopped = () => still || away || document.hidden;

function run(now: number) {
  frame = 0;
  // A frame can be told a time from before the thing was set going. No time has gone by then, and that doesn't mean that nothing moves.
  const seconds = Math.min(LONGEST, Math.max(FIRST, (now - last) / 1000));
  last = now;
  for (const one of moving) if (!one.step(seconds)) moving.delete(one);
  if (moving.size) frame = requestAnimationFrame(run);
  say();
}

/** Nobody sees it, or nobody wants it to move: then everything is where it was going, and nothing is replayed later. */
function settle() {
  cancelAnimationFrame(frame);
  frame = 0;
  const all = [...moving];
  moving.clear();
  for (const one of all) one.rest();
  say();
}

/** Sets something going. While it moves already, it just goes on. */
export function move(one: Mover) {
  if (stopped()) return one.rest();
  moving.add(one);
  if (frame) return;
  last = performance.now();
  frame = requestAnimationFrame(run);
  say();
}

export function stop(one: Mover) {
  moving.delete(one);
}

/** Less motion is asked for, or the page's own button was pressed. */
export function stillness(on: boolean) {
  still = on;
  if (on) settle();
}
export const isStillNow = () => stopped();

/** Looks after the hall: out of view it stands still. `seen` is told, so that the styles' own animations can stop as well, and `moves` when the clock starts
 *  and stops. */
export function watch(hall: Element, seen: (on: boolean) => void, moves: (on: boolean) => void): () => void {
  told = moves;
  const looks = new IntersectionObserver(([entry]) => {
    away = !entry.isIntersecting;
    if (away) settle();
    seen(!away);
  });
  looks.observe(hall);
  const turned = () => document.hidden && settle();
  document.addEventListener("visibilitychange", turned);
  return () => {
    looks.disconnect();
    document.removeEventListener("visibilitychange", turned);
    away = false;
  };
}
