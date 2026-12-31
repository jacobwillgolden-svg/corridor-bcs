// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, settles, startCall, type Page, type Size } from "./page.ts";

type Told = { moment: string; at: number; strength: number };
const HEARD = { type: "read_out", heard: true };
const YOU = (text: string) => ({ type: "you", text });
const REFUSED = { type: "tool", name: "confirm_transfer", reason: "The caller hasn't given a clear yes.", result: { allowed: false } };
const browser = (page: Page) => page as unknown as { emulateMedia(media: object): Promise<void>; on(what: "pageerror", run: (cause: Error) => void): void };

/** Notes the moments, and how often the page has asked for a frame. */
const notes = (page: Page) =>
  page.addInitScript(() => {
    const kept = ((window as any).kept = [] as Told[]);
    document.addEventListener("moment", (event) => kept.push((event as CustomEvent<Told>).detail));
  }, undefined);
const kept = (page: Page): Promise<Told[]> => page.evaluate(() => (window as any).kept);

/** Opens the page and waits until the hall is in pieces, for the first screen and for the call. */
async function inPieces(open: Parameters<Parameters<typeof inBrowser>[1]>[0], size: Size = "laptop"): Promise<Page> {
  const page = await open({ size });
  await notes(page);
  await page.evaluate(() => location.reload());
  await settles(page, () => (document.querySelectorAll(".sheet").length === 2 && document.querySelector("[data-deep]") ? "" : "the hall is still flat"), undefined, 12);
  return page;
}
const still = (page: Page, seconds = 6) => settles(page, () => (document.querySelector("[data-moves]") ? "the hall still moves" : ""), undefined, seconds);
/** What can be seen of the way: how far each gate is open, whether it's red, and where the roll is. */
const looks = (page: Page) =>
  page.evaluate(() => {
    const turn = (one: Element) => Number(/rotate\((-?[\d.]+)deg/.exec((one as HTMLElement).style.transform)?.[1]);
    const roll = document.querySelector<HTMLElement>(".capsule"); // Without a call there's none.
    return {
      open: [...document.querySelectorAll(".shutter.green")].map((one) => (Math.abs(turn(one)) > 100 ? "Y" : Math.abs(turn(one)) < 5 ? "-" : "?")).join(""),
      red: [...document.querySelectorAll(".shutter.red")].map((one) => (Math.abs(turn(one)) < 5 ? "R" : "-")).join(""),
      roll: !roll || roll.style.opacity === "0" ? "none" : roll.style.transform.replace(/ rotate.*/, ""),
      camera: document.querySelector<HTMLElement>(".call-view")!.style.transform,
      first: document.querySelector<HTMLElement>(".first-view")!.style.visibility,
    };
  });

inBrowser("the headline and the button are whole in the first picture, and the light is up soon after the hall is here", async (open) => {
  let arrives = () => {};
  const page = await open({ size: "laptop", hold: /assets\//, until: new Promise((done) => (arrives = done)) });
  try {
    await settles(page, () => (document.querySelector(".start-row .primary") ? "" : "there is no first screen"));
    const words = await page.evaluate(() => [".hero h1 span", ".hero-line", ".start-row .primary"].map((what) => {
      let seen = 1;
      for (let one: Element | null = document.querySelector(what); one; one = one.parentElement) seen *= Number(getComputedStyle(one).opacity);
      return [seen, document.querySelector(what)!.getAnimations().length];
    }));
    assert.deepEqual(words, [[1, 0], [1, 0], [1, 0]]);
  } finally {
    arrives();
  }
  await settles(page, () => (document.querySelector(".hall.lit") ? "" : "it stays dark"), undefined, 8);
  const took = await page.evaluate(async () => {
    const all = document.querySelector(".lights")!.getAnimations({ subtree: true });
    return Math.max(...all.map(({ effect }) => Number(effect!.getComputedTiming().endTime)));
  });
  assert.ok(took > 800 && took <= 1600, `the light takes ${took} ms`);
  await settles(page, () => ([...document.querySelectorAll(".lights i")].every((one) => getComputedStyle(one).opacity === "0") ? "" : "a shade is left"));
});

inBrowser("somebody who comes back gets a shorter arrival", async (open) => {
  const page = await open({ size: "laptop" });
  await settles(page, () => (document.querySelector(".hall.lit") ? "" : "it stays dark"), undefined, 8);
  assert.equal(await page.evaluate(() => document.querySelector(".hall.again")), null);
  await page.evaluate(() => location.reload());
  await settles(page, () => (document.querySelector(".hall.lit.again") ? "" : "it's the long one again"), undefined, 8);
  assert.ok(await page.evaluate(() => Math.max(0, ...document.querySelector(".lights")!.getAnimations({ subtree: true }).map(({ effect }) => Number(effect!.getComputedTiming().endTime))) <= 600));
});

for (const size of ["laptop", "phone"] as Size[]) {
  inBrowser(`a whole transfer goes through its moments in order, ${size}`, async (open) => {
    const page = await inPieces(open, size);
    await startCall(page);
    await says(page, part(0));
    await settles(page, () => (document.querySelector(".hall.answered") && !document.querySelector("[data-travels]") ? "" : "the camera doesn't arrive"), undefined, 8);
    await says(page, part(1));
    await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "gate-open") ? "" : "the first gate stays shut"));
    const [price, he] = [part(2), part(2).findIndex(({ type }) => type === "agent")];
    await says(page, price.slice(0, he));
    await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "roll-stops" && one.at === 3) ? "" : "the roll doesn't get to the read-back"), undefined, 8);
    await says(page, price.slice(he, he + 2));
    await settles(page, () => (document.querySelector('[data-shot="read-back"]') ? "" : "he doesn't read it back"));
    await still(page);
    const calm = await looks(page);
    await pause(400);
    assert.deepEqual(await looks(page), calm, "something moves while he reads it back");
    await says(page, [...price.slice(he + 2), HEARD]);
    await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "roll-stops" && one.at === 4) ? "" : "the roll doesn't get to the last gate"), undefined, 8);
    await says(page, [YOU("Yes, send it.")]);
    await pause(500);
    assert.equal((await looks(page)).open, "YYYY-", "a yes alone opens nothing");
    await says(page, part(3).slice(1));
    await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "light-lands" && one.at === 2) ? "" : "the light doesn't get to the other money"), undefined, 8);
    await still(page);
    const end = await looks(page);
    assert.deepEqual([end.open, end.red, end.roll, end.camera], ["YYYYY", "-----", "none", "none"]);
    await page.click(".end");
    await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "receiver-on") && !document.querySelector("[data-moves]") ? "" : "the receiver doesn't come down"), undefined, 8);
    assert.equal((await looks(page)).first, "visible");
    const told = (await kept(page)).map(({ moment, at }) => (/gate|stops/.test(moment) ? `${moment} ${at + 1}` : moment));
    const wanted = [
      "lifting", "who", "receiver-off", "known", "gate-open 1", "amount", "holds", "roll-off", "roll-in", "gate-open 2", "gate-passed 2", "gate-open 3", "gate-passed 3", "roll-stops 4",
      "read-back", "heard", "gate-open 4", "gate-passed 4", "roll-stops 5", "yes", "sent", "gate-open 5", "gate-passed 5", "roll-out", "light-lands", "hanging-up", "waiting", "receiver-on",
    ];
    let at = -1;
    for (const one of wanted) {
      const next = told.indexOf(one, at + 1);
      assert.ok(next > at, `"${one}" doesn't come after "${told[at]}": ${told.join(", ")}`);
      at = next;
    }
    assert.equal(told.filter((one) => one === "note-dealt").length, size === "phone" ? 2 : 1, "the other country's note is dealt, and on a phone a banded bundle: a computer has that in the register's drawer");
  });
}

