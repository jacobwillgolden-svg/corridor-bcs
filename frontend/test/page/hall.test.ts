// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { asked, inBrowser, part, pause, says, settles, SIZES, startCall, type Page, type Size } from "./page.ts";

const QUOTED = part(2).find((message) => message.name === "get_quote")!;
const COLOMBIA = { ...QUOTED, result: { ...(QUOTED.result as object), destination_name: "Colombia", receive_currency: "COP", rate: 3420, receive_amount: 8_550_000 } };
const BITCOIN = {
  type: "tool", name: "get_quote", reason: "",
  result: { allowed: true, kind: "send_coin", coin: "BTC", coin_amount: 0.01, amount_usd: 482, fee_usd: 2.1, rate: 48200, receive_amount: 482, receive_currency: "USD", eta_minutes: 30, network: "Bitcoin", route: "Bitcoin network", routes: 1, rate_source: "live", rate_as_of: "2026-11-30" },
};
const READ_OUT = (heard: boolean) => ({ type: "read_out", heard });
const REFUSED = { type: "tool", name: "confirm_transfer", reason: "The caller hasn't given a clear yes.", result: { allowed: false } };

/** Which gates are open and which is red, how far the slip says it has come, and where the light lies: over the dollars, the rate or the other money. */
const seen = () => ({
  gates: [...document.querySelectorAll(".gate")].map((gate) => (gate.classList.contains("open") ? "Y" : "-")).join(""),
  names: [...document.querySelectorAll(".gate-names li")].map((one) => ({ yes: "Y", no: "N", pale: "-" })[one.className]).join(""),
  words: document.querySelector(".gate-line")?.textContent ?? "",
  light: [...document.querySelectorAll(".sun")].findIndex((one) => one.classList.contains("here")),
});
const shows = (page: Page, want: Partial<ReturnType<typeof seen>>) =>
  settles(page, ([look, want]) => {
    const now = new Function(`return (${look})()`)();
    return Object.entries(want).every(([what, value]) => now[what] === value) ? "" : `it shows ${JSON.stringify(now)}, not ${JSON.stringify(want)}`;
  }, [seen.toString(), want] as const);

/** A call in the hall, with its pictures. */
async function inTheHall(open: Parameters<Parameters<typeof inBrowser>[1]>[0], visit: Parameters<typeof open>[0] = {}): Promise<Page> {
  const page = await open(visit);
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  return page;
}

inBrowser("the gates, the slip and the light go with what the server has let through", async (open) => {
  const page = await inTheHall(open);
  await shows(page, { gates: "-----", names: "-----", light: -1, words: "5 gates before money moves. First: who's calling" });
  await says(page, part(1));
  await shows(page, { gates: "Y----", light: -1, words: "1 of 5 gates passed. Next: the amount" });
  await says(page, part(2));
  await shows(page, { gates: "YYY--", light: 0, words: "3 of 5 gates passed. Next: the read-back" });
  await says(page, [READ_OUT(true)]);
  await shows(page, { gates: "YYYY-", light: 0, words: "4 of 5 gates passed. Next: your clear yes" });
  await says(page, [{ type: "you", text: "Is it my friend's idea?" }, REFUSED]);
  await shows(page, { gates: "YYYY-", names: "YYYYN", light: 0, words: "Stopped at gate 5: no clear yes" });
  await says(page, [READ_OUT(false)]);
  await shows(page, { gates: "YYY--" });
  await says(page, [READ_OUT(true), { type: "you", text: "Yes, send it." }]);
  await shows(page, { gates: "YYYY-", names: "YYYY-", light: 1 });
  await says(page, [...part(3), READ_OUT(false)]);
  await shows(page, { gates: "YYYYY", light: 2, words: "All 5 gates passed" });
});

inBrowser("when the line drops after a yes, the light doesn't reach the other money and the capsule doesn't go", async (open) => {
  const page = await inTheHall(open);
  await says(page, [...part(1), ...part(2), READ_OUT(true), { type: "you", text: "Yes, send it." }]);
  await shows(page, { gates: "YYYY-", light: 1 });
  await page.evaluate(() => (window as any).desk.breaks());
  await pause(1500);
  await shows(page, { gates: "YYYY-", light: 1 });
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".capsule")!).opacity), "1");
});

inBrowser("only the money that is needed is fetched, none before a price, and what comes late or never moves nothing", async (open) => {
  let come = () => {};
  const money = () => asked.filter((path) => /-\d.*-(front|back)|(coin|pan|beam|stand)-/.test(path)).map((path) => path.split("/").pop()!);
  const page = await open({ hold: /cop-100/, until: new Promise<void>((done) => (come = done)), lose: /usd-500-/, never: true });
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  await pause(300);
  assert.deepEqual(money(), [], "before a price");
  const places = () => JSON.stringify([".paper", ".captions", ".hall-picture"].map((what) => { const { x, y, width, height } = document.querySelector(what)!.getBoundingClientRect(); return [x, y, width, height].map(Math.round); }));
  await says(page, [COLOMBIA]);
  await settles(page, () => (document.querySelectorAll(".piece.here").length > 5 ? "" : "no notes on the counter"));
  await pause(900); // The picture has found its place.
  const before = await page.evaluate(places);
  come();
  await settles(page, () => ([...document.querySelectorAll<HTMLImageElement>(".piece.here")].some((one) => /cop-100/.test(one.currentSrc ?? one.querySelector("img")?.currentSrc ?? "")) ? "" : "the note that was late isn't there"));
  assert.equal(await page.evaluate(places), before);
  assert.ok(money().every((file) => /^(usd-1000|usd-500|cop-100)/.test(file)), `it fetched ${money()}`);
  assert.ok(!(await page.evaluate(() => [...document.querySelectorAll<HTMLImageElement>(".hall-picture img")].some((img) => img.complete && !img.naturalWidth && getComputedStyle(img.closest(".piece") ?? img).opacity !== "0"))), "a broken picture lies on the counter");
});

