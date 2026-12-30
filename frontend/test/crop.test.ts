import assert from "node:assert/strict";
import { test } from "node:test";
import { CARD_ENDS, crop, LONGEST, PHONE, PICTURE, SEEN } from "../src/hall/crop.ts";

/** Window, and the part of it that no words cover. */
const WINDOWS: [string, [number, number], [left: number, bottom: number]][] = [
  ["phone", [390, 664], [0, 300]], ["short phone", [375, 553], [0, 230]], ["small phone", [320, 568], [0, 230]], ["tall phone", [430, 932], [0, 560]], ["phone on its side", [750, 342], [0, 342]],
  ["laptop", [1366, 650], [480, 650]], ["computer", [1440, 810], [480, 810]], ["high window", [1440, 900], [480, 900]], ["wide", [1920, 960], [480, 960]], ["very wide", [2560, 1300], [480, 1300]],
  ["tablet", [1024, 1366], [480, 1366]],
];

for (const [name, [width, height], [left, bottom]] of WINDOWS) {
  test(`the receiver, the money and the rate are in sight, ${name}`, () => {
    const phone = width < 900, side = phone && width > height;
    const free = { left, right: side ? width * 0.4 : width, top: 0, bottom };
    const { scale, x, y } = crop({ width, height }, free, phone);
    const has = phone ? PHONE : { from: 0, to: PICTURE.width };
    assert.ok(has.from * scale + x <= (left ? width * 0.08 : 0) + 0.5 && has.to * scale + x >= free.right - 0.5, "it leaves a strip at the side");
    assert.ok(y <= 0, "it leaves a strip above");
    assert.ok(336 * scale <= free.right * (phone ? LONGEST.phone : LONGEST.wide) + 0.5 && 336 * scale <= 560, `a note is ${Math.round(336 * scale)} px long`);
    assert.ok(SEEN.bottom * scale + y <= free.bottom + 1, "the rate is behind the words");
    assert.ok(SEEN.top * scale + y >= -0.5, "the receiver is above the window");
    assert.ok(SEEN.right * scale + x <= free.right + 1, "the other note is outside");
    if (phone) {
      const card = crop({ width, height }, free, phone, undefined, CARD_ENDS);
      assert.ok(card.y <= 0 && CARD_ENDS * card.scale + card.y <= free.bottom + 1, "the card is behind the words");
    }
    if (left) assert.ok(SEEN.left * scale + x >= left - 1, "the dollars are behind the words");
  });
}