inBrowser("a caller who is faster than the hall isn't kept waiting: what is typed is sent, and the end is the same", async (open) => {
  const page = await inPieces(open);
  await startCall(page);
  await says(page, part(0));
  await page.fill("#caller-text", "What's my balance?");
  await page.keyboard.press("Enter");
  await settles(page, () => ((window as any).desk.sent.at(-1).text === "What's my balance?" ? "" : "the line wasn't sent"), undefined, 1);
  assert.notEqual(await page.evaluate(() => document.querySelector("[data-moves]")), null, "the camera is still on its way");
  await says(page, [...part(1), ...part(2), HEARD, ...part(3)]);
  await settles(page, () => (document.querySelector(".quote-done")?.textContent?.includes("Sent") ? "" : "the slip doesn't say so"), undefined, 1);
  await still(page);
  const { open: gates, roll, camera } = await looks(page);
  assert.deepEqual([gates, roll, camera], ["YYYYY", "none", "none"]);
});

inBrowser("hanging up in the middle of it all brings the first screen back whole, and a second call begins afresh", async (open) => {
  const page = await inPieces(open), wrong: string[] = [];
  browser(page).on("pageerror", (cause) => wrong.push(cause.message));
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2), HEARD, ...part(3).slice(0, 4)]);
  await pause(700); // The roll is on its way, and the camera just there.
  await page.click(".end");
  await pause(120);
  await page.evaluate(() => undefined);
  await still(page);
  assert.deepEqual(await page.evaluate(() => {
    const seen = (what: string) => getComputedStyle(document.querySelector(what)!);
    return [seen(".first-view").visibility, seen(".hall-call").visibility, seen(".hero-copy").opacity, document.querySelectorAll(".hero-shade").length, document.querySelector<HTMLElement>('[data-piece$="-receiver"]')!.style.transform];
  }), ["visible", "hidden", "1", 1, "matrix(1, 0, 0, 1, 0, 0)"]);
  await pause(500);
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await still(page);
  const { open: gates, roll } = await looks(page);
  assert.deepEqual([gates, roll, wrong], ["Y----", "none", []]);
});

