/** What the telephone sounds like: its dial, its bell and its cradle. Small pieces of real recordings out of one file (design/sounds.md), put together as it's
 *  turned: the rasp of the ratchet swells and fades with the hand, and the way back is set down on the sound card's own clock at the moment of letting go, so
 *  that its clicks come evenly however busy the page is. */
import address from "./dial.mp3?no-inline";
import { once } from "../../scene/moments";
import { isStill } from "../../ui/motion";
import { quiet as call, type Bell } from "./quiet";
import places from "./sounds.json";
import { backIn, clicksAt, type Heard } from "./turn";

type Name = keyof typeof places.at;
type Card = { context: AudioContext; out: GainNode };
type Loop = { gain: GainNode; source: AudioBufferSourceNode; dull: BiquadFilterNode | null };
const AT = places.at as unknown as Record<Name, [from: number, lasts: number]>;
const LOUD = 0.56;
const AHEAD = 0.012; // Seconds. What is heard in a frame is spread over the next one, or it would come in heaps.
const SEEN = 0.012; // Seconds until a frame is seen.
const SLEEPS_MS = 2_000, LATE_MS = 250;
// Where the blow is in a piece, in seconds. A click brings its own purr with it, until the next one.
const [STOP, CLICK, HOME] = [0.045, 0.015, 0.006];
const FULL = 350; // Degrees a second, as a quick hand winds it: how the rasp was recorded.
const RINGS = 1.66; // Seconds until the third ring is over, and only its gong is left.
const PICKS_UP = 0.03; // His voice needs that long to begin.
const LATEST_MS = 2_000; // However late the sound card wakes, the call doesn't wait any longer.
const WHISPER = 0.2;
const LANDS_MS = 900; // By then the receiver is down, also where nobody sees it.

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

  let bell: (Loop & { on: AudioContext }) | null = null, rings = -Infinity, answer = () => {}, lands = () => {};
  const telephone: Bell = {
    rings() {
      const one = now();
      if (!one || !buffer || over || document.hidden || !wanted() || isStill()) return null;
      const { context } = one;
      rings = performance.now() + LATEST_MS;
      return new Promise((done) => {
        const strikes = () => {
          if (context.state !== "running" || bell || performance.now() > rings) return;
          context.removeEventListener("statechange", strikes);
          rings = performance.now() + RINGS * 1000;
          bell = { ...alone(context, "ring"), on: context };
          window.clearTimeout(latest);
          latest = window.setTimeout(answer, (RINGS - PICKS_UP) * 1000);
        };
        let latest = window.setTimeout(() => answer(), LATEST_MS);
        answer = () => {
          window.clearTimeout(latest);
          context.removeEventListener("statechange", strikes);
          rings = -Infinity;
          done();
        };
        context.addEventListener("statechange", strikes);
        strikes();
      });
    },
    fades(listens) {
      if (!bell) return;
      const { on, gain, source } = bell, at = on.currentTime;
      gain.gain.setTargetAtTime(listens ? 0 : LOUD * WHISPER, at, 0.03);
      if (listens) source.stop(at + 0.2);
    },
    /** It sounds as it's seen to land. */
    lands() {
      if (!buffer || over || !wanted() || isStill()) return;
      lands = once("receiver-on", 0, LANDS_MS, () => {
        if (document.hidden || call.calling()) return;
        wake();
        rests();
        if (own) bell = { ...alone(own.context, "down"), on: own.context };
      });
    },
    silent() {
      lands();
      answer();
      if (!bell) return;
      const { on, gain, source } = bell, at = on.currentTime;
      bell = null;
      gain.gain.cancelScheduledValues(at);
      gain.gain.setTargetAtTime(0, at, 0.006);
      source.stop(at + 0.04);
    },
  };
  /** Beside the dial's own way out, which is shut whenever he begins to speak. */
  function alone(context: AudioContext, name: "ring" | "down"): Loop {
    const gain = context.createGain(), source = context.createBufferSource(), [from, lasts] = AT[name];
    gain.gain.value = LOUD;
    source.buffer = buffer;
    source.connect(gain).connect(context.destination);
    source.start(0, from + shift, lasts);
    source.onended = () => bell?.source === source && (bell = null);
    return { gain, source, dull: null };
  }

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
      if (!over) call.heard(sleep, telephone);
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
    return one?.context.state === "running" && buffer && !over && !document.hidden && wanted() && !quiet() && performance.now() > rings ? one : null; // While it rings, the bell is heard alone.
  }
  /** Never the same one twice in a row. */
  const oneOf = (name: string, many: number) => {
    let at = 1 + Math.floor(Math.random() * many);
    if (at === last.get(name)) at = (at % many) + 1;
    last.set(name, at);
    return `${name}-${at}` as Name;
  };
  function play({ context, out }: Card, name: Name, at: number, loud = 1, { bright = 20_000, loops = false, skips = 0, even = false } = {}): Loop {
    const source = context.createBufferSource(), gain = context.createGain(), [from, lasts] = AT[name];
    source.buffer = buffer;
    source.playbackRate.value = loops || even ? 1 : any(0.97, 1.03);
    gain.gain.value = loud;
    let to: AudioNode = gain, dull: BiquadFilterNode | null = null;
    if (bright < 16_000) {
      dull = context.createBiquadFilter();
      [dull.type, dull.frequency.value, dull.Q.value] = ["lowpass", bright, 0.4];
      to = dull;
      dull.connect(gain);
    }
    source.connect(to);
    gain.connect(out);
    if (loops) {
      [source.loop, source.loopStart, source.loopEnd] = [true, from + shift, from + shift + lasts];
      source.start(at, from + shift + Math.random() * lasts);
    } else source.start(at, from + shift + skips, lasts - skips);
    later.add(source);
    source.onended = () => later.delete(source);
    return { source, gain, dull };
  }
  const loop = (one: Card, name: Name, bright?: number) => play(one, name, one.context.currentTime, 0, { loops: true, bright });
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

  /** To the stop by itself: the rasp, a little louder to its end, and there the blow. */
  function winds(on: Card, at: number, lasts: number) {
    const rasp = play(on, "brush", at, 0, { loops: true }), { gain } = rasp.gain, hits = at + lasts;
    gain.setValueAtTime(0, at);
    gain.linearRampToValueAtTime(0.75, at + 0.04);
    gain.linearRampToValueAtTime(1, hits - STOP);
    gain.linearRampToValueAtTime(0, hits - STOP + 0.03);
    rasp.source.stop(hits);
    play(on, oneOf("stop", 4), hits - STOP, any(0.85, 1), { even: true });
  }

  /** The whole way back at once: the spring takes the wheel, the governor purrs, a click for each number, and the knock at the end. */
  function runsBack(on: Card, angle: number, at: number) {
    // What the sound card takes to be heard is known, and so is the way back: all but its start is set down that much earlier.
    const early = Math.max(0, Math.min(0.06, (on.context.outputLatency || 0) - SEEN)), long = backIn(angle) - early;
    const clicks = clicksAt(angle).map((one) => Math.max(0, one - early - CLICK)), alone = Math.min(clicks[0] ?? Infinity, long - HOME);
    play(on, oneOf("release", 4), at, any(0.82, 1));
    if (alone > 0.05) {
      const purr = play(on, "whirr", at, 0, { loops: true }), { gain } = purr.gain;
      gain.setValueAtTime(0, at + 0.04);
      gain.linearRampToValueAtTime(1, at + 0.05);
      gain.setValueAtTime(1, at + alone);
      gain.linearRampToValueAtTime(0, at + alone + 0.01);
      purr.source.stop(at + alone + 0.02);
    }
    for (const click of clicks) play(on, oneOf("pulse", 10), at + click, any(0.92, 1.06), { even: true });
    play(on, oneOf("home", 4), at + long - HOME, any(0.88, 1) * Math.min(1, 0.7 + angle / 500), { even: true });
  }

  function catches() {
    const on = may();
    if (on) play(on, oneOf("catch", 4), on.context.currentTime, any(0.75, 1));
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
      if (one.what === "winds") winds(on, at, one.lasts);
      else if (one.what === "stop") {
        const hard = Math.min(1, one.speed / 500);
        if (!one.itself) play(on, oneOf("stop", 4), at, 0.35 + 0.65 * hard, { bright: 4_000 + 9_000 * hard, skips: STOP - 0.005 });
      }
      else if (one.what === "lets-go") {
        fade(brush, 0);
        fade(purrs, 0);
        runsBack(on, one.from, at - AHEAD);
      }
    },
    goes(speed) {
      const on = may();
      if (!on) return;
      if (speed !== 0 && !brush) [brush, purrs] = [loop(on, "brush", 1_500), loop(on, "whirr")];
      // A slow hand lets the ratchet rasp softly, lower and duller, a quick one as it was recorded.
      const quick = Math.min(1.3, Math.abs(speed) / FULL), soon = on.context.currentTime;
      fade(brush, quick ** 0.7, 0.03);
      brush?.source.playbackRate.setTargetAtTime(0.7 + 0.3 * quick, soon, 0.05);
      brush?.dull?.frequency.setTargetAtTime(1_500 + 12_000 * quick, soon, 0.05);
      fade(purrs, speed < -15 ? Math.min(0.8, -speed / 320) : 0, 0.02); // Eased back by hand, the governor turns with it.
    },
    hush,
    dispose() {
      over = true;
      window.clearTimeout(sleeps);
      telephone.silent();
      if (!call.calling()) call.heard(null);
      sleep();
    },
  };
}
