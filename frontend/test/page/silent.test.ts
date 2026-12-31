// A phone can hold his voice back, or stop it. His greeting then waits, and is heard from its first word. And what the page says when no words
// come of what was said. This is Chromium with a sound that the test stops: no Safari.
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, settles, startCall, type Page, type Size } from "./page.ts";

const PIECES = [1, 2, 3, 4, 5];
const HUM = { lose: /speech-/, never: true }; // With that file, the hum that stands in for the caller is no voice.
/** His sound is the first that the page makes. `runs`: whether it may. `lies`: it says that it runs, and its clock stands still. `heard`: which
 *  pieces of his line were heard to their end. */
const holdsSound = async (page: Page, runs: boolean) => {
  await settles(page, () => ((window as any).desk ? "" : "the page isn't there"));
  await page.evaluate((runs) => {
    const desk = (window as any).desk, Real = window.AudioContext, start = AudioBufferSourceNode.prototype.start, stop = AudioBufferSourceNode.prototype.stop;
    Object.assign(desk, { runs, heard: [], his: null });
    window.AudioContext = class extends Real {
      constructor(options?: AudioContextOptions) {
        super(options);
        if (desk.his) return;
        desk.his = this;
        if (!desk.runs) void super.suspend();
      }
      get state() {
        return desk.lies && this === desk.his ? "running" : super.state;
      }
      async suspend() {
        await super.suspend();
        if (!desk.lies || this !== desk.his) return;
        desk.lies = false;
        this.dispatchEvent(new Event("statechange"));
      }
      resume() {
        return this !== desk.his || desk.runs ? super.resume() : new Promise<void>(() => {});
      }
    };
    desk.stops = () => ((desk.runs = false), Real.prototype.suspend.call(desk.his));
    AudioBufferSourceNode.prototype.start = function (this: AudioBufferSourceNode, ...at) {
      const sound = this.buffer!.getChannelData(0), long = 0.3 * this.buffer!.sampleRate; // It can be more than one piece.
      const pieces = Array.from({ length: Math.round(sound.length / long) }, (_, n) => Math.round((sound[Math.floor((n + 0.5) * long)]! * 32768) / 1000));
      if (this.context === desk.his) this.addEventListener("ended", () => (this as any).cut || desk.heard.push(...pieces));
      return start.apply(this, at);
    };
    AudioBufferSourceNode.prototype.stop = function (...at) {
      (this as any).cut = true;
      return stop.apply(this, at);
    };
  }, runs);
};
const mayRun = (page: Page) => page.evaluate(() => void ((window as any).desk.runs = true));
const heard = (page: Page): Promise<number[]> => page.evaluate(() => (window as any).desk.heard);
const sent = (page: Page, type: string): Promise<any[]> => page.evaluate((type) => (window as any).desk.sent.filter((one: any) => one.type === type), type);
/** One line of his: its words, five pieces of sound of 0.3 s, and that this was all. */
const speaks = async (page: Page, text: string, n: number) => {
  await says(page, [{ type: "agent", text }, { type: "state", state: "speaking" }]);
  await page.evaluate((pieces) => pieces.forEach((piece) => (window as any).desk.line.onmessage({ data: new Int16Array(7200).fill(piece * 1000).buffer })), PIECES);
  await says(page, [{ type: "turn", n }]);
};
const notice = (wanted: string) => {
  const told = document.querySelector(".call-panel .notice")?.textContent ?? "";
  return (wanted ? told.includes(wanted) : !told) ? "" : `the notice is "${told}"`;
};
const played = (n: number) => ((window as any).desk.sent.some((one: any) => one.type === "played" && one.n === n) ? "" : `line ${n} wasn't heard to its end`);
const touches = (page: Page) => page.evaluate(() => void document.querySelector(".hall, .call-panel")!.dispatchEvent(new Event("touchend", { bubbles: true })));
const HELLO = "Payments desk. Who's calling?";

inBrowser("a greeting that nobody could hear waits, and a touch brings it from its first word", async (open) => {
  const page = await open();
  await holdsSound(page, false);
  await startCall(page);
  await speaks(page, HELLO, 1);
  await settles(page, notice, "Tap for sound");
  await settles(page, (words) => (document.querySelector(".captions")!.textContent!.includes(words) ? "" : "his words aren't there to read"), HELLO);
  assert.deepEqual([await heard(page), await sent(page, "played")], [[], []]);
  await mayRun(page);
  await touches(page);
  await settles(page, played, 1);
  assert.deepEqual(await heard(page), PIECES);
  await settles(page, notice, "");
});

inBrowser("a sound that says it runs and stands still is started again, and where that needs a touch the page says so", async (open) => {
  const page = await open();
  await holdsSound(page, false);
  await page.evaluate(() => void ((window as any).desk.lies = true));
  await startCall(page);
  await speaks(page, HELLO, 1);
  await settles(page, notice, "Tap for sound", 6);
  assert.equal(await page.evaluate(() => (window as any).desk.his.state), "suspended", "the page has stopped it");
  assert.deepEqual(await heard(page), []);
  await mayRun(page);
  await touches(page);
  await settles(page, played, 1);
  assert.deepEqual(await heard(page), PIECES);
  await settles(page, notice, "");
});

inBrowser("a greeting that is stopped in the middle begins again, once", async (open) => {
  const page = await open();
  await holdsSound(page, true);
  await startCall(page);
  await speaks(page, HELLO, 1);
  await settles(page, () => ((window as any).desk.heard.length >= 2 ? "" : "he hasn't begun"));
  await page.evaluate(() => (window as any).desk.stops());
  await settles(page, notice, "Tap for sound");
  const before = await heard(page);
  assert.ok(before.length < PIECES.length);
  await mayRun(page);
  await touches(page);
  await settles(page, played, 1);
  assert.deepEqual((await heard(page)).slice(before.length), PIECES);
  await pause(700);
  assert.equal((await heard(page)).length, before.length + PIECES.length, "it came twice");
  assert.equal((await sent(page, "played")).length, 1);
});

