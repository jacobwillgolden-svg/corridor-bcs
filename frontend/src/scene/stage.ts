/** Puts the hall on the page in depth, and moves the camera and the receiver. The pictures are the ones the page has already: the telephone, the tube and the
 *  marble are cut out of them once, so that they can move by themselves, and small patches (tools/depth_pictures.py) show what was behind them. Without
 *  this file, or before it has come, the hall is one flat picture, and the call works just the same. */

import { between, EDGE, laid, lifted, onMarble, seated, seen, upright, type Eye, type Seen } from "./camera";
import { isStillNow, move, stop, watch, type Mover } from "./frame";
import type { Dial } from "../hall/dial/dial";
import { onceFree } from "../ui/room";
import { tell } from "./moments";
import places from "./places.json";
import { CURVES, inCss, LENGTHS, MATERIALS, Spring } from "./time";

const FILES = import.meta.glob<string>("./pictures/*.webp", { query: "?no-inline", import: "default", eager: true });
const AT = places.at as unknown as Record<string, readonly [number, number, number, number]>;
const PHONES = "(max-width: 899px)";
const SIDEWAYS = "(max-width: 899px) and (max-height: 500px) and (orientation: landscape)";
const CUT = 660; // Where a phone's file of the call's picture begins, as PHONE.from in hall/crop.ts.
const SHEETS = { wide: { width: 1920, height: 1080 }, tall: { width: 720, height: 1226 } };

/** How far the camera goes after the cursor and the page, in pixels at the front edge. Small: it's a glance, not a ride. */
const GLANCE = { x: 15, y: 7 };
const LANDS = 320; // Milliseconds from when a note is let go until it lies there, as its spring has it.
const HANDED = 0.19; // As far along the camera's way the call's picture has taken over.
const HOVERS = 0.16; // The receiver is off already, and the counter isn't here yet.

/** Between two cuts. A tap, and a call that begins, go first. (Not the one of ui/room.ts: that would add to what a call has to wait for.) */
const breather = () => new Promise<void>((done) => (window.requestIdleCallback ? window.requestIdleCallback(() => done(), { timeout: 400 }) : void setTimeout(done, 30)));

