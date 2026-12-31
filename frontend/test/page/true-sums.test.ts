// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, settles, startCall } from "./page.ts";

inBrowser("the slip never shows a sum that isn't true, not even for a moment", async (open) => {
  const page = await open({ size: "laptop" });
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await page.evaluate(() => {
    const seen = ((window as any).seen = new Set<string>());
    const look = () => {
      for (const one of document.querySelectorAll(".quote-sum, .quote-done, .quote-amount")) for (const sum of one.textContent!.match(/\$[\d,.]*\d/g) ?? []) seen.add(sum);
      requestAnimationFrame(look);
    };
    look();
  });
  await says(page, [...part(2), { type: "read_out", heard: true }]);
  await pause(900);
  await says(page, part(3));
  await pause(900);
  assert.deepEqual(await page.evaluate(() => [...(window as any).seen]), ["$2,500"]);
});

inBrowser("\"again\" means the transfer that has just gone out", async (open) => {
  const page = await open({ size: "laptop" });
  await startCall(page, { mode: "demo" });
  await says(page, [...part(0), ...part(1), ...part(2), { type: "read_out", heard: true }, ...part(3)]);
  await settles(page, () => ([...document.querySelectorAll(".suggest button")].some((one) => one.textContent === "Send Maria $2,500 again") ? "" : `there is ${document.querySelector(".suggest")?.textContent}`));
  await page.click(".suggest button:nth-of-type(2)");
  assert.equal(await page.evaluate(() => (window as any).desk.sent.at(-1).text), "Send 2500 dollars to Maria Gonzalez in Panama.");
});

inBrowser("after the call the slip of what was sent stays there, until the next call", async (open) => {
  const page = await open({ size: "wide screen" });
  await startCall(page, { mode: "demo" });
  await says(page, [...part(0), ...part(1), ...part(2), { type: "read_out", heard: true }, ...part(3)]);
  await settles(page, () => (document.querySelector(".quote-sent") ? "" : "it isn't sent"));
  await page.click(".end");
  await settles(page, () => (document.querySelector(".hero-copy .kept .quote-to")?.textContent === "You sent Maria $2,500." ? "" : `the slip says ${document.querySelector(".kept")?.textContent}`));
  await startCall(page);
  assert.equal(await page.evaluate(() => document.querySelectorAll(".kept").length), 0);
});
