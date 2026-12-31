// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { CLOCKS, hands } from "../../src/hall/cities.ts";
import { fan } from "../../src/hall/notes.ts";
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
  await settles(page, () => ((document.querySelector<HTMLElement>(".capsule")?.style.opacity || "0") === "1" ? "" : "the roll doesn't leave the notes"), undefined, 8);
  await pause(1500);
  await shows(page, { gates: "YYYY-", light: 1 });
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".capsule")!).opacity), "1");
});

inBrowser("only the money that is needed is fetched, none before a price, and what comes late or never moves nothing", async (open) => {
  let come = () => {};
  const money = () => asked.filter((path) => /-\d.*-(front|back)|(coin|pan|beam|stand)-/.test(path)).map((path) => path.split("/").pop()!);
  const page = await open({ hold: /cop-100/, until: new Promise<void>((done) => (come = done)), lose: /usd-100-1890-back-sun/, never: true });
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  await pause(300);
  assert.deepEqual(money(), [], "before a price");
  const places = () => JSON.stringify([".paper", ".captions", ".hall-picture"].map((what) => { const { x, y, width, height } = document.querySelector(what)!.getBoundingClientRect(); return [x, y, width, height].map(Math.round); }));
  await says(page, [COLOMBIA]);
  await settles(page, () => (document.querySelectorAll(".piece.here").length > 5 ? "" : "no notes on the counter"));
  await settles(page, () => (document.querySelector("[data-travels]") ? "the camera is still on its way" : ""), undefined, 8);
  await pause(1500); // The picture has found its place.
  const before = await page.evaluate(places);
  come();
  await settles(page, () => ([...document.querySelectorAll<HTMLImageElement>(".piece.here")].some((one) => /cop-100/.test(one.currentSrc ?? one.querySelector("img")?.currentSrc ?? "")) ? "" : "the note that was late isn't there"));
  assert.equal(await page.evaluate(places), before);
  assert.ok(money().every((file) => /^(usd-100-|cop-100)/.test(file)), `it fetched ${money()}`);
  assert.ok(!(await page.evaluate(() => [...document.querySelectorAll<HTMLImageElement>(".hall-picture img")].some((img) => img.complete && !img.naturalWidth && getComputedStyle(img.closest(".piece") ?? img).opacity !== "0"))), "a broken picture lies on the counter");
});

inBrowser("the customer's card goes across when it's shown, comes back if it was no match, and is gone before the money lies there", async (open) => {
  const page = await inTheHall(open);
  const lies = (where: string) => settles(page, (where) => {
    const now = (document.querySelector(".id-card-place") as HTMLElement | null)?.dataset.where;
    return now === where ? "" : `the card is ${now ?? "missing"}, not ${where}`;
  }, where);
  await lies("yours");
  await page.evaluate(() => (document.querySelector(".id-card") as HTMLElement).click());
  await lies("his");
  assert.equal(await page.evaluate(() => (window as any).desk.sent.filter((one: any) => one.type === "text").map((one: any) => one.text).join()), "My customer ID is CUST-1001 and the last four is 4412.");
  await shows(page, { gates: "-----" }); // Only the server opens the gate.
  await says(page, [{ type: "tool", name: "verify_caller", reason: "The details didn't match.", result: { allowed: false } }]);
  await lies("yours");
  await says(page, part(1));
  await lies("his");
  await says(page, [COLOMBIA]);
  await lies("gone");
  assert.ok(await page.evaluate(() => !!document.querySelector(".id-card-place")!.closest("[aria-hidden=true]")), "a screen reader hears the card and the slip");
});

