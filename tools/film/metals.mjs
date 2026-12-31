/** Films a trade in gold and silver, takes its picture shot by shot, and compares two builds of the page picture by picture. As camera.mjs does it for a transfer:
 *  time goes on only when the camera says so, and no model, no voice and no network is there.
 *
 *    node tools/film/metals.mjs film  computer  out.mp4 [--dist frontend/dist]
 *    node tools/film/metals.mjs shots phone     folder  [--still]
 *    node tools/film/metals.mjs same  OLD_DIST NEW_DIST  [folder]      # While the server doesn't trade metal nothing may look different.
 */
import { spawn } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join, resolve } from "node:path";
import { browser, serve } from "./camera.mjs";
import { story as transfer } from "./story.mjs";

const ROOT = resolve(import.meta.dirname, "../.."), PAGE = join(ROOT, "frontend/test/page");
const SIZES = { computer: { width: 1440, height: 900 }, laptop: { width: 1280, height: 720 }, phone: { width: 390, height: 844 }, side: { width: 844, height: 390 } };
const at = (name) => (process.argv.includes(`--${name}`) ? (process.argv[process.argv.indexOf(`--${name}`) + 1] ?? true) : undefined);
const FPS = 30, FRAME = 1000 / FPS;
const read = async (name) => JSON.parse(await readFile(join(PAGE, name), "utf8"));

/** What the server said in a call: from one time that he listens to the next. */
export function parts(messages) {
  const ends = messages.flatMap((message, i) => (message.type === "state" && message.state === "listening" ? [i + 1] : []));
  return ends.map((end, i) => messages.slice(i ? ends[i - 1] : 0, end));
}

/** Opens the page with time standing still, and gives what a story needs. */
async function open(chromium, url, size, { still = false, film = null, folder = "", exact = false, plain = false } = {}) {
  const viewport = SIZES[size], phone = size === "phone" || size === "side";
  const context = await chromium.newContext({ viewport, hasTouch: phone, isMobile: phone, deviceScaleFactor: film && phone ? 2 : 1, reducedMotion: still ? "reduce" : "no-preference" });
  if (!plain) await context.addInitScript(() => (window.draws3D = true));
  if (exact) await context.addInitScript(() => (Date.now = () => 1_798_700_000_000)); // The clocks in the hall show the time, and chance comes from it too.
  if (exact) await context.addInitScript(() => (Math.random = () => 0.5));
  const page = await context.newPage(), hand = { x: viewport.width * 0.62, y: viewport.height * 0.55 };
  page.on("pageerror", (cause) => console.error("in the page:", cause.message));
  const coming = new Set();
  page.on("request", (one) => coming.add(one));
  for (const over of ["requestfinished", "requestfailed"]) page.on(over, (one) => coming.delete(one));
  /** Until no file is on its way and every picture is unpacked. So the same moment looks the same however fast this computer is just now. */
  const quiet = async () => {
    for (let calm = 0; calm < 2; calm += 1) {
      while (coming.size) (await new Promise((done) => setTimeout(done, 4)), (calm = 0));
      await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].filter((one) => one.currentSrc && !one.done).map((one) => one.decode().then(() => (one.done = true), () => {}))]).then(() => window.__settle()));
    }
  };
  await page.goto(url, { waitUntil: "commit" });
  while (!(await page.evaluate(() => !!window.__step && !!document.querySelector(".start-row .primary")).catch(() => false))) await new Promise((done) => setTimeout(done, 5));
  let time = 0, sum = 0, rolls = false;
  const camera = {
    phone, page, time: () => time, frames: () => sum, roll: () => (rolls = true),
    async go(length, { move } = {}) {
      const start = { ...hand }, first = time, end = time + length;
      while (time < end - 0.01) {
        const part = Math.min(FRAME, end - time);
        if (exact) await quiet();
        // An animation that has just begun has run by the real clock for as long as it took to find it. Between two builds that would be a difference.
        await page.evaluate(async ([ms, exact]) => {
          const begun = (window.__begun ??= new WeakSet()), anew = () => document.getAnimations().forEach((one) => begun.has(one) || (begun.add(one), (one.currentTime = 0)));
          if (exact) anew();
          await window.__step(ms);
          if (exact) anew();
        }, [part, exact]);
        time += part;
        if (move && !phone) {
          const t = Math.min(1, (time - first) / length), eased = t * t * (3 - 2 * t);
          [hand.x, hand.y] = [start.x + (move[0] * viewport.width - start.x) * eased, start.y + (move[1] * viewport.height - start.y) * eased];
          await page.mouse.move(hand.x, hand.y);
        }
        if (!film || !rolls) continue;
        await page.evaluate(() => window.__settle());
        film.stdin.write(await page.screenshot({ type: "jpeg", quality: 92 }));
        sum += 1;
      }
    },
    async until(there) {
      for (let i = 0; i < 150; i++) {
        if (exact) await quiet();
        if (await page.evaluate(there)) return;
        await camera.go(FRAME);
        await new Promise((done) => setTimeout(done, 15));
      }
      throw new Error(`it never came: ${there}`);
    },
    says: (given) => page.evaluate((given) => window.desk.says(given), given),
    async press(what) {
      const { x, y, width, height } = await page.evaluate((what) => document.querySelector(what).getBoundingClientRect().toJSON(), what);
      await page.mouse.click(x + width / 2, y + height / 2);
    },
    async shot(name) {
      if (!folder) return;
      await page.evaluate(() => window.__settle());
      await writeFile(join(folder, `${name}.jpg`), await page.screenshot({ type: "jpeg", quality: 86 }));
    },
  };
  return { camera, close: () => context.close() };
}

