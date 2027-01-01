// The green slip is printed as a banknote, and its lines are really drawn.
import assert from "node:assert/strict";
import { asked, inBrowser, part, pause, says, settles, startCall, type Page } from "./page.ts";

/** How much of a canvas has ink on it, from 0 to 1. What WebGL has drawn can only be read in the frame that drew it, so this looks at many. */
const inked = (page: Page, which: string) => page.evaluate(async (which) => {
  let most = 0;
  for (let i = 0; i < 40 && most < 0.05; i++) {
    await new Promise(requestAnimationFrame);
    const from = document.querySelector<HTMLCanvasElement>(which);
    if (!from?.width) continue;
    const to = Object.assign(document.createElement("canvas"), { width: from.width, height: from.height }).getContext("2d")!;
    to.drawImage(from, 0, 0);
    const { data } = to.getImageData(0, 0, from.width, from.height);
    let many = 0;
    for (let n = 3; n < data.length; n += 4) if (data[n] > 40) many++;
    most = Math.max(most, many / (data.length / 4));
  }
  return most;
}, which);
const printed = async (page: Page, when: string) => {
  await settles(page, () => (document.querySelector(".paper.banknote .note-lines") ? "" : "the slip is plain paper"), undefined, 15);
  const much = await inked(page, ".note-lines");
  assert.ok(much > 0.05, `${when}: its waves aren't drawn, only ${(much * 100).toFixed(1)} % has ink`);
};
const lying = (page: Page) => page.evaluate(() => [...document.querySelectorAll<HTMLElement>(".id-card-place")].map((one) => one.dataset.where));

for (const size of ["wide screen", "phone"] as const) {
  inBrowser(`the slip's waves are drawn with both cards on the counter and after they have gone, ${size}`, async (open) => {
    const page = await open({ size, draws3D: true });
    await startCall(page);
    await says(page, part(0));
    await settles(page, () => (document.querySelectorAll(".id-card-place").length === 2 ? "" : "the two cards aren't there"), undefined, 15);
    await printed(page, "with both cards");
    for (const which of [".id-card-place.identity canvas", ".id-card-place.bank canvas"]) assert.ok((await inked(page, which)) > 0.05, `${which} is empty`);
    for (const n of [1, 2, 3]) await says(page, part(n));
    await settles(page, () => ([...document.querySelectorAll<HTMLElement>(".id-card-place")].every((one) => one.dataset.where === "gone") ? "" : "the cards still lie there"), undefined, 15);
    await pause(1200);
    await printed(page, `after the cards have gone (${await lying(page)})`);
  });
}

inBrowser("a browser that takes a good line for 3g still gets the slip's waves and the hall", async (open) => {
  const page = await open({ size: "wide screen", draws3D: true, line: { effectiveType: "3g" } });
  await startCall(page);
  await says(page, part(0));
  await printed(page, "told 3g");
  await settles(page, () => (document.querySelectorAll(".id-card-place").length === 2 ? "" : "the cards aren't there"), undefined, 15);
});

inBrowser("on a line that is slow indeed the slip is printed once the call stands, and with the data saver on it stays plain", async (open) => {
  const slow = await open({ size: "phone", draws3D: true, line: { effectiveType: "3g" }, slow: 40 });
  await settles(slow, () => (document.fonts.status === "loaded" && document.documentElement.dataset.up === "" ? "" : "the first screen isn't there"), undefined, 15);
  await startCall(slow);
  assert.ok(!asked.some((path) => /\/note-/.test(path)), "not before he has been heard");
  await says(slow, part(0));
  await printed(slow, "a slow line");
  const saver = await open({ size: "phone", draws3D: true, line: { saveData: true } });
  await startCall(saver);
  await says(saver, part(0));
  await pause(4000);
  assert.equal(await saver.evaluate(() => document.querySelectorAll(".note-lines").length), 0);
  assert.ok(!asked.some((path) => /\/note-/.test(path)));
});

inBrowser("when the graphics card starts anew, the lines of the slip and of both cards come back", async (open) => {
  const page = await open({ size: "wide screen", draws3D: true }), all = [".note-lines", ".id-card-place.identity canvas", ".id-card-place.bank canvas"];
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelectorAll(".id-card-place").length === 2 ? "" : "the two cards aren't there"), undefined, 15);
  await printed(page, "before");
  await page.evaluate(async (all) => {
    const cards = all.map((one) => document.querySelector<HTMLCanvasElement>(one)!.getContext("webgl2")!.getExtension("WEBGL_lose_context")!);
    for (const one of cards) one.loseContext();
    await new Promise((done) => setTimeout(done, 300));
    for (const one of cards) one.restoreContext();
  }, all);
  await settles(page, (all) => (all.some((one) => document.querySelector<HTMLCanvasElement>(one)!.getContext("webgl2")!.isContextLost()) ? "a canvas is still lost" : ""), all);
  for (const which of all) {
    let much = 0;
    for (let looks = 0; looks < 3 && much <= 0.05; looks++) much = await inked(page, which); // Between two pictures a canvas can read as empty.
    assert.ok(much > 0.05, `${which} stays empty`);
  }
});
