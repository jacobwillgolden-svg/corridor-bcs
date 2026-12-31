// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { asked, inBrowser, pause, says, settles, type Page } from "./page.ts";

type Place = [x: number, y: number];
const VIEWS = JSON.parse(await readFile(new URL("../../src/hall/dial/dial.json", import.meta.url), "utf8")) as Record<string, { size: number[]; plane: number[] }>;
const PLANES = Object.fromEntries(Object.values(VIEWS).map(({ size, plane }) => [size[0], plane]));

/** The first screen with a dial that can be turned. It keeps what it's told of digits, and how many sounds were started. */
async function withDial(open: Parameters<Parameters<typeof inBrowser>[1]>[0], size: "laptop" | "phone", before = () => {}, api = {}): Promise<Page> {
  const page = await open({ size, draws3D: true, api });
  await page.evaluate(before);
  await settles(page, () => (document.querySelector(".first-view .dial-hand") ? "" : "the dial can't be turned"), undefined, 20);
  await page.evaluate(() => {
    const w = window as any, start = AudioBufferSourceNode.prototype.start;
    [w.digits, w.noises] = ["", 0];
    document.addEventListener("moment", (event: any) => event.detail.moment === "dialled" && (w.digits += event.detail.at));
    AudioBufferSourceNode.prototype.start = function (...rest) {
      w.noises += 1;
      return start.apply(this, rest as []);
    };
  });
  await pause(800); // The hall has come to rest, and the sounds are unpacked.
  return page;
}
const digits = (page: Page) => page.evaluate(() => (window as any).digits as string);
const dialled = (page: Page, what: string) => settles(page, (what) => ((window as any).digits === what ? "" : `it has dialled "${(window as any).digits}", not "${what}"`), what, 6);

/** Where the hole of a digit is in the window, so many degrees on its way to the stop. */
const hole = (page: Page, digit: number, on = 0, inside = ".first-view") => page.evaluate(([planes, digit, on, inside]) => {
  const canvas = document.querySelector<HTMLCanvasElement>(`${inside} .dial-turns`)!, box = canvas.getBoundingClientRect();
  const p = (planes as Record<string, number[]>)[canvas.width]!, way = ((62 + 30 * (((digit as number) + 9) % 10) - (on as number)) * Math.PI) / 180;
  const x = 0.222 * Math.cos(way), y = 0.222 * Math.sin(way), z = p[6]! * x + p[7]! * y + p[8]!;
  return [box.left + ((p[0]! * x + p[1]! * y + p[2]!) / z / canvas.width) * box.width, box.top + ((p[3]! * x + p[4]! * y + p[5]!) / z / canvas.height) * box.height];
}, [PLANES, digit, on, inside] as const) as Promise<Place>;

inBrowser("the telephone's dial is turned by hand, a tap dials by itself, and half a turn counts for less", async (open) => {
  const page = await withDial(open, "laptop");
  const pulls = async (digit: number, to: number) => {
    await page.mouse.move(...(await hole(page, digit)));
    await page.mouse.down();
    for (let on = 15; on < to; on += 15) await page.mouse.move(...(await hole(page, digit, on)));
    await page.mouse.move(...(await hole(page, digit, to)));
    await pause(200); // It has weight, and comes after the hand.
    await page.mouse.up();
  };
  await pulls(3, 125); // The stop is at 117.
  await dialled(page, "3");
  await page.mouse.click(...(await hole(page, 5)));
  await dialled(page, "35");
  await pulls(9, 130);
  await dialled(page, "353");
  assert.ok((await page.evaluate(() => (window as any).noises)) > 20, "it makes no sound");
});

