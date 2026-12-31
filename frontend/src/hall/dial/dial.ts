/** The telephone's dial, turned by hand. The page's own picture stays as it is: over the brass of the dial lies a canvas, and on that the holes travel, while
 *  the numbers under them, the light on the brass and the finger stop stay where they are. What a hole does to the picture was measured from renders of the
 *  same telephone (dial.json and the three pictures: wide, tall and the call's). It's one dial, however many pictures show it. */
import { tell } from "../../scene/moments";
import { isStill } from "../../ui/motion";
import views from "./dial.json";
import { quiet } from "./quiet";
import { dialSound } from "./sound";
import { FIRST, HOLES, STEP, travel, Turn } from "./turn";

const FILES = import.meta.glob<string>("./*.webp", { query: "?no-inline", import: "default", eager: true });
export type View = "wide" | "tall" | "call";

const RING = 0.222; // From the middle of the dial to the middle of a hole, in the measure of dial.json.
const HALF = 0.058;
const REACH = 0.056; // So far a hole changes the brass around it.
const [INNER, OUTER, SOFT] = [0.163, 0.281, 0.004];
const HAND = { inner: 0.13, outer: 0.3 }, FINGER = { inner: 0.08, outer: 0.36 };
const TAP_MS = 260;
const LIT = 0.17, GLOW = 0.009; // The hole that the cursor is over, and how softly its light ends.
const LONGEST = 0.05;

const angleOf = (x: number, y: number) => (Math.atan2(y, x) * 180) / Math.PI;
const wrapped = (degrees: number) => ((((degrees + 180) % 360) + 360) % 360) - 180;

type Face = { canvas: HTMLCanvasElement; hit: HTMLElement; draw: (angle: number, lit: number[]) => void; onDial: (event: PointerEvent) => [x: number, y: number] };

