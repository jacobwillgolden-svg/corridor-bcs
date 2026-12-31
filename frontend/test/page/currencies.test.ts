// From frontend/: npm run test:page
// Foreign money on the counter. What the server says in here was recorded from the real one, on its script, with METALS=1 and CURRENCIES=1 (currencies.json).
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { asked, inBrowser, part, pause, says, settles, startCall, type Page, type Size } from "./page.ts";

type Message = Record<string, any>;
const CALLS: Record<string, Message[]> = JSON.parse(await readFile(join(import.meta.dirname, "currencies.json"), "utf8"));
/** What the server said to one line of theirs: 0 is his greeting, 1 the answer to the first thing they said. `fresh`: a price that has just been given. */
const turn = (call: string, n: number): Message[] => {
  const all = CALLS[call], starts = [0, ...all.flatMap((one, at) => (one.type === "you" ? [at] : []))];
  return all.slice(starts[n], starts[n + 1]).filter((one) => one.type !== "ready").map((one) => (one.result?.expires_at ? { ...one, result: { ...one.result, expires_at: Date.now() / 1000 + 90 } } : one));
};
const LATER = /assets\/(Currencies|Metals)-/;

/** What lies on the counter in the shade, and what is said of it. */
const seen = () => {
  const papers = [...document.querySelectorAll<HTMLElement>(".dealt:not(.leaves) .piece")].filter((one) => Number(getComputedStyle(one).opacity) > 0.9 && one.getBoundingClientRect().width > 0);
  const middle = document.querySelector(".hall-picture")!.getBoundingClientRect(), side = (one: HTMLElement) => { const { left, right } = one.getBoundingClientRect(); return ((left + right) / 2 - middle.left) / middle.width > 0.68 ? "right" : "left"; };
  const name = (one: HTMLElement) => (one instanceof HTMLCanvasElement ? "draft" : /notes\/([a-z]+)-|\/([a-z]+)-[^/]*$/.exec((one as HTMLImageElement).currentSrc)?.slice(1).find(Boolean) ?? "?");
  const words = (what: string) => [...document.querySelectorAll<HTMLElement>(what)].map((one) => one.innerText.replace(/\s+/g, " ").trim());
  return {
    lies: [...new Set(papers.map((one) => `${name(one)} ${side(one)}`))].sort(), rate: words(".stone-rate")[0] ?? "", names: words(".note-names b"), gate: words(".gate-line")[0] ?? "", slip: words(".money-slip")[0] ?? "",
    pin: !!document.querySelector(".globe-pin.here"), balance: !!document.querySelector(".metal-box > .m-counter"),
  };
};
type Seen = ReturnType<typeof seen>;
const look = (page: Page): Promise<Seen> => page.evaluate(seen);
const shows = (page: Page, want: Partial<Seen>, seconds = 9) =>
  settles(page, ([look, want]) => {
    const now = new Function(`return (${look})()`)();
    return Object.entries(want).every(([what, value]) => JSON.stringify(now[what]) === JSON.stringify(value)) ? "" : `it shows ${JSON.stringify(now)}, not ${JSON.stringify(want)}`;
  }, [seen.toString(), want] as const, seconds);
const taps = (page: Page) => page.evaluate(() => [...document.querySelectorAll(".suggest button:not(.suggest-more)")].map((one) => one.textContent));

/** In a call, with the hall's pictures, and he knows who it is. */
async function known(open: Parameters<Parameters<typeof inBrowser>[1]>[0], size: Size = "wide screen", less = false): Promise<Page> {
  const page = await open({ size });
  if (less) await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await startCall(page);
  await says(page, turn("changes", 0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  await says(page, turn("changes", 1));
  await settles(page, () => (document.querySelector(".money-held") ? "" : "it doesn't say what they hold"), undefined, 8);
  return page;
}

inBrowser("dollars and the old note lie side by side with the rate between them, and with a yes one is sold and the other bought", async (open) => {
  const page = await known(open);
  assert.match(await page.evaluate(() => document.querySelector<HTMLElement>(".money-held")!.innerText.replace(/\s+/g, " ")), /^Foreign 640 .*EUR 180 .*GBP 1,850 .*MXN$/);
  assert.deepEqual(await taps(page), ["Send $250 to Maria", "Change $300 into euros", "Buy 10 grams of gold", "Send Priya 200 euros"]);
  await says(page, turn("changes", 2));
  const { gets, rate } = CALLS.changes.find((one) => one.name === "quote_currency")!.result;
  await shows(page, { lies: ["eur right", "usd left"], rate: `1 dollar = ${rate.number} euros`, names: ["You sell $300", `You buy ${gets.said}`], pin: true, balance: false });
  const { slip } = await look(page);
  for (const words of ["$300", `into ${gets.said}`, rate.said, "Fee, on top $1.50, $301.50 in all", "Then you have", "Simulated rate"]) assert.ok(slip.includes(words), `${words}, in ${slip}`);
  assert.match(await page.evaluate(() => document.querySelector<HTMLElement>(".simulated")!.innerText), /Historic notes, shown for the currency, not their value/);
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".till")!).opacity === "0" || document.querySelector(".till")!.classList.contains("away")), true, "the cash register is put away");
  assert.deepEqual(await taps(page), ["Yes, change it", "Make it $100", "Change something", "Trick him"]);
  await says(page, turn("changes", 3));
  await shows(page, { lies: ["eur right", "usd left"], names: ["Sold $300", `Bought ${gets.said}`], gate: "All 5 gates passed" });
  assert.match((await look(page)).slip, new RegExp(`^Bought ${gets.said.replace(".", "\\.")} Sold \\$300 `));
  const now = CALLS.changes.find((one) => one.name === "confirm_currency")!.result.currencies.EUR.amount.toLocaleString("en-US", { minimumFractionDigits: gets.amount % 1 ? 2 : 0 });
  await settles(page, (now) => (document.querySelector<HTMLElement>(".money-held")!.innerText.includes(now) ? "" : `the account says ${document.querySelector<HTMLElement>(".money-held")!.innerText}`), now);
  assert.deepEqual(await taps(page), ["What do I have now?", "Change half of it back", "Send Priya 200 euros", "Goodbye"]);
});

