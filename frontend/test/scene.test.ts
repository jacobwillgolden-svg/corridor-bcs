// From frontend/: npm test
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { test } from "node:test";
import { afterReadOut, afterTakingBack, afterTheQuote, afterTool, afterWords, seals, SHUT, type Gates } from "../src/hall/gates.ts";
import { between, laid, lifted, onMarble, project, seen, upright, type Pair } from "../src/scene/camera.ts";
import { on, tell, type Told } from "../src/scene/moments.ts";
import places from "../src/scene/places.json" with { type: "json" };
import { newsOf, shotOf } from "../src/scene/shots.ts";
import { curveOf, MATERIALS, Spring } from "../src/scene/time.ts";
import { AT, COUNTER, TOP, tube, WAITS, type Truth, type Tube } from "../src/scene/tube.ts";

const near = (is: number, want: number, by: number, what: string) => assert.ok(Math.abs(is - want) <= by, `${what}: ${is}, not ${want}`);
const allowed = (name: string) => ({ name, result: { allowed: true } });
const truthOf = (gates: Gates, calm = false): Truth => ({ seals: seals(gates), priced: gates.priced, sent: gates.sent, calm, pressed: gates.yes });
const KNOWN = afterTool(SHUT, allowed("verify_caller")), PRICED = afterTool(KNOWN, allowed("get_quote")), READY = afterTool(PRICED, allowed("prepare_transfer"));
const HEARD = afterReadOut(READY, true), YES = afterWords(HEARD, "Yes, send it."), SENT = afterTool(YES, allowed("confirm_transfer"));

/** Lets time go by, at sixty frames a second. `look` sees every frame. */
function runs(it: Tube, seconds: number, look: (at: number) => void = () => {}) {
  for (let i = 1; i <= Math.round(seconds * 60); i++) {
    it.step(1 / 60);
    look(i / 60);
  }
}
const heard = async (run: () => void) => {
  const all: Told[] = [], off = on("*", (told) => all.push(told));
  run();
  off();
  return all;
};

test("the pictures that the scene is cut from are still the same ones", async () => {
  for (const [name, print] of Object.entries(places.from)) {
    const now = createHash("sha256").update(await readFile(join(import.meta.dirname, "../src/hall/pictures", name))).digest("hex").slice(0, 16);
    assert.equal(now, print, `${name} has changed. Run "python tools/depth_pictures.py" and look at the telephone's outline again.`);
  }
});

test("a spring's way for the styles begins at 0, ends at 1 and overshoots as its material does", () => {
  for (const [name, material] of Object.entries(MATERIALS)) {
    const { easing, ms } = curveOf(material), at = easing.slice(7, -1).split(", ").map(Number);
    assert.deepEqual([at[0], at.at(-1)], [0, 1], name);
    assert.ok(at.length > 5 && at.length < 45 && ms > 100 && ms < 3000, `${name} takes ${ms} ms and ${at.length} points`);
    const most = Math.max(...at);
    assert.ok(material.damping >= 1 ? most <= 1.001 : most > 1.0001 && most < 1.35, `${name} goes to ${most}`);
  }
});

test("a spring that is turned round on its way doesn't leap, and arrives all the same", () => {
  const one = new Spring(0, MATERIALS.brass);
  one.target = 1;
  for (let i = 0; i < 9; i++) one.step(1 / 60);
  const [value, speed] = [one.value, one.speed];
  one.target = 0;
  one.step(1 / 60);
  assert.ok(Math.abs(one.value - value) < (Math.abs(speed) / 60) * 1.6, `from ${value} to ${one.value}`);
  while (one.step(1 / 60));
  assert.deepEqual([one.value, one.speed], [0, 0]);
});

