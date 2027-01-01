// From frontend/: node --test test/quiet.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { quiet } from "../src/hall/dial/quiet.ts";

test("the hall is hushed when he picks up and when the microphone opens, and nothing else hushes it", () => {
  let hushed = 0;
  const ends = quiet.on(() => (hushed += 1));
  assert.equal(quiet(), false);
  quiet.mic(true);
  assert.deepEqual([quiet(), hushed], [true, 1]);
  quiet.mic(false);
  assert.deepEqual([quiet(), hushed], [false, 1]);
  quiet.voice(() => true);
  assert.equal(quiet(), true);
  quiet.voice(() => false);
  quiet.picksUp();
  assert.deepEqual([quiet(), hushed], [true, 2], "his first word is about to come");
  ends();
  quiet.mic(true);
  assert.equal(hushed, 2);
});

test("a call is lent a fresh context only if the dial can be heard, and none that is begun early", () => {
  const made: object[] = [];
  Object.assign(globalThis, { AudioContext: class { constructor() { made.push(this); } } });
  assert.equal(quiet.begins(), null, "the dial has no sound yet");
  assert.equal(quiet.calling(), true);
  quiet.ends();
  let before = -1;
  quiet.heard(() => (before = made.length));
  const one = quiet.begins();
  assert.deepEqual([before, made.length, quiet.lent() === one], [0, 1, true], "the dial's own is stopped first");
  quiet.ends();
  assert.deepEqual([quiet.lent(), quiet.calling()], [null, false]);
  assert.notEqual(quiet.begins(), one, "no context serves two calls");
  quiet.ends();
  assert.equal(quiet.begins(true), null);
  quiet.ends();
});

test("the telephone rings on the call's own context, and its receiver goes down only after a call that he answered", async () => {
  Object.assign(globalThis, { AudioContext: class {} });
  const did: string[] = [];
  const bell = { rings: () => (did.push("rings"), Promise.resolve()), fades: (listens: boolean) => void did.push(`fades ${listens}`), lands: () => void did.push("lands"), silent: () => void did.push("silent") };
  const all = () => did.splice(0).join(", ");
  quiet.heard(() => {}, bell);
  assert.equal(quiet.rings(), null, "nobody has called");
  quiet.begins();
  assert.ok(quiet.rings() instanceof Promise);
  assert.equal(all(), "silent, rings");
  quiet.ends();
  assert.equal(all(), "silent", "he never picked up");
  quiet.begins();
  quiet.rings();
  quiet.picksUp(true);
  quiet.mic(true);
  quiet.mic(false);
  quiet.ends();
  assert.equal(all(), "silent, rings, fades true, silent, silent, lands");
  quiet.ends();
  assert.equal(all(), "silent", "it goes down once");
  quiet.begins(true);
  assert.equal(quiet.rings(), null, "a call from before the page was up doesn't ring");
  quiet.picksUp();
  quiet.ends();
  assert.equal(all(), "silent, fades false, silent, lands");
  quiet.heard(null);
});
