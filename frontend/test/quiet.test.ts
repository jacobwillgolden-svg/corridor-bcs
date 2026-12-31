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
