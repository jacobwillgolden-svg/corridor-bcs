// The payment's number is on the slip in the call and after it. Nothing on the page calls it a receipt: he says that there is none in this demo.
import assert from "node:assert/strict";
import { inBrowser, part, says, settles, startCall, type Page, type Size } from "./page.ts";

const saysReceipt = (page: Page) => page.evaluate(() => /.{0,30}receipt.{0,30}/i.exec(`${document.body.innerText} ${[...document.querySelectorAll("[aria-label], [title]")].map((one) => `${one.getAttribute("aria-label")} ${one.getAttribute("title")}`).join(" ")}`)?.[0] ?? "");

const LONG = new Date(2026, 11, 28, 12, 48).getTime() / 1000; // As wide as a time gets.
const SENT = [...part(0), ...part(1), ...part(2), { type: "read_out", heard: true }, ...part(3)].map((one: any) => (one.result?.receipt ? { ...one, result: { ...one.result, receipt: { ...one.result.receipt, sent_at: LONG } } } : one));
/** What is wrong with the way `what` can be read: cut off, covered or outside the window. */
const unread = (page: Page, what: string) => page.evaluate((what) => {
  const one = [...document.querySelectorAll<HTMLElement>(what)].find((each) => each.getClientRects().length);
  if (!one) return `${what} isn't there`;
  if (one.textContent !== "PAY-24020") return `it says ${one.textContent}`;
  if (one.getClientRects().length > 1) return "it is broken over two lines";
  const { left, right, top, bottom } = one.getBoundingClientRect(), size = parseFloat(getComputedStyle(one).fontSize);
  if (left < 0 || right > innerWidth || top < 0 || bottom > innerHeight) return `it is outside the window: ${[left, right, top, bottom].map(Math.round)} of ${innerWidth} x ${innerHeight}`;
  if (size < 12) return `its letters are ${size}px`;
  return [left + 2, (left + right) / 2, right - 2].every((x) => one.contains(document.elementFromPoint(x, (top + bottom) / 2))) ? "" : "something lies over it";
}, what);

for (const size of ["wide screen", "laptop", "phone", "short phone", "small phone"] as Size[]) {
  inBrowser(`the payment's number can be read after hanging up, ${size}`, async (open) => {
    const page = await open({ size });
    await startCall(page, { mode: "demo" });
    await says(page, SENT);
    await settles(page, () => (document.querySelector(".quote-sent .receipt-number")?.textContent === "PAY-24020" ? "" : "the slip in the call has no number"));
    assert.match(await page.evaluate(() => document.querySelector(".quote-sent")!.textContent!), /Payment number.*PAY-24020.*Made-up money/);
    assert.equal(await page.evaluate(() => { const row = document.querySelector(".receipt-number")!.closest("div")!, name = row.querySelector("dt")!.getClientRects().length, tall = row.offsetHeight; return name === 1 && tall < 1.5 * parseFloat(getComputedStyle(row).lineHeight) ? "" : `the row is ${tall}px high`; }), "");
    assert.equal(await saysReceipt(page), "");
    await page.click(".end");
    await settles(page, () => (document.querySelector(".kept") ? "" : "the slip is gone"));
    await page.evaluate(() => new Promise((done) => setTimeout(done, 900)));
    assert.equal(await unread(page, ".kept .receipt-line b"), "");
    assert.match(await page.evaluate(() => document.querySelector<HTMLElement>(".kept")!.innerText), /made[ -]up/i, "the slip doesn't say that the money is made up");
    assert.match(await page.evaluate(() => document.querySelector(".kept")!.textContent!), /Payment number PAY-24020/);
    assert.notEqual(await page.evaluate(() => getComputedStyle(document.querySelector(".kept .receipt-line span")!).display), "none", "it isn't read out");
    assert.equal(await saysReceipt(page), "");
  });
}

for (const size of ["laptop", "phone", "short phone", "small phone"] as Size[]) {
  inBrowser(`after a swap the slip says what it brought, and the number is on it, ${size}`, async (open) => {
    const coin = { kind: "buy_coin", coin: "BTC", coin_amount: 0.002164, amount_usd: 200, fee_usd: 1, rate: 92416.27, desk_rate: 92878.35 };
    const page = await open({ size });
    await startCall(page, { mode: "demo" });
    await says(page, SENT.filter((one) => one.name !== "prepare_transfer").map((one) => {
      const result = one.result as Record<string, object>;
      if (one.name === "get_quote") return { ...one, result: { ...result, ...coin } };
      return one.name === "confirm_transfer" ? { ...one, result: { ...result, to: "", receipt: { ...result.receipt, ...coin, to: "" } } } : one;
    }));
    await settles(page, () => (document.querySelector(".quote-sent .receipt-number") ? "" : "the slip in the call has no number"));
    await page.click(".end");
    await settles(page, () => (/^Swapped/.test(document.querySelector(".kept")?.textContent ?? "") ? "" : "there is no slip of the swap"));
    await page.evaluate(() => new Promise((done) => setTimeout(done, 900)));
    assert.match(await page.evaluate(() => document.querySelector(".kept")!.textContent!), /You got 0\.002164 BTC\./);
    assert.equal(await unread(page, ".kept .receipt-line b"), "");
  });
}

inBrowser("a server that sends no payment number gets the slip without one", async (open) => {
  const page = await open({ size: "phone" });
  await startCall(page, { mode: "demo" });
  await says(page, SENT.map((one) => (one.name === "confirm_transfer" ? { ...one, result: { ...(one.result as object), receipt: undefined } } : one)));
  await settles(page, () => (document.querySelector(".quote-sent") ? "" : "it isn't sent"));
  assert.equal(await page.evaluate(() => document.querySelectorAll(".receipt-number").length), 0);
  await page.click(".end");
  await settles(page, () => (document.querySelector(".kept") ? "" : "the slip is gone"));
  assert.equal(await page.evaluate(() => document.querySelectorAll(".receipt-line").length), 0);
});

inBrowser("somebody else who takes the phone doesn't get the number of the one before", async (open) => {
  const page = await open({ size: "laptop" });
  await startCall(page, { mode: "demo" });
  await says(page, SENT);
  await settles(page, () => (document.querySelector(".receipt-number") ? "" : "there is no number"));
  await says(page, [{ type: "stage", stage: "verification" }]);
  await settles(page, () => (document.querySelector(".receipt-number") ? "the number is still there" : ""));
  await page.click(".end");
  await settles(page, () => (document.querySelector(".kept") ? "" : "the slip is gone"));
  assert.equal(await page.evaluate(() => document.querySelectorAll(".receipt-line").length), 0);
});
