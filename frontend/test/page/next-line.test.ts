// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, pause, says, settles, startCall, type Page } from "./page.ts";

type Desk = { sent: { type: string; text?: string }[]; speaks: (seconds: number) => void };
const speaks = (page: Page, seconds: number) => page.evaluate((seconds) => (window as unknown as { desk: Desk }).desk.speaks(seconds), seconds);
const typed = (page: Page) => page.evaluate(() => (window as unknown as { desk: Desk }).desk.sent.filter(({ type }) => type === "text").map(({ text }) => text));
const played = (page: Page, n: number) =>
  settles(page, (n) => ((window as unknown as { desk: { sent: { type: string; n?: number }[] } }).desk.sent.some((one) => one.type === "played" && one.n === n) ? "" : "he hasn't finished"), n, 8);
const type = async (page: Page, text: string) => {
  await page.fill("#caller-text", text);
  await page.keyboard.press("Enter");
};
const says_ = async (page: Page, text: string, seconds: number) => {
  await says(page, [{ type: "agent", text }, { type: "state", state: "speaking" }]);
  await speaks(page, seconds);
};

for (const over of ["his line", "the one before it"]) {
  inBrowser(`what is typed over ${over} is ${over === "his line" ? "passed on once he has finished" : "not kept for the next"}`, async (open) => {
    const page = await open();
    await startCall(page);
    for (const n of [0, 1]) await says(page, part(n));
    await says(page, [{ type: "you", text: "Send 250 dollars to Maria Gonzalez in Panama." }, { type: "state", state: "thinking" }]);
    await says_(page, "One second.", 1);
    if (over !== "his line") await type(page, "Yes, send it.");
    await pause(1200);
    await says_(page, "Please confirm: send $250 to Maria Gonzalez in Panama. Shall I send it?", 1.5);
    if (over === "his line") await type(page, "Yes, send it.");
    await says(page, [{ type: "turn", n: 9 }, { type: "state", state: "listening" }]);
    assert.deepEqual(await typed(page), [], "nothing is passed on before he has finished");
    await played(page, 9);
    await pause(1500);
    assert.deepEqual(await typed(page), over === "his line" ? ["Yes, send it."] : []);
  });
}

inBrowser("a tap over the read-back waits while he asks to make certain", async (open) => {
  const page = await open();
  await startCall(page);
  for (const n of [0, 1]) await says(page, part(n));
  await says(page, [{ type: "you", text: "Send 250 dollars to Maria Gonzalez in Panama." }, { type: "state", state: "thinking" }]);
  await says_(page, "Please confirm: send $250 to Maria Gonzalez in Panama. Shall I send it?", 1.5);
  await type(page, "Yes, send it.");
  await says(page, [{ type: "turn", n: 9 }]);
  await played(page, 9);
  await says(page, [{ type: "agent", text: "I want to be certain I heard you. Tell me in a few words what to do, or tap the button.", fixed: true }, { type: "state", state: "speaking" }]);
  await speaks(page, 1);
  await says(page, [{ type: "turn", n: 10 }, { type: "state", state: "listening" }]);
  await played(page, 10);
  await pause(1500);
  assert.deepEqual(await typed(page), ["Yes, send it."]);
});
