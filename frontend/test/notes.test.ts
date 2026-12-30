import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { CURRENCIES } from "../src/countries.ts";
import { matrixTo } from "../src/hall/flat.ts";
import { beside, dollarName, DOLLARS, fan, OTHERS } from "../src/hall/notes.ts";

const worth = (sum: number) => fan(sum).reduce((all, note) => all + note.worth, 0);
const root = (path: string) => fileURLToPath(new URL(`../../${path}`, import.meta.url));

test("the notes never add up to more than the sum, and only to less where notes can't show it", () => {
  for (const sum of [10, 135, 180, 250, 300, 500, 2500, 4000]) assert.equal(worth(sum), sum, `${sum} dollars`);
  for (const sum of [0, 0.4, 10.99, 999.99, 9999, 12345.67]) assert.ok(worth(sum) <= sum, `${sum} dollars`);
  for (const sum of [1, 99, 999, 9999, 90000]) assert.ok(fan(sum).length <= 9 && fan(sum).length > 0, `${sum} dollars`);
});

test("the largest note lies on top, in its own place", () => {
  const notes = fan(2500);
  assert.deepEqual(notes.map((note) => note.worth), [500, 1000, 1000]);
  assert.deepEqual(notes.at(-1)!.at, DOLLARS[0].at);
  assert.equal(new Set(notes.map((note) => note.at.join())).size, 3, "two lie on the same spot");
  assert.equal(dollarName(notes), "Dollars, 1890 and 1869");
  assert.equal(dollarName(fan(20)), "Dollars, 1890");
});

test("the one note beside a coin never shows more than the coin is worth", () => {
  for (const [sum, worth] of [[20, 20], [99.97, 50], [100, 100], [482.11, 100], [500.15, 500], [12_000, 1000], [1, 1]]) assert.equal(beside(sum)?.worth, worth, `${sum} dollars`);
  assert.equal(beside(0.6), undefined);
  for (const { file } of DOLLARS) for (const end of [".avif", ".webp", "-sun.avif", "-sun.webp"]) assert.ok(existsSync(root(`frontend/src/hall/pictures/notes/${file}-right${end}`)), file + end);
});

test("each note is there in the shade and in the sun, for every browser, and says where it comes from", () => {
  const sources = readFileSync(root("design/notes.md"), "utf8");
  for (const { file } of [...DOLLARS, ...Object.values(OTHERS)]) {
    for (const end of [".avif", ".webp", "-sun.avif", "-sun.webp"]) assert.ok(existsSync(root(`frontend/src/hall/pictures/notes/${file}${end}`)), file + end);
    assert.ok(sources.includes(`| ${file} |`), `${file} has no source`);
  }
});

test("the desk's countries are the ones the page knows", () => {
  const seed = readFileSync(root("backend/app/seed.py"), "utf8");
  const names = [...seed.matchAll(/^ {4}\("[A-Z]{2}", "([^"]+)"/gm)].map((found) => found[1]);
  assert.equal(names.length, 27);
  assert.deepEqual(names.sort(), Object.keys(CURRENCIES).sort());
});

test("our own paper lies with its corners where they belong", () => {
  const corners: [number, number][] = [[1463, 745], [1705, 759], [1764, 841], [1486, 822]];
  const m = matrixTo(660, 270, corners).slice(9, -1).split(",").map(Number);
  [[0, 0], [660, 0], [660, 270], [0, 270]].forEach(([x, y], i) => {
    const w = m[3] * x + m[7] * y + m[15];
    const at = [(m[0] * x + m[4] * y + m[12]) / w, (m[1] * x + m[5] * y + m[13]) / w];
    assert.ok(Math.hypot(at[0] - corners[i][0], at[1] - corners[i][1]) < 0.5, `corner ${i} is at ${at}`);
  });
});
