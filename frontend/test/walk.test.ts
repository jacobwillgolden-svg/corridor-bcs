/** What the page below the hall says, against the code it speaks of. */
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import { join } from "node:path";
import { test } from "node:test";
import { CURRENCIES } from "../src/countries.ts";
import { PLACES } from "../src/regulators.ts";
import example from "../src/sections/example.json" with { type: "json" };
import { exampleThread } from "../src/sections/exampleThread.ts";
import gates from "../src/sections/gateCode.json" with { type: "json" };
import { leaves, SPREADS } from "../src/sections/pages.ts";
import { eased, shutter } from "../src/sections/way.ts";

const read = async (path: string) => (await readFile(join(import.meta.dirname, "../..", path), "utf8")).replaceAll("\r\n", "\n"); // As Git may lay it down on Windows.

test("behind each shutter are lines as they stand in policy.py, and what the server then says", async () => {
  const policy = await read("backend/app/policy.py"), shown = await read("backend/app/shown.py");
  assert.equal(gates.length, 5);
  for (const { name, within, code, record } of gates) {
    const from = policy.indexOf(`    ${within}`), whole = policy.slice(from, policy.indexOf("\n    def ", from));
    assert.ok(from > 0 && whole.includes(code.join("\n")), `${name}: ${within} has changed in policy.py, so gateCode.json has to`);
    assert.ok(shown.includes(`"${record}"`), `${name}: the server never says "${record}"`);
  }
});

test("the shutters have the names of the hall's five gates", async () => {
  const [, rules] = /const RULES = (\[.*?\]);/.exec(await read("frontend/src/hall/Tube.tsx"))!;
  assert.deepEqual(gates.map(({ name }) => name), JSON.parse(rules));
});

test("the figures in the text are the code's", async () => {
  const text = await read("frontend/src/sections/Gates.tsx");
  const callers = await Promise.all((await readdir(join(import.meta.dirname, "../../evals/callers"))).map((file) => read(`evals/callers/${file}`)));
  const many = callers.join("\n").match(/^\[\[/gm)!.length;
  assert.match(text, new RegExp(`\\b${many} made-up callers\\b`));
  const [, seconds] = /_int\("QUOTE_TTL_SECONDS", (\d+)\)/.exec(await read("backend/app/config.py"))!;
  assert.match(gates[2].says, new RegExp(`\\b${seconds} seconds\\b`));
  for (const path of text.matchAll(/path="([^"]+)"/g)) await read(path[1]); // Each file that is linked is there.
});

test("every country he sends to has a drawer", () => {
  for (const country of Object.keys(CURRENCIES)) assert.ok(PLACES.some(({ place }) => place === country), country);
});

test("a shutter goes up for its gate and is down when the next one comes, and the last stays up", () => {
  assert.deepEqual(shutter(-1, 5), { gate: 0, up: 0 });
  for (let gate = 0; gate < 5; gate++) assert.deepEqual(shutter(gate + 0.7, 5), { gate, up: 1 });
  for (let gate = 1; gate < 5; gate++) {
    assert.equal(shutter(gate, 5).up, 0);
    assert.ok(shutter(gate - 0.001, 5).up < 0.01, "it's down before the plate gets its next name");
  }
  assert.deepEqual(shutter(5.4, 5), { gate: 4, up: 1 });
  assert.equal(eased(0.5, 0, 1), 0.5);
});

test("the leaves of the ledger hold the whole example, and one after the other they turn", () => {
  const { turns } = exampleThread(example);
  assert.deepEqual(SPREADS.flat().map(({ turn }) => turn), turns.map((_, i) => i));
  const many = SPREADS.length;
  /** What a reader sees: the uppermost page on each side. */
  const open = (at: number) => (["left", "right"] as const).map((side) => SPREADS.map((_, s) => leaves(s, many, at)[side].over).reduce((top, over, s, all) => (over > all[top] ? s : top), 0));
  assert.deepEqual(open(0), [0, 0]);
  assert.deepEqual(open(1), [1, 1]);
  assert.deepEqual(open(2), [2, 2]);
  assert.deepEqual(open(0.4), [0, 0], "the leaf goes up on the right");
  assert.deepEqual(open(0.6), [1, 1], "and comes down on the left");
  for (let at = 0; at <= many - 1; at += 0.01) SPREADS.forEach((_, s) => {
    const { left, right } = leaves(s, many, at);
    assert.ok(right.angle > -90 && right.angle <= 0 && left.angle >= 0 && left.angle < 90, "no page is ever seen from behind");
  });
});

test("the page below shares no class with the hall or the call, or one would dress the other", async () => {
  const src = join(import.meta.dirname, "../src"), files = (await readdir(src, { recursive: true })).filter((name) => name.endsWith(".css"));
  const classes = async (names: string[]) => new Set((await Promise.all(names.map((name) => readFile(join(src, name), "utf8")))).join("\n").replace(/\/\*[\s\S]*?\*\/|url\([^)]*\)/g, "").match(/\.[a-z][\w-]*/g));
  const isMine = (name: string) => name.startsWith("sections");
  const others = await classes(files.filter((name) => !isMine(name)));
  assert.deepEqual([...await classes(files.filter(isMine))].filter((name) => others.has(name) && name !== ".here"), []); // .here only ever comes with another.
});