test("what stands on the marble stays on its spot when the camera moves, and nothing moves when it doesn't", () => {
  const foot: Pair = [1214, 700];
  for (const eye of [{ x: 15, y: 0, push: 0 }, { x: -15, y: 7, push: 0 }, { x: 9, y: -7, push: 1 }]) {
    const [x, y] = project(onMarble(eye), foot), [sx, sy] = project(upright("phone", eye), foot);
    near(sx, x, 0.6, "sideways");
    near(sy, y, 0.6, "up and down");
  }
  const still = { x: 0, y: 0, push: 0 };
  for (const matrix of [onMarble(still), upright("hall", still), upright("tube", still)]) assert.deepEqual(project(matrix, [300, 900]).map(Math.round), [300, 900]);
  const shift = (what: "hall" | "phone") => Math.abs(project(upright(what, { x: 15, y: 0, push: 0 }), foot)[0] - foot[0]);
  assert.ok(shift("phone") > shift("hall") * 3, "what is near moves more");
});

test("in both pictures of the hall the telephone is on the same spot all the way, and both ends are where they were", () => {
  const first = seen("wide", 0.83, -40, 0), call = seen("call", 0.77, -30, 2);
  for (const share of [0, 0.19, 0.5, 1]) {
    const at = between(first, call, share);
    for (const own of [first, call]) {
      const [, x, y, size] = /translate3d\((.*?)px, (.*?)px, 0\) scale\((.*?)\)/.exec(laid(own, at))!.map(Number);
      near(own.x * size + x, at.x, 0.05, "sideways");
      near(own.y * size + y, at.y, 0.05, "up and down");
      near(own.size * size, at.size, 0.05, "as large");
    }
  }
  assert.deepEqual([between(first, call, 0), between(first, call, 1)].map(({ x }) => Math.round(x)), [first.x, call.x].map(Math.round));
});

test("on its cradle and in the hand the receiver is where the pictures have it, and its cord keeps to both ends", () => {
  const same = (matrix: string, point: Pair) => project(matrix, point).forEach((one, i) => near(one, point[i], 0.1, matrix));
  for (const kind of ["wide", "tall"] as const) {
    const lies = lifted(kind, kind, 0), up = lifted("call", kind, 1);
    for (const one of [lies.receiver, lies.cord]) same(one, places.telephone[kind].left as unknown as Pair);
    for (const one of [up.receiver, up.cord]) same(one, places.telephone.call.left as unknown as Pair);
    for (const off of [0.1, 0.4, 0.8, 1.05]) {
      const { receiver, cord } = lifted("call", kind, off), { plug, socket } = places.telephone.call as unknown as Record<string, Pair>;
      same(cord, socket);
      const [end, cup] = [project(cord, plug), project(receiver, plug)];
      near(end[0], cup[0], 0.2, "the cord hangs from the cup");
      near(end[1], cup[1], 0.2, "the cord hangs from the cup");
    }
  }
});

test("a whole transfer: each thing happens in its order, and never before the server has said so", async () => {
  const it = tube(), saw: string[] = [];
  const told = await heard(() => {
    const goes = (gates: Gates, seconds: number, calm = false) => {
      it.want(truthOf(gates, calm));
      const passed = seals(gates).filter((one) => one === "yes").length;
      runs(it, seconds, () => {
        it.shutters.forEach(({ open }, i) => assert.ok(i < passed || open < 0.05, `gate ${i + 1} opens after ${passed} were passed`));
        if (it.roll && passed < 5) assert.ok(it.roll.at < AT[passed], `the roll is at ${it.roll.at} with ${passed} gates passed`);
      });
      saw.push(it.roll ? `${Math.round(it.roll.at)}` : "none");
    };
    goes(KNOWN, 0.8);
    goes(PRICED, 0.4);
    goes(READY, 3);
    goes(READY, 2, true);
    goes(HEARD, 1.6);
    goes(YES, 0.8);
    goes(SENT, 1.5);
  });
  const order = told.map(({ moment, at }) => (/gate/.test(moment) ? `${moment} ${at + 1}` : moment));
  assert.deepEqual(order, ["gate-open 1", "roll-off", "roll-in", "gate-passed 1", "gate-open 2", "gate-passed 2", "gate-open 3", "gate-passed 3", "roll-stops", "gate-open 4", "gate-passed 4", "roll-stops", "gate-open 5", "gate-passed 5", "roll-out"]);
  assert.equal(saw.at(-1), "none");
});

