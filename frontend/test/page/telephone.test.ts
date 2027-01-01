// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, pause, rings, says, settles, type Page } from "./page.ts";

/** Writes down each sound that is started: how long it is, when it's heard, and by which context. */
const writesDown = () => {
  const w = window as any, start = AudioBufferSourceNode.prototype.start;
  w.started = [];
  AudioBufferSourceNode.prototype.start = function (when = 0, from = 0, lasts?: number) {
    const at = Math.max(when, this.context.currentTime), one = { lasts: lasts ?? this.buffer!.duration, loops: this.loop, at: performance.now() / 1000 + at - this.context.currentTime, context: this.context, stopped: 0, own: /\/dial-/.test(new Error().stack ?? "") };
    w.started.push(one);
    const stop = this.stop.bind(this);
    this.stop = (then = 0) => ((one.stopped ||= performance.now() / 1000 + Math.max(0, then - this.context.currentTime)), stop(then));
    return lasts === undefined ? start.call(this, when, from) : start.call(this, when, from, lasts);
  };
};
type Started = { lasts: number; loops: boolean; at: number; stopped: number; own: boolean };
const started = (page: Page) => page.evaluate(() => (window as any).started.map(({ context, ...one }: any) => one) as Started[]);
const isRing = (one: Started) => one.own && one.lasts > 3, isDown = (one: Started) => one.own && !one.loops && one.lasts > 1 && one.lasts < 2;

async function ready(open: Parameters<Parameters<typeof inBrowser>[1]>[0], { size = "laptop" as const as "laptop" | "phone", heard = "computers", before = () => {}, visit = {} } = {}) {
  const page = await open({ size, draws3D: true, api: { "/api/dial": { heard } }, ...visit });
  await page.evaluate(before);
  await settles(page, () => (document.querySelector(".first-view .dial-hand") ? "" : "the hall isn't up"), undefined, 20);
  await page.evaluate(writesDown);
  await pause(800); // The hall has come to rest, and the sounds are unpacked.
  return page;
}
const READY = { type: "ready", seconds: 300, quote_seconds: 90, mode: "live", mic: false, closed: "off", opens: "2026-12-26T00:00:00Z" };
const HELLO = [{ type: "agent", text: "Marigold desk, good evening." }, { type: "state", state: "speaking" }];
/** All of his greeting at once, as the server sends it. */
async function greets(page: Page, more = {}, seconds = 2) {
  await says(page, [{ ...READY, ...more }, ...HELLO]);
  await page.evaluate((seconds) => (window as any).desk.speaks(seconds), seconds);
  await says(page, [{ type: "turn", n: 1 }]);
}
const hearsHim = (page: Page) => settles(page, () => ((window as any).started.some((one: any) => !one.own) ? "" : "he says nothing"), undefined, 6);
const over = (page: Page) => settles(page, () => (document.querySelector(".start-row .primary") ? "" : "the call isn't over"), undefined, 6);

inBrowser("it rings three times from the tap, and he answers right after the third, however soon the server was there", async (open) => {
  const page = await ready(open);
  await page.evaluate(() => {
    const look = () => (document.body.innerText.includes("Marigold desk") ? ((window as any).shown = performance.now() / 1000) : requestAnimationFrame(look));
    look();
  });
  await page.click(".start-row .primary");
  await rings(page);
  await greets(page);
  const came = await page.evaluate(() => performance.now() / 1000);
  await hearsHim(page);
  const all = await started(page), bell = all.find(isRing)!, him = all.find((one) => !one.own)!;
  assert.ok(bell, "it doesn't ring");
  assert.ok(came < bell.at + 1.5, "the server was too late for this test");
  assert.deepEqual(all.filter((one) => one !== bell && one.at < bell.at + 1.6), [], "something else is heard with the bell");
  assert.ok(him.at - bell.at > 1.63 && him.at - bell.at < 1.8, `he begins ${(him.at - bell.at).toFixed(3)} s after the bell`);
  await settles(page, () => ((window as any).shown ? "" : "his words aren't shown"));
  assert.ok((await page.evaluate(() => (window as any).shown as number)) > bell.at + 1.6, "his words are there before he has picked up");
  await pause(2500);
  assert.equal((await started(page)).filter(isRing).length, 1, "it rings again");
});