inBrowser("a send has one note and no rate, and it slides over to the other side when it has gone out", async (open) => {
  const page = await known(open);
  await says(page, turn("sends", 2));
  await shows(page, { lies: ["eur left"], rate: "no exchange", names: ["You send 200 euros", "Priya gets 200 euros"], pin: true });
  const { slip } = await look(page);
  for (const words of ["200 euros", "to Priya Shah in India", "Exchange None, it goes as it is", "Fee, in dollars $0.35"]) assert.ok(slip.includes(words), `${words}, in ${slip}`);
  assert.deepEqual(await taps(page), ["Yes, send it", "Make it 100 euros", "Change something", "Trick him"]);
  await says(page, turn("sends", 3));
  await shows(page, { lies: ["eur right"], rate: "no exchange", names: ["Priya gets 200 euros"], gate: "All 5 gates passed" });
  assert.match((await look(page)).slip, /^Sent 200 euros to Priya Shah in India/);
});

inBrowser("where there aren't enough euros its gate says so, nothing lies there, and he offers to buy the rest first", async (open) => {
  const page = await known(open);
  await says(page, turn("short", 2));
  await shows(page, { lies: [], slip: "", gate: "Stopped at gate 2: not enough there" });
  assert.deepEqual(await taps(page), ["Yes, please", "No, thanks"]);
  await says(page, turn("short", 3));
  await shows(page, { lies: ["eur right", "usd left"] });
  assert.match((await look(page)).names[1], /^You buy 260 euros$/);
});

inBrowser("a price that runs out: the rate goes, nobody sells or buys any more, and there's no yes to tap", async (open) => {
  const page = await known(open);
  await says(page, turn("changes", 2).map((one) => (one.name === "quote_currency" ? { ...one, result: { ...one.result, expires_at: Date.now() / 1000 + 3 } } : one)));
  await shows(page, { names: ["You sell $300", (await look(page)).names[1] ?? ""], pin: true }, 2.5);
  await shows(page, { lies: ["eur right", "usd left"], rate: "", names: ["$300", "euros"], gate: "Stopped at gate 3: the price ran out" });
  assert.match((await look(page)).slip, /This price has run out\. He gets a new one and reads it to you before anything moves\./);
  assert.deepEqual(await taps(page), ["Get a new price", "Never mind"]);
});

inBrowser("from gold to euros and back to gold, only what they want now lies on the counter", async (open) => {
  const page = await known(open);
  await says(page, turn("both", 2));
  await settles(page, () => (document.querySelector(".metal-slip") && document.querySelector(".metal-box > .m-counter") ? "" : "the balance doesn't come"), undefined, 8);
  await says(page, turn("both", 3));
  await shows(page, { lies: ["eur right", "usd left"], names: ["You sell $100", `You buy ${CALLS.both.find((one) => one.name === "quote_currency")!.result.gets.said}`], balance: false });
  assert.equal(await page.evaluate(() => document.querySelectorAll(".metal-slip").length), 0);
  await says(page, turn("both", 4));
  await shows(page, { lies: [], slip: "", balance: true, names: [] });
  assert.match(await page.evaluate(() => document.querySelector<HTMLElement>(".metal-slip")!.innerText.replace(/\s+/g, " ")), /of gold, to sell/);
});