inBrowser("a coin goes on the balance, which sways while the price is open and is level once it's locked", async (open) => {
  const page = await inTheHall(open);
  await says(page, [...part(1), BITCOIN]);
  await settles(page, () => (document.querySelector(".balance.open") ? "" : "no balance that sways"));
  await says(page, [{ type: "tool", name: "prepare_transfer", reason: "", result: { allowed: true, to: "Maria Gonzalez", kind: "send_coin", address_end: "7k2f", network: "Bitcoin", route: "Bitcoin network", routes: 1 } }, { type: "stage", stage: "readback" }]);
  await settles(page, () => (document.querySelector(".balance.level") ? "" : "it isn't level"));
  await says(page, [{ type: "tool", name: "confirm_transfer", reason: "", result: { allowed: true } }]);
  await settles(page, () => (document.querySelector(".balance.gone") ? "" : "the coin is still there"));
  assert.equal(await page.evaluate(() => document.querySelector(".note-names")), null, "no note is named where none lies");
});

inBrowser("with less motion wanted nothing wanders and the slip stays open, and the end is the same", async (open) => {
  const page = await open();
  await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  await says(page, [...part(2), READ_OUT(true), ...part(3)]);
  await shows(page, { gates: "YYYYY", light: 2 });
  assert.equal(await page.evaluate(() => document.querySelector(".folded")), null);
  assert.deepEqual(await page.evaluate(() => document.querySelector(".hall")!.getAnimations({ subtree: true }).filter((one) => !(one instanceof CSSTransition)).length), 0);
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".capsule")!).opacity), "0");
});

inBrowser("on a phone the slip folds while the capsule goes, comes back by itself or at a tap, and keeps its words", async (open) => {
  const page = await inTheHall(open);
  await says(page, [...part(1), ...part(2), READ_OUT(true), ...part(3)]);
  const folded = () => (document.querySelector(".paper.folded .fold-line") ? "" : "the slip isn't folded"), back = () => (document.querySelector(".folded, .fold-line") ? "the slip is still folded" : "");
  await settles(page, folded);
  assert.match(await page.evaluate(() => document.querySelector(".fold-line")!.textContent!), /^Sent to Maria, on its way, about \d+ minutes$/);
  assert.match(await page.evaluate(() => document.querySelector(".quote-facts")!.textContent!), /2,493\.50 PAB/, "a screen reader still has it");
  await pause(600);
  const inSight = await page.evaluate(() => [...document.querySelectorAll(".gate")].map((gate) => gate.querySelector("img")!.getBoundingClientRect()).every(({ top, bottom }) => bottom > 0 && top > -10 && bottom < document.querySelector(".paper")!.getBoundingClientRect().top));
  assert.ok(inSight, "a gate is hidden");
  await settles(page, back, undefined, 7);
  await says(page, part(2));
  await says(page, part(3));
  await settles(page, folded);
  await page.click(".fold-line");
  await settles(page, back, undefined, 1);
});

for (const size of Object.keys(SIZES) as Size[]) {
  inBrowser(`that the money is simulated and where the rate comes from is in sight in every moment, ${size}`, async (open) => {
    const page = await inTheHall(open, { size });
    const inSight = (rate: boolean) => settles(page, (rate) => [".simulated", ...(rate ? [".quote-note"] : [])].flatMap((what) => {
      const one = document.querySelector(what), box = one?.getBoundingClientRect();
      if (!one || !box || !box.height) return [`no ${what}`];
      if (box.top < 0 || box.bottom > innerHeight || box.left < 0 || box.right > innerWidth) return [`${what} is at ${Math.round(box.top)} to ${Math.round(box.bottom)} of ${innerHeight}`];
      return what === ".simulated" && !/Simulated/.test((one as HTMLElement).innerText) ? ["it doesn't say so"] : [];
    }).join(", "), rate);
    await inSight(false);
    await says(page, part(1));
    await inSight(false);
    await says(page, part(2));
    await inSight(true);
    await says(page, [READ_OUT(true), { type: "you", text: "Yes, send it." }]);
    await inSight(true);
    await says(page, part(3));
    await settles(page, () => (document.querySelector(".quote-sent") && !document.querySelector(".folded") ? "" : "the slip doesn't come back"), undefined, 8);
    await inSight(true);
  });
}