test("the first frame can bear a time from before the start, and what was set going still gets there", async () => {
  // A browser of a few lines: frames are asked for and given by hand.
  const asked: ((now: number) => void)[] = [], old = new Map<string, unknown>();
  const stands = { requestAnimationFrame: (run: (now: number) => void) => asked.push(run), cancelAnimationFrame: () => {}, document: { hidden: false, dispatchEvent: () => true } };
  for (const [name, one] of Object.entries(stands)) old.set(name, (globalThis as any)[name]), ((globalThis as any)[name] = one);
  try {
    const { move } = await import("../src/scene/frame.ts"), it = tube();
    it.want(truthOf(HEARD));
    let now = performance.now() - 40;
    move(it);
    for (let i = 0; asked.length && i < 400; i++) asked.shift()!((now += 16.7));
    assert.ok(it.shutters[3].open > 0.98 && it.roll!.at > AT[3], "it was forgotten");
  } finally {
    for (const [name, one] of old) (globalThis as any)[name] = one;
  }
});

test("while he reads it back nothing in the tube moves", () => {
  const it = tube();
  it.want(truthOf(READY));
  runs(it, 3);
  it.want(truthOf(READY, true));
  runs(it, 3.5);
  const before = it.roll!.at;
  runs(it, 2, () => assert.ok(Math.abs(it.roll!.at - before) < 0.4, `the roll went from ${before} to ${it.roll!.at}`));
  assert.equal(it.step(1 / 60), false, "and there's no frame to draw");
});

test("a refused gate shuts red once, without a second swing, and the roll below it settles again", async () => {
  const it = tube();
  it.want(truthOf(HEARD));
  runs(it, 3);
  const refused = afterTool(HEARD, { name: "confirm_transfer", reason: "The caller hasn't given a clear yes.", result: { allowed: false } });
  let turns = 0, was = 0, up = true, least = Infinity, shutAt = 0;
  const told = await heard(() => {
    it.want(truthOf(refused));
    runs(it, 2, (at) => {
      const { red, open } = it.shutters[4];
      if (red < was - 0.01 && up) [turns, up] = [turns + 1, false];
      if (red > was + 0.01) up = true;
      if (red >= 0.98) shutAt ||= at;
      was = red;
      least = Math.min(least, it.roll!.at);
      assert.ok(open < 0.05, "it opens");
    });
  });
  assert.ok(shutAt < 0.15, `it takes ${shutAt} s`);
  assert.ok(turns <= 1, `it swings ${turns} times`);
  assert.equal(told.filter(({ moment }) => moment === "gate-refused").length, 1);
  assert.ok(least < WAITS[4] - 4, "the roll feels it");
  near(it.roll!.at, WAITS[4], 4, "and is back");
});

test("a transfer that is taken back runs back down, gate after gate, and is gone from the counter", async () => {
  const it = tube();
  it.want(truthOf(HEARD));
  runs(it, 3);
  let last = it.roll!.at;
  const told = await heard(() => {
    it.want(truthOf(afterTakingBack(HEARD)));
    runs(it, 4, () => {
      if (!it.roll) return;
      assert.ok(Math.abs(it.roll.at - last) < 25, "it leaps");
      it.shutters.forEach(({ open }, i) => i && it.roll!.at > AT[i] + 5 && assert.ok(open > 0.9, `gate ${i + 1} shuts on it`));
      last = it.roll.at;
    });
  });
  assert.equal(it.roll, null);
  assert.deepEqual(told.map(({ moment, at }) => (/gate/.test(moment) ? `${moment} ${at + 1}` : moment)), ["gate-shut 4", "gate-shut 3", "gate-shut 2", "roll-back"]);
});

test("when the price runs out the roll sinks to below the second gate, and the third is red", () => {
  const it = tube();
  it.want(truthOf(READY));
  runs(it, 3);
  it.want(truthOf(afterTheQuote(READY)));
  runs(it, 3);
  near(it.roll!.at, WAITS[1], 4, "the roll");
  assert.ok(it.shutters[2].red > 0.98 && it.shutters[1].open < 0.02);
});

