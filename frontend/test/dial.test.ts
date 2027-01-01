import assert from "node:assert/strict";
import { test } from "node:test";
import { backIn, clicks, clicksAt, travel, Turn, type Heard } from "../src/hall/dial/turn.ts";

function dialled(calm = false) {
  const heard: (Heard & { at: number })[] = [];
  let now = 0;
  const turn = new Turn((one) => heard.push({ ...one, at: now + one.after }), calm);
  const run = (seconds: number, frame = 1 / 60) => {
    for (const end = now + seconds; now < end - 1e-9; now += frame) turn.step(frame);
  };
  const digits = () => heard.flatMap((one) => (one.what === "home" ? [one.digit] : []));
  return { turn, heard, run, digits };
}

test("a tap on each hole dials its own digit, and it comes back to rest", () => {
  for (let hole = 0; hole < 10; hole++) {
    const { turn, run, digits } = dialled();
    turn.dial(hole);
    run(3);
    assert.deepEqual(digits(), [(hole + 1) % 10]);
    assert.ok(turn.still);
    assert.equal(turn.angle, 0);
  }
});

test("it can't be pulled past the stop, nor behind its rest", () => {
  const { turn, run, heard } = dialled();
  turn.hold(4);
  for (let i = 0; i < 40; i++) {
    turn.pull(i * 30);
    run(1 / 60);
    assert.ok(turn.angle <= travel(4), `${turn.angle}`);
  }
  assert.equal(heard.filter((one) => one.what === "stop").length, 1);
  turn.pull(-200);
  run(0.4);
  assert.ok(turn.angle >= 0 && turn.angle < 1);
});

test("the clicks on the way back come ten a second, as many as the digit", () => {
  for (let hole = 0; hole < 10; hole++) {
    const at = clicksAt(travel(hole));
    assert.equal(at.length, hole + 1);
    at.slice(1).forEach((one, i) => assert.ok(Math.abs(one - at[i]! - 0.1) < 1e-9));
    assert.ok(at[0]! > 0 && at.at(-1)! < backIn(travel(hole)));
  }
});

test("it's home when its sound says so", () => {
  const { turn, heard, run } = dialled();
  turn.dial(6);
  run(3);
  const go = heard.find((one) => one.what === "lets-go")!, home = heard.find((one) => one.what === "home")!;
  assert.ok(go.what === "lets-go" && Math.abs(home.at - go.at - backIn(go.from)) < 0.005, `${home.at - go.at}`);
});

test("let go before the stop, it counts how far it was pulled", () => {
  const { turn, run, digits } = dialled();
  turn.hold(8);
  turn.pull(100);
  run(0.3);
  turn.letGo();
  run(2);
  assert.deepEqual(digits(), [clicks(100)]);
  assert.equal(clicks(100), 3);
});

test("hardly touched, it dials nothing", () => {
  const { turn, run, digits, heard } = dialled();
  turn.hold(2);
  turn.pull(2);
  run(0.2);
  turn.letGo();
  run(1);
  assert.deepEqual(digits(), [-1]);
  assert.ok(!heard.some((one) => one.what === "lets-go"));
});

test("taps that come faster than it runs wait their turn", () => {
  const { turn, run, digits } = dialled();
  for (const hole of [4, 4, 9]) turn.dial(hole);
  run(6);
  assert.deepEqual(digits(), [5, 5, 0]);
});

test("a call's short digit is over in half a second", () => {
  const { turn, run, heard } = dialled();
  turn.dial(0, true);
  run(1);
  assert.ok(heard.find((one) => one.what === "home")!.at < 0.5);
});

test("turning by itself it says at the start when it will be at the stop, whatever the screen's own pace", () => {
  for (const frame of [1 / 30, 1 / 60, 1 / 144])
    for (const quick of [false, true]) {
      const { turn, run, heard } = dialled();
      turn.dial(7, quick);
      turn.dial(2); // And the next one, which begins in the middle of a frame.
      run(4, frame);
      const winds = heard.filter((one) => one.what === "winds"), stops = heard.filter((one) => one.what === "stop");
      assert.equal(winds.length, 2);
      assert.ok(stops.length === 2 && stops.every((one) => one.itself));
      winds.forEach((one, i) => assert.ok(Math.abs(one.at + one.lasts - stops[i]!.at) < 0.006, `${stops[i]!.at - one.at - one.lasts}`));
    }
});

test("a hand that reaches the stop is told from a turn by itself", () => {
  const { turn, run, heard } = dialled();
  turn.hold(4);
  turn.pull(300);
  run(0.5);
  assert.deepEqual(heard.map((one) => one.what), ["stop"]);
  assert.ok(heard[0]!.what === "stop" && !heard[0]!.itself);
});

test("with less motion it turns and comes back, and nothing beyond that", () => {
  const { turn, run, digits } = dialled(true);
  turn.dial(1);
  let below = false, was = 0, turnsAgain = 0;
  for (let i = 0; i < 120; i++) {
    run(1 / 60);
    if (was === 0 && turn.angle > 0 && below) turnsAgain++;
    if (turn.angle === 0) below = true;
    was = turn.angle;
  }
  assert.deepEqual(digits(), [2]);
  assert.equal(turnsAgain, 0);
});