inBrowser("when the line takes longer, it's silent after the third ring, and then he waits for nothing", async (open) => {
  const page = await ready(open);
  await page.click(".start-row .primary");
  await rings(page);
  await pause(3200);
  assert.equal((await started(page)).filter((one) => !one.loops).length, 1, "there is more than the three rings");
  const asked = await page.evaluate(() => performance.now() / 1000);
  await greets(page);
  await hearsHim(page);
  const him = (await started(page)).find((one) => !one.own)!;
  assert.ok(him.at - asked < 0.25, `he begins only after ${(him.at - asked).toFixed(3)} s`);
});

/** A room in which the microphone hears all that the loudspeaker plays, as loud as it is, and nobody takes it out again. */
const hearsItself = () => {
  const w = window as any, connect = AudioNode.prototype.connect as any, taps = new Map<BaseAudioContext, MediaStreamAudioDestinationNode>();
  const room = new AudioContext(), mic = room.createMediaStreamDestination();
  Object.assign(w, { room, mic });
  document.addEventListener("click", () => void room.resume(), true); // Only from a click on may it run.
  const meter = room.createAnalyser(), wave = new Float32Array(2048);
  connect.call(room.createMediaStreamSource(mic.stream), meter);
  w.loudest = 0;
  setInterval(() => (meter.getFloatTimeDomainData(wave), (w.loudest = Math.max(w.loudest, ...wave))), 30);
  (AudioNode.prototype as any).connect = function (to: any, ...rest: any[]) {
    if (to instanceof AudioDestinationNode && this.context !== room && !(this instanceof AnalyserNode)) {
      if (!taps.has(this.context)) {
        const tap = (this.context as AudioContext).createMediaStreamDestination();
        taps.set(this.context, tap);
        connect.call(room.createMediaStreamSource(tap.stream), mic);
      }
      connect.call(this, taps.get(this.context));
    }
    return connect.call(this, to, ...rest);
  };
  navigator.mediaDevices.getUserMedia = async () => mic.stream;
};
const sent = (page: Page) => page.evaluate(() => {
  const { desk } = window as any;
  return { sounds: desk.sounds as number, said: desk.sent.map((one: any) => one.type).filter((type: string) => /speech_end|barge_in/.test(type)) as string[] };
});

inBrowser("the bell never reaches the server as a voice, nor as somebody who talks over the greeting", async (open) => {
  // The networks would know a bell from a voice. Without them it's only how loud it is.
  const page = await ready(open, { visit: { lose: /\/(worker|speech|closest)-/, never: true } });
  await page.evaluate(hearsItself);
  await page.click(".start-row .primary");
  await rings(page);
  await settles(page, () => ((window as any).loudest > 0.05 ? "" : "the bell can't be heard in this room"));
  await greets(page, { mic: true, closed: "" }, 3);
  await hearsHim(page);
  const all = await started(page), bell = all.find(isRing)!, him = all.find((one) => !one.own)!;
  assert.ok(bell.stopped && bell.stopped - him.at < 0.3, "its gong is still there while he is listened to");
  await pause(3600); // All of his greeting, and a moment more.
  assert.deepEqual(await sent(page), { sounds: 0, said: [] });
  assert.ok(await page.evaluate(() => (window as any).desk.sent.some((one: any) => one.type === "played")), "his greeting was cut short");

  // And the other way round: this microphone does hear a bell, and would take it for a voice.
  await page.evaluate(async () => {
    const { room, mic } = window as any, file = performance.getEntriesByType("resource").find(({ name }) => /\/dial-.*mp3/.test(name))!.name;
    const source = room.createBufferSource(), gain = room.createGain();
    source.buffer = await room.decodeAudioData(await (await fetch(file)).arrayBuffer());
    gain.gain.value = 0.56;
    source.connect(gain).connect(mic);
    source.start(0, 11.84, 3.2);
  });
  await pause(2800);
  const heard = await sent(page);
  assert.ok(heard.sounds > 10, `an open microphone hears nothing of the bell, so this test shows nothing: ${JSON.stringify(heard)}`);
});