test("somebody who is faster than the picture isn't kept: it catches up, or changes course, and ends the same", () => {
  const all = [KNOWN, PRICED, READY, HEARD, YES, SENT];
  const quick = tube();
  let out = 0;
  for (const gates of all) quick.want(truthOf(gates));
  runs(quick, 4, (at) => !quick.roll && (out ||= at));
  assert.ok(out > 0 && out < 2.2, `the money is out after ${out} s`);
  // Any news at any moment. The numbers come from a small generator, so a failure can be played again.
  let seed = 11;
  const chance = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const some = [...all, SHUT, afterTakingBack(HEARD), afterTheQuote(READY), afterTool(READY, { name: "prepare_transfer", reason: "That's over this account's limit.", result: { allowed: false } })];
  for (let round = 0; round < 60; round++) {
    const it = tube();
    let gates = SHUT, last = it.roll?.at ?? null;
    for (let n = 0; n < 8; n++) {
      gates = some[Math.floor(chance() * some.length)];
      it.want(truthOf(gates, chance() < 0.3));
      runs(it, chance() * 0.9, () => {
        const at = it.roll?.at ?? null;
        if (at !== null) assert.ok(Number.isFinite(at) && at >= -COUNTER - 1 && at <= TOP + 40, `the roll is at ${at}`);
        if (at !== null && last !== null && !(at < -COUNTER + 30)) assert.ok(Math.abs(at - last) < 60, `it leaps from ${last} to ${at}`);
        last = at;
      });
    }
    it.want(truthOf(gates));
    runs(it, 6);
    const rests = tube();
    rests.want(truthOf(gates));
    rests.rest();
    it.shutters.forEach(({ open, red }, i) => {
      near(open, rests.shutters[i].open, 0.02, `gate ${i + 1} in round ${round}`);
      near(red, rests.shutters[i].red, 0.02, `gate ${i + 1}, red, in round ${round}`);
    });
    assert.equal(!it.roll, !rests.roll, `the roll in round ${round}`);
    if (it.roll) near(it.roll.at, rests.roll!.at, 14, `the roll in round ${round}`);
  }
});

test("the shots go by what the server has decided, and one that goes wrong tells nobody else", () => {
  const shot = (gates: Gates, speaks = false) => shotOf({ onCall: true, gates, speaks });
  assert.deepEqual([SHUT, KNOWN, PRICED, READY, HEARD, YES, SENT].map((gates) => shot(gates)), ["who", "known", "amount", "holds", "heard", "yes", "sent"]);
  assert.equal(shot(READY, true), "read-back");
  assert.equal(shot(HEARD, true), "heard", "what he says after that is no read-back");
  assert.equal(shotOf({ onCall: false, gates: SENT, speaks: false }), "waiting");
  const seen = (gates: Gates, speaks = false, onCall = true) => ({ onCall, gates, speaks });
  assert.deepEqual(newsOf(seen(SHUT, false, false), seen(SHUT)), ["lifting", "who"]);
  assert.deepEqual(newsOf(seen(KNOWN), seen(READY, true)), ["amount", "read-back"], "both came in one breath");
  assert.deepEqual(newsOf(seen(SHUT), seen(PRICED)), ["known", "amount"]);
  assert.deepEqual(newsOf(seen(SENT), seen(READY)), ["amount", "holds"], "the next transfer");
  assert.deepEqual(newsOf(seen(READY), seen(READY)), []);
  assert.deepEqual(newsOf(seen(SENT), seen(SENT, false, false)), ["hanging-up", "waiting"]);
  let heard = 0;
  const warn = console.warn;
  console.warn = () => {};
  const off = [on("sent", () => { throw new Error("a sound that can't be played"); }), on("sent", () => heard++)];
  tell("sent");
  off.forEach((end) => end());
  console.warn = warn;
  tell("sent");
  assert.equal(heard, 1);
});
