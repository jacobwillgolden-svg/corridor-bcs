// From frontend/: npm run test:page
// What the strict jury found (handover/award-jury.md), so that it doesn't come back.
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, settles, startCall, type Page } from "./page.ts";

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
