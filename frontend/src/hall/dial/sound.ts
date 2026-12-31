/** What the dial sounds like. Small sounds out of one file, put together as it's turned: the clicks of the ratchet follow the hand, and the way back is set
 *  down on the sound card's own clock at the moment of letting go, so that its clicks come evenly however busy the page is. */
import address from "./dial.mp3?no-inline";
import { quiet as call } from "./quiet";
import places from "./sounds.json";
import { backIn, clicksAt, type Heard } from "./turn";

type Name = keyof typeof places.at;
type Card = { context: AudioContext; out: GainNode };
type Loop = { gain: GainNode; source: AudioBufferSourceNode };
const AT = places.at as unknown as Record<Name, [from: number, lasts: number]>;
const LOUD = 0.8;
const AHEAD = 0.012; // Seconds. What is heard in a frame is spread over the next one, or it would come in heaps.
const SEEN = 0.012; // Seconds until a frame is seen.
const SLEEPS_MS = 2_000, LATE_MS = 250;

const any = (from: number, to: number) => from + Math.random() * (to - from);
/** The one button for all of the hall's sounds keeps it here (sounds/sounds.ts). */
const wanted = () => {
  try {
    return localStorage.getItem("corridor-sounds") !== "off";
  } catch {
    return true;
  }
};

/** The server's switch (DIAL_SOUND): "" everywhere, "computers" not on phones and tablets, anything else nowhere. */
export const heardHere = (where: string, finger: boolean) => where === "" || (where === "computers" && !finger);
async function allowed() {
  const answer = await fetch("/api/dial");
  if (!answer.ok) return false; // Without a clear word it stays silent.
  const { heard = "off" } = (await answer.json()) as { heard?: string };
  return heardHere(heard, matchMedia("(pointer: coarse)").matches);
}

export type DialSound = {
  /** The cursor comes near. What takes a moment to make is made now, and not in the middle of the first turn. */
  near: () => void;
  /** In the tap or the drag itself: a browser lets a page be heard only from there on. */
  wake: () => void;
  /** It's home, and nobody holds it. */
  rests: () => void;
  touch: () => void;
  heard: (one: Heard) => void;
  /** How fast it goes under a hand, in degrees a second. Backwards is less than 0. */
  goes: (speed: number) => void;
  hush: () => void;
  dispose: () => void;
};

