// From frontend/: npm run test:page
// What the strict jury found (handover/award-jury.md), so that it doesn't come back.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { test } from "node:test";
import { asked, built, inBrowser, part, pause, says, settles, startCall } from "./page.ts";

inBrowser("\"read-back\" is as wide with figures of one width as without, and the figures still are", async (open) => {
  const page = await open({ size: "laptop" });
  await settles(page, () => ([...document.fonts].some((one) => one.family === "Inter" && one.status === "loaded") ? "" : "the page's letters aren't here"), undefined, 8);
  const wide = await page.evaluate(() => {
    const box = Object.assign(document.createElement("span"), { style: "position:absolute;white-space:nowrap;font:400 100px Inter" });
    document.body.append(box);
    const width = (text: string, figures: string) => ((box.textContent = text), (box.style.fontVariantNumeric = figures), box.getBoundingClientRect().width);
    return { plain: width("-", "normal"), tabular: width("-", "tabular-nums"), one: width("1", "tabular-nums"), eight: width("8", "tabular-nums") };
  });
  assert.equal(wide.tabular, wide.plain);
  assert.equal(wide.one, wide.eight);
});

test("without script the page shows the hall, says so, and has no button that does nothing", async () => {
  const page = await readFile(join(await built(), "index.html"), "utf8");
  const [style, words = ""] = [...page.matchAll(/<noscript>(.*?)<\/noscript>/gs)].map((one) => one[1]);
  const pictures = [...style.matchAll(/url\(\/([^)]+)\)/g)].map((one) => one[1]);
  assert.equal(pictures.length, 2, style);
  for (const file of pictures) assert.ok((await readFile(join(await built(), file))).length > 10_000, file);
  assert.match(style, /\.start-row,\.below\{display:none/);
  assert.match(words, /needs JavaScript/);
});

inBrowser("on a large phone on its side the button is on the screen, and the headline and what is made up with it", async (open) => {
  const page = await open({ size: "laptop" });
  for (const [width, height] of [[915, 360], [932, 400], [960, 540]]) {
    await (page as any).setViewportSize({ width, height });
    await settles(page, () => !document.querySelector(".hero h1") ? "nothing is here yet" : [".hero h1", ".hero-line", ".start-row .primary"].filter((what) => { const { top, bottom } = document.querySelector(what)!.getBoundingClientRect(); return top < 0 || bottom > innerHeight; }).join(" and "));
  }
});

inBrowser("nothing in the hall moves and no wave is drawn while somebody reads further down", async (open) => {
  const page = await open({ size: "laptop" });
  await settles(page, () => (document.querySelector(".first-clocks.here .pendulum") ? "" : "no clocks"), undefined, 8);
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".hall.answered .pendulum") && document.querySelector("#regulators") ? "" : "the hall or the page below isn't here"), undefined, 8);
  const moving = () => page.evaluate(async () => {
    let waves = 0;
    const clear = CanvasRenderingContext2D.prototype.clearRect;
    CanvasRenderingContext2D.prototype.clearRect = function (...where) { waves += this.canvas.className === "wave" ? 1 : 0; clear.apply(this, where); };
    await new Promise((done) => setTimeout(done, 500));
    CanvasRenderingContext2D.prototype.clearRect = clear;
    return { waves, endless: document.querySelector(".hero")!.getAnimations({ subtree: true }).filter((one) => one.playState === "running" && one.effect!.getComputedTiming().endTime === Infinity).length };
  });
  const seen = await moving();
  assert.ok(seen.waves > 5 && seen.waves < 40 && seen.endless >= 5, JSON.stringify(seen));
  await page.evaluate(() => document.querySelector("#regulators")!.scrollIntoView({ behavior: "instant" }));
  /** A busy machine takes a while to tell the page what is in sight. */
  const comesTo = async (right: (now: Awaited<ReturnType<typeof moving>>) => boolean, what: string) => {
    let now = await moving();
    for (let i = 0; i < 6 && !right(now); i++) now = await moving();
    assert.ok(right(now), `${what}: ${JSON.stringify(now)}`);
  };
  await comesTo(({ waves, endless }) => !waves && !endless, "it goes on out of sight");
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await comesTo(({ waves, endless }) => waves > 5 && endless >= 5, "it doesn't go on when it's in sight again");
});