/** Ten grams of gold, from the first word to "Done". The caller has said who they are already. */
async function purchase({ go, until, says, press, shot, roll }, film) {
  const { buys } = await read("metals.json"), [hello, known, asks, yes] = parts(buys);
  const quick = (list) => list.filter((one) => one.type !== "turn");
  await go(400);
  await until(() => document.querySelector(".hall .first.here") && document.documentElement.dataset.up === "");
  await go(1500);
  await press(".start-row .primary");
  await go(200);
  await until(() => window.desk.line?.readyState === 1 && !!window.desk.line.onmessage);
  await says(quick(hello).map((one) => (one.type === "ready" ? { ...one, mode: "live", mic: true, closed: "" } : one)));
  await until(() => document.querySelector(".hall.answered .gate-names"));
  await go(1500);
  await says(quick(known));
  await until(() => document.querySelector(".metal-held"));
  await go(1500, { move: [0.6, 0.7] });
  await shot("1-known");
  roll();
  await go(500);
  // The first word: it lies in the pan at once.
  const quote = asks.findIndex((one) => one.name === "quote_metal"), ready = asks.findIndex((one) => one.name === "prepare_metal"), says_ = asks.findIndex((one) => one.type === "agent");
  await says(asks.slice(0, quote));
  await go(500);
  await shot("2-asked-0.5s");
  await go(1300);
  await shot("3-asked");
  await says(asks.slice(quote, ready));
  await go(700);
  await shot("4-weights-0.7s");
  await go(300);
  await says(asks.slice(ready, says_ + 3));
  await go(film ? 4200 : 5000);
  await shot("5-level");
  await says([{ type: "read_out", heard: true }, { type: "turn", n: 3 }, { type: "state", state: "listening" }]);
  await go(film ? 800 : 1200);
  await shot("6-heard");
  const done = yes.findIndex((one) => one.name === "confirm_metal");
  await says(yes.slice(0, done));
  await go(film ? 900 : 1200, { move: [0.7, 0.62] });
  await shot("7-yes");
  await says(quick(yes.slice(done)));
  for (const [i, ms] of [350, 300, 300, 400].entries()) {
    await go(ms);
    await shot(`8-goes-${i + 1}`);
  }
  await go(film ? 3600 : 6000);
  await shot("9-done");
}