/** `quiet`: nothing may be heard now, since the microphone is open or he is speaking. */
export function dialSound(quiet: () => boolean): DialSound {
  let own: Card | null = null, theirs: Card | null = null, buffer: AudioBuffer | null = null, shift = 0;
  let sleeps = 0, waits = 0, over = false, awake = false;
  const last = new Map<string, number>();
  const later = new Set<AudioScheduledSourceNode>();
  let brush: Loop | null = null, purrs: Loop | null = null;

  /** It's read while nobody waits for it. Some browsers leave the silence in that the packing puts before a sound, so its first blow is looked for. */
  void allowed()
    .then((may) => (may ? fetch(address).then(unpack) : undefined))
    .catch((cause) => console.warn("The dial makes no sound.", cause));
  const unpack = (answer: Response) => Promise.resolve(answer)
    .then((answer) => (answer.ok ? answer.arrayBuffer() : Promise.reject(new Error(`${answer.status}`))))
    .then((bytes) => new OfflineAudioContext(1, 1, 44_100).decodeAudioData(bytes))
    .then((found) => {
      const wave = found.getChannelData(0), first = wave.findIndex((one) => Math.abs(one) > places.first.over);
      shift = Math.max(-0.01, Math.min(0.08, first / found.sampleRate - places.first.at));
      buffer = found;
      if (!over) call.heard(sleep);
    });

  const card = (context: AudioContext): Card => {
    const out = context.createGain();
    out.gain.value = LOUD;
    out.connect(context.destination);
    return { context, out };
  };
  /** What it's heard through now: the call's during a call, and otherwise its own. */
  function now(): Card | null {
    if (!call.calling()) return own;
    const lent = call.lent();
    if (!lent) return null;
    return theirs?.context === lent ? theirs : (theirs = card(lent));
  }

  /** The card it can be heard through at this moment, if it may be. */
  function may(): Card | null {
    const one = now();
    return one?.context.state === "running" && buffer && !over && !document.hidden && wanted() && !quiet() ? one : null;
  }
  /** Never the same one twice in a row. */
  const oneOf = (name: string, many: number) => {
    let at = 1 + Math.floor(Math.random() * many);
    if (at === last.get(name)) at = (at % many) + 1;
    last.set(name, at);
    return `${name}-${at}` as Name;
  };
  function play({ context, out }: Card, name: Name, at: number, loud = 1, bright = 20_000, loops = false) {
    const source = context.createBufferSource(), gain = context.createGain(), [from, lasts] = AT[name];
    source.buffer = buffer;
    source.playbackRate.value = loops ? 1 : any(0.97, 1.03);
    gain.gain.value = loud;
    let to: AudioNode = gain;
    if (bright < 16_000) {
      const dull = context.createBiquadFilter();
      [dull.type, dull.frequency.value, dull.Q.value] = ["lowpass", bright, 0.4];
      to = dull;
      dull.connect(gain);
    }
    source.connect(to);
    gain.connect(out);
    if (loops) {
      [source.loop, source.loopStart, source.loopEnd] = [true, from + shift, from + shift + lasts];
      source.start(at, from + shift + Math.random() * lasts);
    } else source.start(at, from + shift, lasts);
    later.add(source);
    source.onended = () => later.delete(source);
    return { source, gain };
  }
  const loop = (one: Card, name: Name) => play(one, name, one.context.currentTime, 0, 20_000, true);
  const fade = (one: Loop | null, to: number, seconds = 0.02) => one?.gain.gain.setTargetAtTime(to, one.gain.context.currentTime, seconds);

  function near() {
    if (over || own || call.calling() || !buffer || !wanted()) return;
    own = card(new AudioContext());
    awake = true; // It is, if the page was touched before.
    rests();
  }
  function wake() {
    if (over || call.calling() || !wanted()) return; // A call's context is the call's to wake.
    near();
    window.clearTimeout(sleeps);
    awake = true;
    void own?.context.resume().catch(() => undefined);
  }
  /** The wheel is home. Soon after, its context sleeps. */
  function rests() {
    window.clearTimeout(sleeps);
    if (!call.calling()) sleeps = window.setTimeout(sleep, SLEEPS_MS);
  }
  /** Never while a call is on: right before it, it's done already. */
  function sleep() {
    window.clearTimeout(sleeps);
    if (!own || !awake || call.calling()) return;
    awake = false;
    still();
    void own.context.suspend().catch(() => undefined);
  }
  function still() {
    for (const one of [brush, purrs]) one?.source.stop();
    brush = purrs = null;
  }
  function hush() {
    for (const one of [own, theirs]) {
      if (!one) continue;
      const { gain } = one.out, at = one.context.currentTime;
      gain.cancelScheduledValues(at);
      gain.setTargetAtTime(0, at, 0.006);
      gain.setValueAtTime(LOUD, at + 0.035);
    }
    for (const one of later) one.stop(one.context.currentTime + 0.03);
    brush = purrs = null;
    waits += 1; // And what is still waited for doesn't come.
  }

  /** Runs `act` once it can be heard. Its own is woken for that. For a call's it's only waited, since the call wakes it. */
  function onceRuns({ context }: Card, act: () => void) {
    const mine = ++waits, look = () => {
      if (context.state === "suspended" && mine === waits) return;
      context.removeEventListener("statechange", look);
      if (context.state === "running" && mine === waits) act();
    };
    context.addEventListener("statechange", look);
    if (!call.calling()) wake();
    look();
  }

  /** The whole way back at once: the spring takes the wheel, the governor purrs, a click for each number, and the knock at the end. */
  function runsBack(on: Card, angle: number, at: number) {
    // What the sound card takes to be heard is known, and so is the way back: all but its start is set down that much earlier.
    const early = Math.max(0, Math.min(0.06, (on.context.outputLatency || 0) - SEEN)), long = backIn(angle) - early, purr = play(on, "whirr", at, 0, 20_000, true);
    play(on, oneOf("release", 2), at, any(0.82, 1));
    const { gain } = purr.gain;
    gain.setValueAtTime(0, at + 0.004);
    gain.linearRampToValueAtTime(any(0.92, 1.05), at + 0.045);
    gain.setValueAtTime(1, at + long - 0.012);
    gain.linearRampToValueAtTime(0, at + long + 0.006);
    purr.source.stop(at + long + 0.02);
    for (const click of clicksAt(angle)) {
      play(on, oneOf("pulse", 4), at + click - early, any(0.88, 1.08));
      play(on, oneOf("shut", 2), at + click - early + 0.061, any(0.8, 1.1));
    }
    play(on, oneOf("home", 2), at + long, any(0.88, 1) * Math.min(1, 0.7 + angle / 500));
  }

  function catches() {
    const on = may();
    if (on) play(on, oneOf("catch", 2), on.context.currentTime, any(0.75, 1));
  }
  return {
    near,
    wake,
    rests,
    touch() {
      const on = now(), from = performance.now();
      if (!on || on.context.state === "running") return catches();
      // The first time, the sound card has to be opened. Better a little late than not at all.
      onceRuns(on, () => performance.now() - from < LATE_MS && catches());
    },
    heard(one) {
      const card = now();
      if (one.what === "lets-go" && card && card.context.state !== "running" && !quiet() && wanted()) {
        // On a phone the page may be heard only once the finger has gone up. The sound card then needs a moment, and the wheel has run on meanwhile.
        const from = performance.now();
        return onceRuns(card, () => {
          const left = one.from - ((performance.now() - from) / 1000) * 300, on = may();
          if (on && left > 20) runsBack(on, left, on.context.currentTime + 0.005);
        });
      }
      const on = may();
      if (!on) return;
      const at = on.context.currentTime + AHEAD + one.after;
      if (one.what === "tooth") {
        // A slow hand hears each tooth softly, a quick one louder and brighter.
        const quick = Math.min(1, one.speed / 720), loud = (0.4 + 0.6 * quick ** 0.7) * (one.faint ? 0.42 : 1) * any(0.86, 1.1);
        play(on, oneOf("tick", 6), at, loud, (2_600 + 13_500 * quick) * (one.faint ? 0.5 : 1));
      } else if (one.what === "stop") play(on, oneOf("stop", 2), at, 0.5 + 0.5 * Math.min(1, one.speed / 500), 4_000 + 9_000 * Math.min(1, one.speed / 500));
      else if (one.what === "lets-go") {
        fade(brush, 0);
        fade(purrs, 0);
        runsBack(on, one.from, at - AHEAD);
      }
    },
    goes(speed) {
      const on = may();
      if (!on) return;
      if (speed !== 0 && !brush) [brush, purrs] = [loop(on, "brush"), loop(on, "whirr")];
      fade(brush, Math.min(1.4, Math.abs(speed) / 420), 0.03);
      fade(purrs, speed < -15 ? Math.min(0.8, -speed / 320) : 0, 0.02); // Eased back by hand, the governor turns with it.
    },
    hush,
    dispose() {
      over = true;
      window.clearTimeout(sleeps);
      if (!call.calling()) call.heard(null);
      sleep();
    },
  };
}