inBrowser("a currency without an old note lies there as a banker's draft, at the left and at the right", async (open) => {
  const page = await known(open);
  await says(page, turn("sells", 2));
  await shows(page, { lies: ["draft left", "usd right"], pin: true });
  assert.match(await page.evaluate(() => document.querySelector<HTMLElement>(".note-names")!.innerText), /Banker's draft, made up/);
  assert.match((await look(page)).slip, /^1,850 pesos Mexican pesos, into \$\d+/);
  await says(page, turn("sells", 3));
  await shows(page, { gate: "All 5 gates passed" });
  assert.match((await look(page)).slip, /^Sold 1,850 Mexican pesos Bought \$\d+/);
});

inBrowser("never mind: the counter is clear, and the account is there again", async (open) => {
  const page = await known(open);
  await says(page, turn("between", 2));
  await shows(page, { lies: ["eur left", "gbp right"], names: ["You sell 100 euros", "You buy 87.16 pounds"] });
  for (const n of [3, 4]) await says(page, turn("between", n));
  await shows(page, { lies: [], names: [], slip: "", rate: "" });
  assert.equal(await page.evaluate(() => document.querySelectorAll(".money-held").length), 1);
});

inBrowser("with less motion wanted each state is a whole still picture", async (open) => {
  const page = await known(open, "wide screen", true);
  const still = async (want: Partial<Seen>) => {
    await shows(page, want, 3);
    await pause(900); // Its pictures.
    const picture = () => (page as any).screenshot({ clip: { x: 700, y: 560, width: 1200, height: 380 } });
    const one = await picture();
    await pause(400);
    assert.ok(one.equals(await picture()), `something moves in ${JSON.stringify(want)}`);
  };
  await says(page, turn("sends", 2));
  await still({ lies: ["eur left"] });
  await says(page, turn("sends", 3));
  await still({ lies: ["eur right"] });
});

for (const size of ["phone", "small phone", "phone on its side"] as Size[]) {
  inBrowser(`both notes and their names stand in the window beside the slip, ${size}`, async (open) => {
    const page = await known(open, size);
    await says(page, turn("between", 2));
    await shows(page, { lies: ["eur left", "gbp right"] });
    await pause(900);
    const at = await page.evaluate(() => {
      const words = document.querySelector(".call-panel")!.getBoundingClientRect(), free = words.width > innerWidth * 0.9 ? { right: innerWidth, bottom: words.top } : { right: words.left, bottom: innerHeight };
      const box = (one: Element) => { const { left, right, top, bottom } = one.getBoundingClientRect(); return { left, right, top, bottom }; };
      return { free, papers: [...document.querySelectorAll(".dealt .piece")].map(box), names: [...document.querySelectorAll(".note-names b")].map(box) };
    });
    assert.equal(at.papers.length, 2);
    for (const { left, right, top, bottom } of [...at.papers, ...at.names]) assert.ok(left >= -8 && right <= at.free.right + 8 && top >= 0 && bottom <= at.free.bottom + 2, JSON.stringify(at));
    assert.ok(at.names[0].right < at.names[1].left, "and neither name covers the other");
  });
}

inBrowser("on a phone the slip folds to what was bought, and comes back by itself", async (open) => {
  const page = await known(open, "phone");
  await says(page, turn("changes", 2));
  await shows(page, { lies: ["eur right", "usd left"] });
  await says(page, turn("changes", 3));
  await settles(page, () => (/^Bought: [\d.]+ euros$/.test(document.querySelector(".paper.folded .fold-line")?.textContent ?? "") ? "" : `the slip says ${document.querySelector(".fold-line")?.textContent}`));
  await settles(page, () => (document.querySelector(".folded, .fold-line") ? "the slip is still folded" : ""), undefined, 7);
});

inBrowser("while the server trades neither, the page knows nothing of them", async (open) => {
  const page = await open({ size: "wide screen" });
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  for (const n of [1, 2, 3]) await says(page, part(n));
  await pause(4500); // Longer than it takes to fetch them quietly.
  assert.deepEqual(asked.filter((path) => LATER.test(path)), []);
  assert.equal(await page.evaluate(() => document.querySelectorAll(".money-held, .money-slip, .metal-held, .stone-rate.own").length), 0);
});

inBrowser("with the data saver on their files come only when they are spoken of, and no picture with them", async (open) => {
  const page = await open({ size: "phone", line: { saveData: true } });
  await startCall(page);
  await says(page, turn("changes", 0));
  await says(page, turn("changes", 1));
  await pause(4500);
  assert.deepEqual(asked.filter((path) => LATER.test(path)), [], "he is only told who it is");
  await says(page, turn("changes", 2));
  await settles(page, () => (/^\$300/.test(document.querySelector<HTMLElement>(".money-slip")?.innerText ?? "") ? "" : "the slip doesn't come"), undefined, 8);
  assert.deepEqual(asked.filter((path) => /(eur|usd|gbp)-.*\.(avif|webp)/.test(path)), []);
});

for (const size of ["laptop", "wide screen"] as Size[]) {
  inBrowser(`with a notice in the column the slip still ends inside the window, ${size}`, async (open) => {
    const page = await known(open, size), ends = () => page.evaluate(() => document.querySelector(".paper")!.getBoundingClientRect().bottom - innerHeight);
    await says(page, [{ type: "no_voice" }]);
    await settles(page, () => (document.querySelector(".call-panel .notice") ? "" : "there is no notice"));
    for (const [call, n] of [["changes", 2], ["changes", 3], ["sends", 2], ["sends", 3]] as const) {
      await says(page, turn(call, n));
      await pause(900);
      assert.ok((await ends()) < 6, `${call} ${n}: ${await ends()} px below it`);
    }
  });
}
