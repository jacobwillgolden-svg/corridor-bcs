import assert from "node:assert/strict";
import { test } from "node:test";
import events from "../src/sections/example.json" with { type: "json" };
import { exampleThread } from "../src/sections/exampleThread.ts";

const example = exampleThread(events);

test("every spoken line appears once, in order, with decisions in the caller's turn", () => {
  const spoken = events.filter(event => event.type === "you" || event.type === "agent");
  assert.deepEqual(
    example.turns.flatMap(turn => turn.said.map(line => [line.role, line.text])),
    spoken.map(event => [event.type === "you" ? "caller" : "agent", event.text]),
  );
  assert.deepEqual(example.turns.map(turn => turn.steps.map(step => step.number)), [
    [], [], [1, 2], [3], [4, 5], [], [6],
  ]);
  assert.equal(example.turns[3].steps[0].decided, "refused", "too much is said before there is a price");
  assert.equal(example.turns[6].steps[0].moved, true);
});
