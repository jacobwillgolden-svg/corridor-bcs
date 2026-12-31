// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, startCall } from "./page.ts";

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
