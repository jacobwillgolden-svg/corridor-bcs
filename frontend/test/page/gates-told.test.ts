// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, says, settles, startCall, type Page } from "./page.ts";

const READ_OUT = { type: "read_out", heard: true };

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
