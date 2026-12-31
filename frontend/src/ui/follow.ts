import { useLayoutEffect, type RefObject } from "react";

export const WORDS_ON_TOP = "(min-width: 900px)"; // As in call.css.
const NEAR = 4; // Pixels. Further from where the window was left, somebody is reading another part of the page.

/** On a phone what is newest stands at the end of `box`, with the buttons that answer it. A price makes it taller than the window, so the
 *  window keeps to its end while `on`, and goes back to the top of the page after. It lets go of somebody who scrolls away, until
 *  they press something in the box again. On a computer his words stand at the top and only the slip at the end, so there the window stays at
 *  the top, and the hall doesn't jump when the slip grows by a line. */
export function useEndInView(box: RefObject<HTMLElement | null>, on: boolean) {
  // A layout effect, so the window is back at the top before the start page is drawn.
  useLayoutEffect(() => {
    const element = box.current;
    if (!on || !element) return;
    let left = 0; // Where the window was left. A call begins at the top.
    let near = true; // Whether they are still there.
    const follow = () => {
      let end = element.offsetHeight + parseFloat(getComputedStyle(element).marginBottom);
      for (let at: Element | null = element; at instanceof HTMLElement; at = at.offsetParent) end += at.offsetTop; // Not its rectangle: it may still be sliding in.
      const to = window.matchMedia(WORDS_ON_TOP).matches ? 0 : Math.max(0, Math.round(end - window.innerHeight));
      if (near) window.scrollTo({ top: to, behavior: "instant" });
      left = to;
    };
    const look = () => {
      near = Math.abs(window.scrollY - left) <= NEAR;
    };
    const again = () => {
      near = true;
      left = window.scrollY; // The event of a scroll right before the tap may still be on its way.
    };
    const sizes = new ResizeObserver(follow);
    sizes.observe(element);
    element.addEventListener("click", again);
    window.addEventListener("scroll", look, { passive: true });
    return () => {
      sizes.disconnect();
      element.removeEventListener("click", again);
      window.removeEventListener("scroll", look);
      if (near) window.scrollTo({ top: 0, behavior: "instant" });
    };
  }, [box, on]);
}
