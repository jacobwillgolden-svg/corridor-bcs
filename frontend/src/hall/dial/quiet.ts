/** What the page tells the dial of the call (App.tsx).
 *
 *  A call has its own sound context, made afresh in the tap, and only the call wakes it, stops it or closes it. If the dial can be heard, that one is
 *  made here and lent to both, so that on a phone nothing else sounds beside his voice. In the tap its own is stopped first: when
 *  an iPhone's sound stands still, it helps only to stop all of it at once, and the call knows of no other. From then until the end the dial neither
 *  makes nor wakes, stops or closes one.
 *
 *  The same telephone rings when a call begins, three times, and he picks up after the third (`rings`). Nothing of the call is opened before that, so the
 *  bell is never in the microphone. When the call is over, its receiver goes down (`lands`).
 *
 *  Whether the hall has to be silent: the microphone is open, so that he'd take a click for the caller, or he is speaking himself, or about to. App.tsx says so. */
/** The telephone's bell and its cradle (sound.ts). */
export type Bell = {
  /** Three times, and then it's answered. Null if it can't be heard. */
  rings: () => Promise<void> | null;
  /** He has picked up: the last gong dies away under his voice, or at once if somebody listens. */
  fades: (listens: boolean) => void;
  lands: () => void;
  silent: () => void;
};

const listening = new Set<() => void>();
const hush = () => listening.forEach((one) => one());
const FIRST_WORD_MS = 1_500; // His greeting comes right after he has picked up. From then on it's his voice that counts.
let mic = false, comes = -Infinity, speaks = () => false;
let bell: Bell | null = null, pickedUp = false;
let sleeps: (() => void) | null = null, calling = false, lent: AudioContext | null = null;

export const quiet = Object.assign(() => mic || speaks() || performance.now() < comes, {
  /** The dial has a sound: this stops its own context. Null if it has none. */
  heard(stops: (() => void) | null, rings: Bell | null = null) {
    [sleeps, bell] = [stops, rings];
  },
  /** In the tap, right before the call. Gives the context that the call has to use, or null if it makes its own. `early`: it has one already. */
  begins(early = false): AudioContext | null {
    hush();
    bell?.silent();
    sleeps?.();
    [calling, pickedUp] = [true, false];
    return (lent = sleeps && !early ? new AudioContext() : null);
  },
  /** Right after `begins`. He picks up once this is over. Null: there's nothing to wait for. */
  rings: () => (lent ? (bell?.rings() ?? null) : null),
  ends() {
    hush();
    bell?.silent();
    calling = false;
    lent = null;
    if (pickedUp) bell?.lands(); // Without him it never was a call.
    pickedUp = false;
  },
  calling: () => calling,
  lent: () => lent,
  hush,
  mic(open: boolean) {
    mic = open;
    if (!open) return;
    hush();
    bell?.silent();
  },
  /** He has picked up. What still sounds of the dial ends now, before his first word. `listens`: the microphone is about to open. */
  picksUp(listens = false) {
    comes = performance.now() + FIRST_WORD_MS;
    pickedUp = true;
    hush();
    bell?.fades(listens);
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