inBrowser("a finger on the dial turns it, and beside it the page goes on as everywhere", async (open) => {
  const page = await withDial(open, "phone"), line = await (page as any).context().newCDPSession(page);
  const finger = (type: string, at?: Place) => line.send("Input.dispatchTouchEvent", { type, touchPoints: at ? [{ x: at[0], y: at[1] }] : [] });
  const goes = async (from: Place, to: Place) => {
    await finger("touchStart", from);
    for (let n = 1; n <= 8; n++) {
      await finger("touchMove", [from[0] + ((to[0] - from[0]) * n) / 8, from[1] + ((to[1] - from[1]) * n) / 8]);
      await pause(16);
    }
    await finger("touchEnd");
    await pause(500);
  };
  const seven = await hole(page, 7);
  await goes(seven, [seven[0], seven[1] - 120]);
  assert.equal(await page.evaluate(() => scrollY), 0, "the page went away under the finger");
  await settles(page, () => ((window as any).digits ? "" : "the finger didn't turn it"), undefined, 5);
  await goes([12, seven[1]], [12, seven[1] - 160]);
  assert.ok((await page.evaluate(() => scrollY)) > 60, "the page doesn't go up beside the dial");
});

inBrowser("a call begins at the tap, the dial spins once, and then the receiver goes up", async (open) => {
  const page = await withDial(open, "laptop");
  await page.evaluate(() => {
    const w = window as any;
    w.order = [];
    document.addEventListener("moment", (event: any) => ["lifting", "dialled", "receiver-off"].includes(event.detail.moment) && w.order.push(event.detail.moment));
  });
  await page.click(".start-row .primary");
  await settles(page, () => ((window as any).order.includes("receiver-off") ? "" : "the receiver stays on its hook"), undefined, 8);
  assert.deepEqual(await page.evaluate(() => (window as any).order), ["lifting", "dialled", "receiver-off"]);
  assert.equal(await digits(page), "1");
});

inBrowser("he picks up while the dial still runs back: it's silent before his first word, and the receiver goes up all the same", async (open) => {
  const page = await withDial(open, "laptop");
  await page.evaluate(() => {
    const w = window as any, start = AudioBufferSourceNode.prototype.start;
    w.sounding = new Set();
    AudioBufferSourceNode.prototype.start = function (...rest) {
      w.sounding.add(this);
      this.addEventListener("ended", () => w.sounding.delete(this));
      return start.apply(this, rest as []);
    };
  });
  await page.click(".start-row .primary");
  // From the moment of letting go, all of the way back has been set down.
  await settles(page, () => ((window as any).sounding.size >= 3 && (window as any).desk.line?.onmessage ? "" : "the dial doesn't run back with a sound"), undefined, 8);
  await says(page, [{ type: "ready", seconds: 300, quote_seconds: 90, mode: "live", mic: false, closed: "off", opens: "2026-12-26T00:00:00Z" }]);
  await pause(90);
  assert.equal(await page.evaluate(() => (window as any).sounding.size), 0, "the dial is still heard");
  await settles(page, () => ((window as any).digits === "1" ? "" : "the dial hasn't come home"), undefined, 5);
});

inBrowser("with the hall's sounds turned off, the dial turns without a sound", async (open) => {
  const page = await withDial(open, "laptop", () => localStorage.setItem("corridor-sounds", "off"));
  await page.mouse.click(...(await hole(page, 2)));
  await dialled(page, "2");
  assert.equal(await page.evaluate(() => (window as any).noises), 0);
});

inBrowser("the dial comes after the first screen, and never on a line that has to be spared", async (open) => {
  const page = await open({ size: "laptop", draws3D: true, line: { saveData: true, effectiveType: "3g" } });
  await pause(5000);
  assert.deepEqual(asked.filter((path) => /\/dial-/.test(path)), []);
  assert.equal(await page.evaluate(() => document.querySelectorAll(".dial-hand").length), 0);
});

