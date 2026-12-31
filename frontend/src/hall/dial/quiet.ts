/** Whether the hall has to be silent: the microphone is open, so that he'd take a click for the caller, or he is speaking himself. App.tsx says so. */
type Quiet = { (): boolean; mic: boolean; speaks: () => boolean; set: (mic: boolean) => void; on: (hushed: () => void) => () => void };

const listening = new Set<() => void>();
export const quiet: Quiet = Object.assign(() => quiet.mic || quiet.speaks(), {
  mic: false,
  speaks: () => false,
  set(mic: boolean) {
    quiet.mic = mic;
    if (mic) for (const one of listening) one();
  },
  on(hushed: () => void) {
    listening.add(hushed);
    return () => void listening.delete(hushed);
  },
});
