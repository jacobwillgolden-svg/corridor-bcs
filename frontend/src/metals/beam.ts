/** The beam as a thing with weight: it turns because one pan is heavier, and swings until friction has had enough. There's no timetable in here. What moves
 *  it is the difference between the pans and nothing else, so it can be loaded, cleared and loaded anew at any moment.
 *
 *  A beam hangs a little below its knife edge. That pulls it level, and the heavier both pans are, the more it takes to turn it. So what counts is the
 *  difference as a part of the whole load, and the last small weights move a full balance only a little. */

export const MOST = (5 * Math.PI) / 180; // Then the arm lies on its stop, and the pan is just above the marble.
const PULL = 0.62; // How far a difference turns it.
const EMPTY = 1_600; // Milligrams. The beam's own weight, as it's felt at its ends.
const EVERY = 2.15; // Seconds for one swing.
const FRICTION = 0.36; // 1 wouldn't swing at all.
const SOFT = 0.18; // What is left of its speed when the arm meets its stop.
const W = (2 * Math.PI) / EVERY;
const QUIET = 0.0011; // Nobody sees it move any more.

export class Beam {
  /** In radians. Above zero the left pan is down. */
  angle = 0;
  speed = 0;
  left = 0;
  right = 0;

  /** Where it would come to rest. Exactly level when both weigh the same. */
  get rests(): number {
    return Math.max(-MOST, Math.min(MOST, Math.atan((PULL * (this.left - this.right)) / (this.left + this.right + EMPTY))));
  }

  /** Something is set down in a pan, and the pan gives a little under it. `side`: 1 for the left one. */
  knock(side: 1 | -1, mg: number, hard = 1) {
    this.speed += (side * hard * 0.34 * mg) / (this.left + this.right + EMPTY);
  }

  /** On by so many seconds. Gives whether it still moves. */
  step(seconds: number): boolean {
    for (let left = seconds; left > 0; left -= 1 / 240) {
      const dt = Math.min(left, 1 / 240), part = (this.left - this.right) / (this.left + this.right + EMPTY);
      this.speed += (W * W * (PULL * part * Math.cos(this.angle) - Math.sin(this.angle)) - 2 * FRICTION * W * this.speed) * dt;
      this.angle += this.speed * dt;
      if (Math.abs(this.angle) > MOST) {
        this.angle = MOST * Math.sign(this.angle);
        if (this.speed * this.angle > 0) this.speed *= -SOFT;
      }
    }
    if (Math.abs(this.angle - this.rests) > QUIET || Math.abs(this.speed) > QUIET * 4) return true;
    this.rest();
    return false;
  }

  rest() {
    this.angle = this.rests;
    this.speed = 0;
  }
}