/** Writes down which sound contexts are made and what is done with each, and by whom. `stands`: the clock of the call's stands still. */
const watchesSound = () => {
  const w = window as any, Real = window.AudioContext, dials = () => /\/dial-/.test(new Error().stack ?? "");
  [w.made, w.done] = [[], []];
  const notes = (what: string, one: any) => w.done.push({ what, n: w.made.indexOf(one), dial: dials() });
  window.AudioContext = class extends Real {
    constructor(options?: AudioContextOptions) {
      super(options);
      w.made.push(this);
      notes("made", this);
    }
    get currentTime() {
      return w.stands && this === w.made[1] ? 1 : super.currentTime;
    }
    resume() {
      notes("resume", this);
      return super.resume();
    }
    suspend() {
      notes("suspend", this);
      return super.suspend();
    }
    close() {
      notes("close", this);
      return super.close();
    }
  };
};
type Done = { what: string; n: number; dial: boolean };
const done = (page: Page) => page.evaluate(() => (window as any).done.splice(0) as Done[]);
const noises = (page: Page) => page.evaluate(() => (window as any).noises as number);
const READY = { type: "ready", seconds: 300, quote_seconds: 90, mode: "live", opens: "2026-12-26T00:00:00Z" };

for (const [size, mic] of [["phone", true], ["phone", false], ["laptop", false]] as const)
  inBrowser(`during a call the dial makes, wakes, stops and closes no sound context: ${size}, microphone ${mic ? "on" : "off"}`, async (open) => {
    const page = await withDial(open, size, watchesSound), line = await (page as any).context().newCDPSession(page);
    const tap = async (digit: number, inside?: string) => {
      const [x, y] = await hole(page, digit, 0, inside);
      if (size === "phone") await line.send("Input.synthesizeTapGesture", { x, y });
      else await page.mouse.click(x, y);
    };
    await tap(2);
    await dialled(page, "2");
    assert.ok((await noises(page)) > 5, "the dial isn't heard before the call");
    await page.evaluate(() => ((window as any).noises = 0));
    await page.click(".start-row .primary"); // At once, so that the dial's own still runs.
    const before = await done(page), itsOwn = before.filter(({ n }) => n === 0), called = before.findIndex(({ what, n }) => what === "made" && n === 1);
    assert.deepEqual([itsOwn[0]!.what, itsOwn.at(-1)!.what, itsOwn.every(({ dial }) => dial)], ["made", "suspend", true]);
    assert.ok(called > before.findLastIndex(({ n }) => n === 0), "the dial's own isn't stopped before the call's is made");
    assert.deepEqual(before.slice(called).filter(({ dial }) => dial), []);
    await dialled(page, "21");
    assert.ok((await noises(page)) > 5, "the short digit isn't heard");
    await settles(page, () => ((window as any).desk.line?.onmessage ? "" : "the page hasn't called the server"), undefined, 5);
    await says(page, [{ ...READY, mic, closed: mic ? "" : "off" }]);
    await pause(2300); // His first word is over, and the dial's sleep would have come.
    await page.evaluate(() => ((window as any).noises = 0));
    await tap(3, ".hall-call");
    await dialled(page, "213");
    assert.equal((await noises(page)) > 5, !mic, "it's heard only while the microphone is shut");
    const during = await done(page);
    assert.deepEqual(during.filter(({ dial, n }) => dial || n === 0), [], "the dial had its hand on a sound context");

    await page.evaluate(() => (window as any).desk.line.onmessage({ data: '{"type":"ended","why":"over"}' }));
    await settles(page, () => (document.querySelector(".start-row .primary") ? "" : "the call isn't over"), undefined, 6);
    await pause(2500); // The picture has gone all the way back.
    assert.ok((await done(page)).some(({ what, n }) => what === "close" && n === 1), "the call's context stays open");
    await page.evaluate(() => ((window as any).noises = 0));
    await tap(4);
    await dialled(page, "2134");
    assert.ok((await noises(page)) > 5, "the dial isn't heard after the call");
    await pause(2300);
    const after = await done(page);
    assert.deepEqual(after.filter(({ n }) => n !== 0), [], "it has touched the call's");
    assert.equal(after.at(-1)!.what, "suspend", "it doesn't go to sleep");
    const many = await page.evaluate(() => (window as any).made.length);
    await page.click(".start-row .primary");
    await pause(600);
    assert.equal((await done(page)).find(({ what }) => what === "made")?.n, many, "the next call has no fresh context");
  });

