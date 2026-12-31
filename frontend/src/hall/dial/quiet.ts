/** Whether the hall has to be silent: the microphone is open, so that he'd take a click for the caller, or he is speaking himself, or about to. App.tsx says so. */
const listening = new Set<() => void>();
const hush = () => listening.forEach((one) => one());
const FIRST_WORD_MS = 1_500; // His greeting comes right after he has picked up. From then on it's his voice that counts.
let mic = false, comes = -Infinity, speaks = () => false;

export const quiet = Object.assign(() => mic || speaks() || performance.now() < comes, {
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
