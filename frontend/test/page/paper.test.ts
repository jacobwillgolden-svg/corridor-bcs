// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { asked, inBrowser, part, pause, says, settles, startCall, type Page, type Size } from "./page.ts";

const QUOTED = part(2).find((message) => message.name === "get_quote")!;
const quote = (more: object) => ({ ...QUOTED, result: { ...(QUOTED.result as object), ...more } });
const COLOMBIA = quote({ destination_name: "Colombia", receive_currency: "COP", rate: 3420, receive_amount: 8_550_000 });

/** Money lies there: the dollars, and what the other country gets. */
async function money(open: Parameters<Parameters<typeof inBrowser>[1]>[0], size: Size, message: object = COLOMBIA): Promise<Page> {
  const page = await open({ size, draws3D: true });
  await startCall(page);
  await says(page, [...part(0), ...part(1), message as never]);
  await settles(page, () => (document.querySelectorAll(".paper-hand").length ? "" : "no money lies there"), undefined, 10);
  await pause(2600); // The drawer is open, and the notes are dealt.
  return page;
}
/** The places where a hand finds paper, from the left. */
const places = (page: Page) => page.evaluate(() => [...document.querySelectorAll(".paper-hand")].map((one) => one.getBoundingClientRect()).map(({ left, top, width, height }) => [left + width * 0.5, top + height * 0.6, height] as const).sort((a, b) => a[0] - b[0]));
/** Upwards over the place: in the drawer the note lies lower in it than on the stone. */
async function strokes(page: Page, [x, y, height]: readonly [number, number, number]) {
  for (const up of [0, 0.12, 0.24, 0.3]) await page.mouse.move(x, y - up * height), await pause(60);
}
const bent = (page: Page) => page.evaluate(() => document.querySelectorAll(".bent").length);

for (const size of ["laptop", "phone"] as const) {
  inBrowser(`the notes bend under a hand and lie down again (${size})`, async (open) => {
    const page = await money(open, size);
    assert.ok(!asked.some((path) => /bend/.test(path)), "what bends them is fetched before anybody needs it");
    const all = await places(page);
    assert.ok(all.length >= 2, "there is a place for the dollars and one for the pesos");
    for (const place of [all[0], all.at(-1)!]) {
      const [x, y] = place;
      assert.ok(await page.evaluate(([x, y]) => !!document.elementFromPoint(x, y)?.closest(".paper-hand"), [x, y] as const), "something lies over the note");
      await strokes(page, place);
      await settles(page, () => (document.querySelector(".bent") ? "" : "the note doesn't bend"));
      await page.mouse.move(5, 5);
      await settles(page, () => (document.querySelector(".bent, [data-bent]") ? "the note doesn't lie down again" : ""), undefined, 8);
    }
  });
}

inBrowser("a note that is swept away under a hand leaves nothing behind", async (open) => {
  const page = await money(open, "laptop");
  await strokes(page, (await places(page)).at(-1)!);
  await settles(page, () => (document.querySelector(".bent") ? "" : "the note doesn't bend"));
  await says(page, [quote({}) as never]); // Now it goes to Panama: a draft lies there.
  await pause(1500);
  await page.mouse.move(5, 5);
  await settles(page, () => (document.querySelector(".bent, [data-bent]") ? "something of the old note is left" : ""), undefined, 8);
  assert.equal(await bent(page), 0);
});
