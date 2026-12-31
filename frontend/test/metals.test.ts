// From frontend/: npm test
import assert from "node:assert/strict";
import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { Beam, MOST } from "../src/metals/beam.ts";
import { dollarsInThePan, inTheLeftPan, inTheRightPan, THINGS } from "../src/metals/lay.ts";
import { lean, PHONE, WIDE } from "../src/metals/place.ts";
import { deskAfter, holdsAfter, short, type Said } from "../src/metals/trade.ts";
import { brass, CARRIES, dollarNotes, inGrams, milligrams, pieces, SET, type Metal, type Unit } from "../src/metals/weights.ts";
import { Works, type Heard, type Truth } from "../src/metals/works.ts";

/** The same numbers each time. */
function chance(seed: number) {
  let now = seed;
  return () => (now = (now * 48271) % 2147483647) / 2147483647;
}
const sum = (all: number[]) => all.reduce((a, b) => a + b, 0);
const OUNCE = 31.1034768;
const weight = (amount: number, unit: Unit = "gram") => ({ amount, unit, grams: Math.round(amount * (unit === "gram" ? 1 : unit === "kilogram" ? 1000 : OUNCE) * 1000) / 1000, said: `${amount} ${unit}` });

test("the brass weights add up to what was said, for 200 random weights, out of one box", () => {
  const next = chance(20261231);
  for (let i = 0; i < 200; i++) {
    const mg = Math.max(1, Math.round(10 ** (next() * 6.3))), found = brass(mg);
    assert.equal(sum(found), mg, `${mg} mg came to ${sum(found)}`);
    const box = [...SET];
    for (const one of found) assert.ok(box.includes(one) && box.splice(box.indexOf(one), 1), `${one} mg isn't in the box a second time`);
    assert.deepEqual(found, [...found].sort((a, b) => b - a), "the heaviest first");
    assert.equal(sum(inTheRightPan(mg).map((one) => one.mg)), mg, "and all of them lie in the pan");
  }
  assert.deepEqual(brass(10_000), [10_000]);
  assert.deepEqual(brass(155_517), [100_000, 50_000, 5_000, 500, 10, 5, 2]);
  assert.deepEqual([brass(0), brass(CARRIES + 1)], [[], []], "and what it can't carry isn't put on it");
  assert.equal(sum(brass(CARRIES)), CARRIES);
});

test("the metal weighs what was said as well, no stamp says more than the truth, and a pile of it stays the same pile", () => {
  const next = chance(7);
  for (let i = 0; i < 200; i++) {
    const unit: Unit = next() < 0.5 ? "gram" : "troy_ounce", metal: Metal = next() < 0.5 ? "gold" : "silver";
    const said = weight(Math.max(0.001, Math.round(10 ** (next() * (unit === "gram" ? 4.2 : 2.6) - 1) * 1000) / 1000), unit);
    const lumps = pieces(metal, said), whole = milligrams(said.grams);
    if (whole > CARRIES) {
      assert.deepEqual(lumps, []);
      continue;
    }
    assert.ok(Math.abs(sum(lumps.map((one) => one.mg)) - whole) < 2, `${said.said}: ${sum(lumps.map((one) => one.mg))} for ${whole}`);
    for (const { name, mg } of lumps) {
      assert.ok(name in THINGS && name.startsWith(metal), name);
      const stamp = (THINGS[name] as { stamp?: string }).stamp;
      if (stamp) assert.ok(Math.abs(new Function(`return (${stamp.replace(" g", "* 1").replace(" oz", `* ${OUNCE}`)})`)() * 1000 - mg) < 1, `${name} says ${stamp} and weighs ${mg} mg`);
    }
    assert.deepEqual(inTheLeftPan(metal, said), inTheLeftPan(metal, said));
  }
});

test("four sizes: grains up to 5 g, small bars up to 50 g, a round for an ounce, and several of them for more", () => {
  const kinds = (metal: Metal, amount: number, unit?: Unit) => pieces(metal, weight(amount, unit)).map(({ name }) => name.replace(`${metal}-`, "").replace(/grains.*/, "grains"));
  assert.deepEqual(kinds("gold", 3), ["grains"]);
  assert.deepEqual(kinds("gold", 5), ["grains"]);
  assert.deepEqual(kinds("gold", 10), ["bar-10g"]);
  assert.deepEqual(kinds("gold", 8.64), ["bar-5g", "grains"]);
  assert.deepEqual(kinds("silver", 50), ["bar-50g"]);
  assert.deepEqual(kinds("silver", 1, "troy_ounce"), ["round-1oz"]);
  assert.deepEqual(kinds("gold", 0.5, "troy_ounce"), ["round-1-2oz"]);
  assert.deepEqual(kinds("silver", 5, "troy_ounce"), Array(5).fill("round-1oz"));
  assert.deepEqual(kinds("silver", 59, "troy_ounce"), [...Array(5).fill("loaf-10oz"), ...Array(9).fill("round-1oz")]);
  assert.deepEqual(kinds("silver", 1, "kilogram"), Array(10).fill("bar-100g"));
});