async function face(view: View): Promise<Face> {
  const { at, size, plane: p, hole: N, stop } = views[view];
  const image = new Image();
  image.src = FILES[`./${view}.webp`]!;
  await image.decode();
  const [w, h] = size as [number, number], sheet = Object.assign(document.createElement("canvas"), { width: image.naturalWidth, height: image.naturalHeight });
  const from = sheet.getContext("2d", { willReadFrequently: true })!;
  from.drawImage(image, 0, 0);
  const part = (x: number, y: number, width: number, height: number) => from.getImageData(x, y, width, height).data;
  const whole = part(0, 0, w, h), plate = part(w, 0, w, h), brass = part(0, h, N, N), seen = part(N, h, N, N), shine = part(2 * N, h, N, N);
  const [sx, sy, sw, sh] = stop as [number, number, number, number], dims = part(3 * N, h, sw, sh), adds = part(3 * N + sw, h, sw, sh);
  sheet.width = sheet.height = 0;

  // Where each pixel lies on the dial itself, which leans back and is seen from one side.
  const [a, b, c, d, e, f, g, i, k] = p as number[] as [number, number, number, number, number, number, number, number, number];
  const det = a * (e * k - f * i) - b * (d * k - f * g) + c * (d * i - e * g);
  const back = [e * k - f * i, c * i - b * k, b * f - c * e, f * g - d * k, a * k - c * g, c * d - a * f, d * i - e * g, b * g - a * i, a * e - b * d].map((one) => one / det);
  const onPlane = (x: number, y: number): [number, number] => {
    const z = back[6]! * x + back[7]! * y + back[8]!;
    return [(back[0]! * x + back[1]! * y + back[2]!) / z, (back[3]! * x + back[4]! * y + back[5]!) / z];
  };
  const inPicture = (x: number, y: number): [number, number] => {
    const z = g * x + i * y + k;
    return [(a * x + b * y + c) / z, (d * x + e * y + f) / z];
  };
  const px = new Float32Array(w * h), py = new Float32Array(w * h), ground = new ImageData(w, h), shown = new ImageData(w, h);
  const stopped = (data: Uint8ClampedArray, x: number, y: number) => {
    if (x < sx || y < sy || x >= sx + sw || y >= sy + sh) return;
    const at = 4 * ((y - sy) * sw + x - sx), to = 4 * (y * w + x);
    for (let j = 0; j < 3; j++) data[to + j] = (data[to + j]! * dims[at + j]!) / 255 + (dims[at]! > 251 ? 0 : adds[at + j]!);
  };
  for (let y = 0, n = 0; y < h; y++)
    for (let x = 0; x < w; x++, n++) {
      const [X, Y] = onPlane(x + 0.5, y + 0.5), r = Math.hypot(X, Y);
      [px[n], py[n]] = [X, Y];
      for (let j = 0; j < 3; j++) ground.data[4 * n + j] = whole[4 * n + j]!;
      ground.data[4 * n + 3] = 255 * Math.max(0, Math.min(1, (r - INNER) / SOFT, (OUTER - r) / SOFT));
      stopped(ground.data, x, y);
    }

  const canvas = Object.assign(document.createElement("canvas"), { width: w, height: h, className: "dial-turns" });
  const hit = Object.assign(document.createElement("div"), { className: "dial-hand" });
  for (const one of [canvas, hit]) {
    const [left, top, width, height] = at as [number, number, number, number];
    Object.assign(one.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
  }
  const to = canvas.getContext("2d")!;
  const cells = (N - 1) / (2 * HALF);
  return {
    canvas,
    hit,
    onDial(event) {
      const box = canvas.getBoundingClientRect();
      return onPlane(((event.clientX - box.left) / box.width) * w, ((event.clientY - box.top) / box.height) * h);
    },
    draw(angle, lit) {
      const data = shown.data;
      data.set(ground.data);
      for (let hole = 0; hole < HOLES; hole++) {
        const way = ((FIRST + STEP * hole - angle) * Math.PI) / 180, mx = RING * Math.cos(way), my = RING * Math.sin(way), bright = LIT * (lit[hole] ?? 0);
        const corners = [inPicture(mx - REACH, my - REACH), inPicture(mx + REACH, my - REACH), inPicture(mx + REACH, my + REACH), inPicture(mx - REACH, my + REACH)];
        const x0 = Math.max(0, Math.floor(Math.min(...corners.map((one) => one[0])))), x1 = Math.min(w, Math.ceil(Math.max(...corners.map((one) => one[0]))));
        const y0 = Math.max(0, Math.floor(Math.min(...corners.map((one) => one[1])))), y1 = Math.min(h, Math.ceil(Math.max(...corners.map((one) => one[1]))));
        for (let y = y0; y < y1; y++)
          for (let x = x0, n = y * w + x0; x < x1; x++, n++) {
            const ux = px[n]! - mx, uy = py[n]! - my;
            const far = ux * ux + uy * uy;
            if (far >= REACH * REACH) continue;
            const more = 1 + bright * Math.min(1, (REACH - Math.sqrt(far)) / GLOW);
            const gx = (ux + HALF) * cells, gy = (uy + HALF) * cells, ix = gx | 0, iy = gy | 0, fx = gx - ix, fy = gy - iy, m = 4 * n, q = 4 * (iy * N + ix), r = q + 4 * N;
            const s0 = (1 - fx) * (1 - fy), s1 = fx * (1 - fy), s2 = (1 - fx) * fy, s3 = fx * fy;
            for (let j = 0; j < 3; j++) {
              const of = (one: Uint8ClampedArray) => one[q + j]! * s0 + one[q + 4 + j]! * s1 + one[r + j]! * s2 + one[r + 4 + j]! * s3;
              data[m + j] = ((of(brass) * whole[m + j]! + 2 * of(seen) * plate[m + j]!) / 255 + of(shine) - 127.5) * more;
            }
            stopped(data, x, y);
          }
      }
      to.putImageData(shown, 0, 0);
    },
  };
}

export type Dial = {
  /** Lays the dial over one of the pictures, right after the piece that holds the telephone's body. */
  over: (view: View, body: HTMLElement) => Promise<void>;
  /** One short digit by itself, as a call begins. `done` when it's home again. Gives false if it won't turn, and then nothing has to wait. */
  short: (done: () => void) => boolean;
  dispose: () => void;
};

export function dial(): Dial {
  const faces = new Map<View, Face>(), sound = dialSound(quiet);
  const lit = Array.from({ length: HOLES }, () => 0);
  let over = -1; // The hole under the cursor.
  let frame = 0, before = 0, gone = false;
  let home: (() => void) | null = null;
  let hand: { id: number; face: Face; hole: number; last: number; way: number; since: number; from: number } | null = null;

  const turn = new Turn((one) => {
    sound.heard(one);
    if (one.what !== "home") return;
    if (one.digit >= 0) tell("dialled", one.digit, 0.5);
    home?.();
    home = null;
  }, isStill());

  /** What is seen of it. At rest, with no cursor over it, the page's own picture is all there is. */
  function draw(shines: boolean) {
    const shows = !turn.still || shines;
    for (const { canvas, draw } of faces.values()) {
      if (shows) draw(turn.angle, lit);
      canvas.classList.toggle("here", shows);
    }
  }
  function run(now: number) {
    frame = 0;
    const seconds = Math.min(LONGEST, Math.max(0.001, (now - before) / 1000));
    before = now;
    let moves = turn.step(seconds), shines = false;
    if (hand) sound.goes(turn.speed);
    for (let i = 0; i < HOLES; i++) {
      const to = i === over || (hand && i === hand.hole) ? 1 : 0, step = isStill() ? 1 : seconds / 0.14;
      if (lit[i] !== to) moves = true;
      lit[i] = to > lit[i]! ? Math.min(1, lit[i]! + step) : Math.max(0, lit[i]! - step);
      shines ||= lit[i]! > 0;
    }
    draw(shines);
    if (moves && !gone) frame = requestAnimationFrame(run);
    else if (turn.still && !hand) sound.rests();
  }
  function go() {
    if (frame || gone) return;
    before = performance.now();
    frame = requestAnimationFrame(run);
  }

  /** The hole that a hand means. A finger is broader than a hole, so it only has to be near. */
  function holeAt([x, y]: [number, number], touch: boolean) {
    const r = Math.hypot(x, y), { inner, outer } = touch ? FINGER : HAND;
    if (r < inner || r > outer) return -1;
    const along = (angleOf(x, y) - FIRST + turn.angle + 360 * 3) / STEP, near = Math.round(along), hole = near % 12;
    return hole < HOLES && Math.abs(along - near) < (touch ? 0.5 : 0.42) ? hole : -1;
  }
  const point = (hole: number) => {
    if (hole === over) return;
    over = hole;
    go();
  };

  function listen(one: Face) {
    const { hit } = one;
    hit.addEventListener("pointerenter", (event) => event.pointerType === "mouse" && sound.near());
    hit.addEventListener("pointermove", (event) => {
      if (!hand) {
        const hole = event.pointerType === "mouse" ? holeAt(one.onDial(event), false) : -1;
        hit.classList.toggle("on-hole", hole >= 0);
        return point(hole);
      }
      if (event.pointerId !== hand.id) return;
      const [x, y] = one.onDial(event);
      if (Math.hypot(x, y) < 0.05) return; // Over the middle a small way would be half a turn.
      const at = angleOf(x, y);
      hand.way -= wrapped(at - hand.last);
      hand.last = at;
      // Past the stop the hand goes on alone, and the way back begins where it comes back to the hole.
      hand.way = Math.max(-25, Math.min(travel(hand.hole) + 25, hand.way));
      turn.pull(hand.way);
      go();
    });
    hit.addEventListener("pointerdown", (event) => {
      if (hand || event.button) return;
      const at = one.onDial(event), hole = holeAt(at, event.pointerType !== "mouse");
      if (hole < 0) return;
      event.preventDefault(); // No text is selected on the way round.
      sound.wake();
      hit.setPointerCapture(event.pointerId);
      hit.classList.add("held");
      turn.calm = isStill();
      const busy = !turn.still;
      hand = { id: event.pointerId, face: one, hole, last: angleOf(...at), way: turn.angle, since: performance.now(), from: turn.angle };
      if (busy) return; // It may only be the next tap. Taken hold of below, if the hand moves.
      sound.touch();
      turn.hold(hole);
      go();
    });
    // A wheel on its way back is caught as soon as the hand moves with it.
    hit.addEventListener("pointermove", (event) => {
      if (!hand || event.pointerId !== hand.id || turn.does === "held" || Math.abs(hand.way - hand.from) < 6) return;
      sound.hush();
      hand.way = turn.angle;
      hand.hole = Math.max(0, holeAt(one.onDial(event), true));
      sound.touch();
      turn.hold(hand.hole);
      go();
    });
    const ends = (event: PointerEvent) => {
      if (!hand || event.pointerId !== hand.id) return;
      const { hole, since, way, from } = hand;
      hand = null;
      hit.classList.remove("held");
      sound.wake(); // A finger lets the page be heard only as it goes up.
      sound.goes(0);
      const tapped = event.type === "pointerup" && performance.now() - since < TAP_MS && Math.abs(way - from) < 9;
      if (tapped) turn.dial(hole);
      else turn.letGo();
      if (event.pointerType !== "mouse") point(-1);
      go();
    };
    hit.addEventListener("pointerup", ends);
    hit.addEventListener("pointercancel", ends);
    hit.addEventListener("pointerleave", () => !hand && point(-1));
  }

  const hides = () => {
    if (!document.hidden) return;
    sound.hush();
    turn.rest();
    home?.();
    home = null;
    go();
  };
  document.addEventListener("visibilitychange", hides);
  const stopHearing = quiet.on(() => sound.hush());

  return {
    async over(view, body) {
      if (!faces.has(view)) {
        const one = await face(view);
        if (gone) return;
        faces.set(view, one);
        listen(one);
      }
      const { canvas, hit } = faces.get(view)!;
      body.after(canvas, hit);
      go();
    },
    short(done) {
      if (gone || !faces.size || isStill() || document.hidden || quiet()) return false;
      if (hand) hand = null; // It's let go for the call.
      if (!turn.still) turn.rest();
      home = done;
      sound.wake();
      turn.calm = false;
      turn.dial(0, true);
      go();
      return true;
    },
    dispose() {
      gone = true;
      cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange", hides);
      stopHearing();
      sound.dispose();
      home?.();
      for (const { canvas, hit } of faces.values()) (canvas.remove(), hit.remove());
    },
  };
}
