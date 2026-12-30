/** Time as the hall's one material. Everything that moves in the hall takes its curves and lengths from here, and from nowhere else, so that a gate, a
 *  note, the camera, and what comes later (the register, the globe, the card) feel like things in the same room.
 *
 *  A spring is told by two numbers that can be felt: how long it takes to answer (`response`, in seconds) and how soon it is quiet again
 *  (`damping`: 1 doesn't swing at all, 0.5 rings out a few times). In TypeScript a thing goes by a `Spring`, which can change its mind at any
 *  moment and keeps its speed. In CSS it goes by the same springs as `var(--as-brass)` and `var(--as-brass-ms)`, which `inCss` gives to the page. */

export type Material = { response: number; damping: number };

export const MATERIALS = {
  brass: { response: 0.36, damping: 0.56 }, // Shutters, levers, a drawer, a tab that pops up: heavy, and it overshoots once.
  slam: { response: 0.13, damping: 0.8 }, // Brass that is shut on purpose: hard, and once.
  paper: { response: 0.5, damping: 0.74 }, // Notes, a card that is pushed across the counter.
  air: { response: 0.64, damping: 0.4 }, // What is held by air in the tube: it bulges, lags and rings out.
  hand: { response: 0.62, damping: 0.7 }, // The receiver.
  wood: { response: 1.15, damping: 0.86 }, // A globe, a drawer full of money.
  lead: { response: 0.4, damping: 1 }, // What pulls the camera, so that it sets off gently.
  camera: { response: 0.78, damping: 1 }, // On its way from one place to another: it arrives, and that's that.
  glance: { response: 1.5, damping: 1 }, // The camera after the cursor. Slow, or the hall would swim.
} as const satisfies Record<string, Material>;
export type MaterialName = keyof typeof MATERIALS;

/** For what fades or walks and has no weight. Milliseconds. */
export const LENGTHS = {
  press: 120, // An answer to a tap.
  quick: 240,
  move: 500,
  slow: 900, // The hall goes quiet, and comes back.
  walk: 1900, // The sun, from one place on the marble to the next.
  between: 70, // From one thing to the next of its kind: notes, chandeliers.
} as const;

export const CURVES = {
  out: "cubic-bezier(0.16, 1, 0.3, 1)",
  walk: "cubic-bezier(0.5, 0, 0.2, 1)",
  fade: "ease-out",
} as const;

/** One number that follows another like a thing with weight. */
export class Spring {
  value: number;
  target: number;
  speed = 0;
  private readonly k: number;
  private readonly c: number;

  constructor(value: number, { response, damping }: Material) {
    this.value = this.target = value;
    const w = (2 * Math.PI) / response;
    [this.k, this.c] = [w * w, 2 * damping * w];
  }

  /** On by so many seconds. Gives whether it still moves. */
  step(seconds: number, quiet = 0.0005): boolean {
    for (let left = seconds; left > 0; left -= 1 / 240) {
      const dt = Math.min(left, 1 / 240);
      this.speed += (this.k * (this.target - this.value) - this.c * this.speed) * dt;
      this.value += this.speed * dt;
    }
    if (Math.abs(this.target - this.value) > quiet || Math.abs(this.speed) > quiet * 10) return true;
    this.rest();
    return false;
  }

  rest() {
    this.value = this.target;
    this.speed = 0;
  }
}

/** The way of a spring from 0 to 1, for CSS and the Web Animations API. */
export function curveOf(material: Material): { easing: string; ms: number } {
  const spring = new Spring(0, material), at: number[] = [0];
  spring.target = 1;
  while (at.length < 400 && spring.step(1 / 60, 0.004)) at.push(spring.value);
  const every = Math.max(1, Math.floor(at.length / 32)), points = at.filter((_, i) => i % every === 0 && i < at.length - 1).map((value) => +value.toFixed(3));
  return { easing: `linear(${[...points, 1].join(", ")})`, ms: Math.round((at.length / 60) * 1000) };
}

/** Hands all of it to the styles, on the element that holds the hall. A browser without `linear()` gets a curve that overshoots by about as much. */
export function inCss(on: HTMLElement) {
  const springs = CSS.supports("transition-timing-function", "linear(0, 1)");
  for (const [name, material] of Object.entries(MATERIALS)) {
    const { easing, ms } = curveOf(material);
    on.style.setProperty(`--as-${name}`, springs ? easing : material.damping < 0.9 ? `cubic-bezier(0.3, ${(2.4 - material.damping).toFixed(2)}, 0.5, 1)` : CURVES.out);
    on.style.setProperty(`--as-${name}-ms`, `${ms}ms`);
  }
  for (const [name, ms] of Object.entries(LENGTHS)) on.style.setProperty(`--as-${name}-ms`, `${ms}ms`);
}