/** The cash register: the sum on its tabs, which picture of the drawer is seen, how many notes lie in front of it, and where the light is. */
const till = () => {
  const names = (what: string) => [...document.querySelectorAll<HTMLImageElement>(`${what} img`)].filter((one) => getComputedStyle(one).visibility === "visible" && getComputedStyle(one).opacity !== "0").map((one) => one.currentSrc.split("/").pop()!.replace(/-[\w-]{8}\.\w+$/, ""));
  const top = document.querySelector(".till");
  return {
    there: !!top && !top.classList.contains("away"),
    sum: document.querySelector(".register-tabs.up")?.textContent ?? "",
    drawer: names(".register").filter((name) => /^(bundle|three|two|two-fifty|none|\d+)-\d$/.test(name)).join(),
    loose: names(".till .dealt > picture").length,
    light: [...document.querySelectorAll(".sun")].findIndex((one) => one.classList.contains("here")),
  };
};
const rings = (page: Page, want: Partial<ReturnType<typeof till>>) =>
  settles(page, ([look, want]) => {
    const now = new Function(`return (${look})()`)();
    return Object.entries(want).every(([what, value]) => now[what] === value) ? "" : `the register shows ${JSON.stringify(now)}, not ${JSON.stringify(want)}`;
  }, [till.toString(), want] as const);
const quoted = (amount: number) => ({ ...QUOTED, result: { ...(QUOTED.result as object), amount_usd: amount } });

inBrowser("the cash register rings up a transfer, opens only on what the sum is, shuts at the yes, and makes room for coins", async (open) => {
  const page = await inTheHall(open, { size: "laptop" });
  await rings(page, { there: false });
  await says(page, part(1));
  await rings(page, { there: true, sum: "", drawer: "", loose: 0, light: -1 });
  await says(page, [quoted(20)]);
  await rings(page, { sum: "$20", drawer: "20-6", loose: 0, light: 1 }); // Its own shadow lies where the dollars' light would.
  await says(page, [quoted(250)]);
  await rings(page, { sum: "$250", drawer: "two-fifty-6", loose: 0 });
  await says(page, [quoted(482.5)]);
  await rings(page, { sum: "$482.50", drawer: "", loose: fan(482.5).length, light: 1 }); // No picture of the drawer is that sum, so it lies in front.
  await says(page, [...part(2), READ_OUT(true)]);
  await rings(page, { sum: "$2,500", drawer: "bundle-6", loose: 0 });
  await says(page, [{ type: "you", text: "Yes, send it." }, ...part(3)]);
  await rings(page, { sum: "$2,500", drawer: "", loose: 0, light: 2 });
  await says(page, [BITCOIN]);
  await rings(page, { there: false });
});

inBrowser("with less motion wanted the cash register shows the sum at once", async (open) => {
  const page = await inTheHall(open, { size: "laptop" });
  await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await says(page, [...part(1), quoted(20)]);
  await rings(page, { sum: "$20", drawer: "20-6" });
});

inBrowser("the globe turns to the country that the money goes to, and a pin marks it", async (open) => {
  const page = await inTheHall(open, { size: "laptop" });
  const globe = () => {
    const pin = document.querySelector<HTMLElement>(".globe-pin"), canvas = document.querySelector<HTMLCanvasElement>(".globe canvas");
    const drawn = !!canvas?.width && canvas.getContext("2d")!.getImageData(canvas.width / 2, canvas.height / 2, 1, 1).data[3] > 200;
    return { drawn, pin: pin?.classList.contains("here") ? `${pin.style.left} ${pin.style.top}` : "" };
  };
  await says(page, part(1));
  await settles(page, () => { const canvas = document.querySelector<HTMLCanvasElement>(".globe canvas"); return canvas && canvas.width > 0 && canvas.getContext("2d")!.getImageData(canvas.width / 2, canvas.height / 2, 1, 1).data[3] > 200 ? "" : "the globe isn't drawn"; });
  assert.equal((await page.evaluate(globe)).pin, "", "no pin before there is a country");
  const pinned = () => settles(page, () => (document.querySelector(".globe-pin.here") ? "" : "there is no pin"));
  await says(page, [COLOMBIA]);
  await pinned();
  const first = (await page.evaluate(globe)).pin;
  await says(page, [{ ...QUOTED, result: { ...(QUOTED.result as object), destination_name: "Japan", receive_currency: "JPY", rate: 155, receive_amount: 387_500 } }]);
  await settles(page, () => (document.querySelector(".globe-pin.here") ? "the pin is still in the old country" : ""));
  await pinned();
  assert.notEqual((await page.evaluate(globe)).pin, first);
});