test("every thing in the list has its pictures, in the shade and in the sun, and its size follows from its weight", () => {
  const folder = join(import.meta.dirname, "../src/metals/pictures"), there = new Set(readdirSync(folder));
  for (const name of Object.keys(THINGS)) for (const more of ["", "-sun", "-shadow", "-shadow-sun"]) for (const kind of ["avif", "webp"]) assert.ok(there.delete(`${name}${more}.${kind}`), `no ${name}${more}.${kind}`);
  assert.deepEqual([...there], [], "nothing lies there that the list doesn't name");
  const long = (name: string) => THINGS[name].mm[0];
  assert.ok(Math.abs(long("gold-bar-10g") / long("gold-bar-5g") - Math.cbrt(2)) < 0.01, "twice the weight, and longer by its cube root");
  assert.ok(Math.abs(long("silver-bar-10g") / long("gold-bar-10g") - Math.cbrt(19.32 / 10.49)) < 0.01, "silver is lighter, so it takes more room");
  assert.ok(Math.abs(long("weight-100g") / long("weight-50g") - Math.cbrt(2)) < 0.01);
  assert.ok(long("gold-grains-5g") < long("gold-bar-20g") && long("gold-bar-10g") < long("gold-round-1oz") && long("gold-round-1oz") < long("silver-round-1oz"));
  assert.ok(existsSync(folder));
});

test("the notes are true, and none is worth more than a hundred dollars", () => {
  assert.deepEqual(dollarNotes(209.15), [100, 100, 1, 1, 1, 1, 1, 1, 1, 1, 1]);
  assert.equal(sum(dollarNotes(1163.19)), 1163);
  assert.ok(Math.max(...dollarNotes(4000)) === 100);
  assert.deepEqual(dollarsInThePan(0.5), [], "less than a dollar is no note");
  for (const total of [1, 9, 10, 23.5, 59, 100, 209.15, 895.99, 2487.5]) assert.ok(dollarsInThePan(total)[0].name in THINGS, `${total}`);
});

/** On until it's quiet. Gives the seconds it took. */
function until(step: (seconds: number) => boolean, most = 12) {
  let took = 0;
  while (step(1 / 60) && took < most) took += 1 / 60;
  return took;
}

test("the beam is a real one: it falls to the heavier side, swings less and less, and is level only when both weigh the same", () => {
  const beam = new Beam();
  beam.left = 10_000;
  const down = until((dt) => beam.step(dt));
  assert.equal(beam.angle, MOST, "ten grams and nothing on the other side: it lies on its stop");
  assert.ok(down > 0.15 && down < 3, `${down} s`);
  beam.right = 10_000;
  const tops: number[] = [];
  let was = beam.angle, rises = false;
  until((dt) => {
    const goes = beam.step(dt);
    if (rises !== beam.angle > was && Math.abs(beam.angle - was) > 1e-9) (rises = beam.angle > was), tops.push(Math.abs(was));
    was = beam.angle;
    return goes;
  });
  assert.equal(beam.angle, 0, "exactly level");
  const swings = tops.filter((top) => top > 0.002);
  assert.ok(swings.length >= 2 && swings.length <= 6, `it swings ${swings.length} times`);
  for (let i = 1; i < swings.length; i++) assert.ok(swings[i] < swings[i - 1], "each swing is smaller than the one before");
  beam.right = 9_900;
  until((dt) => beam.step(dt));
  assert.ok(beam.angle > 0 && beam.angle < MOST / 4, "a tenth of a gram on ten turns it a little");
});

const truth = (left: ReturnType<typeof inTheLeftPan>, right: ReturnType<typeof inTheRightPan> = [], goes: Truth["goes"] = ""): Truth => ({ left, right, goes });
const GOLD = inTheLeftPan("gold", weight(10)), SILVER = inTheLeftPan("silver", weight(5, "troy_ounce"));

