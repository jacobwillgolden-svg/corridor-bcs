// The library globe beside the drawers: it turns to the open one, a hand spins it, and a tap on a country opens its drawer.
import assert from "node:assert/strict";
import { asked, inBrowser, pause, settles } from "./page.ts";
import scene from "../../src/sections/globe/globe.json" with { type: "json" };

const comes = async (page: any) => {
  await settles(page, () => (document.querySelector("#regulators") ? "" : "the page below isn't there"), undefined, 12);
  await page.evaluate(() => document.querySelector("#regulators")!.scrollIntoView({ behavior: "instant" }));
};
const turns = (page: any) => settles(page, () => (document.querySelector(".library-globe canvas.turns") ? "" : "the globe doesn't turn"), undefined, 15);
const pin = (page: any) => page.evaluate(() => {
  const one = document.querySelector(".library-pin")!, { left, top, width, height } = one.getBoundingClientRect();
  return { x: left + width / 2, y: top + height / 2, here: one.classList.contains("here") };
});
const open_ = (page: any) => page.evaluate(() => document.querySelector<HTMLSelectElement>(".one-drawer select")!.value);
const rests = async (page: any) => {
  for (let before = "", same = 0; same < 3; await pause(60)) {
    const now = JSON.stringify(await pin(page));
    same = now === before ? same + 1 : 0;
    before = now;
  }
  return pin(page);
};
const picks = (page: any, iso: string) => page.evaluate((iso: string) => document.querySelector<HTMLInputElement>(`.drawer [value="${iso}"]`)!.click(), iso);

inBrowser("the large globe turns to every country that has a drawer, and a tap there opens it", async (open) => {
  const page: any = await open({ size: "laptop" });
  await comes(page);
  await turns(page);
  const all = Object.keys(scene.places), wrong: string[] = [];
  for (const [n, iso] of all.entries()) {
    await page.emulateMedia({ reducedMotion: "reduce" }); // It stands there at once.
    await picks(page, iso);
    await pause(60);
    const at = await pin(page);
    if (!at.here) wrong.push(`${iso} isn't in sight`);
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await pause(30);
    // Another drawer, and before the globe has begun to turn there, a tap on this one.
    const opened = await page.evaluate(async ({ x, y, other }: { x: number; y: number; other: string }) => {
      const canvas = document.querySelector(".library-globe canvas")!;
      document.querySelector<HTMLInputElement>(`.drawer [value="${other}"]`)!.click();
      for (const type of ["pointerdown", "pointerup"]) canvas.dispatchEvent(new PointerEvent(type, { pointerId: 1, clientX: x, clientY: y, bubbles: true, pointerType: "touch" }));
      await new Promise((done) => setTimeout(done, 30));
      return document.querySelector<HTMLSelectElement>(".one-drawer select")!.value;
    }, { x: at.x, y: at.y, other: all[(n + 1) % all.length] });
    if (opened !== iso) wrong.push(`a tap on ${iso} opens ${opened}`);
  }
  assert.deepEqual(wrong, []);
});

inBrowser("a hand spins the large globe, it runs out, and the next drawer turns it back", async (open) => {
  const page: any = await open({ size: "laptop" });
  await comes(page);
  await turns(page);
  const from = await rests(page);
  await page.mouse.move(from.x - 60, from.y + 60);
  await page.mouse.down();
  for (let n = 1; n <= 6; n++) {
    await page.mouse.move(from.x - 60 + n * 9, from.y + 60);
    await pause(16);
  }
  const held = await pin(page);
  await page.mouse.up();
  await pause(250);
  const later = await pin(page);
  assert.ok(held.x > from.x + 15, `under the hand it goes along: ${from.x} to ${held.x}`);
  assert.ok(later.x > held.x + 2 || !later.here, `let go, it runs on: ${held.x} to ${later.x}`);
  await rests(page);
  assert.equal(await open_(page), "ISR", "a spin opens no drawer");
  await picks(page, "JPN");
  assert.ok((await rests(page)).here, "Japan comes into sight");
});

inBrowser("with less motion the large globe is there at once, and with the data saver only its picture", async (open) => {
  const calm: any = await open({ size: "phone" });
  await calm.emulateMedia({ reducedMotion: "reduce" });
  await comes(calm);
  await turns(calm);
  await calm.selectOption(".one-drawer select", "BRA");
  await pause(120);
  const first = await pin(calm);
  await pause(300);
  assert.deepEqual(await pin(calm), first);
  assert.ok(first.here);

  const before = asked.length;
  const saver: any = await open({ line: { saveData: true } });
  await settles(saver, () => (document.querySelector(".to-record") ? "" : "there is no way to the page below"), undefined, 8);
  await saver.click(".to-record"); // This fetches it.
  await comes(saver);
  await settles(saver, () => (document.querySelector<HTMLImageElement>(".library-globe img")?.naturalWidth ? "" : "no picture of the globe"));
  await pause(500);
  assert.deepEqual(asked.slice(before).filter((path) => /turning-|places-|shine-/.test(path)), []);
});
