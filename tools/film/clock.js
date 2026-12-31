// Runs in the page before its own code, after desk.js. Time stands still, and goes on only when the camera says so (camera.mjs), so every frame
// of a film is drawn in full however slow this computer is. It moves what asks for the time, for a frame or for a timer, and all animations.
(() => {
  let now = 0, last = 0;
  const from = Date.now(), Real = Date, frames = new Map(), timers = new Map();
  const real = { frame: requestAnimationFrame.bind(window), wait: setTimeout.bind(window) };
  performance.now = () => now;
  window.Date = class extends Real {
    constructor(...given) {
      super(...(given.length ? given : [from + now]));
    }
    static now = () => from + now;
  };
  window.requestAnimationFrame = (run) => (frames.set(++last, run), last);
  window.cancelAnimationFrame = (id) => void frames.delete(id);
  const timer = (every) => (run, ms = 0, ...given) => (timers.set(++last, { run: () => run(...given), at: now + Math.max(1, +ms || 0), every: every && Math.max(4, +ms || 0) }), last);
  window.setTimeout = timer(false);
  window.setInterval = timer(true);
  window.clearTimeout = window.clearInterval = (id) => void timers.delete(id);
  window.requestIdleCallback = (run) => window.setTimeout(() => run({ didTimeout: false, timeRemaining: () => 40 }), 1);

  const held = new WeakSet();
  const hold = () => {
    for (const one of document.getAnimations()) {
      if (held.has(one) || one.playState !== "running") continue;
      one.pause();
      held.add(one);
    }
  };
  const animate = (ms) => {
    for (const one of document.getAnimations()) {
      if (!held.has(one)) continue;
      const end = one.effect?.getComputedTiming().endTime ?? 0, at = Number(one.currentTime ?? 0) + ms * one.playbackRate;
      if (one.playbackRate > 0 ? at >= end - 0.5 : at <= 0.5) { // A hair before its end, or the browser drops it there without a word.
        held.delete(one);
        one.finish();
      } else one.currentTime = at;
    }
  };
  /** One frame: `ms` later. */
  window.__step = async (ms) => {
    hold();
    const until = now + ms;
    for (;;) {
      const [id, next] = [...timers].filter(([, one]) => one.at <= until).sort(([, a], [, b]) => a.at - b.at)[0] ?? [];
      if (!next) break;
      now = Math.max(now, next.at);
      if (next.every) next.at = now + next.every;
      else timers.delete(id);
      next.run();
      await null;
    }
    now = until;
    animate(ms);
    const due = [...frames];
    frames.clear();
    for (const [, run] of due) run(now);
    await new Promise((done) => real.wait(done));
    hold();
  };
  window.__now = () => now;
  window.__settle = () => new Promise((done) => real.frame(() => real.frame(done)));
})();
