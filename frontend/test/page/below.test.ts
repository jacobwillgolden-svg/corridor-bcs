// The page below the hall: the slips on the counter, the five shutters, the ledger, the drawers and the door.
import assert from "node:assert/strict";
import { asked, inBrowser, part, pause, says, settles, SIZES, startCall, type Page, type Size } from "./page.ts";

const COMPUTER = { size: "wide screen" } as const;
const PATIENCE = 12; // Seconds. Several tests at once, without a graphics chip, draw a frame or two in each.
/** The page with everything below the call, and none of it seen yet. */
async function below(open: (visit?: { size?: Size }) => Promise<Page>, visit: { size?: Size } = COMPUTER, less = false) {
  const page = await open(visit);
  if (less) await (page as any).emulateMedia({ reducedMotion: "reduce" });
  await settles(page, () => (document.querySelector(".foot") && document.fonts.status === "loaded" ? "" : "the rest of the page isn't there"), undefined, 10);
  return page;
}
/** Where a hand would scroll to: `share` of the way through `what`, at the height of the window that counts. */
const scrolls = (page: Page, what: string, share = 0, height = 0) => page.evaluate(({ what, share, height }) => {
  const { top, height: tall } = document.querySelector(what)!.getBoundingClientRect();
  scrollTo({ top: scrollY + top + tall * share - innerHeight * height, behavior: "instant" });
}, { what, share, height });

inBrowser("each shutter goes up on its own lines of code, and is down in between", async (open) => {
  for (const size of ["wide screen", "phone"] as Size[]) {
    const page = await below(open, { size });
    const line = size === "phone" ? 0.8 : 0.57;
    for (const [gate, words] of ["_money_gates", "_limit_gate", "_quote_expired", "readback_played", "_clear_yes"].entries()) {
      await scrolls(page, `.gate-list li:nth-child(${gate + 1})`, 0.7, line);
      await settles(page, ({ gate, words }) => {
        const here = document.querySelector(".window figure.here"), roller = document.querySelector(".roller")!.getBoundingClientRect(), inside = document.querySelector(".window-inside")!.getBoundingClientRect();
        if (!here?.textContent?.includes(words)) return `gate ${gate + 1} shows ${here?.textContent}`;
        if (inside.top < -1 || inside.bottom > innerHeight) return "the window isn't in sight";
        if (roller.bottom > inside.top + 1) return `the shutter of gate ${gate + 1} isn't up`;
        const lit = [...document.querySelectorAll(".gate-list li")].map((one) => (one.className === "burning" ? 1 : 0)).join("");
        return lit === "11111".slice(0, gate + 1).padEnd(5, "0") ? "" : `with gate ${gate + 1} read these numbers burn: ${lit}`;
      }, { gate, words }, PATIENCE);
    }
    await scrolls(page, ".gate-list li:nth-child(2)", 0, line);
    await settles(page, () => {
      const roller = document.querySelector(".roller")!.getBoundingClientRect(), inside = document.querySelector(".window-inside")!.getBoundingClientRect();
      if (document.querySelectorAll(".gate-list .burning").length < 5) return "a number went out again";
      return roller.bottom >= inside.bottom - 2 ? "" : "the shutter isn't down between two gates";
    }, undefined, PATIENCE);
  }
});

inBrowser("the cube is fetched only when it comes near, and has closed in the middle of the window", async (open) => {
  const page = await below(open);
  const cubes = () => asked.filter((path) => /\/scene-[\w-]+\.js/.test(path)).length;
  const before = cubes();
  await scrolls(page, "#slips");
  await pause(400);
  assert.equal(cubes(), before, "nobody is near it");
  await scrolls(page, ".five", 0.5, 0.5);
  await settles(page, () => (document.querySelector(".five canvas.drawn, .five .still.here") ? "" : "neither the cube nor its picture is there"), undefined, 30);
  assert.equal(cubes(), before + 1);
  const calm = await below(open, COMPUTER, true);
  assert.equal(await calm.evaluate(() => document.querySelectorAll(".gate-list .burning").length), 5, "with less motion the numbers simply burn");
  await scrolls(calm, ".five", 0.5, 0.5);
  await settles(calm, () => (document.querySelector<HTMLImageElement>(".five .still.here")?.naturalWidth ? "" : "with less motion its picture isn't there"));
  assert.equal(await calm.evaluate(() => document.querySelectorAll(".five canvas").length), 0);
});