inBrowser("a refusal shuts its gate red, and a transfer that is taken back leaves nothing on the counter", async (open) => {
  const page = await inPieces(open);
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2), HEARD]);
  await still(page).catch(() => undefined); // While the price holds, the roll floats.
  await says(page, [YOU("Is it my friend's idea?"), REFUSED]);
  await settles(page, () => ((window as any).kept.filter((one: Told) => one.moment === "gate-refused").length === 1 ? "" : "the gate doesn't slam"));
  await pause(300);
  assert.deepEqual([(await looks(page)).open, (await looks(page)).red], ["YYYY-", "----R"]);
  await says(page, [{ type: "dropped" }]);
  await settles(page, () => ((window as any).kept.some((one: Told) => one.moment === "roll-back") ? "" : "the roll doesn't come back"), undefined, 8);
  await still(page);
  const { open: gates, red, roll } = await looks(page);
  assert.deepEqual([gates, red, roll, await page.evaluate(() => document.querySelectorAll(".dealt").length)], ["Y----", "-----", "none", 0]);
});

/** The end of a call without any motion, and with it: the same picture. */
const picture = (page: Page) => page.evaluate(() => ({
  open: [...document.querySelectorAll<HTMLElement>(".shutter.green")].map((one) => one.style.transform).join(),
  roll: document.querySelector<HTMLElement>(".capsule")!.style.opacity,
  camera: document.querySelector<HTMLElement>(".call-view")!.style.transform,
  receiver: document.querySelector<HTMLElement>('[data-piece="call-receiver"]')?.style.transform ?? "",
  sun: getComputedStyle(document.querySelectorAll(".sun")[2]).opacity,
  hush: getComputedStyle(document.querySelector(".hush")!).opacity,
}));
const RUNS = () => document.getAnimations().filter((one) => one.playState === "running" && !(one instanceof CSSTransition) && (one.effect as KeyframeEffect).target?.closest(".hero")).length;

for (const how of ["less motion is wanted", "the page's own button was pressed"]) {
  inBrowser(`when ${how} every state is there at once, whole and still`, async (open) => {
    const page = await inPieces(open);
    if (how.startsWith("less")) await browser(page).emulateMedia({ reducedMotion: "reduce" });
    else await page.click(".stop-clocks");
    await startCall(page);
    for (const [step, open_, roll] of [[part(0), "-----", "none"], [part(1), "Y----", "none"], [part(2).slice(0, 5), "YYY--", "there"], [part(2).slice(5), "YYY--", "there"], [[HEARD], "YYYY-", "there"], [part(3), "YYYYY", "none"]] as const) {
      await says(page, [...step]);
      await pause(120);
      const now = await looks(page);
      assert.deepEqual([now.open, now.roll === "none" ? "none" : "there", now.camera], [open_, roll, "none"]);
      assert.equal(await page.evaluate(() => document.querySelector("[data-moves]")), null);
      assert.equal(await page.evaluate(RUNS), 0, "something still runs");
    }
    const end = await picture(page);
    assert.deepEqual([end.roll, end.sun, end.hush, end.receiver], ["0", "1", "0", "matrix(1, 0, 0, 1, 0, 0)"]);
  });
}

