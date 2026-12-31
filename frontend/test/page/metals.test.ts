// From frontend/: npm run test:page
// Gold and silver on the balance. What the server says in here was recorded from the real one, on its script, with METALS=1 (metals.json).
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { asked, inBrowser, part, pause, says, settles, startCall, type Page, type Size } from "./page.ts";

type Message = Record<string, any>;
const CALLS: Record<string, Message[]> = JSON.parse(await readFile(join(import.meta.dirname, "metals.json"), "utf8"));
/** What the server said from one time that he listens to the next. 0 is his greeting. */
const turn = (call: string, n: number): Message[] => {
  const all = CALLS[call], ends = all.flatMap((one, at) => (one.type === "state" && one.state === "listening" ? [at + 1] : []));
  return all.slice(n ? ends[n - 1] : 0, ends[n]).filter((one) => one.type !== "ready");
};
const upTo = (list: Message[], name: string) => list.slice(0, list.findIndex((one) => one.name === name));
const from = (list: Message[], name: string) => list.slice(list.findIndex((one) => one.name === name));
const HELLO = { type: "metal", doing: "nothing" };
const METAL = /assets\/Metals-|weight-\d|plate-\d|(gold|silver)-(bar|round|loaf|grains)|wad-/;

/** What lies on the balance in the shade, in milligrams, how far the beam is turned, and what stands beside it. */
const seen = () => {
  const counter = document.querySelector(".metal-box > .m-counter"), pan = (side: string) => [...(counter?.querySelectorAll<HTMLElement>(`.m-pan.${side} .m-thing`) ?? [])].filter((one) => Number(getComputedStyle(one.querySelector(".m-it")!).opacity) > 0.99);
  const mg = (side: string) => pan(side).reduce((sum, one) => sum + Number(one.dataset.mg), 0);
  const [, tilt = "0"] = /rotate\(([-\d.]+)deg/.exec(counter?.querySelector<HTMLElement>(".m-beam")?.style.transform ?? "") ?? [];
  const gone = counter?.querySelector<HTMLElement>(".m-gone");
  return {
    there: !!counter, left: mg("left"), right: mg("right"), tilt: Number(tilt),
    names: [...document.querySelectorAll(".m-names span")].map((one) => one.textContent), gone: [...(gone?.querySelectorAll<HTMLElement>(".m-thing") ?? [])].map((one) => one.dataset.i!.split(":").at(-1)),
    pan: pan("left").map((one) => one.dataset.i!.split(":").at(-1)), words: document.querySelector(".gate-line")?.textContent ?? "", slip: document.querySelector<HTMLElement>(".metal-slip")?.innerText.replace(/\s+/g, " ") ?? "",
  };
};
type Seen = ReturnType<typeof seen>;
const look = (page: Page): Promise<Seen> => page.evaluate(seen);
const shows = (page: Page, want: Partial<Seen>, seconds = 9) =>
  settles(page, ([look, want]) => {
    const now = new Function(`return (${look})()`)();
    return Object.entries(want).every(([what, value]) => JSON.stringify(now[what]) === JSON.stringify(value)) ? "" : `it shows ${JSON.stringify(now)}, not ${JSON.stringify(want)}`;
  }, [seen.toString(), want] as const, seconds);

/** In a call, with the hall's pictures, and he knows who it is. */
async function known(open: Parameters<Parameters<typeof inBrowser>[1]>[0], size: Size = "wide screen", less = false): Promise<Page> {
  const page = await open({ size });
  if (less) await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await startCall(page);
  await says(page, turn("buys", 0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  await says(page, turn("buys", 1));
  await settles(page, () => (document.querySelector(".metal-held") ? "" : "it doesn't say what they own"), undefined, 8);
  return page;
}

inBrowser("the metal lies in the pan as soon as it's said, the weights come with the price, and with a yes it's theirs", async (open) => {
  const page = await known(open), asks = turn("buys", 2);
  await says(page, upTo(asks, "quote_metal"));
  await shows(page, { left: 10_000, right: 0, tilt: -5, names: ["10 grams of gold", ""], words: "1 of 5 gates passed. Next: the amount" });
  await says(page, from(asks, "quote_metal"));
  await shows(page, { left: 10_000, right: 10_000, tilt: 0, names: ["10 grams of gold", "10 g"], words: "4 of 5 gates passed. Next: your clear yes" });
  const { slip } = await look(page);
  const [price, gold, fee, total] = ["price", "amount_usd", "fee_usd", "total_usd"].map((what) => asks.find((one) => one.name === "quote_metal")!.result[what]);
  const dollars = (value: number) => `$${value.toLocaleString("en-US", { minimumFractionDigits: 2 })}`;
  for (const words of ["10 grams", "of gold, to buy", `${dollars(price.usd)} a gram`, "Locked", dollars(gold), dollars(fee), dollars(total), `30 g of gold, ${dollars(3000 - total)}`, "Simulated price, 29 Dec"]) assert.ok(slip.includes(words), `${words}, in ${slip}`);
  assert.match(await page.evaluate(() => (document.querySelector(".simulated:not([hidden])") as HTMLElement && [...document.querySelectorAll<HTMLElement>(".simulated")].map((one) => one.innerText).join(" "))), /Historic notes, shown for the currency, not their value/);
  assert.equal(await page.evaluate(() => document.querySelectorAll('.metal-box > .m-counter .m-dollars img[src*="-1000-"], .metal-box > .m-counter .m-dollars img[src*="-500-"]').length), 0, "there's nothing above a hundred");
  await says(page, turn("buys", 3));
  await shows(page, { left: 0, right: 0, tilt: 0, gone: ["gold-bar-10g"], names: ["", "", "10 grams of gold, yours"], words: "All 5 gates passed" });
  assert.match((await look(page)).slip, /^Bought 10 grams of gold/);
  assert.match(await page.evaluate(() => (document.querySelector(".metal-held") as HTMLElement).innerText.replace(/\s+/g, " ")), /^Gold 30 g .*worth \$3,\d{3}[\d.]* .*today Silver 10 oz /);
});

inBrowser("a change in the middle clears the pans and loads them anew, and when they let it go nothing is left on it", async (open) => {
  const page = await known(open);
  await says(page, turn("changes", 2));
  await pause(700); // The weights are on their way.
  await says(page, turn("changes", 3));
  await shows(page, { left: 155_517, right: 155_517, tilt: 0, names: ["5 troy ounces of silver", "155.517 g"], pan: Array(5).fill("silver-round-1oz") });
  assert.match((await look(page)).slip, /^5 oz 5 troy ounces of silver, to buy In grams 155\.517 g/);
  await says(page, turn("changes", 4));
  await shows(page, { there: true, left: 0, right: 0, tilt: 0, slip: "" });
  await says(page, [{ type: "you", text: "What's my balance?" }, HELLO]);
  await shows(page, { there: false });
});

inBrowser("a refusal shuts its gate, and the balance tips back empty", async (open) => {
  const page = await known(open), asks = turn("refused", 2);
  await says(page, upTo(asks, "quote_metal"));
  await shows(page, { left: 30_000, tilt: -5, pan: ["gold-bar-20g", "gold-bar-10g"] });
  await says(page, from(asks, "quote_metal"));
  await shows(page, { left: 0, right: 0, tilt: 0, words: "Stopped at gate 2: over the limit", slip: "" });
  assert.equal(await page.evaluate(() => document.querySelector(".gate-names .no")?.textContent), "over the limit");
});

inBrowser("a price that runs out is told on the slip, it stays on the balance, and nothing trembles", async (open) => {
  const page = await known(open), asks = turn("buys", 2);
  await says(page, asks.map((one) => (one.name === "quote_metal" ? { ...one, result: { ...one.result, expires_at: Date.now() / 1000 + 16 } } : one)));
  await shows(page, { left: 10_000, right: 10_000, tilt: 0 }, 14); // On a busy computer the beam takes its time, and it has to lie still before the price runs out.
  await settles(page, () => (document.querySelector(".metal-slip.quote-expired") ? "" : "the slip doesn't say so"), undefined, 18);
  await shows(page, { left: 10_000, right: 10_000, tilt: 0, words: "Stopped at gate 3: the price ran out" });
  assert.match((await look(page)).slip, /This price has run out\. It still lies on the balance\./);
  const moved = await page.evaluate(async () => {
    const box = document.querySelector(".metal-box > .m-counter")!, changes: string[] = [];
    const looks = new MutationObserver((all) => all.forEach(({ target }) => changes.push((target as HTMLElement).className)));
    looks.observe(box, { subtree: true, attributes: true, attributeFilter: ["style"] });
    await new Promise((done) => setTimeout(done, 1200));
    return changes;
  });
  assert.deepEqual(moved, []);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".suggest button")].map((one) => one.textContent)), ["Get a new price", "Never mind"]);
});