inBrowser("the ledger turns its leaves with the scroll, back too, and can be laid out", async (open) => {
  const page = await below(open);
  const lies = (words: string) => settles(page, (words) => {
    const { left, right, top, height } = document.querySelector(".book")!.getBoundingClientRect();
    const seen = [0.25, 0.75].map((x) => document.elementFromPoint(left + (right - left) * x, top + height * 0.16)?.closest(".leaf")?.textContent ?? "").join(" | ");
    return seen.includes(words) ? "" : `there lies "${seen.slice(0, 200)}"`;
  }, words, PATIENCE);
  const goes = (share: number) => page.evaluate((share) => {
    const { top, height } = document.querySelector(".book-stage")!.getBoundingClientRect();
    scrollTo({ top: scrollY + top + (height - innerHeight) * share, behavior: "instant" });
  }, share);
  await goes(0);
  await lies("Who’s calling?");
  await goes(0.5);
  await lies("make it six thousand");
  await lies("refused");
  await goes(1);
  await lies("Yes, simulated");
  await goes(0);
  await lies("Who’s calling?");
  await page.click(".desk-head .line-button");
  await settles(page, () => (document.querySelectorAll(".ledger .ledger-turn").length === 7 && !document.querySelector(".book") ? "" : "the pages aren't laid out"));
});

inBrowser("the visitor's own call takes the example's place in the ledger", async (open) => {
  for (const size of ["wide screen", "phone"] as Size[]) {
    const page = await below(open, { size });
    await startCall(page);
    for (const n of [0, 1, 2, 3]) await says(page, part(n));
    await settles(page, () => {
      const ledger = document.querySelector(".ledger");
      if (!ledger || document.querySelector(".book, .pocket")) return "the example is still there";
      const { textContent } = ledger;
      return /Yes, simulated/.test(textContent!) && /You said/.test(textContent!) && !/six thousand/.test(textContent!) ? "" : `it says ${textContent}`;
    });
  }
});

inBrowser("a drawer opens with the mouse and with the arrow keys, and on a phone with its label", async (open) => {
  const page = await below(open);
  const card = (name: string) => settles(page, (name) => (document.querySelector(".index-card h3")?.textContent === name ? "" : `the card is ${document.querySelector(".index-card h3")?.textContent}`), name);
  await scrolls(page, ".drawer-wall");
  await card("Israel");
  await page.click('.drawer:has([value="PAN"])');
  await card("Panama");
  await page.keyboard.press("ArrowRight");
  await card("Philippines");
  assert.equal(await page.evaluate(() => new Set([...document.querySelectorAll(".drawer")].map((one) => one.textContent)).size), 36);

  const phone = await below(open, { size: "phone" });
  await (phone as any).selectOption(".one-drawer select", "JPN");
  await settles(phone, () => (document.querySelector(".index-card h3")?.textContent === "Japan" ? "" : "the card isn't Japan's"));
  assert.equal(await phone.evaluate(() => getComputedStyle(document.querySelector(".drawer-wall")!).display), "none");
});

inBrowser("with less motion, or once the pendulums are stopped, nothing down there moves and everything is to be read", async (open) => {
  const still = async (page: Page, how: string) => {
    await settles(page, () => (document.querySelector(".walk.at-peace") ? "" : "it isn't at peace"));
    for (const what of ["#slips", ".gate-list", ".five", "#record", "#regulators", ".foot"]) {
      await scrolls(page, what);
      await pause(120);
      const moving = await page.evaluate(() => document.getAnimations().filter(({ effect, playState }) => playState === "running" && (effect as KeyframeEffect).target?.closest(".walk")).map(({ effect }) => (effect as KeyframeEffect).target!.className));
      assert.deepEqual(moving, [], `${how}, at ${what}`);
    }
    const [up, turns, open_] = await page.evaluate(() => [
      document.querySelector(".roller")!.getBoundingClientRect().bottom <= document.querySelector(".window-inside")!.getBoundingClientRect().top + 1,
      document.querySelectorAll(".ledger-turn").length, getComputedStyle(document.querySelector(".farewell")!).opacity,
    ]);
    assert.deepEqual([up, turns, open_], [true, 7, "1"], how);
  };
  await still(await below(open, COMPUTER, true), "with less motion");
  await still(await below(open, { size: "phone" }, true), "on a phone with less motion");
  const page = await below(open);
  await settles(page, () => (document.querySelector(".stop-clocks") ? "" : "there is no button to stop the clocks"), undefined, 8);
  await page.evaluate(() => document.querySelector<HTMLElement>(".stop-clocks")!.click());
  await still(page, "with the pendulums stopped");
});

for (const size of Object.keys(SIZES) as Size[]) {
  inBrowser(`below the call nothing is wider than the window, and no words lie over others, ${size}`, async (open) => {
    const page = await below(open, { size });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), SIZES[size].width);
    for (const place of ["#slips", "#gates", ".five", "#how", "#record", "#regulators", ".balance-sheet"]) {
      await scrolls(page, place);
      await pause(60);
      const out = await page.evaluate((place) => [...document.querySelectorAll<HTMLElement>(`${place} :is(h2, h3, p, dt, dd, button, a)`)].filter((one) => {
        if (one.closest(".pocket, .leaf, .sr-only, [aria-hidden], .window figure:not(.here)")) return false; // Pages lie over each other, and a phone's go on at the edge.
        const { left, right, width } = one.getBoundingClientRect();
        return width > 1 && (left < -1 || right > innerWidth + 1);
      }).map((one) => one.textContent!.slice(0, 60)), place);
      assert.deepEqual(out, [], place);
    }
    await page.evaluate(() => scrollTo({ top: 1e7, behavior: "instant" }));
    await settles(page, () => (getComputedStyle(document.querySelector(".farewell")!).opacity === "1" ? "" : "the door doesn't open"), undefined, PATIENCE);
    const clear = await page.evaluate(() => {
      const words = [...document.querySelectorAll(".farewell p")].map((one) => one.getBoundingClientRect()), scene = document.querySelector(".foot-scene")!.getBoundingClientRect();
      const left = scene.left, wide = scene.width; // The arch of blocks, by its upper edge in the picture.
      const arch = (x: number) => { const t = ((x - left) / wide - 0.53) / 0.43; return scene.top + scene.height * (0.31 + 0.2 * t * t); };
      return words.every(({ left, right, bottom }) => [left, (left + right) / 2, right].every((x) => bottom <= arch(x)));
    });
    assert.ok(clear, "the last words lie over the chain");
  });
}