inBrowser("when the call's clock stands still, the dial's own is asleep, so that all of it stops at once", async (open) => {
  const page = await withDial(open, "phone", watchesSound);
  await page.mouse.click(...(await hole(page, 2)));
  await dialled(page, "2");
  await page.click(".start-row .primary");
  await settles(page, () => ((window as any).desk.line?.onmessage ? "" : "the page hasn't called the server"), undefined, 5);
  await says(page, [{ ...READY, mic: false, closed: "off" }, { type: "agent", text: "Payments desk." }, { type: "state", state: "speaking" }]);
  await page.evaluate(() => {
    const w = window as any, suspend = w.made[1].suspend;
    w.made[1].suspend = function () {
      w.dials ??= w.made[0].state;
      w.stands = false;
      return suspend.call(this);
    };
    w.desk.speaks(8);
    w.stands = true;
  });
  await settles(page, () => (!(window as any).dials ? "the call doesn't stop its sound" : ""), undefined, 8);
  assert.equal(await page.evaluate(() => (window as any).dials), "suspended");
});

inBrowser("he begins to speak while the dial runs back during a call: it ends under his first word", async (open) => {
  const page = await withDial(open, "laptop");
  await page.click(".start-row .primary");
  await dialled(page, "1");
  await settles(page, () => ((window as any).desk.line?.onmessage ? "" : "the page hasn't called the server"), undefined, 5);
  await says(page, [{ ...READY, mic: false, closed: "off" }]);
  await pause(2300);
  await page.evaluate(() => {
    const w = window as any, start = AudioBufferSourceNode.prototype.start;
    w.dial = new Set();
    AudioBufferSourceNode.prototype.start = function (...rest) {
      if (/\/dial-/.test(new Error().stack ?? "")) {
        w.dial.add(this);
        this.addEventListener("ended", () => w.dial.delete(this));
      }
      return start.apply(this, rest as []);
    };
  });
  await page.mouse.click(...(await hole(page, 0, 0, ".hall-call")));
  await settles(page, () => ((window as any).dial.size > 15 ? "" : "the dial doesn't run back"), undefined, 5);
  await says(page, [{ type: "agent", text: "Payments desk." }, { type: "state", state: "speaking" }]);
  await page.evaluate(() => (window as any).desk.speaks(3));
  await pause(350); // His voice begins within a moment, and nine clicks were still to come.
  assert.equal(await page.evaluate(() => (window as any).dial.size), 0, "it clicks on under his words");
  await dialled(page, "10");
});

for (const [answer, size] of [[{ heard: "off" }, "laptop"], [{ heard: "computers" }, "phone"], [{}, "laptop"], [undefined, "laptop"]] as const)
  inBrowser(`the dial is silent when the server says ${JSON.stringify(answer) ?? "nothing, but gives an error"}, on a ${size}`, async (open) => {
    const page = await withDial(open, size, watchesSound, { "/api/dial": answer });
    await page.mouse.click(...(await hole(page, 2)));
    await dialled(page, "2");
    assert.deepEqual([await noises(page), (await done(page)).length, asked.filter((path) => /\/dial-.*mp3/.test(path)).length], [0, 0, 0]);
  });

inBrowser("silenced on phones, the dial is still heard on a computer", async (open) => {
  const page = await withDial(open, "laptop", watchesSound, { "/api/dial": { heard: "computers" } });
  await page.mouse.click(...(await hole(page, 2)));
  await dialled(page, "2");
  assert.ok((await noises(page)) > 5);
});
