/** What the page tells the dial of the call (App.tsx).
 *
 *  A call has its own sound context, made afresh in the tap, and only the call wakes it, stops it or closes it. If the dial can be heard, that one is
 *  made here and lent to both, so that on a phone nothing else sounds beside his voice. In the tap its own is stopped first: when
 *  an iPhone's sound stands still, it helps only to stop all of it at once, and the call knows of no other. From then until the end the dial neither
 *  makes nor wakes, stops or closes one.
 *
 *  Whether the hall has to be silent: the microphone is open, so that he'd take a click for the caller, or he is speaking himself, or about to. App.tsx says so. */
const listening = new Set<() => void>();
const hush = () => listening.forEach((one) => one());
const FIRST_WORD_MS = 1_500; // His greeting comes right after he has picked up. From then on it's his voice that counts.
let mic = false, comes = -Infinity, speaks = () => false;
let sleeps: (() => void) | null = null, calling = false, lent: AudioContext | null = null;

export const quiet = Object.assign(() => mic || speaks() || performance.now() < comes, {
  /** The dial has a sound: this stops its own context. Null if it has none. */
  heard(stops: (() => void) | null) {
    sleeps = stops;
  },
  /** In the tap, right before the call. Gives the context that the call has to use, or null if it makes its own. `early`: it has one already. */
  begins(early = false): AudioContext | null {
    hush();
    sleeps?.();
    calling = true;
    return (lent = sleeps && !early ? new AudioContext() : null);
  },
  ends() {
    hush();
    calling = false;
    lent = null;
  },
  calling: () => calling,
  lent: () => lent,
  hush,
  mic(open: boolean) {
    mic = open;
    if (open) hush();
  },
  /** He has picked up. What still sounds ends now, before his first word: no word of his ever waits for it. */
  picksUp() {
    comes = performance.now() + FIRST_WORD_MS;
    hush();
  },
  voice(heard: () => boolean) {
    speaks = heard;
  },
  /** Runs `hushed` whenever what sounds has to end. Gives what takes it back. */
  on(hushed: () => void) {
    listening.add(hushed);
    return () => void listening.delete(hushed);
  },
});