test("the metal comes first, then the weights one by one, and the beam is level once, for 200 random weights", () => {
  const next = chance(99);
  for (let i = 0; i < 200; i++) {
    const heard: Heard[] = [], works = new Works((one) => heard.push(one));
    const said = weight(Math.max(0.1, Math.round(10 ** (next() * 3.2) * 1000) / 1000)), mg = milligrams(said.grams);
    works.want(truth(inTheLeftPan("silver", said), inTheRightPan(mg)));
    const took = until((dt) => works.step(dt));
    const order = heard.map((one) => one.what), last = order.lastIndexOf("metal"), first = order.indexOf("weight");
    assert.ok(last < first && first > 0, order.join());
    assert.equal(sum(heard.filter((one) => one.what === "weight").map((one) => one.mg)), mg);
    assert.deepEqual([works.lies("right"), works.lies("left"), works.beam.angle], [mg, mg, 0]);
    assert.deepEqual(heard.filter((one) => one.what === "level").map((one) => one.mg), [mg], "it says so once");
    assert.ok(took < 9, `${said.said} took ${took} s`);
  }
});

test("a change in the middle clears both pans and loads them anew, and nothing of the old is left", () => {
  for (const after of [0.05, 0.3, 0.8, 1.4, 5]) {
    const heard: Heard[] = [], works = new Works((one) => heard.push(one));
    works.want(truth(GOLD, inTheRightPan(10_000)));
    for (let t = 0; t < after; t += 1 / 60) works.step(1 / 60);
    works.want(truth(SILVER));
    until((dt) => works.step(dt));
    assert.deepEqual([works.lies("left"), works.lies("right")], [155_517, 0], `after ${after} s`);
    assert.equal(works.beam.angle, MOST);
    works.want(truth(SILVER, inTheRightPan(155_517)));
    until((dt) => works.step(dt));
    assert.deepEqual([works.items.length, works.beam.angle], [SILVER.length + brass(155_517).length, 0]);
  }
});

test("a refusal tips it back empty, and what is bought or sold goes over to one side, with the dollars in its place", () => {
  const works = new Works();
  works.want(truth(GOLD));
  until((dt) => works.step(dt));
  works.want(truth([]));
  until((dt) => works.step(dt));
  assert.deepEqual([works.items.length, works.beam.angle, works.gone], [0, 0, null], "refused");

  works.want(truth(GOLD, inTheRightPan(10_000)));
  until((dt) => works.step(dt));
  works.want(truth([], [], "caller"));
  until((dt) => works.step(dt));
  assert.deepEqual([works.items.length, works.beam.angle, works.gone?.to, works.gone?.way, works.gone?.items.map((one) => one.name)], [0, 0, "caller", 1, ["gold-bar-10g"]], "bought");

  works.want(truth(SILVER, inTheRightPan(155_517)));
  until((dt) => works.step(dt));
  assert.equal(works.gone, null);
  works.want(truth(dollarsInThePan(209.15), [], "banker"));
  until((dt) => works.step(dt));
  assert.deepEqual([works.gone?.to, works.gone?.items.length, works.items.map((one) => one.name)], ["banker", 5, ["wad-100-many"]], "sold");
  assert.ok(works.beam.angle > 0, "the notes weigh something too");
});

test("at rest everything is where it was going, at any moment", () => {
  for (const after of [0, 0.2, 0.6, 1.1]) {
    const heard: Heard[] = [], works = new Works((one) => heard.push(one));
    works.want(truth(SILVER, inTheRightPan(155_517)));
    for (let t = 0; t < after; t += 1 / 60) works.step(1 / 60);
    works.rest();
    assert.ok(works.items.every((one) => one.state === "lies" && one.above === 0 && one.seen === 1));
    assert.deepEqual([works.beam.angle, works.beam.speed, works.lies("left"), works.lies("right")], [0, 0, 155_517, 155_517]);
    assert.equal(works.step(1 / 60), false, "and nothing moves");
    const { turn } = works;
    works.rest();
    assert.equal(works.turn, turn, "and nothing has to be drawn again");
    assert.equal(heard.filter((one) => one.what === "level").length, 1);
  }
});

