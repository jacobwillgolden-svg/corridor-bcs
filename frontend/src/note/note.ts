import "./note.css";
import { waveField, type Calm, type Field, type Line, type Waves } from "./field.ts";

/** The slip as a banknote of our own: green waves, a rosette, an engraved border, fibres in the paper, and the sum in cut figures. Every
 *  line is a formula. Nothing on it comes from a real note, and it has no portrait, no arms and no number. */

const { sin, cos, PI, max, min, abs, round } = Math;
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const GREEN = [0.12, 0.42, 0.29] as const, DEEP = [0.04, 0.24, 0.17] as const, OLIVE = [0.36, 0.47, 0.2] as const;
export const INK = "#0a2a20", PAPER = "#dfebd0";

/** Two families of waves that cross at a small angle, so that they swim before the eye when they move. */
const WAVES: [Waves, Waves] = [
  { every: 7.4, width: 0.6, ink: [...OLIVE, 0.6], tilt: 0.09, sways: [[11, 66, 44, 0.34], [4, 27, 90, -0.5], [2, 140, 21, 0.4]] },
  { every: 4.6, width: 0.8, ink: [...GREEN, 0.86], tilt: 0, sways: [[9, 74, 61, 0.42], [5, 31, -37, -0.55], [3, 140, 21, 0.3]] },
];

/** Nested curves, woven by turning one half left and the other right. */
export function rosette(x: number, y: number, radius: number, petals = 16): Line[] {
  const lines: Line[] = [];
  const ring = (inner: number, outer: number, k: number, many: number, twist: number, petal: number, alpha: number) => {
    for (const way of [1, -1]) for (let j = 0; j < many; j++) {
      const q = j / (many - 1), points: Line["points"] = [], steps = max(90, k * 14);
      for (let i = 0; i <= steps; i++) {
        const t = (i / steps) * 2 * PI, c = cos(k * t + way * twist * q);
        const r = radius * mix(inner, outer, q) * (1 + petal * (0.25 + 0.75 * q) * c);
        points.push([x + r * cos(t), y + r * sin(t), max(0.3, 0.7 * (1 + 0.45 * (0.55 * cos(t) + 0.72 * sin(t)) - 0.25 * c))]);
      }
      lines.push({ points, ink: [...DEEP, alpha], bend: 0.85, drift: 0.12 });
    }
  };
  ring(0.68, 0.95, petals, 7, 3.2, 0.07, 0.72);
  ring(0.2, 0.56, petals / 2, 7, 3, 0.13, 0.72);
  return lines;
}

/** Four strands plaited along the edge, between a thick line and a thin one. */
export function border(width: number, height: number): Line[] {
  const lines: Line[] = [];
  const round_ = (inset: number, corner: number, width_: number, wander: (s: number, whole: number) => number, alpha: number): Line => {
    const w = width - 2 * inset, h = height - 2 * inset, c = corner, whole = 2 * (w + h - 4 * c) + 2 * PI * c, points: Line["points"] = [];
    const sides: [number, (s: number) => [number, number, number, number]][] = [
      [w - 2 * c, (s) => [inset + c + s, inset, 0, -1]], [(PI * c) / 2, (s) => [inset + w - c + c * sin(s / c), inset + c - c * cos(s / c), sin(s / c), -cos(s / c)]],
      [h - 2 * c, (s) => [inset + w, inset + c + s, 1, 0]], [(PI * c) / 2, (s) => [inset + w - c + c * cos(s / c), inset + h - c + c * sin(s / c), cos(s / c), sin(s / c)]],
      [w - 2 * c, (s) => [inset + w - c - s, inset + h, 0, 1]], [(PI * c) / 2, (s) => [inset + c - c * sin(s / c), inset + h - c + c * cos(s / c), -sin(s / c), cos(s / c)]],
      [h - 2 * c, (s) => [inset, inset + h - c - s, -1, 0]], [(PI * c) / 2, (s) => [inset + c - c * cos(s / c), inset + c - c * sin(s / c), -cos(s / c), -sin(s / c)]],
    ];
    let gone = 0;
    for (const [length, at] of sides) {
      for (let s = 0; s < length; s += 2) {
        const [x, y, nx, ny] = at(s), off = wander(gone + s, whole);
        points.push([x + nx * off, y + ny * off, width_]);
      }
      gone += length;
    }
    points.push(points[0]);
    return { points, ink: [...DEEP, alpha], bend: 0.35, drift: 0 };
  };
  lines.push(round_(3.2, 3, 1.5, () => 0, 0.95), round_(11.6, 2, 0.7, () => 0, 0.8));
  for (let j = 0; j < 4; j++) lines.push(round_(7.4, 3, 0.6, (s, whole) => 2.9 * sin((s / whole) * 2 * PI * round(whole / 21) + (j * PI) / 2), 0.8));
  return lines;
}

