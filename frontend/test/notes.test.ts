import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { CURRENCIES } from "../src/countries.ts";
import { matrixTo } from "../src/hall/flat.ts";
import { BUNDLES, counted, dollarName, DOLLARS, fan, IN_FRONT, inDrawer, OTHERS } from "../src/hall/notes.ts";

const root = (path: string) => fileURLToPath(new URL(`../../${path}`, import.meta.url));
/** What the words under the notes add up to. */
const read = (words: string) => words.split(", ").filter(Boolean).reduce((all, part) => {
  const [, many = "1", worth, cents] = part.match(/^(?:([\d,]+) × )?(?:\$(\d+)|(\d+)¢)$/) ?? assert.fail(`"${part}" can't be read`);
  return all + Number(many.replace(",", "")) * (worth ? Number(worth) * 100 : Number(cents));
}, 0);

test("the words under the dollars add up to the sum, and name no note above a hundred", () => {
  assert.equal(counted(2500), "25 × $100");
  assert.equal(counted(300), "3 × $100");
  assert.equal(counted(1240), "12 × $100, 2 × $20");
  assert.equal(counted(482.11), "4 × $100, $50, $20, $10, 2 × $1, 11¢");
  for (const sum of [0, 0.4, 1, 10.99, 99.97, 135, 999.99, 4000, 12345.67, 250_000]) assert.equal(read(counted(sum)), Math.round(sum * 100), `${sum} dollars`);
  assert.ok(DOLLARS.every(({ worth }) => worth <= 100));
});

test("up to three of a kind lie loose with their numbers in sight, and more are a stack", () => {
  assert.deepEqual(fan(300).map(({ worth }) => worth), [100, 100, 100]);
  const tops = fan(300).map(({ at }) => at[1]);
  assert.ok(tops[1] - tops[0] > 35 && tops[2] - tops[1] > 35, `one covers another's number: ${tops}`);
  assert.deepEqual(fan(170).map(({ worth }) => worth), [20, 50, 100], "the largest lies in front");
  assert.deepEqual(fan(300).at(-1)!.at, DOLLARS[0].at, "and in its own place");
  assert.ok(fan(500).length === 5 && fan(250_000).length < 12, "a stack is a few pictures, not one for each note");
  assert.deepEqual(fan(0.6), []);
  assert.equal(dollarName(fan(20)), "Dollars, 1890");
  assert.equal(dollarName(fan(250)), "Dollars, 1918 and 1890");
});

test("from eight hundreds on they are a banded bundle, as thick as the number says", () => {
  const front = (sum: number) => fan(sum).at(-1)!.file;
  assert.deepEqual([700, 800, 1240, 2500, 4000, 90_000].map(front), ["usd-100-1890-back", "usd-100-bundle-10", "usd-100-bundle-10", "usd-100-bundle-25", "usd-100-bundle-50", "usd-100-bundle-50"]);
  assert.equal(fan(2500).length, 1);
  assert.equal(dollarName(fan(2500)), "Dollars, 1890");
});

test("beside the balance each of them has a picture too", () => {
  for (const { file } of [...DOLLARS, ...BUNDLES]) for (const end of [".avif", ".webp", "-sun.avif", "-sun.webp"]) assert.ok(existsSync(root(`frontend/src/hall/pictures/notes/${file}-right${end}`)), file + end);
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

test("a flat sheet lies with its corners where they belong", () => {
  const corners: [number, number][] = [[1463, 745], [1705, 759], [1764, 841], [1486, 822]];
  const m = matrixTo(660, 270, corners).slice(9, -1).split(",").map(Number);
  [[0, 0], [660, 0], [660, 270], [0, 270]].forEach(([x, y], i) => {
    const w = m[3] * x + m[7] * y + m[15];
    const at = [(m[0] * x + m[4] * y + m[12]) / w, (m[1] * x + m[5] * y + m[13]) / w];
    assert.ok(Math.hypot(at[0] - corners[i][0], at[1] - corners[i][1]) < 0.5, `corner ${i} is at ${at}`);
  });
});

test("the drawer of the cash register opens only on a picture that is the sum", () => {
  for (const [sum, what] of [[1, "1"], [20, "20"], [100, "100"], [200, "two"], [250, "two-fifty"], [300, "three"], [1000, "bundle"], [4000, "bundle"]] as const) assert.equal(inDrawer(sum), what);
  for (const sum of [0, 2, 40, 120, 400, 482, 1240, 2500.5, 20.5]) assert.equal(inDrawer(sum), "", `${sum}`);
  const [back, ...rest] = fan(250, 40, IN_FRONT, 2.2);
  assert.equal(back.worth, 50);
  assert.ok(rest.every(({ at }) => at[0] - back.at[0] >= 40), "its number is in sight at the left");
});
