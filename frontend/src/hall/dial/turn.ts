/** How a telephone's dial turns, and nothing of how it looks or sounds. Degrees clockwise from rest. A hole goes as far as the finger stop and no further, and
 *  let go it runs back at the speed that its governor keeps, whoever turned it: ten clicks a second, and it's the clicks that make the digit. */

/** Where the holes are at rest, counted against the clock from three o'clock: 1, 2, 3 and so on up to 0. */
export const FIRST = 62;
export const STEP = 30;
export const HOLES = 10;
const STOPS_AT = 5; // The middle of a hole, when what is in it comes against the stop.
const SPEED = 300; // The governor's: a step in a tenth of a second.
const STARTS = 0.025; // Seconds, until the spring has it at that speed.
const TOOTH = STEP / 2; // A click of the ratchet for each hole, and a fainter one between them.
const NEAR = 6; // So close to the stop, it goes there: the hand meant it.
const FOLLOWS = (2 * Math.PI) / 0.075; // How closely the wheel goes after the hand. It has some weight.
const FASTEST = 1300;
const DWELL = 0.07; // On the stop, when it turns by itself.
const TICK = 1 / 480;

/** How far a hole goes to the stop. */
export const travel = (hole: number) => FIRST + STEP * hole - STOPS_AT;
/** What it dials when it's let go there. Not pulled all the way, a telephone counts what it was pulled. */
export const clicks = (angle: number) => Math.min(HOLES, Math.floor((angle + 0.5) / STEP));
/** How long it takes to run back from there. */
export const backIn = (angle: number) => angle / SPEED + STARTS;
/** When its clicks come, in seconds from when it's let go. */
export const clicksAt = (angle: number) => Array.from({ length: clicks(angle) }, (_, i) => (angle - STEP * (clicks(angle) - i)) / SPEED + STARTS);

/** What can be heard of it. `after`: seconds from the beginning of the step in which it happens. */
export type Heard =
  | { what: "tooth"; after: number; speed: number; faint: boolean }
  | { what: "stop"; after: number; speed: number }
  | { what: "lets-go"; after: number; from: number } // And with it all of the way back.
  | { what: "home"; after: number; digit: number }; // The way back has ended: 0 to 9, or -1 if it was hardly turned.

type Does = "rests" | "held" | "by-itself" | "stands" | "runs-back" | "settles";

export class Turn {
  angle = 0;
  speed = 0;
  does: Does = "rests";
  /** What comes next, when somebody taps faster than it runs. */
  private readonly next: { hole: number; quick: boolean }[] = [];
  private hole = 0;
  private hand = 0;
  private since = 0;
  private from = 0;
  private lasts = 0;
  private dwell = DWELL;
  private touched = false;
  private readonly heard: (one: Heard) => void;
  calm: boolean;

  /** `calm`: less motion is wanted. It turns, since somebody turned it, and does nothing beyond that. */
  constructor(heard: (one: Heard) => void, calm = false) {
    [this.heard, this.calm] = [heard, calm];
  }

  get still() {
    return this.does === "rests";
  }

  /** Something is in a hole. It may take hold of the wheel while that runs back. */
  hold(hole: number) {
    this.next.length = 0;
    [this.does, this.hole, this.hand, this.touched] = ["held", hole, this.angle, false];
  }

  /** The hand has gone so far. */
  pull(to: number) {
    if (this.does !== "held") return;
    const most = travel(this.hole);
    this.hand = to > most - NEAR ? most : Math.max(0, to);
  }

  letGo() {
    if (this.does === "held") this.back(0);
  }

  /** By itself, as after a tap: it's wound to the stop and let go. `quick`: a little faster, for a call that begins. */
  dial(hole: number, quick = false) {
    if (this.does === "rests" || this.does === "settles" || (this.does === "held" && this.angle < 12)) this.wind(hole, quick);
    else if (this.next.length < 12) this.next.push({ hole, quick });
  }

