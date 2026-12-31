import { useEffect, useRef, useSyncExternalStore, type RefObject } from "react";

/** How far along something is, from 0 to 1 on its way from `from` to `to`, starting and ending softly. */
export function eased(at: number, from: number, to: number): number {
  const t = Math.min(1, Math.max(0, (at - from) / (to - from)));
  return t * t * (3 - 2 * t);
}

/** How far the window's shutter is up when the page is `at` gates down, out of `many`: up over the first quarter of a gate, and down again just
 *  before the next. The first one waits until its words are there, or nobody would see it shut. Behind the last it stays up. */
export function shutter(at: number, many: number): { gate: number; up: number } {
  const gate = Math.min(many - 1, Math.max(0, Math.floor(at))), here = at - gate;
  return { gate, up: (gate ? eased(here, 0.04, 0.28) : eased(here, 0.32, 0.56)) * (gate < many - 1 ? 1 - eased(here, 0.9, 1) : 1) };
}

const SOFT_MS = 90; // A wheel scrolls in jumps. What follows the scroll takes this long to catch up.

/** Tells `act` where the window stands, as `where` measures it, whenever that changes. It follows softly, or at once where `still`.
 *  Nothing runs while nobody scrolls or the thing is far away, and the scrolling itself is never touched. */
export function useWay(ref: RefObject<HTMLElement | null>, where: (box: DOMRect) => number, act: (at: number) => void, still: boolean) {
  const given = useRef({ where, act });
  given.current = { where, act };
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    let near = false, frame = 0, last = 0, shown = NaN;
    const step = (now: number) => {
      const to = given.current.where(element.getBoundingClientRect());
      const passed = last ? now - last : 16;
      last = now;
      shown = still || Number.isNaN(shown) || Math.abs(to - shown) < 0.0008 ? to : shown + (to - shown) * (1 - Math.exp(-passed / SOFT_MS));
      given.current.act(shown);
      frame = shown === to ? 0 : requestAnimationFrame(step);
    };
    const wake = () => {
      if (frame || !near) return;
      last = 0;
      frame = requestAnimationFrame(step);
    };
    const observer = new IntersectionObserver(([entry]) => {
      near = entry.isIntersecting;
      wake();
    }, { rootMargin: "60% 0px" });
    observer.observe(element);
    window.addEventListener("scroll", wake, { passive: true });
    window.addEventListener("resize", wake);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener("scroll", wake);
      window.removeEventListener("resize", wake);
    };
  }, [ref, still]);
}

export const useMatches = (media: string) =>
  useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia(media);
      query.addEventListener("change", changed);
      return () => query.removeEventListener("change", changed);
    },
    () => window.matchMedia(media).matches,
  );
