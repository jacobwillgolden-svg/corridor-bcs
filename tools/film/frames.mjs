/** How long the page's own work for a frame takes, with the processor slowed down as many times, moment by moment. Without a graphics chip the drawing itself
 *  says nothing here, so this counts what the main thread does: script, styles, layout and handing over.
 *
 *    node tools/film/frames.mjs phone 4 [--dist frontend/dist]
 */
import { readFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { browser, serve, SIZES } from "./camera.mjs";

const [, , size, times] = process.argv, at = process.argv.indexOf("--dist"), ROOT = resolve(import.meta.dirname, "../..");
const { url, close } = await serve(resolve(at > 0 ? process.argv[at + 1] : join(ROOT, "frontend/dist"))), chromium = await browser(), phone = size === "phone";
const context = await chromium.newContext({ viewport: SIZES[size], isMobile: phone, hasTouch: phone, deviceScaleFactor: 1 }), page = await context.newPage(), told = await context.newCDPSession(page);
await page.goto(`${url}?live`);
await page.waitForTimeout(3500);
await told.send("Performance.enable", { timeDomain: "threadTicks" }).catch(() => told.send("Performance.enable"));
await told.send("Emulation.setCPUThrottlingRate", { rate: +times });
await page.evaluate(() => {
  let last = 0;
  window.gaps = [];
  const frame = (now) => (last && window.gaps.push(now - last), (last = now), requestAnimationFrame(frame));
  requestAnimationFrame(frame);
});
const messages = JSON.parse(await readFile(join(ROOT, "frontend/test/page/transfer.json"), "utf8"));
const ends = messages.flatMap((message, at) => (message.type === "state" && message.state === "listening" ? [at + 1] : [])), part = (n) => messages.slice(n ? ends[n - 1] : 0, ends[n]);
const says = (list) => page.evaluate((list) => window.desk.says(list), list);
const rows = [];
const read = async () => Object.fromEntries((await told.send("Performance.getMetrics")).metrics.map(({ name, value }) => [name, value]));
async function during(name, ms, act) {
  await page.evaluate(() => void (window.gaps.length = 0));
  const before = await read();
  await act();
  await page.waitForTimeout(ms);
  const after = await read(), gaps = (await page.evaluate(() => window.gaps)).sort((a, b) => a - b), each = (what) => ((after[what] - before[what]) * 1000) / gaps.length;
  rows.push({ moment: name, frames: gaps.length, "main thread, ms a frame": +each("TaskDuration").toFixed(1), script: +each("ScriptDuration").toFixed(1), styles: +each("RecalcStyleDuration").toFixed(1), layout: +each("LayoutDuration").toFixed(1), "95 of 100 frames within": Math.round(gaps[Math.floor(gaps.length * 0.95)] ?? 0), longest: Math.round(gaps.at(-1) ?? 0) });
}
const press = async (what) => {
  const { x, y, width, height } = await page.evaluate((what) => document.querySelector(what).getBoundingClientRect().toJSON(), what);
  await page.mouse.click(x + width / 2, y + height / 2);
};
if (!phone) await during("the cursor", 1000, async () => { for (let i = 0; i < 20; i++) await page.mouse.move(700 + i * 25, 300 + i * 10); });
await during("lifting", 1300, () => press(".start-row .primary"));
await says([{ type: "ready", seconds: 300, quote_seconds: 90, mode: "live", mic: true, closed: "", opens: "" }, ...part(0), ...part(1)]);
await page.waitForTimeout(1500);
await during("amount, price", 2200, () => says(part(2).slice(0, 4)));
await says(part(2).slice(4));
await page.waitForTimeout(1500);
await during("read-back", 1200, async () => {});
await says([{ type: "read_out", heard: true }]);
await page.waitForTimeout(1200);
await during("sent", 2600, () => says(part(3)));
await page.waitForTimeout(3500);
await during("hanging up", 1300, () => press(".end"));
console.log(`${size}, ${times} times slower`);
process.argv.includes("--json") ? console.log("JSON" + JSON.stringify(rows)) : console.table(rows);
await chromium.close();
close();