  private wind(hole: number, quick = false) {
    const way = travel(hole) - this.angle;
    [this.does, this.hole, this.since, this.from, this.touched] = ["by-itself", hole, 0, this.angle, false];
    [this.lasts, this.dwell] = quick ? [0.2, 0.04] : [0.19 + way * 0.00125, DWELL];
  }

  private back(after: number) {
    [this.does, this.since, this.from] = ["runs-back", 0, this.angle];
    if (this.angle > 3) this.heard({ what: "lets-go", after, from: this.angle });
  }

  /** On by so many seconds. Gives whether it still moves. */
  step(seconds: number): boolean {
    for (let gone = 0; gone < seconds - 1e-9; gone += TICK) this.tick(Math.min(TICK, seconds - gone), gone);
    return this.does !== "rests";
  }

  private tick(dt: number, gone: number) {
    const was = this.angle, most = travel(this.hole);
    this.since += dt;
    if (this.does === "held") {
      if (this.calm) this.speed = (this.hand - was) / dt;
      else this.speed += (FOLLOWS * FOLLOWS * (this.hand - was) - 2 * FOLLOWS * this.speed) * dt;
      if (!this.calm) this.speed = Math.max(-FASTEST, Math.min(FASTEST, this.speed));
      this.angle = Math.max(0, was + this.speed * dt);
      if (this.angle >= most - 0.4 && this.hand === most) this.strikes(gone, most);
    } else if (this.does === "by-itself") {
      const share = Math.min(1, this.since / this.lasts), way = most - this.from;
      this.angle = this.from + way * (0.82 * ((1 - Math.cos(Math.PI * share)) / 2) + 0.18 * share); // It arrives with some way on it.
      this.speed = (this.angle - was) / dt;
      if (share === 1) {
        this.strikes(gone, most);
        [this.does, this.since] = ["stands", 0];
      }
    } else if (this.does === "stands") {
      this.speed = 0;
      if (this.since >= this.dwell) this.back(gone);
    } else if (this.does === "runs-back") {
      const t = Math.max(0, this.since);
      this.angle = this.from - SPEED * (t - STARTS * (1 - Math.exp(-t / STARTS)));
      this.speed = (this.angle - was) / dt;
      if (this.angle <= 0) this.home(gone);
    } else if (this.does === "settles") {
      // The weight of the wheel comes back from its rest a little, and lies down.
      this.speed += (-2600 * this.angle - 34 * this.speed) * dt;
      this.angle = Math.max(0, was + this.speed * dt);
      if (this.since > 0.14) this.rests();
    }
    if (this.angle > was && (this.does === "held" || this.does === "by-itself" || this.does === "stands"))
      for (let tooth = Math.floor(was / TOOTH) + 1; tooth * TOOTH <= this.angle; tooth++)
        if (tooth * TOOTH < most - 2) this.heard({ what: "tooth", after: gone, speed: this.speed, faint: tooth % 2 === 1 });
  }

  /** It can't be pulled past the stop. */
  private strikes(gone: number, most: number) {
    if (!this.touched) this.heard({ what: "stop", after: gone, speed: Math.abs(this.speed) });
    this.touched = true;
    this.angle = most;
    this.speed = this.calm || this.does !== "held" ? 0 : -this.speed * 0.1;
  }

  private home(gone: number) {
    const digit = clicks(this.from);
    this.angle = 0;
    this.heard({ what: "home", after: gone, digit: this.from <= 3 ? -1 : digit ? digit % 10 : -1 });
    const next = this.next.shift();
    if (next) return this.wind(next.hole, next.quick);
    if (this.calm || this.from <= 3) return this.rests();
    [this.does, this.since, this.speed] = ["settles", 0, 62];
  }

  private rests() {
    [this.does, this.angle, this.speed] = ["rests", 0, 0];
  }

  /** At once to where it would come to rest: nobody sees it. */
  rest() {
    this.next.length = 0;
    this.rests();
  }
}
