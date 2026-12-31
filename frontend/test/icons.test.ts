/** The red telephone in the tab, on a phone's home screen and beside the name. */
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

const at = (path: string) => new URL(`../public${path}`, import.meta.url);
const page = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const manifest = JSON.parse(readFileSync(at("/manifest.json"), "utf8")) as { icons: { src: string; sizes: string }[] };
/** How wide and high a PNG is, from its own first bytes. */
const size = (path: string) => {
  const file = readFileSync(at(path));
  return `${file.readUInt32BE(16)}x${file.readUInt32BE(20)}`;
};

test("every icon that the page and its manifest name is there, in the size they say", () => {
  const linked = [...page.matchAll(/<link rel="(icon|apple-touch-icon|manifest)" href="([^"]+)"/g)].map(([, , path]) => path);
  assert.deepEqual(linked, ["/telephone-48.png", "/telephone.svg", "/telephone-180.png", "/manifest.json"]);
  for (const path of [...linked, ...manifest.icons.map((one) => one.src)]) assert.ok(existsSync(at(path)), path);
  assert.equal(size("/telephone-48.png"), "48x48");
  assert.equal(size("/telephone-180.png"), "180x180");
  for (const { src, sizes } of manifest.icons) if (src.endsWith(".png")) assert.equal(size(src), sizes);
});