inBrowser("a phone has the money on the counter, and fetches neither the cash register nor the globe", async (open) => {
  const page = await inTheHall(open);
  await says(page, [...part(1), ...part(2)]);
  await shows(page, { light: 0 });
  assert.equal(await page.evaluate(() => document.querySelectorAll(".till, .globe").length), 0);
  assert.deepEqual(asked.filter((path) => /(body|keys|crank|bundle-\d|foot|map)-/.test(path)), []);
});

inBrowser("a coin goes on the balance, which sways while the price is open and is level once it's locked", async (open) => {
  const page = await inTheHall(open);
  await says(page, [...part(1), BITCOIN]);
  await settles(page, () => (document.querySelector(".balance.open") ? "" : "no balance that sways"));
  await says(page, [{ type: "tool", name: "prepare_transfer", reason: "", result: { allowed: true, to: "Maria Gonzalez", kind: "send_coin", address_end: "7k2f", network: "Bitcoin", route: "Bitcoin network", routes: 1 } }, { type: "stage", stage: "readback" }]);
  await settles(page, () => (document.querySelector(".balance.level") ? "" : "it isn't level"));
  await says(page, [{ type: "tool", name: "confirm_transfer", reason: "", result: { allowed: true } }]);
  await settles(page, () => (document.querySelector(".balance.gone") ? "" : "the coin is still there"));
  assert.equal(await page.evaluate(() => document.querySelector(".note-names b")!.textContent), "4 × $100, $50, $20, $10, 2 × $1");
  const lies = await page.evaluate(() => [...document.querySelectorAll<HTMLImageElement>(".hall-picture .piece")].map((one) => one.currentSrc).filter((file) => /weights|-right/.test(file)).map((file) => file.split("/").pop()!));
  assert.ok(lies.some((file) => file.startsWith("weights-")), `no weights: ${lies}`);
  assert.ok(lies.some((file) => file.startsWith("usd-100-1890-back-right")) && !lies.some((file) => /usd-(500|1000)/.test(file)), `a coin worth $482 lies beside ${lies}`);
});

/** How far each pair of hands has turned, by city, and how many pendulums there are and move. */
const clocks = (page: Page, box: string) =>
  page.evaluate((box) => ({
    hands: Object.fromEntries([...document.querySelectorAll(`${box} [data-city]`)].map((one) => [(one as SVGElement).dataset.city, [...one.querySelectorAll(":scope > path")].map((hand) => Number(/rotate\(([\d.]+)/.exec(hand.getAttribute("transform")!)![1]))])),
    pendulums: document.querySelectorAll(`${box} .pendulum`).length,
    moving: [...document.querySelectorAll(`${box} .pendulum`)].filter((one) => one.getAnimations().some((motion) => motion.playState === "running")).length,
  }), box);
const SHOWN = () => (document.querySelectorAll(".first-clocks.here [data-city]").length === 5 ? "" : "the clocks have no hands");
const rightNow = () => Object.fromEntries(CLOCKS.map(({ key, zone }) => { const { hour, minute } = hands(zone, new Date())!; return [key, [hour, minute]]; }));

inBrowser("the clocks show the real time in five cities, and a button stops the pendulums, also for the call", async (open) => {
  const page = await open({ size: "wide screen" });
  await settles(page, SHOWN, undefined, 8);
  const before = rightNow(), first = await clocks(page, ".first-clocks"), after = rightNow(); // The minute may change while we look.
  assert.ok([before, after].some((time) => JSON.stringify(time) === JSON.stringify(first.hands)), `${JSON.stringify(first.hands)}, not ${JSON.stringify(after)}`);
  assert.ok(first.pendulums >= 2 && first.moving === first.pendulums, JSON.stringify(first));
  assert.equal(await page.evaluate(() => document.querySelector(".stop-clocks")!.getAttribute("aria-label")), "Stop the pendulums");
  await page.click(".stop-clocks");
  assert.equal((await clocks(page, ".first-clocks")).moving, 0);
  assert.equal(await page.evaluate(() => document.querySelector(".stop-clocks")!.getAttribute("aria-label")), "Let the pendulums swing");
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelectorAll(".hall.answered .hall-call .pendulum").length === 5 ? "" : "no clocks in the call"), undefined, 8);
  assert.equal((await clocks(page, ".hall-call")).moving, 0, "they swing again");
  await page.click(".stop-clocks");
  const call = await clocks(page, ".hall-call");
  assert.deepEqual([Object.keys(call.hands).length, call.moving], [5, 5]);
  assert.equal((await clocks(page, ".first-clocks")).moving, 0, "nobody sees those now");
});

