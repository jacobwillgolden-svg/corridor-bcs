import { globe, type Ball } from "../../hall/ball";
import { fetched } from "../../ui/room";
import scene from "./globe.json";
import land from "./map.avif";
import light from "./light.webp";
import shine from "./shine.webp";
import places from "./places.webp";

const PINS = scene.places as unknown as Record<string, [east: number, north: number]>;
const ISOS = Object.keys(PINS); // In places.webp a place's grey is seven times its number in this row, from 1.
const PULL = 6.4; // How hard it's drawn to a country: there within about a second, and the last degrees softly.
const RUN_OUT = 0.75; // Seconds until a third of a push is left.
const TAP = 7; // Pixels a finger may slip and still mean the country under it.
const TIGHT = 13; // Pixels beside the pin of a country too small to hit.
const SMALL = new Set(["SGP", "HKG", "ISR", "CHE", "RWA", "BTN", "GEO", "ARE", "PAN"]);
const [WIDTH, HEIGHT] = scene.size, [LEFT, TOP, WIDE] = scene.box;

const ACROSS = (scene.focus * scene.radius) / Math.hypot(...scene.eye); // From its middle to its rim, in the picture.

/** Which way it looks for a country to be seen well. The south is turned to the left, where the tilt lifts it over the wooden ring. */
const facing = ([east, north]: [number, number]) => east + 8 + 20 * Math.min(1, Math.max(0, (5 - north) / 30));

async function pixels(file: string, wide = Infinity): Promise<ImageData> {
  const image = Object.assign(new Image(), { src: file });
  await image.decode();
  const width = Math.min(image.naturalWidth, Math.round(wide)), height = Math.round((image.naturalHeight * width) / image.naturalWidth);
  const to = Object.assign(document.createElement("canvas"), { width, height }).getContext("2d", { willReadFrequently: true })!;
  to.imageSmoothingQuality = "high";
  to.drawImage(image, 0, 0, width, height);
  return to.getImageData(0, 0, width, height);
}

export type Turning = { show: (iso: string, still: boolean) => void; stop: () => void };

/** Turns the library globe: to a country, and under a hand, after which it runs out. `pin` stays in its country and goes round with it.
 *  A tap on a country that has a drawer gives it to `onPick`. */