async function loaded(name: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.src = FILES[`./pictures/${name}.webp`];
  await image.decode();
  return image;
}
function lay(one: HTMLElement, name: string) {
  const [left, top, width, height] = AT[name];
  Object.assign(one.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
  one.dataset.piece = name;
  return one;
}
const patch = async (name: string) => lay(await loaded(name), name);

/** Cuts a thing out of a picture that the page has, as sharp as the picture is. It ends as a picture and not as a canvas: Safari's engine loses what is on a
 *  canvas once its layers change, and then the telephone has no shoulders. The server's rules let `blob:` in. */
async function cut(shown: HTMLImageElement, wide: number, from: number, name: string): Promise<HTMLElement> {
  // The file that the page chose, but by itself: beside `sizes` a browser gives a picture's size as the page shows it, and not as it is.
  const picture = Object.assign(new Image(), { src: shown.currentSrc });
  await picture.decode();
  const mask = await loaded(name), k = picture.naturalWidth / wide, [left, top, width, height] = AT[name];
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [Math.round(width * k), Math.round(height * k)];
  const to = canvas.getContext("2d")!;
  to.imageSmoothingQuality = "high";
  to.drawImage(mask, 0, 0, canvas.width, canvas.height);
  to.globalCompositeOperation = "source-in";
  to.drawImage(picture, (left - from) * k, top * k, width * k, height * k, 0, 0, canvas.width, canvas.height);
  const cutOut = await new Promise<Blob | null>((done) => canvas.toBlob(done));
  canvas.width = canvas.height = 0; // Safari keeps its memory otherwise.
  if (!cutOut) throw new Error(`${name} can't be cut out.`);
  const image = new Image();
  image.src = URL.createObjectURL(cutOut);
  await image.decode();
  return lay(image, name);
}

/** Marks for the styles. Not classes: the page writes those anew. */
function flag(one: HTMLElement, name: string, on: boolean) {
  if (on !== name in one.dataset) on ? (one.dataset[name] = "") : delete one.dataset[name];
}

type Pieces = { receiver?: HTMLElement; cord?: HTMLElement };

/** `here`: the call's own picture is. */
type Now = { onCall: boolean; here: boolean; calm: boolean };
export type Stage = {
  set: (now: Now) => void;
  dispose: () => void;
};

export function stage(hall: HTMLElement): Stage {
  const find = <E extends HTMLElement>(what: string) => hall.querySelector<E>(what);
  const phones = window.matchMedia(PHONES), sideways = window.matchMedia(SIDEWAYS), fine = window.matchMedia("(pointer: fine)");
  const view = find(".first-view")!, far = find(".far")!, near = find(".near")!;
  const lead = new Spring(0, MATERIALS.lead), camera = new Spring(0, MATERIALS.camera), hand = new Spring(0, MATERIALS.hand), push = new Spring(0, MATERIALS.wood);
  const [x, y, scroll] = [new Spring(0, MATERIALS.glance), new Spring(0, MATERIALS.glance), new Spring(0, { response: 0.3, damping: 1 })];
  let now: Now = { onCall: false, here: false, calm: false };
  const hero = hall.closest<HTMLElement>(".hero");
  inCss(hero ?? hall);
  let kind: "wide" | "tall" | null = null; // The first screen's picture that is in pieces.
  let first: Pieces = {}, call: Pieces = {};
  let dressing = 0;
  let gone = false;
  let called = false; // The call's picture is in pieces.
  let off = false; // The receiver has left its cradle.
  let dial: Dial | null = null; // The telephone's, once it can be turned.
  let dials = false; // It turns by itself for the call that begins, and the receiver waits for it.

  const was = new WeakMap<Element, string>();
  const set = (one: HTMLElement | null | undefined, name: "transform" | "opacity" | "visibility", value: string) => {
    if (!one || was.get(one)?.includes(`${name}=${value};`)) return;
    was.set(one, `${(was.get(one) ?? "").replace(new RegExp(`${name}=[^;]*;`), "")}${name}=${value};`);
    one.style[name] = value;
  };

  // Kept, since asking for them in a frame would have the page laid out anew in the middle of it.
  let [w, h, tall, lies] = [hall.clientWidth, hall.clientHeight, phones.matches, sideways.matches];
  let sheets: HTMLElement[] = [];
  const [shown, inside] = [find(".hall-call"), find(".call-view")], depths = ["hall", "counter", "phone", "globe", "till", "card", "tube"].map((what) => find(`[data-depth="${what}"]`));
  const measure = () => {
    [w, h, tall, lies] = [hall.clientWidth, hall.clientHeight, phones.matches, sideways.matches];
    draw();
  };

  /** Where the first screen's picture lies in the window: it covers it, as `.hall .first` in first.css. */
  const sheet = () => {
    const { width, height } = SHEETS[tall ? "tall" : "wide"];
    const scale = Math.max(w / width, h / height);
    return { scale, left: (w - width * scale) * 0.72, top: h - height * scale };
  };
  const calls = () => {
    const read = (name: string) => parseFloat(hall.style.getPropertyValue(name)) || 0, scale = read("--scale") || 1;
    return { scale, left: read("--x"), top: read("--ends") - 1080 * scale };
  };

  const draw = () => {
    const which = tall ? "tall" : "wide", one = sheet(), eye: Eye = { x: x.value * GLANCE.x, y: y.value * GLANCE.y, push: push.value };
    const share = Math.max(0, Math.min(1, camera.value)), turns = share > 0.001 && share < 0.999;
    const own = seen(which, one.scale, one.left, one.top);
    let at = own, covers = false, least = 0;
    flag(hall, "travels", turns);
    flag(hall, "rides", turns && share < 0.93);
    if (share > 0 && inside) {
      const two = calls(), there: Seen = seen("call", two.scale, two.left, two.top);
      const flat = lies;
      at = flat ? own : between(own, there, share);
      least = flat ? 0 : between(own, there, HANDED).size;
      set(inside, "transform", flat || share === 1 ? "none" : laid(there, at));
      const size = at.size / there.size, left = at.x - (there.x - two.left) * size, right = left + 1920 * two.scale * size;
      covers = share === 1 || (at.y - (there.y - two.top) * size <= 0 && left <= 0 && right >= w);
    }
    // One picture takes over from the other while both have the telephone and its receiver on the same spot. That's early on, or the edges of the first
    // would come into sight.
    const over = Math.max(0, Math.min(1, (share - 0.02) / (HANDED - 0.02))), soft = over * over * (3 - 2 * over);
    set(shown, "visibility", share > 0.001 ? "visible" : "hidden");
    set(shown, "opacity", soft.toFixed(3));
    set(view, "visibility", soft === 1 && covers ? "hidden" : "visible");
    // Where the first is seen above the call's picture, on a phone, it doesn't get any smaller after that, or it would end inside the window.
    set(view, "transform", share > 0 ? laid(own, { ...at, size: Math.max(at.size, least) }) : "none");

    if (!(soft === 1 && covers) && kind) {
      const room = 1 + 0.012, page = scroll.value;
      // As the camera goes back from the telephone, the hall far behind it hardly gets smaller. `back`: by how much it is made larger again.
      const shift = (much: number, sinks: number, back = 1) => {
        const size = room * back, [px, py] = [own.x * (1 - back), own.y * (1 - back)];
        return `translate3d(${(px - eye.x * much - w * (room - 1) * 0.72).toFixed(2)}px, ${(py + eye.y * much + page * sinks - h * (room - 1) * 0.8).toFixed(2)}px, 0) scale(${size.toFixed(5)})`;
      };
      set(far, "transform", shift(0.22, 0.13, own.size / Math.max(at.size, least)));
      set(near, "transform", shift(0.85, 0.06));
      for (const part of sheets) set(part, "transform", `translate(${one.left.toFixed(2)}px, ${one.top.toFixed(2)}px) scale(${one.scale.toFixed(5)})`);
      const { receiver, cord } = lifted(kind, kind, hand.value);
      set(first.receiver, "transform", seated(receiver, AT[`${kind}-receiver`]));
      set(first.cord, "transform", seated(cord, AT[`${kind}-cord`]));
    }
    if (soft > 0 && called) {
      [upright("hall", eye), onMarble(eye), upright("phone", eye), upright("globe", eye), upright("till", eye), onMarble(eye), upright("tube", eye)].forEach((matrix, i) => set(depths[i], "transform", matrix));
      const { receiver, cord } = lifted("call", kind ?? which, hand.value);
      set(call.receiver, "transform", seated(receiver, AT["call-receiver"]));
      set(call.cord, "transform", seated(cord, AT["call-cord"]));
    }
  };

  const mover: Mover = {
    step(seconds) {
      let moves = lead.step(seconds, 0.0004);
      camera.target = lead.value; // It sets off gently.
      for (const spring of [camera, push, x, y, scroll]) moves = spring.step(seconds, 0.0004) || moves;
      moves = hand.step(seconds) || moves;
      if (hand.target === 0 && hand.value <= 0) {
        // It lands on its cradle, and that's hard: it gives a little, once.
        if (off) tell("receiver-on", 0, Math.min(1, -hand.speed / 2));
        off = false;
        hand.value = 0;
        hand.speed = hand.speed < -0.9 ? -hand.speed * 0.16 : 0;
      }
      if (!off && hand.value >= 0.02 && hand.target > 0) {
        off = true;
        tell("receiver-off", 0, 0.5);
      }
      draw();
      return moves;
    },
    rest() {
      [x.target, y.target] = [x.value, y.value]; // A glance stops where it is.
      lead.rest();
      camera.target = lead.target;
      for (const spring of [camera, hand, push, x, y, scroll]) spring.rest();
      off = hand.value > 0;
      draw();
    },
  };
  const go = () => move(mover);

  /** Takes the first screen's picture apart. One piece after another, so that nothing waits for it. */
  const dressFirst = async () => {
    const picture = find<HTMLImageElement>(".first"), which = phones.matches ? "tall" : "wide", turn = ++dressing;
    if (kind === which || !picture) return;
    kind = null;
    for (const one of sheets.splice(0)) {
      for (const piece of one.querySelectorAll<HTMLImageElement>('[src^="blob:"]')) URL.revokeObjectURL(piece.src);
      one.remove();
    }
    first = {};
    // In a window that somebody makes wider, the picture for the other width may still be on its way.
    const { width, height } = SHEETS[which];
    if (!picture.complete || !(Math.abs(picture.naturalWidth / picture.naturalHeight - width / height) < 0.02)) return void picture.addEventListener("load", () => void dressFirst().catch(warn), { once: true });
    await picture.decode();
    const made: HTMLElement[] = [];
    for (const name of ["near", "cord", "prongs"]) {
      made.push(await cut(picture, width, 0, `${which}-${name}`));
      await breather();
    }
    const [behind, receiver] = [await patch(`${which}-behind`), await patch(`${which}-receiver`)];
    if (gone || turn !== dressing) return;
    const box = (...inside: HTMLElement[]) => {
      const one = Object.assign(document.createElement("div"), { className: "sheet" });
      one.append(...inside);
      sheets.push(one);
      return one;
    };
    const [body, cord, prongs] = made;
    [first, kind] = [{ receiver, cord }, which];
    far.append(box(behind));
    near.append(box(body, cord, receiver, prongs));
    draw(); // Exactly over what was there.
    if (dial) void dial.over(which, body).catch(warnDial);
    else getDial();
  };

  const dressCall = async () => {
    const picture = find<HTMLImageElement>('[data-depth="hall"] .hall-layer'), counter = find(".marble"), phone = find('[data-depth="phone"]'), tube = find(".glass");
    if (called || !picture?.naturalWidth || !counter || !phone || !tube) return;
    called = true;
    try {
      await picture.decode();
      const small = picture.naturalWidth < 1200, wide = small ? 1220 : 1920, from = small ? CUT : 0;
      const pieces: HTMLElement[] = [];
      for (const name of ["near", "cord", "beside"]) {
        pieces.push(await cut(picture, wide, from, `call-${name}`));
        await breather();
      }
      const [behind, under, receiver] = [await patch("call-behind"), await patch("call-marble"), await patch("call-receiver")];
      if (gone) return;
      const [body, cord, glass] = pieces, strip = Object.assign(document.createElement("div"), { className: "strip" });
      const again = picture.closest("picture")!.cloneNode(true) as HTMLElement;
      again.querySelector("img")!.style.top = `${-EDGE}px`;
      strip.append(again);
      for (const [host, ...inside] of [[find(".behind")!, behind], [counter, strip, under], [phone, cord, body, receiver], [tube, glass]] as HTMLElement[][]) host.replaceChildren(...inside);
      call = { receiver, cord };
      void dial?.over("call", body).catch(warnDial);
      flag(hall, "deep", true);
      go();
    } catch (cause) {
      called = false;
      throw cause;
    }
  };
  const warnDial = (cause: unknown) => console.warn("The dial can't be turned.", cause);
  /** The dial comes after all that the first screen needs, and never while a weak line has a call on it. */
  let asksDial = () => {};
  const getDial = () => {
    asksDial();
    asksDial = onceFree(() => void import("../hall/dial/dial").then((found) => {
      if (gone || dial) return;
      dial = found.dial();
      const first = find(`[data-piece="${kind}-near"]`), again = find('[data-piece="call-near"]');
      return Promise.all([kind && first && dial.over(kind, first), again && dial.over("call", again)]);
    }).catch(warnDial));
  };
  /** How far off its cradle the receiver has to be. */
  const reaches = () => (now.onCall && !dials ? (now.here ? 1 : HOVERS) : 0);
  /** The shade behind the words is another one during a call, and the words of the first screen are new when it comes back. Neither may jump. */
  let shade = "";
  const words = (onCall: boolean) => {
    const over = hero?.querySelector<HTMLElement>(".hero-shade");
    if (over && shade && !isStillNow()) {
      const old = Object.assign(over.cloneNode() as HTMLElement, { ariaHidden: "true" });
      old.style.background = shade;
      over.after(old);
      const goes = () => old.remove();
      old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: LENGTHS.slow, easing: CURVES.fade }).finished.then(goes, goes);
    }
    if (over) shade = getComputedStyle(over).backgroundImage;
    if (!onCall && !isStillNow()) hero?.querySelector(".hero-copy")?.animate([{ opacity: 0, transform: "translateY(10px)" }, {}], { duration: LENGTHS.move, delay: LENGTHS.quick, easing: CURVES.out, fill: "backwards" });
  };
  const warn = (cause: unknown) => console.warn("The hall stays flat.", cause);

  const away = new AbortController(), listen = { passive: true, signal: away.signal };
  window.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse" || !fine.matches || tall || now.calm || isStillNow()) return;
    x.target = (event.clientX / window.innerWidth - 0.5) * 2;
    y.target = (0.5 - event.clientY / window.innerHeight) * 2;
    go();
  }, listen);
  document.documentElement.addEventListener("pointerleave", () => {
    if (isStillNow()) return;
    x.target = y.target = 0;
    go();
  }, listen);
  window.addEventListener("scroll", () => {
    scroll.target = now.onCall ? 0 : Math.min(window.scrollY, window.innerHeight * 1.1);
    if (!now.onCall) go();
  }, listen);
  const sized = new ResizeObserver(measure);
  sized.observe(hall);
  window.addEventListener("resize", () => {
    shade = getComputedStyle(hero?.querySelector(".hero-shade") ?? hall).backgroundImage;
  }, listen);
  phones.addEventListener("change", () => void dressFirst().catch(warn), listen);

  flag(hall, "scened", true);
  const unwatch = watch(hall, (on) => flag(hall, "asleep", !on), (on) => flag(hall, "moves", on));
  const lands = (event: TransitionEvent) => {
    const sun = event.target as HTMLElement;
    if (event.propertyName !== "opacity" || !sun.classList?.contains("sun") || !sun.classList.contains("here")) return;
    tell("light-lands", [...hall.querySelectorAll(".sun")].indexOf(sun), 0.2);
  };
  hall.addEventListener("transitionend", lands, listen);
  hall.addEventListener("animationstart", (event) => {
    if (event.animationName !== "dealt") return;
    const n = [...hall.querySelectorAll(".dealt > picture > .piece, .dealt > canvas")].indexOf(event.target as HTMLElement);
    window.setTimeout(tell, LANDS, "note-dealt", n, 0.3);
  }, listen);
  void dressFirst().catch(warn);
  shade = getComputedStyle(hero?.querySelector(".hero-shade") ?? hall).backgroundImage;
  draw();

  return {
    set(next) {
      const before = now;
      now = next;
      if (next.here) void dressCall().catch(warn);
      lead.target = push.target = next.onCall && next.here ? 1 : 0;
      if (next.onCall !== before.onCall) {
        // It answers the tap at once: with one short digit, and then the receiver goes up. The call itself waits for neither.
        const lifts = () => {
          dials = false;
          if (!now.onCall || gone) return;
          hand.target = reaches();
          hand.speed = Math.max(hand.speed, 1.2);
          go();
        };
        dials = next.onCall && !!dial?.short(lifts);
        if (next.onCall && !dials) hand.speed = Math.max(hand.speed, 1.2);
        scroll.target = 0;
        words(next.onCall);
      }
      hand.target = reaches();
      go();
    },
    dispose() {
      gone = true;
      stop(mover);
      asksDial();
      dial?.dispose();
      away.abort();
      unwatch();
      for (const name of ["scened", "deep", "travels", "rides", "moves", "asleep"]) flag(hall, name, false);
      for (const one of [view, far, near, find(".hall-call"), find(".call-view")]) one?.removeAttribute("style");
      for (const one of hall.querySelectorAll<HTMLImageElement>('[src^="blob:"]')) URL.revokeObjectURL(one.src);
      for (const one of sheets) one.remove();
      sized.disconnect();
    },
  };
}