for (const who of ["the caller", "he", "the line"] as const)
  inBrowser(`the receiver goes down once when ${who} ends the call, and not over his voice`, async (open) => {
    const page = await ready(open);
    await page.click(".start-row .primary");
    await rings(page);
    await greets(page, {}, 1);
    await hearsHim(page);
    await pause(who === "the caller" ? 300 : 1600); // They may hang up in the middle of his word.
    assert.deepEqual((await started(page)).filter(isDown), []);
    const ends = await page.evaluate(() => performance.now() / 1000);
    if (who === "the caller") await page.evaluate(() => [...document.querySelectorAll("button")].find((one) => /end call|hang up/i.test(one.textContent + (one.ariaLabel ?? "")))!.click());
    else if (who === "he") await says(page, [{ type: "ended", why: "over" }]);
    else await says(page, [{ type: "ended", why: "line" }]);
    await over(page);
    await pause(1500);
    const all = await started(page), down = all.filter(isDown);
    assert.equal(down.length, 1, "the receiver isn't heard, or more than once");
    assert.ok(down[0]!.at > ends && down[0]!.at - ends < 1.1, `${down[0]!.at - ends}`);
    for (const one of all.filter((one) => !one.own)) assert.ok((one.stopped || one.at + one.lasts) <= down[0]!.at, "it goes down over his voice");
  });

inBrowser("hung up before he answers, the bell stops and no receiver goes down", async (open) => {
  const page = await ready(open);
  await page.click(".start-row .primary");
  await rings(page);
  await pause(700);
  await page.evaluate(() => [...document.querySelectorAll("button")].find((one) => /end call|hang up/i.test(one.textContent + (one.ariaLabel ?? "")))!.click());
  await over(page);
  await pause(1500);
  const all = await started(page);
  assert.ok(all.find(isRing)!.stopped, "it rings on");
  assert.deepEqual(all.filter(isDown), []);
});

const quietly = { "with the sounds turned off": { before: () => localStorage.setItem("corridor-sounds", "off") }, "with the server's switch off": { heard: "off" }, "on a phone, which is silent for now": { size: "phone" as const } };
for (const [when, how] of Object.entries(quietly))
  inBrowser(`neither bell nor receiver ${when}, and he answers at once`, async (open) => {
    const page = await ready(open, how);
    await page.click(".start-row .primary");
    await rings(page);
    const asked = await page.evaluate(() => performance.now() / 1000);
    await greets(page, {}, 1);
    await hearsHim(page);
    assert.ok((await started(page)).find((one) => !one.own)!.at - asked < 0.25, "he waits for a bell that nobody hears");
    await pause(1500);
    await says(page, [{ type: "ended", why: "over" }]);
    await over(page);
    await pause(1300);
    assert.deepEqual((await started(page)).filter((one) => one.own), []);
  });

inBrowser("with less motion wanted, a call begins and ends without them, as before", async (open) => {
  const page = await ready(open);
  await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await page.click(".start-row .primary");
  await rings(page);
  const asked = await page.evaluate(() => performance.now() / 1000);
  await greets(page, {}, 1);
  await hearsHim(page);
  assert.ok((await started(page)).find((one) => !one.own)!.at - asked < 0.25);
  await pause(1500);
  await says(page, [{ type: "ended", why: "over" }]);
  await over(page);
  await pause(1300);
  assert.deepEqual((await started(page)).filter((one) => isRing(one) || isDown(one)), []);
});