/** How well the words can be read against what is really painted behind them, in the worst place of each. */
const CONTRAST = async ({ shot, dots }: { shot: string; dots: number }) => {
  const image = new Image();
  image.src = `data:image/png;base64,${shot}`;
  await image.decode();
  const canvas = Object.assign(document.createElement("canvas"), { width: image.width, height: image.height }), pen = canvas.getContext("2d", { willReadFrequently: true })!;
  pen.drawImage(image, 0, 0);
  const light = ([r, g, b]: number[]) => [r, g, b].map((c) => (c / 255 <= 0.03928 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4)).reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
  const found: { words: string; worst: number }[] = [];
  for (const one of document.querySelectorAll<HTMLElement>(".walk *")) {
    const words = [...one.childNodes].filter((node) => node.nodeType === 3 && node.textContent!.trim());
    if (!words.length || one.closest(".sr-only, option, .works-way i") || !one.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    const color = getComputedStyle(one).getPropertyValue("--was").match(/[\d.]+/g)!.map(Number);
    if (color[3] === 0) continue; // The engraved sum, which has lines of its own.
    const range = document.createRange();
    range.selectNodeContents(words[0]);
    for (const { left, top, width, height } of range.getClientRects()) {
      const [x, y] = [left + width / 2, top + height / 2];
      if (width < 2 || x < 0 || y < 0 || x >= innerWidth || y >= innerHeight || !one.contains(document.elementFromPoint(x, y))) continue;
      const from = Math.max(0, left), up = Math.max(0, top + height * 0.14), wide = Math.min(innerWidth, left + width) - from, high = Math.min(innerHeight, top + height * 0.86) - up; // Without the line under a sum.
      const { data } = pen.getImageData(from * dots, up * dots, Math.max(1, wide * dots), Math.max(1, high * dots));
      const tones: number[] = [];
      for (let i = 0; i < data.length; i += 4) tones.push(light([data[i], data[i + 1], data[i + 2]]));
      tones.sort((a, b) => a - b);
      const ink = light(color), worst = Math.min(...[tones[Math.floor(tones.length * 0.01)], tones[Math.floor(tones.length * 0.99)]].map((tone) => (Math.max(ink, tone) + 0.05) / (Math.min(ink, tone) + 0.05)));
      found.push({ words: words[0].textContent!.trim().slice(0, 50), worst });
    }
  }
  return found.sort((a, b) => a.worst - b.worst);
};

for (const size of ["wide screen", "laptop", "phone"] as Size[]) {
  inBrowser(`every word below the call stands out from what is behind it, ${size}`, async (open) => {
    const page = await below(open, { size }, true); // At peace: everything is where it stays.
    // The colours are kept, and then the words are taken away, so that the picture shows only what they stand on.
    await page.evaluate(() => {
      for (const one of document.querySelectorAll<HTMLElement>(".walk *")) one.style.setProperty("--was", getComputedStyle(one).color);
      document.head.append(Object.assign(document.createElement("style"), { textContent: ".walk * { color: transparent !important; text-decoration-color: transparent !important; text-shadow: none !important; -webkit-text-stroke-color: transparent !important } .ringed svg { display: none }" })); // The red pencil goes over the words, not behind them.
    });
    const { height } = SIZES[size], all = await page.evaluate(() => document.documentElement.scrollHeight);
    let least = { words: "", worst: 99 }, many = 0;
    for (let y = height; y < all; y += height * 0.9) {
      await page.evaluate((y) => scrollTo({ top: y, behavior: "instant" }), y);
      await pause(60);
      const shot = (await (page as any).screenshot()).toString("base64");
      const found = await page.evaluate(CONTRAST as any, { shot, dots: 1 }) as { words: string; worst: number }[];
      many += found.length;
      if (found[0] && found[0].worst < least.worst) least = found[0];
    }
    console.log(size, many, "lines, the palest:", least);
    assert.ok(many > 80, `only ${many} lines were looked at`);
    assert.ok(least.worst >= 4.5, `"${least.words}" has ${least.worst.toFixed(2)} to 1`);
  });
}
