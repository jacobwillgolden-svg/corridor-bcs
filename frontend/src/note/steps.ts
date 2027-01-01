/** What is moved by springs and waves goes on in steps this small, in seconds, however often the screen shows a picture. */
const STEP = 0.0025;
/** The time between two pictures, in equal steps. `share` is how much of it has gone by once a step is done: a hand that was seen in two places has
 *  been on its way between them, and not in the second one all the time. */
export function inSteps(passed: number, one: (dt: number, share: number) => void) {
  const steps = Math.max(0, Math.ceil(passed / STEP - 1e-6)), dt = passed / steps;
  for (let i = 1; i <= steps; i++) one(dt, i / steps);
}

/** A hand on the skin. It follows the cursor closely, and comes and goes softly. */
export function handOn() {
  const hand = { x: 0, y: 0, press: 0, here: false }, from = [0, 0], to = [0, 0];
  return Object.assign(hand, {
    /** Where the cursor is now. It presses where it comes in, and doesn't fly there. */
    touch(x: number, y: number) {
      if (!hand.here && hand.press < 0.05) [hand.x, hand.y, from[0], from[1]] = [x, y, x, y];
      [to[0], to[1], hand.here] = [x, y, true];
    },
    /** One step on. Gives how far it went. */
    step(dt: number, share: number, firm: number): number {
      const { x, y } = hand, follow = 1 - Math.exp(-dt * 26);
      hand.x += (from[0] + (to[0] - from[0]) * share - x) * follow;
      hand.y += (from[1] + (to[1] - from[1]) * share - y) * follow;
      hand.press += ((hand.here ? 1 : 0) - hand.press) * (1 - Math.exp(-dt * firm));
      if (share === 1) [from[0], from[1]] = to;
      return Math.hypot(hand.x - x, hand.y - y);
    },
  });
}
export type Hand = ReturnType<typeof handOn>;
