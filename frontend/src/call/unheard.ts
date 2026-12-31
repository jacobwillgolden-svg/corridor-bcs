import type { CallState } from "../live";

/** They have spoken, and no words have come of it yet, or none at all. Empty: that's over. */
export type Unheard = "working" | "missed" | "";

const WORDS_MS = 1_500; // They are mostly here by now.
const NO_WORDS_MS = 8_000;
const MISSED_MS = 5_000; // It may have been a cough.

/** What the page says of it. Nothing of this stands for long. */
export function unheardWords(show: (now: Unheard) => void) {
  let timer = 0;
  let waits = false;
  let thinks = false; // He has it. What he says of himself before that is about something else.
  const later = (now: Unheard, ms: number, then?: () => void) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => (show(now), then?.()), ms);
  };
  /** They came, or something else counts now. */
  const over = () => {
    window.clearTimeout(timer);
    waits = thinks = false;
    show("");
  };
  return {
    over,
    spoke() {
      over();
      waits = true;
      later("working", WORDS_MS, () => later("", NO_WORDS_MS));
    },
    state(state: CallState) {
      if (state === "hearing") return over();
      if (!waits) return;
      if (state === "thinking") thinks = true;
      if (state !== "listening") return;
      const missed = thinks;
      over();
      if (!missed) return;
      show("missed");
      later("", MISSED_MS);
    },
  };
}