inBrowser("when they sell all of it, it goes to the teller's side, dollars lie where it was, and nothing of it is theirs", async (open) => {
  const page = await known(open);
  await says(page, turn("sells", 2));
  await shows(page, { left: 311_035, right: 311_035, tilt: 0, pan: ["silver-loaf-10oz"] });
  assert.match((await look(page)).slip, /0 oz of silver, \$3,417\.90/);
  await says(page, turn("sells", 3));
  await shows(page, { right: 0, gone: ["silver-loaf-10oz"], pan: ["wad-100-many"] });
  assert.match((await look(page)).slip, /^Sold 10 troy ounces of silver, 311\.035 g/);
  assert.match(await page.evaluate(() => (document.querySelector(".metal-held") as HTMLElement).innerText.replace(/\s+/g, " ")), /Silver none/);
  assert.equal(await page.evaluate(() => [...document.querySelectorAll(".m-sun")].findIndex((one) => one.classList.contains("here"))), 0, "and the light is on them");
});

for (const how of ["with less motion wanted", "after the page's own button"]) {
  inBrowser(`${how} every state is a whole still picture`, async (open) => {
    const page = await known(open, "wide screen", how.startsWith("with"));
    if (how.startsWith("after")) await page.click(".stop-clocks");
    const still = async (want: Partial<Seen>) => {
      await shows(page, want, 1.5); // At once: nobody waits for a movement that isn't there.
      await pause(700); // Its pictures.
      const picture = () => (page as any).screenshot({ clip: { x: 820, y: 520, width: 1100, height: 420 } });
      const one = await picture();
      await pause(400);
      assert.ok(one.equals(await picture()), `something moves in ${JSON.stringify(want)}`);
      assert.ok(await page.evaluate(() => [...document.querySelectorAll<HTMLImageElement>(".metal-box > .m-counter img")].every((img) => img.complete && img.naturalWidth > 0)), "a picture is missing");
    };
    const asks = turn("buys", 2);
    await says(page, upTo(asks, "quote_metal"));
    await still({ left: 10_000, right: 0, tilt: -5 });
    await says(page, from(asks, "quote_metal"));
    await still({ left: 10_000, right: 10_000, tilt: 0 });
    await says(page, turn("buys", 3));
    await still({ left: 0, right: 0, tilt: 0, gone: ["gold-bar-10g"] });
    await says(page, turn("refused", 2).filter((one) => one.name !== "quote_metal"));
    await still({ left: 30_000, right: 0, tilt: -5, gone: [] });
    await says(page, turn("refused", 2));
    await still({ left: 0, right: 0, tilt: 0 });
  });
}