function fibres(width: number, height: number): Line[] {
  let seed = 7;
  const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  return Array.from({ length: round((width * height) / 2600) }, (_, i) => {
    const x = chance() * width, y = chance() * height, a = chance() * 2 * PI, l = 5 + chance() * 6, curl = (chance() - 0.5) * 1.6;
    return { points: [0, 1, 2, 3].map((k) => [x + (k / 3) * l * cos(a + (k / 3) * curl), y + (k / 3) * l * sin(a + (k / 3) * curl), 0.6]), ink: i % 3 ? [0.55, 0.2, 0.16, 0.5] : [...DEEP, 0.5], bend: 0.6, drift: 0.4 } satisfies Line;
  });
}

/** The sum as an engraver cuts it: an outline, rows inside that swell and thin, and a hatched side in the shadow. */
function engrave(to: CanvasRenderingContext2D, text: string, x: number, base: number, size: number, font: string, dots: number) {
  const { width, height } = to.canvas, deep = size * 0.065, face = `400 ${size}px ${font}`;
  const sheet = (draw: (g: CanvasRenderingContext2D) => void) => {
    const g = Object.assign(document.createElement("canvas"), { width, height }).getContext("2d")!;
    g.scale(dots, dots);
    Object.assign(g, { font: face, lineJoin: "round", fillStyle: INK, strokeStyle: INK });
    draw(g);
    to.drawImage(g.canvas, 0, 0, width / dots, height / dots);
  };
  const w = width / dots, h = height / dots, row = max(1.75, size * 0.03);
  sheet((g) => { // The paper round it, so that the waves end before the figures.
    g.fillStyle = g.strokeStyle = PAPER;
    g.lineWidth = size * 0.09;
    for (let i = 0; i <= deep; i += 0.6) g.strokeText(text, x + i, base + i * 0.9), g.fillText(text, x + i, base + i * 0.9);
  });
  sheet((g) => {
    for (let i = 0; i <= deep; i += 0.4) g.fillText(text, x + i, base + i * 0.9);
    g.globalCompositeOperation = "source-atop";
    g.strokeStyle = PAPER;
    g.lineWidth = 0.75;
    g.beginPath();
    for (let i = -h; i < w + h; i += 2.2) g.moveTo(i, 0), g.lineTo(i - h * 0.5, h);
    g.stroke();
    g.globalCompositeOperation = "destination-out";
    g.lineWidth = size * 0.028;
    g.strokeText(text, x, base);
  });
  sheet((g) => g.fillText(text, x, base));
  sheet((g) => {
    g.fillText(text, x, base);
    g.globalCompositeOperation = "destination-out";
    g.lineWidth = size * 0.062;
    g.strokeText(text, x, base);
    g.globalCompositeOperation = "source-atop";
    g.fillStyle = PAPER;
    g.fillRect(0, 0, w, h);
    g.fillStyle = INK;
    const top = base - size * 0.76;
    for (let y0 = top - 4; y0 < base + size * 0.2; y0 += row) {
      const tone = 0.42 + 0.5 * min(1, abs((y0 - top) / (size * 0.76) - 0.36) * 1.35) ** 1.4;
      g.beginPath();
      for (const side of [-1, 1]) for (let i = 0; i <= w / 3; i++) {
        const at = side < 0 ? i * 3 : w - i * 3, y = y0 + size * 0.022 * sin((at / size) * 6 + y0 * 0.05);
        g.lineTo(at, y + (side * row * min(0.86, tone + 0.1 * sin((at / size) * 5))) / 2);
      }
      g.fill();
    }
  });
}

/** A window in which the slip has to be low, as in note.css. */
const LOW = "(min-width: 900px) and (max-height: 780px), (min-width: 500px) and (max-width: 899px) and (max-height: 500px)";

/** Where small print stands on the slip, and how pale the lines are there. */
const QUIET: [string, number][] = [[".gate-line", 0.66], [".quote-to", 0.56], [".quote-slip", 0.8], [".quote-word", 0.66], [".receipt-line", 0.6], [".quote-facts", 0.6], [".quote-foot", 0.64], [".quote-all", 0.7], [":scope > .wallet", 0.6], [".caller-card", 0.6]];

export type Note = Pick<Field, "wave"> & { set: (what: { voice?: number; still?: boolean }) => void; dispose: () => void };

