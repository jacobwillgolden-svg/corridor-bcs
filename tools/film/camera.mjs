/** Films the built page, or takes its picture shot by shot, with test/page/desk.js standing in for the server. No model, no voice, no network.
 *
 *    node tools/film/camera.mjs film  computer   out.mp4  [--dist frontend/dist]
 *    node tools/film/camera.mjs shots phone      folder   [--still]
 */
import { spawn } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { extname, join, resolve } from "node:path";
import { story } from "./story.mjs";

const ROOT = resolve(import.meta.dirname, "../.."), PAGE = join(ROOT, "frontend/test/page");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".avif": "image/avif", ".webp": "image/webp" };
export const SIZES = {
  computer: { width: 1440, height: 900 },
  laptop: { width: 1280, height: 720 },
  phone: { width: 390, height: 844 },
};
const flag = (name) => (process.argv.includes(`--${name}`) ? (process.argv[process.argv.indexOf(`--${name}`) + 1] ?? true) : undefined);

export async function serve(dist) {
  const day = "2026-11-30";
  const rates = {
    code: "PAB", kind: "currency", mid: 1, desk_buy: 0.992, desk_sell: 1.008, source: "live", provider: "frankfurter", as_of: day, stale: false, timestamp: `${day}T12:00:00Z`,
    series_source: "live", series_provider: "frankfurter", series_as_of: day, history_days: 29,
    series: Array.from({ length: 30 }, (_, i) => ({ date: `2026-11-${String(i + 1).padStart(2, "0")}`, rate: 1 + 0.004 * Math.sin(i) })),
  };
  const server = createServer(async (request, response) => {
    const path = new URL(request.url, "http://page").pathname;
    const json = { "/api/hours": { mic: true, why: "", opens: "" } }[path] ?? (path.startsWith("/api/rates/") ? rates : null);
    if (path.startsWith("/api/")) return response.writeHead(json ? 200 : 404, { "Content-Type": "application/json" }).end(JSON.stringify(json ?? {}));
    try {
      const found = await readFile(path === "/desk.js" ? join(PAGE, "desk.js") : path === "/clock.js" ? join(import.meta.dirname, "clock.js") : join(dist, path === "/" ? "index.html" : path));
      const scripts = (clocked) => `<head><script src="/desk.js"></script>${clocked ? '<script src="/clock.js"></script>' : ""}`;
      response.writeHead(200, { "Content-Type": TYPES[extname(path)] ?? (path === "/" ? "text/html" : "application/octet-stream") });
      response.end(path === "/" ? found.toString().replace("<head>", scripts(!/live/.test(request.url))) : found);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
  return { url: `http://127.0.0.1:${server.address().port}/`, close: () => (server.close(), server.closeAllConnections()) };
}

export const browser = () => createRequire(import.meta.url)("playwright").chromium.launch({ args: ["--enable-unsafe-swiftshader", "--force-color-profile=srgb"] });

const messages = JSON.parse(await readFile(join(PAGE, "transfer.json"), "utf8"));

async function run() {
  const [, , what, size, out] = process.argv;
  const { url, close } = await serve(resolve(flag("dist") ?? join(ROOT, "frontend/dist")));
  const chromium = await browser(), viewport = SIZES[size], phone = size === "phone";
  const context = await chromium.newContext({ viewport, hasTouch: phone, isMobile: phone, deviceScaleFactor: phone ? 2 : 1, reducedMotion: process.argv.includes("--still") ? "reduce" : "no-preference" });
  await context.addInitScript(() => (window.draws3D = true));
  const page = await context.newPage();
  page.on("pageerror", (cause) => console.error("in the page:", cause.message));
  await page.goto(url, { waitUntil: "commit" });
  while (!(await page.evaluate(() => !!window.__step && !!document.querySelector(".start-row .primary")).catch(() => false))) await new Promise((done) => setTimeout(done, 5));
  const fps = 30, ms = 1000 / fps;
  let at = 0, film = null, folder = out;
  if (what === "film") {
    await mkdir(resolve(out, ".."), { recursive: true });
    film = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", `${fps}`, "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", flag("crf") ?? "24", "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
  } else await mkdir(folder, { recursive: true });
  const hand = { x: viewport.width * 0.62, y: viewport.height * 0.55 };
  const camera = {
    phone, page, messages,
    time: () => at,
    /** Lets so many milliseconds go by, and films them. `move`: where the cursor goes meanwhile. */
    async go(length, { move, unseen = false } = {}) {
      const start = { ...hand }, end = at + length, first = at;
      while (at < end - 0.01) {
        const part = Math.min(ms, end - at);
        await page.evaluate((ms) => window.__step(ms), part);
        at += part;
        if (move && !phone) {
          const t = Math.min(1, (at - first) / length), eased = t * t * (3 - 2 * t);
          [hand.x, hand.y] = [start.x + (move[0] * viewport.width - start.x) * eased, start.y + (move[1] * viewport.height - start.y) * eased];
          await page.mouse.move(hand.x, hand.y);
        }
        if (!film || unseen) continue;
        await page.evaluate(() => window.__settle()); // Or a part of the page may not be drawn yet, and is black in the film.
        film.stdin.write(await page.screenshot({ type: "jpeg", quality: 92 }));
      }
    },
    /** Waits for files. The film runs on. */
    async until(there) {
      for (let i = 0; i < 150; i++) {
        if (await page.evaluate(there)) return;
        await camera.go(ms);
        await new Promise((done) => setTimeout(done, 15));
      }
      throw new Error(`it never came: ${there}`);
    },
    says: (given) => page.evaluate((given) => window.desk.says(given), given),
    voice: (seconds) => page.evaluate((seconds) => window.desk.speaks(seconds), seconds),
    /** With the real mouse: without a hand on the page a browser gives no sound, and he isn't called. */
    async press(what) {
      const { x, y, width, height } = await page.evaluate((what) => document.querySelector(what).getBoundingClientRect().toJSON(), what);
      await page.mouse.click(x + width / 2, y + height / 2);
    },
    async shot(name) {
      if (what === "shots") await writeFile(join(folder, `${name}.jpg`), await page.screenshot({ type: "jpeg", quality: 84 }));
    },
  };
  await story(camera, what === "film");
  if (film) {
    film.stdin.end();
    await new Promise((done) => film.on("close", done));
  }
  console.log(`${out}: ${(at / 1000).toFixed(1)} s`);
  await chromium.close();
  close();
}
if (process.argv[1] === import.meta.filename) await run();
