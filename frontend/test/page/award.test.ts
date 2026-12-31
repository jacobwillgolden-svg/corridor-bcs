// From frontend/: npm run test:page
// What the strict jury found (handover/award-jury.md), so that it doesn't come back.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { test } from "node:test";
import { asked, built, inBrowser, part, pause, says, settles, startCall, type Page } from "./page.ts";

const READ_OUT = { type: "read_out", heard: true };

/** The words that can be seen in a box, whatever a screen reader finds there. */
const seenIn = (page: Page, box: string) =>
  page.evaluate((box) => [...document.querySelectorAll<HTMLElement>(`${box} *`)].filter((one) => [...one.childNodes].some((node) => node.nodeType === 3 && node.textContent!.trim())
    && !one.closest(".sr-only") && one.checkVisibility({ opacityProperty: true, visibilityProperty: true })).map((one) => one.textContent!.trim()), box);

inBrowser("the line that a phone's slip folds to is the only one on it, also once the slip is printed as a banknote", async (open) => {
  const page = await open({ draws3D: true });
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2), READ_OUT]);
  await settles(page, () => (document.querySelector(".paper.banknote") && document.querySelector(".hall.answered .gate-names") ? "" : "the slip isn't printed, or the hall isn't here"), undefined, 12);
  await says(page, part(3));
  await settles(page, () => (document.querySelector(".paper.folded .fold-line") ? "" : "the slip isn't folded"));
  await pause(700);
  const words = await seenIn(page, ".paper.folded");
  assert.ok(words.length > 0 && words.every((one) => /^Sent( to Maria, on its way, about \d+ minutes)?$/.test(one)), `on one line: ${words.join(" | ")}`);
  await settles(page, () => (document.querySelector(".folded") ? "the slip is still folded" : ""), undefined, 7);
  assert.ok((await seenIn(page, ".paper")).some((one) => /gates passed/.test(one)), "what was folded away comes back");
});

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
  const [style, words] = [...page.matchAll(/<noscript>(.*?)<\/noscript>/gs)].map((one) => one[1]);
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

/** What a screen reader is told, in the order it is told, from the parts of the page that speak by themselves. */
const listens = (page: Page) => page.evaluate(() => {
  const told: string[] = ((window as any).told = []);
  new MutationObserver((all) => {
    for (const box of new Set(all.map(({ target }) => (target.nodeType === 3 ? target.parentElement! : (target as Element)).closest("[role=status],[aria-live]")))) if (box?.textContent!.trim()) told.push(box.textContent!.trim());
  }).observe(document.body, { subtree: true, childList: true, characterData: true });
});
const told = (page: Page) => page.evaluate(() => (window as any).told as string[]);

inBrowser("a screen reader is told of each gate, of a price that ran out and of a refusal, and the page has a main part", async (open) => {
  const page = await open();
  await startCall(page, { quote_seconds: 3 });
  await listens(page);
  await says(page, [...part(0), ...part(1)]);
  await settles(page, () => ((window as any).told.includes("1 of 5 gates passed. Next: the amount") ? "" : "nothing of the first gate"));
  await says(page, part(2));
  await settles(page, () => ((window as any).told.includes("3 of 5 gates passed. Next: the read-back") ? "" : "nothing of the amount and the price"));
  await says(page, [READ_OUT]);
  await settles(page, () => ((window as any).told.includes("4 of 5 gates passed. Next: your clear yes") ? "" : "nothing of the read-back"));
  await settles(page, () => ((window as any).told.includes("Stopped at gate 3: the price ran out") ? "" : "nothing of the price that ran out"), undefined, 6);
  await says(page, [{ type: "tool", name: "prepare_transfer", result: { allowed: false }, reason: "The balance is short, so he offers the bank, which takes days." }]);
  await settles(page, () => ((window as any).told.some((one: string) => /Refused|Stopped at gate 2/.test(one)) ? "" : `nothing of the refusal: ${(window as any).told}`));
  const all = await told(page);
  assert.equal(new Set(all.filter((one) => /gate/.test(one))).size, all.filter((one) => /gate/.test(one)).length, `twice the same: ${all.join(" | ")}`);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("main")].map((one) => one.id)), ["call"]);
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
  await pause(300);
  assert.deepEqual(await moving(), { waves: 0, endless: 0 });
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await pause(300);
  assert.ok((await moving()).endless >= 5, "and they go on when it's in sight again");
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
