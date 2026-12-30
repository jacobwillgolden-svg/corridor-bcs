import assert from "node:assert/strict";
import { test } from "node:test";
import { paperBlock } from "../src/cube/shape.ts";

test("the paper block is a box of one, a little worn at its edges", () => {
  const { position, normal } = paperBlock().attributes;
  const far = Array.from(position.array, Math.abs);
  assert.equal(position.count, 6 * 17 * 17);
  assert.equal(Math.max(...far), 0.5);
  for (let i = 0; i < position.count; i++) {
    const [out, , flat] = far.slice(i * 3, i * 3 + 3).sort((a, b) => b - a);
    assert.ok(out > 0.48, "a dent goes too deep");
    if (flat < 0.478 && out === 0.5) assert.ok(Math.max(...Array.from(normal.array.slice(i * 3, i * 3 + 3), Math.abs)) > 0.9, "a side isn't flat");
  }
});
