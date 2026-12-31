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