inBrowser("in a hidden tab nothing runs, and whoever comes back finds the end and no repeat of it", async (open) => {
  const page = await inPieces(open);
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2)]);
  await pause(500);
  assert.notEqual(await page.evaluate(() => document.querySelector("[data-moves]")), null);
  await page.evaluate(() => {
    Object.defineProperty(document, "hidden", { value: true, configurable: true });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  assert.equal(await page.evaluate(() => document.querySelector("[data-moves]")), null, "it still runs");
  assert.equal((await looks(page)).open, "YYY--");
  await says(page, [HEARD, ...part(3)]);
  await pause(200);
  const hidden = await looks(page);
  assert.deepEqual([hidden.open, hidden.roll], ["YYYYY", "none"]);
  assert.equal(await page.evaluate(() => document.querySelector("[data-moves]")), null, "it runs again");
  await page.evaluate(() => {
    delete (document as any).hidden;
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await pause(300);
  assert.deepEqual(await looks(page), hidden);
});

inBrowser("out of view the hall stands still, also what the styles move", async (open) => {
  const page = await inPieces(open);
  await page.evaluate(() => scrollTo({ top: innerHeight * 2.2, behavior: "instant" }));
  await settles(page, () => (document.querySelector("[data-asleep]") ? "" : "it doesn't notice"));
  assert.equal(await page.evaluate(() => document.querySelector("[data-moves]")), null);
  assert.equal(await page.evaluate(RUNS), 0);
  await page.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
  await settles(page, () => (document.querySelector("[data-asleep]") ? "it stays still" : ""));
  await settles(page, () => (document.getAnimations().some((one) => one.playState === "running" && (one.effect as KeyframeEffect).target?.closest(".first-clocks")) ? "" : "the pendulums don't swing again"));
});

inBrowser("the hall goes after the cursor, slowly, and the words don't move by a hair", async (open) => {
  const page = await inPieces(open);
  await pause(1400);
  const where = () => page.evaluate(() => [".hero h1", ".sim-note", ".near", ".far"].map((what) => {
    const { x, y } = document.querySelector(what)!.getBoundingClientRect();
    return [x, y].map((one) => Math.round(one * 10) / 10);
  }));
  await page.mouse.move(683, 325);
  await still(page);
  const before = await where();
  await page.mouse.move(1360, 325);
  await pause(60);
  const soon = await where();
  assert.ok(Math.abs(soon[2][0] - before[2][0]) < 4, "it jumps");
  await still(page);
  const after = await where();
  assert.deepEqual(after.slice(0, 2), before.slice(0, 2), "the words move");
  const [near, far] = [2, 3].map((i) => before[i][0] - after[i][0]);
  assert.ok(near > 6 && near < 20 && far > 1 && far < near / 2, `the telephone moves by ${near}, the hall by ${far}`);
});

inBrowser("a phone's hall goes with the page only, and never asks for a sensor", async (open) => {
  const page = await inPieces(open, "phone");
  await page.evaluate(() => {
    for (const what of ["DeviceOrientationEvent", "DeviceMotionEvent"]) if ((window as any)[what]) (window as any)[what].requestPermission = () => ((window as any).asked = true);
  });
  await still(page);
  const near = () => page.evaluate(() => document.querySelector<HTMLElement>(".near")!.style.transform);
  const before = await near();
  await page.mouse.move(380, 20);
  await pause(200);
  assert.equal(await near(), before);
  await page.evaluate(() => scrollTo({ top: 200, behavior: "instant" }));
  await settles(page, (before) => (document.querySelector<HTMLElement>(".near")!.style.transform === before ? "it doesn't go along" : ""), before);
  assert.equal(await page.evaluate(() => (window as any).asked), undefined);
});

inBrowser("every piece of the hall is a picture that is whole, and none is a canvas, which Safari's engine would lose", async (open) => {
  const page = await inPieces(open);
  const pieces = await page.evaluate(() => [...document.querySelectorAll("[data-piece]")].map((one) => `${one.tagName} ${(one as HTMLImageElement).complete && (one as HTMLImageElement).naturalWidth > 0}`));
  assert.ok(pieces.length >= 11, `${pieces.length} pieces`);
  assert.deepEqual([...new Set(pieces)], ["IMG true"]);
});

inBrowser("a window that is made wider or narrower gets the pieces of its own picture", async (open) => {
  const page = await inPieces(open), size = (width: number, height: number) => (page as any).setViewportSize({ width, height });
  const pieces = () => page.evaluate(() => [...document.querySelectorAll<HTMLElement>(".sheet [data-piece]")].map((one) => one.dataset.piece!.split("-")[0]).filter((one, i, all) => all.indexOf(one) === i).join());
  assert.equal(await pieces(), "wide");
  await size(390, 664);
  await settles(page, () => (document.querySelector('.sheet [data-piece="tall-receiver"]') ? "" : "it has no pieces"), undefined, 8);
  assert.equal(await pieces(), "tall");
  await size(1366, 650);
  await settles(page, () => (document.querySelector('.sheet [data-piece="wide-receiver"]') ? "" : "it has no pieces"), undefined, 8);
  assert.equal(await pieces(), "wide");
  await startCall(page);
  await still(page);
  assert.equal((await looks(page)).camera, "none");
});
