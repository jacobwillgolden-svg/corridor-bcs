import assert from "node:assert/strict";
import { test } from "node:test";
import type { Seal } from "../src/hall/gates.ts";
import { between, GATES, pointAt, shareFor, WAY } from "../src/hall/way.ts";

const seals = (word: string) => [...word].map((one) => ({ Y: "yes", N: "no", "-": "pale" })[one] as Seal);

test("the capsule waits before the first gate that hasn't let it through", () => {
  const last = [0, 1, 2, 3, 4].map((open) => pointAt(shareFor(seals("Y".repeat(open) + "-".repeat(5 - open))))[1]);
  assert.equal(shareFor(seals("-----")), 0);
  for (let open = 1; open < 5; open++) assert.ok(last[open] < GATES[open - 1] && last[open] > GATES[open], `with ${open} open it's at ${last[open]}`);
  assert.equal(shareFor(seals("YYY-N")), shareFor(seals("YYY--")), "a refusal further up doesn't take it past a dark gate");
  assert.equal(shareFor(seals("Y-N--")), shareFor(seals("Y----")));
});

test("it leaves only with all five open", () => {
  assert.equal(shareFor(seals("YYYYY")), 1);
  for (const word of ["YYYY-", "YYYYN", "NYYYY", "YYY--"]) assert.ok(shareFor(seals(word)) < 0.8, word);
});

test("up and back down it goes through the same points", () => {
  const up = between(0.1, 0.9), down = between(0.9, 0.1);
  assert.deepEqual(down, [...up].reverse());
  assert.ok(up.every((point, i) => !i || point[4] > up[i - 1][4]));
  assert.deepEqual(pointAt(0), WAY[0]);
  assert.deepEqual(pointAt(1), WAY.at(-1));
});
