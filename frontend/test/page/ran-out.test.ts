// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, says, settles, startCall } from "./page.ts";

inBrowser("once the price has run out there is no yes to press, only a new price", async (open) => {
  const page = await open({ size: "laptop" });
  await startCall(page, { quote_seconds: 2 });
  await says(page, [...part(0), ...part(1), ...part(2), { type: "read_out", heard: true }]);
  await settles(page, () => (/^Yes, send it/.test(document.querySelector(".suggest .primary")?.textContent ?? "") ? "" : "no yes while the price holds"));
  await settles(page, () => (document.querySelector(".suggest .primary")?.textContent === "Get a new price" ? "" : "the old price can still be said yes to"), undefined, 5);
  assert.ok(!(await page.evaluate(() => [...document.querySelectorAll(".suggest button")].some((one) => /yes/i.test(one.textContent!)))));
  await page.click(".suggest .primary");
  assert.deepEqual(await page.evaluate(() => (window as any).desk.sent.at(-1).text), "Get me a new price.");
  await says(page, part(2));
  await settles(page, () => (/^Yes, send it/.test(document.querySelector(".suggest .primary")?.textContent ?? "") ? "" : "no yes to the new price"));
});