/** Prints the slip. What stands on it stays text: only its sum is drawn over. */
export function banknote(paper: HTMLElement): Note | null {
  const lines = Object.assign(document.createElement("canvas"), { className: "note-lines", ariaHidden: "true" });
  const figures = Object.assign(document.createElement("canvas"), { className: "note-figures", ariaHidden: "true" });
  const size = () => ({ width: paper.clientWidth, height: paper.clientHeight });
  const all = ({ width, height }: { width: number; height: number }) => {
    const [x, y, radius] = width < 380 ? [width - 52, 64, 42] : [width - 60, 76, 52];
    return { width, height, waves: WAVES, mouth: [x, y] as const, lines: [...fibres(width, height), ...(height > y + radius + 30 && !matchMedia(LOW).matches ? rosette(x, y, radius) : []), ...border(width, height)] };
  };
  let now = size();
  const field = waveField(lines, all(now));
  if (!field) return null;
  paper.prepend(lines, figures);
  paper.classList.add("banknote");

  /** Its place on the slip, which may be turned a little. */
  const placeOf = (one: HTMLElement) => {
    let x = 0, y = 0;
    for (let up: HTMLElement | null = one; up && up !== paper; up = up.offsetParent as HTMLElement | null) x += up.offsetLeft, y += up.offsetTop;
    return { x, y, width: one.offsetWidth, height: one.offsetHeight };
  };
  let cut = "", asked = 0;
  /** The slip is folding or unfolding: its height changes in every frame, and each time all its lines would be laid out again. */
  const folds = () => paper.getAnimations().some((one) => one.playState === "running" && !(one instanceof CSSTransition) && !(one instanceof CSSAnimation));
  const print = () => {
    asked = 0;
    if (folds()) return again(); // Once, when it lies still. Until then its lines go up and down with it.
    const next = size();
    if (next.width !== now.width || next.height !== now.height) field.draw(all((now = next)));
    const sum = paper.querySelector<HTMLElement>(".quote-done, .quote-amount");
    const words = sum ? (sum.querySelector<HTMLElement>("[aria-hidden]") ?? sum).textContent ?? "" : "";
    const g = figures.getContext("2d")!, dots = min(devicePixelRatio, 3);
    if (sum) {
      g.font = "400 100px Gloock";
      const room = now.width - 44 - (sum.closest(".quote-change") ? 4 : 0);
      paper.style.setProperty("--sum", `${min(matchMedia(LOW).matches ? 34 : now.width < 380 ? 50 : 60, (room / g.measureText(words).width) * 100).toFixed(1)}px`);
    }
    const at = sum ? placeOf(sum) : null, look = JSON.stringify([words, at, now, dots]);
    const calm: Calm[] = QUIET.flatMap(([what, strength]) => [...paper.querySelectorAll<HTMLElement>(what)].map((one) => ({ ...placeOf(one), strength })));
    field.set({ calm });
    if (look === cut) return;
    cut = look;
    Object.assign(figures, { width: round(now.width * dots), height: round(now.height * dots) });
    if (!sum || !at || !words) return;
    g.scale(dots, dots);
    const style = getComputedStyle(sum), px = parseFloat(style.fontSize), line = parseFloat(style.lineHeight);
    engrave(g, words, at.x, at.y + line / 2 + px * 0.355, px, "Gloock", dots);
  };
  const again = () => void (asked ||= requestAnimationFrame(print));
  const changed = new MutationObserver((all) => all.some(({ target }) => target !== paper && target !== figures) && again());
  changed.observe(paper, { subtree: true, childList: true, characterData: true });
  const sized = new ResizeObserver(again);
  sized.observe(paper);
  document.fonts.load("400 60px Gloock").then(() => ((cut = ""), again()), again);
  print();

  const at = (event: PointerEvent) => {
    const box = paper.getBoundingClientRect(); // The slip is turned by less than a degree.
    return [((event.clientX - box.left) / box.width) * now.width, ((event.clientY - box.top) / box.height) * now.height] as const;
  };
  const away = new AbortController(), listen = { passive: true, signal: away.signal };
  const leave = () => field.leave();
  paper.addEventListener("pointermove", (event) => field.touch(...at(event)), listen);
  paper.addEventListener("pointerdown", (event) => (field.touch(...at(event)), field.tap(...at(event))), listen);
  paper.addEventListener("pointerleave", leave, listen);
  paper.addEventListener("pointercancel", leave, listen);
  paper.addEventListener("pointerup", (event) => event.pointerType !== "mouse" && leave(), listen);

  return {
    wave: field.wave,
    set: field.set,
    dispose() {
      cancelAnimationFrame(asked);
      changed.disconnect();
      sized.disconnect();
      field.dispose();
      away.abort();
      paper.classList.remove("banknote");
      lines.remove();
      figures.remove();
    },
  };
}