inBrowser("a sound that never comes keeps nobody from the call, and the greeting never comes late", async (open) => {
  const page = await open();
  await holdsSound(page, false);
  await startCall(page);
  await speaks(page, HELLO, 1);
  await settles(page, notice, "Tap for sound");
  await touches(page);
  await says(page, [{ type: "state", state: "listening" }]); // He has waited for half a minute.
  await page.fill("#caller-text", "What's my balance?");
  await page.keyboard.press("Enter");
  await settles(page, () => ((window as any).desk.sent.at(-1).text === "What's my balance?" ? "" : "the line wasn't sent"));
  await mayRun(page);
  await touches(page);
  await pause(1200);
  assert.deepEqual([await heard(page), await sent(page, "played")], [[], []]);
  await settles(page, notice, "");
});

for (const how of ["types", "speaks"]) {
  inBrowser(`whoever ${how} before the greeting could be heard hears the answer, and not the greeting`, async (open) => {
    const page = await open(HUM);
    await holdsSound(page, false);
    await startCall(page);
    await settles(page, () => ((window as any).desk.talks ? "" : "there is no microphone"));
    await speaks(page, HELLO, 1);
    await settles(page, notice, "Tap for sound");
    if (how === "types") {
      await page.fill("#caller-text", "What's my balance?");
      await page.keyboard.press("Enter");
    } else {
      await pause(600); // Until the microphone hears.
      await page.evaluate(() => (window as any).desk.talks(true));
      await settles(page, () => ((window as any).desk.sent.some((one: any) => one.type === "barge_in") ? "" : "he wasn't told that they were first"));
      await pause(300);
      await page.evaluate(() => (window as any).desk.talks(false));
      await settles(page, () => ((window as any).desk.sent.some((one: any) => one.type === "speech_end") ? "" : "what they said didn't go out"));
      assert.equal((await sent(page, "speech_end"))[0].left, undefined, "it wasn't said over him");
    }
    assert.equal((await sent(page, "barge_in")).length, 1);
    await says(page, [{ type: "flush" }, { type: "you", text: "What's my balance?" }]);
    await mayRun(page);
    await touches(page);
    await pause(600);
    assert.deepEqual(await heard(page), []);
    await speaks(page, "You have $3,000.", 2);
    await settles(page, played, 2);
    assert.deepEqual(await heard(page), PIECES, "only his answer");
  });
}

inBrowser("a read-back that is stopped doesn't begin again, and counts as heard only at its end", async (open) => {
  const page = await open();
  await holdsSound(page, true);
  await startCall(page);
  await speaks(page, HELLO, 1);
  await settles(page, played, 1);
  await speaks(page, "Please confirm: send $250. Shall I send it?", 2);
  await settles(page, () => ((window as any).desk.heard.length >= 7 ? "" : "he hasn't begun"));
  await page.evaluate(() => (window as any).desk.stops());
  await settles(page, notice, "Tap for sound");
  assert.equal((await sent(page, "played")).length, 1);
  await mayRun(page);
  await touches(page);
  await settles(page, played, 2);
  assert.deepEqual(await heard(page), [...PIECES, ...PIECES]);
});

/** They say something of a second. */
const talks = async (page: Page) => {
  await settles(page, () => ((window as any).desk.talks ? "" : "there is no microphone"));
  await pause(600);
  await page.evaluate(() => (window as any).desk.talks(true));
  await pause(1000);
  await page.evaluate(() => (window as any).desk.talks(false));
  await settles(page, () => ((window as any).desk.sent.some((one: any) => one.type === "speech_end") ? "" : "what they said didn't go out"));
  await says(page, [{ type: "state", state: "thinking" }]);
};

for (const size of ["phone", "small phone", "laptop"] as Size[]) {
  inBrowser(`when no words come of what was said, the page says so and nothing leaves the screen, ${size}`, async (open) => {
    const page = await open({ size, ...HUM });
    await startCall(page, { mode: "demo" });
    await says(page, [...part(0), ...part(1), ...part(2)]);
    await talks(page);
    await pause(800);
    assert.equal(await page.evaluate(notice, ""), "", "not at once");
    await settles(page, notice, "Still working out what you said.");
    const off = () => [".captions", ".notice", ".suggest button", "#caller-text", ".end"]
      .map((what) => ({ what, ...document.querySelector(`.call-panel ${what}`)!.getBoundingClientRect().toJSON() }))
      .filter(({ top, bottom }) => top < 0 || bottom > innerHeight + 1)
      .map(({ what, top, bottom }) => `${what} is at ${Math.round(top)} to ${Math.round(bottom)} of ${innerHeight}`).join(", ");
    await settles(page, off);
    await says(page, [{ type: "state", state: "listening" }]);
    await settles(page, notice, "I didn't catch that. Say it again, or type it.".slice(0, 20));
    await settles(page, off);
    await settles(page, notice, "", 7);
  });
}

inBrowser("words that come late take the note away, and words that come soon never bring it", async (open) => {
  const page = await open(HUM);
  await startCall(page, { mode: "demo" });
  await says(page, part(0));
  await talks(page);
  await settles(page, notice, "Still working out");
  await says(page, [{ type: "you", text: "What's my balance?" }]);
  await settles(page, notice, "");
  await says(page, [{ type: "agent", text: "You have $3,000." }, { type: "turn", n: 2 }, { type: "state", state: "listening" }]);
  await pause(300);
  assert.equal(await page.evaluate(notice, ""), "");
});
