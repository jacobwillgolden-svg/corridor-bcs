/** The counter's own noises during a call: the till, the money, the tube. They come from the same sound card as the clerk, only in the gaps
 *  between voices, and the microphone is told how loud they are, so that it doesn't take a bell for a caller. */

export type Sound = "key-1" | "key-2" | "key-3" | "tab-1" | "tab-2" | "tabs" | "drawer-out" | "crank" | "bell" | "drawer-shut" | "notes" | "notes-up" | "coins" | "tube" | "tick";
type Around = {
  /** Somebody can be heard: the clerk, or a caller. */
  voices: () => boolean;
  /** Stopped with the pause button, or less motion is wanted. */
  still: () => boolean;
  /** The microphone is open, and no headphones are known of. */
  open: () => boolean;
};
export type Sounds = {
  /** `after`: seconds from now. False if it stays silent: a noise that comes late is worse than none. */
  play: (sound: Sound, after?: number) => boolean;
  /** Everything quiet, without a click. Call it when he or the caller begins to speak. */
  hush: () => void;
  on: () => boolean;
  turn: (on: boolean) => void;
  /** How loud they were at a moment of the sound's own clock, on the scale of the clerk's levelAt. */
  levelAt: (time: number) => number;
  stop: () => void;
};

const KEPT = "corridor-sounds"; // "on" once somebody has turned them on. Until then the counter is silent.
const LOUD = 0.5; // The loudest of them is then under his voice.
const LOUD_BY_THE_MIC = 0.25; // On a loudspeaker with the microphone open: 6 decibels less.
const SLICE = 0.01;
const FADE = 0.02;

const remembered = () => { try { return localStorage.getItem(KEPT) === "on"; } catch { return false; } };

/** `files` holds the address of each sound. Make it after "Start a call", with the clerk's own context. */
export function hallSounds(context: AudioContext, files: Partial<Record<Sound, string>>, around: Around): Sounds {
  const buffers = new Map<string, { buffer: AudioBuffer; loud: Float32Array }>();
  let wanted = remembered(), over = false, fetching = false;
  let playing: { source: AudioBufferSourceNode; gain: GainNode; from: number; to: number; by: number; loud: Float32Array }[] = [];
  let past: { from: number; to: number; by: number; loud: Float32Array }[] = [];
  let watch = 0;

  function load() {
    if (fetching || !wanted || over) return;
    fetching = true;
    for (const [name, file] of Object.entries(files)) {
      fetch(file).then((answer) => (answer.ok ? answer.arrayBuffer() : Promise.reject(answer.status))).then((data) => context.decodeAudioData(data)).then((buffer) => {
        const samples = buffer.getChannelData(0), size = Math.round(SLICE * buffer.sampleRate);
        const loud = Float32Array.from({ length: Math.ceil(samples.length / size) }, (_, slice) => {
          let sum = 0;
          for (let i = slice * size; i < Math.min(samples.length, (slice + 1) * size); i++) sum += samples[i] ** 2;
          return sum / size;
        });
        buffers.set(name, { buffer, loud });
      }).catch((cause) => console.warn(`The counter has no ${name}.`, cause));
    }
  }

  function hush() {
    const now = context.currentTime;
    for (const one of playing.splice(0)) {
      one.gain.gain.cancelScheduledValues(0);
      one.gain.gain.setTargetAtTime(0, now, FADE);
      one.source.stop(Math.max(now, one.from) + 5 * FADE);
      const heard = past.find(({ from, loud }) => from === one.from && loud === one.loud);
      if (heard) heard.to = Math.max(now, one.from) + 5 * FADE;
    }
    window.clearInterval(watch);
    watch = 0;
  }

  load();
  return {
    play(name, after = 0) {
      const sound = buffers.get(name);
      if (!sound || over || !wanted || document.hidden || context.state !== "running" || around.still() || around.voices()) return false;
      const by = around.open() ? LOUD_BY_THE_MIC : LOUD, from = context.currentTime + after;
      const source = context.createBufferSource(), gain = context.createGain();
      source.buffer = sound.buffer;
      gain.gain.value = by;
      source.connect(gain).connect(context.destination);
      source.start(from);
      const one = { source, gain, from, to: from + sound.buffer.duration, by, loud: sound.loud };
      source.onended = () => { playing = playing.filter((other) => other !== one); };
      playing.push(one);
      past = [...past.filter(({ to }) => to > context.currentTime - 2), { from, to: one.to, by, loud: sound.loud }];
      // Whoever begins to speak has the floor.
      watch ||= window.setInterval(() => {
        if (!playing.length) { window.clearInterval(watch); watch = 0; } else if (around.voices() || around.still() || document.hidden) hush();
      }, 40);
      return true;
    },
    hush,
    on: () => wanted,
    turn(on) {
      wanted = on;
      try { if (on) localStorage.setItem(KEPT, "on"); else localStorage.removeItem(KEPT); } catch { /* It holds for this visit. */ }
      if (on) load(); else hush();
    },
    levelAt(time) {
      let sum = 0;
      for (let at = time - 3.5 * SLICE; at < time; at += SLICE) for (const { from, to, by, loud } of past) if (at >= from && at < to) sum += (loud[Math.floor((at - from) / SLICE)] ?? 0) * by * by;
      return Math.min(1, Math.sqrt(sum / 4) * 4);
    },
    stop() {
      over = true;
      hush();
    },
  };
}