/** The same moments of a transfer and of a coin in two builds. Gives how many pictures were looked at, and those that differ. */
async function same(before, now, folder) {
  const stories = {
    transfer: async (camera) => transfer({ ...camera, messages: await read("transfer.json") }, false),
    coin: async (camera) => {
      const [hello, known] = parts(await read("transfer.json"));
      const { coin } = await read("metals.json");
      await camera.go(400);
      await camera.until(() => document.querySelector(".hall .first.here") && document.documentElement.dataset.up === "");
      await camera.press(".start-row .primary");
      await camera.go(250);
      await camera.until(() => window.desk.line?.readyState === 1 && !!window.desk.line.onmessage);
      await camera.says([{ type: "ready", seconds: 300, quote_seconds: 90, mode: "demo", mic: false, closed: "", opens: "" }, ...hello]);
      await camera.until(() => document.querySelector(".hall.answered .gate-names"));
      await camera.go(1500);
      await camera.says(known);
      await camera.go(1200);
      await camera.shot("c1-known");
      for (const [i, part] of parts(coin).entries()) {
        await camera.says(part);
        await camera.until(() => document.querySelectorAll(".balance .piece.here").length > 4);
        for (const ms of [500, 1500]) {
          await camera.go(ms);
          await camera.shot(`c${i + 2}-${ms}`);
        }
      }
    },
  };
  const chromium = await browser(), found = { seen: 0, other: [] };
  const [one, two] = [await serve(resolve(before)), await serve(resolve(now))];
  const judge = await (await chromium.newContext()).newPage();
  /** How many pixels are apart by more than the renderer's own rounding, which is a few levels of 256. */
  const apart = (a, b) => (a.equals(b) ? 0 : judge.evaluate(async (pictures) => {
    const [x, y] = await Promise.all(pictures.map(async (data) => {
      const picture = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob()), { width, height } = picture;
      const to = new OffscreenCanvas(width, height).getContext("2d");
      to.drawImage(picture, 0, 0);
      return to.getImageData(0, 0, width, height).data;
    }));
    let many = 0;
    for (let i = 0; i < x.length; i += 4) if (Math.max(Math.abs(x[i] - y[i]), Math.abs(x[i + 1] - y[i + 1]), Math.abs(x[i + 2] - y[i + 2])) > 8) many += 1;
    return x.length === y.length ? many : Infinity;
  }, [a.toString("base64"), b.toString("base64")]));
  const taken = async (url, size, tell, still) => {
    const shots = new Map(), { camera, close } = await open(chromium, url, size, { exact: true, still, plain: !still });
    camera.shot = async (what) => {
      await camera.page.evaluate(() => window.__settle());
      shots.set(what, await camera.page.screenshot({ type: "png" }));
    };
    await tell(camera);
    await close();
    return shots;
  };
  const sizes = process.env.SIZE ? process.env.SIZE.split(",") : Object.keys(SIZES);
  await Promise.all(sizes.map(async (size) => {
    // Once with everything in motion, but without the waves on the slip: where they are depends on when their file came. And once standing still, with all of it.
    for (const [name, tell, still] of Object.entries(stories).flatMap(([name, tell]) => [[name, tell, false], [`${name}, still,`, tell, true]])) {
      let left = null;
      // A file that comes a frame later moves a picture in the middle of a movement by that frame. Then the same call is made again, three times at most.
      for (let turn = 0; turn < 3 && (!left || left.size); turn += 1) {
        const [was, is] = await Promise.all([one, two].map(({ url }) => taken(url, size, tell, still)));
        if (!left) (left = new Map(was)), (found.seen += was.size);
        for (const what of [...left.keys()]) {
          left.set(what, [was.get(what), is.get(what)]);
          if ((await apart(was.get(what), is.get(what))) < 20) left.delete(what);
        }
      }
      for (const [what, pictures] of left) {
        found.other.push(`${size} ${name} ${what}`);
        if (!folder) continue;
        await mkdir(folder, { recursive: true });
        for (const [i, called] of ["before", "now"].entries()) await writeFile(join(folder, `${size}-${still ? "still-" : ""}${what}-${called}.png`), pictures[i]);
      }
    }
  }));
  await chromium.close();
  one.close();
  two.close();
  return found;
}

if (process.argv[1] === import.meta.filename) {
  const [, , what, size, out, more] = process.argv;
  if (what === "same") {
    const { seen, other } = await same(size, out, more);
    console.log(`${seen} pictures, ${process.env.SIZE ?? Object.keys(SIZES).join()}: ${other.length} differ${other.length ? `: ${other.join(", ")}` : ""}`);
    process.exit(other.length ? 1 : 0);
  }
  const { url, close } = await serve(resolve(at("dist") ?? join(ROOT, "frontend/dist"))), chromium = await browser();
  let film = null;
  if (what === "film") {
    await mkdir(resolve(out, ".."), { recursive: true });
    film = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", `${FPS}`, "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", at("crf") ?? "24", "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
  } else await mkdir(out, { recursive: true });
  const { camera, close: leave } = await open(chromium, url, size, { still: process.argv.includes("--still"), film, folder: film ? "" : out });
  await purchase(camera, !!film);
  if (film) {
    film.stdin.end();
    await new Promise((done) => film.on("close", done));
  }
  console.log(`${out}: ${(film ? camera.frames() / FPS : camera.time() / 1000).toFixed(1)} s`);
  await leave();
  await chromium.close();
  close();
}
