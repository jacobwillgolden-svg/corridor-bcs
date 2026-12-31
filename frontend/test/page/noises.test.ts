// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { asked, inBrowser, part, pause, says, settles, startCall, type Page } from "./page.ts";

const READ_OUT = { type: "read_out", heard: true };
const mp3 = () => asked.filter((path) => path.endsWith(".mp3"));

/** Counts each sound that is started. The page's own code decides which and when. */
const listens = (page: Page) => page.evaluate(() => {
  const start = AudioBufferSourceNode.prototype.start, made: number[] = ((window as any).noises = []);
  AudioBufferSourceNode.prototype.start = function (when = 0, ...rest: number[]) {
    made.push(when - this.context.currentTime);
    return start.call(this, when, ...rest);
  };
});
const made = (page: Page) => page.evaluate(() => (window as any).noises.splice(0) as number[]);

/** A call in which he can't listen, up to the ID, with the cash register on the counter. */
async function atTheTill(open: Parameters<Parameters<typeof inBrowser>[1]>[0], ready = {}): Promise<Page> {
  const page = await open({ size: "laptop" });
  await startCall(page, ready);
  await listens(page);
  await says(page, [...part(0), ...part(1)]);
  await settles(page, () => (document.querySelector(".till .register") ? "" : "there is no cash register"), undefined, 8);
  return page;
}

inBrowser("a button turns the sounds on, then the cash register is heard when it rings up a sum and when it's paid", async (open) => {
  const page = await atTheTill(open, { mic: false, closed: "off" });
  await settles(page, () => (document.querySelector(".turn-sounds") ? "" : "there is no button for the sounds"), undefined, 8);
  await pause(300);
  assert.deepEqual(mp3(), [], "nobody has asked for sounds");
  await page.click(".turn-sounds");
  assert.equal(await page.evaluate(() => localStorage.getItem("corridor-sounds")), "on");
  await pause(1500); // They have come, and are unpacked.
  assert.equal(new Set(mp3()).size, 11);
  await made(page);
  await says(page, [...part(2), READ_OUT]);
  await pause(300);
  const rung = await made(page);
  assert.equal(rung.length, 2 + 6 + 1, `for $2,500: two keys, six tabs and the drawer, not ${rung}`);
  await pause(1500);
  await says(page, part(3));
  await pause(300);
  assert.equal((await made(page)).length, 5, "crank, notes, bell, drawer and tube");
  await page.click(".turn-sounds");
  assert.equal(await page.evaluate(() => document.querySelector(".turn-sounds")!.getAttribute("aria-label")), "Turn the sounds on");
  await says(page, part(2));
  await pause(300);
  assert.deepEqual(await made(page), []);
  assert.equal(await page.evaluate(() => localStorage.getItem("corridor-sounds")), null);
});

inBrowser("with the microphone open there are no noises, no button for them, and nothing of them is fetched", async (open) => {
  const page = await atTheTill(open);
  await says(page, [...part(2), READ_OUT, ...part(3)]);
  await pause(1500);
  assert.equal(await page.evaluate(() => document.querySelectorAll(".turn-sounds").length), 0);
  assert.deepEqual(mp3(), []);
});