inBrowser("the hands lie on their dials, in every shape of window", async (open) => {
  const page = await open({ size: "wide screen" });
  await settles(page, SHOWN, undefined, 8);
  for (const [width, height] of [[1440, 900], [1024, 768], [1920, 800], [900, 1200]]) {
    await (page as any).setViewportSize({ width, height });
    await pause(150);
    const off = await page.evaluate(() => {
      const picture = document.querySelector(".hall .first")!.getBoundingClientRect(), box = document.querySelector(".first-clocks")!.getBoundingClientRect();
      const size = Math.max(picture.width / 1920, picture.height / 1080); // As object-fit: cover does it.
      return [box.left - picture.left - (picture.width - 1920 * size) * 0.72, box.bottom - picture.bottom, box.width - 1920 * size].map(Math.abs);
    });
    assert.ok(Math.max(...off) < 1, `${width} by ${height}: off by ${off}`);
  }
});

inBrowser("with less motion wanted the pendulums hang still, with nothing to stop, and the hands are right", async (open) => {
  const page = await open({ size: "wide screen" });
  await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await settles(page, SHOWN, undefined, 8);
  assert.equal((await clocks(page, ".first-clocks")).moving, 0);
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".stop-clocks")!).display), "none");
});

inBrowser("a phone's first screen has no clocks and doesn't fetch any, and in a call they swing only while the hall is open", async (open) => {
  const page = await open({ size: "phone" });
  await settles(page, () => (document.querySelector(".hall .first.here") ? "" : "no picture"), undefined, 8);
  await pause(400);
  assert.equal(await page.evaluate(() => document.querySelector(".first-clocks")), null);
  await startCall(page);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".hall.answered .gate-names") ? "" : "the hall doesn't come"), undefined, 8);
  assert.equal((await clocks(page, ".hall-call")).moving, 0);
  await says(page, [...part(1), ...part(2), READ_OUT(true), ...part(3)]);
  await settles(page, () => (document.querySelector(".paper.folded") ? "" : "the slip isn't folded"));
  assert.equal((await clocks(page, ".hall-call")).moving, 5);
  await settles(page, () => (document.querySelector(".folded") ? "the slip is still folded" : ""), undefined, 7);
  assert.equal((await clocks(page, ".hall-call")).moving, 0);
  assert.equal(await page.evaluate(() => getComputedStyle(document.querySelector(".stop-clocks")!).display), "none");
});

inBrowser("with less motion wanted nothing wanders and the slip stays open, and the end is the same", async (open) => {
  const page = await open({ size: "wide screen" });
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
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".paper > :not(.fold-line, .note-lines)")].filter((one) => getComputedStyle(one).opacity !== "0" && getComputedStyle(one).display !== "none").map((one) => one.className)), [], "words show through the fold");
  // The slip folds first, and then the hall moves down. On a busy PC that takes a second.
  await settles(page, () => ([...document.querySelectorAll(".gate")].map((gate) => gate.querySelector("img")!.getBoundingClientRect()).every(({ top, bottom }) => bottom > 0 && top > -10 && bottom < document.querySelector(".paper")!.getBoundingClientRect().top) ? "" : "a gate is hidden"), undefined, 2);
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