inBrowser("a screen reader hears what lies in the pan and when the beam is level, once each", async (open) => {
  const page = await known(open);
  await page.evaluate(() => {
    const heard: string[] = ((window as any).heard = []);
    new MutationObserver((all) => all.forEach(({ target }) => {
      const live = (target instanceof Element ? target : target.parentElement)?.closest("[aria-live]");
      if (live?.textContent && /pan|balance|counter|teller's side/.test(live.textContent) && !/^Teller:/.test(live.textContent)) heard.push(live.textContent);
    })).observe(document.querySelector("#call")!, { subtree: true, childList: true, characterData: true });
  });
  await says(page, turn("buys", 2));
  await shows(page, { tilt: 0, right: 10_000 });
  await pause(300);
  await says(page, turn("buys", 3));
  await shows(page, { gone: ["gold-bar-10g"], names: ["", "", "10 grams of gold, yours"] });
  assert.deepEqual(await page.evaluate(() => (window as any).heard), ["In the left pan: 10 grams of gold.", "The balance is level at 10 g.", "10 grams of gold now lie on your side of the counter."]);
  assert.ok(await page.evaluate(() => !!document.querySelector(".metal-box")!.closest('[aria-hidden="true"]')), "and the pictures say nothing twice");
});

for (const size of ["phone", "small phone", "phone on its side"] as Size[]) {
  inBrowser(`the balance stands beside the tube while metal is spoken of, large enough to read, and the hall goes back afterwards, ${size}`, async (open) => {
    const page = await known(open, size);
    await settles(page, () => { const { style } = document.querySelector<HTMLElement>(".hall-picture")!, now = `${getComputedStyle(document.querySelector(".hall-picture")!).transform}`; const same = (window as any).was === now; (window as any).was = now; return same && style.transform ? "" : "the hall still moves"; });
    await says(page, turn("buys", 2));
    await shows(page, { left: 10_000, right: 10_000, tilt: 0 });
    await pause(600);
    const at = await page.evaluate(() => {
      const box = (what: string) => document.querySelector(what)!.getBoundingClientRect(), words = box(".call-panel"), free = words.width > innerWidth * 0.9 ? { right: innerWidth, bottom: words.top } : { right: words.left, bottom: innerHeight };
      const pans = ["left", "right"].map((side) => box(`.metal-box > .m-counter .m-pan.${side} > picture > img`)), tube = box(".glass img, .way .piece");
      return { free, pans: pans.map(({ left, right, bottom, width }) => ({ left, right, bottom, width })), tube: tube.right, names: [...document.querySelectorAll(".m-names span")].map((one) => { const { left, bottom, height } = one.getBoundingClientRect(); return { left, bottom, height }; }) };
    });
    for (const pan of at.pans) assert.ok(pan.left >= -1 && pan.right <= at.free.right && pan.bottom <= at.free.bottom && pan.width > at.free.right * 0.28, JSON.stringify(at));
    for (const name of at.names) assert.ok(name.left >= 0 && name.bottom <= at.free.bottom + 1 && name.height >= 15, `${JSON.stringify(name)} of ${JSON.stringify(at.free)}`);
    await says(page, [...turn("changes", 4), { type: "you", text: "What's my balance?" }, HELLO]);
    await shows(page, { there: false });
    // Where it stands then goes by how high the words are, as always. What it did for the balance is over.
    await settles(page, () => { const picture = document.querySelector<HTMLElement>(".hall-picture")!, { translate, scale } = getComputedStyle(picture); return translate === "none" && scale === "none" && !document.querySelector("[data-metal]") ? "" : `the hall still leans: ${translate} ${scale}`; });
  });
}

inBrowser("on a phone the slip folds while the metal goes over, and comes back by itself", async (open) => {
  const page = await known(open, "phone");
  await says(page, turn("buys", 2));
  await shows(page, { tilt: 0, right: 10_000 });
  await says(page, turn("buys", 3));
  await settles(page, () => (/^Bought: 10 grams of gold$/.test(document.querySelector(".paper.folded .fold-line")?.textContent ?? "") ? "" : "the slip isn't folded"));
  await settles(page, () => (document.querySelector(".folded, .fold-line") ? "the slip is still folded" : ""), undefined, 7);
  await shows(page, { names: ["", "", "yours"] });
});

inBrowser("what he offers to tap says so while metal is traded, and each line is one that he understands", async (open) => {
  const page = await open({ size: "wide screen" }), taps = () => page.evaluate(() => [...document.querySelectorAll(".suggest button:not(.suggest-more)")].map((one) => one.textContent));
  await startCall(page);
  await says(page, turn("buys", 0));
  assert.deepEqual(await taps(), ["Show my cards", "How much is silver?", "Ask the price", "Break the rules"]);
  await says(page, turn("buys", 1));
  assert.deepEqual(await taps(), ["Send $250 to Maria", "Buy 10 grams of gold", "Sell half my silver", "Add a zero by mistake"]);
  await says(page, turn("buys", 2));
  assert.deepEqual(await taps(), ["Yes, buy it", "Make it 5 grams", "Change something", "Trick him"]);
  await says(page, turn("buys", 3));
  assert.deepEqual(await taps(), ["What do I have now?", "Sell half my silver", "Goodbye"]);
});

inBrowser("while the server doesn't trade metal, the page knows nothing of it", async (open) => {
  const page = await open({ size: "wide screen" }), taps = () => page.evaluate(() => [...document.querySelectorAll(".suggest button:not(.suggest-more)")].map((one) => one.textContent));
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  assert.deepEqual(await taps(), ["Show my cards", "Ask the price", "Break the rules"]);
  await says(page, part(1));
  assert.deepEqual(await taps(), ["Send $250 to Maria", "Send 500 USDT to Maria", "Add a zero by mistake", "What do I have?"]);
  await says(page, part(2));
  await says(page, part(3));
  await pause(4500); // Longer than it takes to fetch it quietly.
  assert.deepEqual(asked.filter((path) => METAL.test(path)), []);
  assert.equal(await page.evaluate(() => document.querySelectorAll(".metal-box, .metal-held, .metal-slip, [data-metal], [data-notes]").length), 0);
});

inBrowser("nothing of it is fetched before the call has begun, and then quietly, without a picture of metal", async (open) => {
  const page = await open({ size: "wide screen" });
  await startCall(page);
  await says(page, turn("buys", 0));
  await pause(500);
  assert.deepEqual(asked.filter((path) => METAL.test(path)), [], "he still says hello");
  await settles(page, () => "", undefined, 1);
  const end = Date.now() + 7000;
  while (!asked.some((path) => /Metals-.*\.js/.test(path)) && Date.now() < end) await pause(100);
  assert.ok(asked.some((path) => /Metals-.*\.js/.test(path)), "it never comes");
  await pause(300);
  assert.deepEqual(asked.filter((path) => /\/(weight|plate|gold|silver|wad)-/.test(path)), []);
});