const PRICE = { usd: 115.74, a: "gram", source: "simulated", as_of: "2026-12-29" };
const step = (name: string, result: Said): Said => ({ type: "tool", name, result });
const TEN = { metal: "gold", direction: "buy", weight: { grams: 10, amount: 10, unit: "gram", said: "10 grams" } };
const KNOWN = step("verify_caller", { allowed: true, metals: { gold: { grams: 20, amount: 20, unit: "gram", said: "20 grams", worth_usd: 2314.8 }, silver: { grams: 311.035, amount: 10, unit: "troy_ounce", said: "10 troy ounces", worth_usd: 420 } } });
const ASKS = { type: "metal", doing: "weighing", ...TEN, dollars: null };
const QUOTE = step("quote_metal", { allowed: true, ...TEN, price: PRICE, amount_usd: 1157.4, fee_usd: 5.79, total_usd: 1163.19 });
const READY = step("prepare_metal", { allowed: true, ...TEN, price: { usd: 115.74, a: "gram" }, amount_usd: 1157.4, fee_usd: 5.79, total_usd: 1163.19 });

test("what lies there follows the server's words, and so does what they hold afterwards", () => {
  const states = (...events: Said[]) => events.map((_, i) => deskAfter(events.slice(0, i + 1)).trade?.state ?? "");
  assert.deepEqual(states(KNOWN, ASKS, QUOTE, READY, step("confirm_metal", { allowed: true, ...TEN, price: PRICE, total_usd: 1163.19 }), { type: "metal", doing: "nothing" }), ["", "asked", "priced", "priced", "done", ""]);
  const ready = deskAfter([KNOWN, ASKS, QUOTE, READY]);
  assert.deepEqual([ready.trade!.price!.source, ready.trade!.price!.asOf], ["simulated", "2026-12-29"], "the read-back names no source, and the quote's stays");
  assert.equal(short(holdsAfter(ready.held, ready.trade!)!), "30 g");
  const over = step("quote_metal", { allowed: false, ...TEN, why: "limit" }), asks = step("quote_metal", { allowed: false, ...TEN, why: "who" });
  assert.deepEqual(states(ASKS, over), ["asked", "refused"]);
  assert.deepEqual(states(ASKS, asks), ["asked", "asked"], "he only asks who is calling, and it stays on the balance");
  assert.deepEqual(states(ASKS, QUOTE, READY, step("confirm_metal", { allowed: false, ...TEN, why: "no_yes" })), ["asked", "priced", "priced", "priced"]);
  assert.deepEqual(states(ASKS, QUOTE, { type: "dropped" }), ["asked", "priced", "refused"], "never mind: the pan is emptied");
  assert.deepEqual(states(ASKS, QUOTE, { ...ASKS, weight: { ...TEN.weight, grams: 5 } }, { type: "dropped" }), ["asked", "priced", "asked", "asked"], "five instead: it's loaded anew");
  assert.deepEqual(states(ASKS, QUOTE, step("get_quote", { allowed: true })), ["asked", "priced", ""], "a transfer needs the counter");
  assert.equal(deskAfter([ASKS, QUOTE, { type: "metal", doing: "nothing" }]).slip!.total, 1163.19, "in writing it stays");
});

test("selling all of it leaves nothing, to the last milligram", () => {
  const all = { metal: "silver", direction: "sell", weight: { grams: 311.035, amount: 10, unit: "troy_ounce", said: "10 troy ounces" } };
  const desk = deskAfter([KNOWN, step("quote_metal", { allowed: true, ...all, price: { ...PRICE, usd: 42, a: "troy_ounce" }, amount_usd: 420, fee_usd: 2.1, total_usd: 417.9 })]);
  assert.deepEqual([holdsAfter(desk.held, desk.trade!)!.grams, short(holdsAfter(desk.held, desk.trade!)!)], [0, "0 oz"]);
  assert.equal(inGrams(milligrams(311.035)), "311.035 g");
});

test("on a phone the balance and the tube are both in the window, whatever the slip leaves of it", () => {
  for (const [width, height] of [[390, 330], [390, 250], [375, 260], [320, 230], [360, 390]]) {
    const now = { scale: width / 986, x: -300, y: -40 }, to = lean(now, { width, height }), scale = now.scale * to.scale;
    const at = (x: number, y: number) => [to.x + to.scale * (now.x + now.scale * x), to.y + to.scale * (now.y + now.scale * y)];
    const [left] = at(PHONE.foot[0] - 247 * PHONE.size, 900), [right, names] = at(1745, PHONE.names + 14), low = names + 20;
    assert.ok(left >= 0 && right <= width && low <= height + 1, `${width} x ${height}: ${left}, ${right}, ${low}`);
    assert.ok(195 * PHONE.size * scale > width * 0.28, "a pan is more than a quarter of the window wide");
  }
  assert.ok(WIDE.foot[0] + 251 * WIDE.size < 1450, "and on a computer it stands beside the notes under the tube");
});