inBrowser("on a phone a finger has 44 px for the links and buttons of the hall that stand by themselves", async (open) => {
  const page = await open();
  const low = () => page.evaluate(() => [...document.querySelectorAll<HTMLElement>(".made-by a, .to-record, .start-row button, .quote-more")].filter((one) => one.getClientRects().length).flatMap((one) => {
    const box = one.getBoundingClientRect(), more = getComputedStyle(one, "::after"), up = more.position === "absolute" ? -parseFloat(more.top) - parseFloat(more.bottom) : 0;
    return box.height + up >= 44 ? [] : [`${one.textContent} ${Math.round(box.height + up)} px`];
  }));
  await settles(page, () => (document.querySelector(".foot") ? "" : "the page below isn't here"), undefined, 8);
  if (await page.evaluate(() => matchMedia("(pointer: coarse)").matches)) assert.deepEqual(await low(), []);
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2)]);
  await settles(page, () => (document.querySelector(".quote-more") ? "" : "no price"));
  if (await page.evaluate(() => matchMedia("(pointer: coarse)").matches)) assert.deepEqual(await low(), []);
});

inBrowser("a finger on a button shows at once, before the page has done anything", async (open) => {
  const page = await open();
  await settles(page, () => (document.documentElement.dataset.up === "" ? "" : "the page isn't up"), undefined, 8);
  await pause(1200); // It has slid in.
  const look = () => page.evaluate(() => getComputedStyle(document.querySelector(".start-row .primary")!).filter);
  const [x, y] = await page.evaluate(() => { const { left, top } = document.querySelector(".start-row .primary")!.getBoundingClientRect(); return [left + 20, top + 20]; });
  assert.equal(await look(), "none");
  await page.mouse.move(x, y);
  await page.mouse.down();
  assert.match(await look(), /brightness/);
  await page.mouse.move(x, y + 300); // Let go somewhere else, it isn't a tap.
  await page.mouse.up();
  assert.equal(await page.evaluate(() => document.querySelector(".call-panel")), null);
});

inBrowser("on a good line the hall's picture is asked for with the rest of the page, once and in one size", async (open) => {
  const page = await open({ size: "laptop" });
  await settles(page, () => (document.querySelector(".hall .first.here") ? "" : "no picture"), undefined, 8);
  const hall = asked.filter((path) => /first-(wide|phone)-/.test(path));
  assert.equal(hall.length, 1, hall.join());
  assert.match(hall[0], /first-wide-.*avif/);
  assert.ok(asked.indexOf(hall[0]) < asked.findIndex((path) => /\/Rest-|\/Clocks-/.test(path)), "it came after the page below");
});

inBrowser("when a part of the page fails, the hall stays, it's said out loud, and the page can be loaded again", async (open) => {
  const page = await open();
  await settles(page, () => (document.documentElement.dataset.up === "" ? "" : "the page isn't up"), undefined, 8);
  await pause(600);
  await page.evaluate(() => { (window as any).ResizeObserver = class { constructor() { throw new Error("broken for the test"); } }; });
  await page.click(".start-row .primary");
  await settles(page, () => (/desk closed for a moment/.test(document.querySelector("main [role=alert] h1")?.textContent ?? "") ? "" : "nothing is said"));
  await settles(page, () => (document.querySelector<HTMLImageElement>(".page-broken .first.here")?.naturalWidth ? "" : "no hall"));
  await page.click(".page-broken .primary");
  await settles(page, () => (/Start a call/.test(document.querySelector(".start-row .primary")?.textContent ?? "") ? "" : "the page isn't loaded again"), undefined, 6);
});