export async function turning(canvas: HTMLCanvasElement, pin: HTMLElement, onPick: (iso: string) => void): Promise<Turning> {
  const shown = canvas.clientWidth * Math.min(3, window.devicePixelRatio || 1), dots = Math.min(WIDE, Math.max(200, shown)); // No more of them than the screen has.
  const [map, lit, gloss, lands] = await fetched(() => Promise.all([pixels(land, dots * 3.4), pixels(light, dots), pixels(shine, dots), pixels(places)]));
  const ball = globe(canvas, scene as unknown as Ball, map, lit, gloss);
  let at = 0, speed = 0, goal: number | null = null, held: { id: number; x: number; from: number; moved: boolean; when: number } | null = null;
  let still = false, frame = 0, before = 0, iso = "";

  const draw = () => {
    ball.turnTo(at);
    if (!iso) return;
    const [east, north] = PINS[iso], [x, y] = ball.seen(east, north, at), there = ball.where(x, y);
    pin.style.left = `${(x / WIDTH) * 100}%`;
    pin.style.top = `${(y / HEIGHT) * 100}%`;
    pin.classList.toggle("here", !!there && Math.abs(there[1] - north) < 4 && Math.abs(((there[0] - east + 540) % 360) - 180) < 8); // Not on the far side, and not below the ring.
  };
  const step = (now: number) => {
    frame = 0;
    const s = Math.min(0.05, (now - before) / 1000);
    before = now;
    if (goal !== null) {
      // A spring that doesn't swing over. It takes up the turn it is in, so a new drawer can be opened halfway.
      const off = at - goal, push = speed + PULL * off, less = Math.exp(-PULL * s);
      at = goal + (off + push * s) * less;
      speed = (speed - PULL * push * s) * less;
      if (Math.abs(at - goal) < 0.05 && Math.abs(speed) < 0.5) [at, speed, goal] = [goal, 0, null];
    } else if (!held) {
      at += speed * s;
      speed *= Math.exp(-s / RUN_OUT);
      if (Math.abs(speed) < 1.5) speed = 0;
    }
    draw();
    if (goal !== null || (!held && speed)) go();
  };
  const go = () => {
    if (!frame) frame = requestAnimationFrame(step);
  };
  const start = () => {
    if (!frame) before = performance.now();
    go();
  };

  const place = ({ clientX, clientY }: PointerEvent): [x: number, y: number, scale: number] => {
    const box = canvas.getBoundingClientRect(), scale = WIDE / box.width;
    return [LEFT + (clientX - box.left) * scale, TOP + (clientY - box.top) * scale, scale];
  };
  const under = (event: PointerEvent): string | null => {
    const [x, y, scale] = place(event), spot = ball.where(x, y);
    if (!spot) return null;
    const column = Math.min(lands.width - 1, Math.floor(((spot[0] + 180) / 360) * lands.width)), row = Math.min(lands.height - 1, Math.floor(((90 - spot[1]) / 180) * lands.height));
    let found = ISOS[lands.data[(row * lands.width + column) * 4] / 7 - 1] ?? null;
    const far = (one: string) => {
      const [a, b] = ball.seen(...PINS[one], at);
      return Math.hypot(a - x, b - y);
    };
    let near = Math.min(TIGHT * scale, found ? far(found) : Infinity); // Beside Switzerland, France is still France.
    for (const one of SMALL) if (Math.abs(((spot[0] - PINS[one][0] + 540) % 360) - 180) < 60 && far(one) < near) [near, found] = [far(one), one];
    return found;
  };
  const degrees = (event: PointerEvent) => ((event.clientX - held!.x) * place(event)[2] * 180) / Math.PI / ACROSS;
  const press = (event: PointerEvent) => {
    if (held || event.button || !ball.where(...(place(event).slice(0, 2) as [number, number]))) return;
    held = { id: event.pointerId, x: event.clientX, from: at, moved: false, when: event.timeStamp };
    [speed, goal] = [0, null];
    if (event.pointerType === "mouse") event.preventDefault(); // Or it would mark the words beside it.
  };
  const move = (event: PointerEvent) => {
    if (!held) return void (event.pointerType === "mouse" && (canvas.style.cursor = under(event) ? "pointer" : ball.where(...(place(event).slice(0, 2) as [number, number])) ? "grab" : ""));
    if (event.pointerId !== held.id) return;
    if (!held.moved && Math.abs(event.clientX - held.x) < TAP) return;
    if (!held.moved) {
      Object.assign(held, { moved: true, x: event.clientX }); // From here on, or it would jump by what a slip may be.
      canvas.setPointerCapture(held.id);
      canvas.style.cursor = "grabbing";
    }
    const to = held.from - degrees(event), s = Math.max(0.001, (event.timeStamp - held.when) / 1000);
    speed += ((to - at) / s - speed) * Math.min(1, s / 0.04);
    held.when = event.timeStamp;
    at = to;
    start();
  };
  const release = (event: PointerEvent) => {
    if (event.pointerId !== held?.id) return;
    const { moved, when } = held, cancelled = event.type === "pointercancel";
    held = null;
    canvas.style.cursor = "";
    if (moved) {
      speed = still || cancelled || event.timeStamp - when > 90 ? 0 : Math.max(-500, Math.min(500, speed)); // Held still at the end, it stays.
      return start();
    }
    const found = cancelled ? null : under(event);
    if (found === iso) api.show(iso, still);
    else if (found) onPick(found);
  };
  canvas.addEventListener("pointerdown", press);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", release);
  canvas.addEventListener("pointercancel", release);

  const api: Turning = {
    show(to, calm) {
      const first = !iso, end = facing(PINS[to]);
      [iso, still] = [to, calm];
      if (held) return;
      goal = at + ((((end - at) % 360) + 540) % 360) - 180; // The shorter way round.
      if (first || calm) [at, speed, goal] = [end, 0, null];
      start();
    },
    stop() {
      cancelAnimationFrame(frame);
      canvas.removeEventListener("pointerdown", press);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerup", release);
      canvas.removeEventListener("pointercancel", release);
    },
  };
  return api;
}
