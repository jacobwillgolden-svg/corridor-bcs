// From frontend/: npm run test:page
import assert from "node:assert/strict";
import { inBrowser, part, pause, rings, says, settles, SIZES, startCall, type Page, type Size } from "./page.ts";
import { CARD_WORD } from "../../src/pieces.ts";

const SHOW = `Show my ${CARD_WORD}`;

/** What it takes to answer him, as far as it isn't whole on the screen. `besides`: something else that has to be there by now. */
const offTheScreen = (besides?: string) =>
  besides && !document.querySelector(besides) ? `no ${besides}` : [".captions", ".suggest button", "#caller-text", ".end"]
    .map((what) => ({ what, ...document.querySelector(what)!.getBoundingClientRect().toJSON() }))
    .filter(({ top, bottom }) => top < 0 || bottom > innerHeight + 1)
    .map(({ what, top, bottom }) => `${what} is at ${Math.round(top)} to ${Math.round(bottom)} of ${innerHeight}`)
    .join(", ");

/** Press one of the buttons that say a line for the caller. */
const tap = async (page: Page, label: string) => {
  await settles(page, (label) => ([...document.querySelectorAll(".suggest button")].some((one) => one.textContent === label) ? "" : `there is no button "${label}"`), label);
  await page.evaluate((label) => ([...document.querySelectorAll(".suggest button")].find((one) => one.textContent === label) as HTMLElement).click(), label);
};
const lines = (page: Page): Promise<string[]> => page.evaluate(() => (window as any).desk.sent.filter((one: any) => one.type === "text").map((one: any) => one.text));
const cuts = (page: Page) => page.evaluate(() => (window as any).desk.sent.filter((one: any) => one.type === "barge_in").length);
const ID = "My customer ID is CUST-1001 and the last four is 4412.";
const READY = { type: "ready", seconds: 300, quote_seconds: 90, mode: "live", mic: true, closed: "", opens: "" };
/** Whether the button for the ID can be seen, and so be pressed. */
const offersId = (on: boolean) => {
  const button = [...document.querySelectorAll(".suggest button")].find((one) => /^Show my cards?$/.test(one.textContent!));
  const there = !!button && getComputedStyle(button).visibility === "visible";
  return there === on ? "" : there ? "he can still be given the ID" : "there is no way to give the ID";
};
/** The start page, with a browser that will ask for the microphone and wait. */
const asks = async (page: Page) => {
  await settles(page, () => (document.documentElement.dataset.up === "" && document.querySelector(".start-row .primary") ? "" : "there is no button to start a call"));
  await page.evaluate(() => ((window as any).desk.microphone = "asking"));
};

inBrowser("a line that is typed is sent, and after hanging up he can be called again", async (open) => {
  const page = await open();
  for (let call = 0; call < 2; call++) {
    await startCall(page);
    await says(page, part(0));
    await page.fill("#caller-text", "What's my balance?");
    await page.keyboard.press("Enter");
    await settles(page, () => ((window as any).desk.sent.at(-1).text === "What's my balance?" ? "" : "the line wasn't sent"));
    await settles(page, () => ((document.querySelector("#caller-text") as HTMLInputElement).value ? "the line is still in the text box" : ""));
    await pause(600); // As below: this fast, it would be the second half of the tap that began the call.
    await page.click(".end");
    await settles(page, () => ((window as any).desk.sent.at(-1).type === "hangup" ? "" : "he wasn't told that the call is over"));
    await pause(600); // Sooner, it would be the second half of a double tap.
  }
});

for (const size of Object.keys(SIZES) as Size[]) {
  inBrowser(`his question and the buttons that answer it are on the screen at the read-back, ${size}`, async (open) => {
    const page = await open({ size });
    await startCall(page);
    await says(page, part(0));
    await settles(page, offTheScreen);
    if (!size.includes("on its side")) assert.equal(await page.evaluate(() => scrollY), 0, "it all fits, so the page stays at its top");
    for (const n of [1, 2]) {
      await says(page, part(n));
      await settles(page, offTheScreen);
    }
    await settles(page, offTheScreen, ".quote");
    await settles(page, () => (document.querySelector(".hall.answered .hall-layer") ? "" : "there is no picture of the hall"));
    const scene = await page.evaluate(() => document.querySelector(".hall")!.getBoundingClientRect().top);
    if (SIZES[size].width >= 900 || size.includes("on its side")) assert.ok(Math.abs(scene) < 1, "the hall keeps its place behind the call");
    await says(page, part(3));
    await settles(page, offTheScreen);
    await page.click(".end");
    await settles(page, () => (document.querySelector(".hero h1:not(.sr-only)") && scrollY === 0 ? "" : `the start page is scrolled by ${scrollY}`));
  });
}

inBrowser("somebody who reads further down during a call isn't pulled back to it", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await page.evaluate(() => document.querySelector("#record")!.scrollIntoView({ behavior: "instant" }));
  await says(page, part(2));
  await settles(page, () => (document.querySelector(".quote") ? "" : "no price"));
  assert.ok(await page.evaluate(() => document.querySelector(".call-panel")!.getBoundingClientRect().bottom < 0));
});

// A scripted call has no voice: his answers are only written. The page told these visitors that he answers out loud.
for (const [why, ready] of Object.entries({
  "nobody can be heard here": { mode: "demo", mic: false, closed: "off" },
  "the day's free talking is used up": { mode: "backup", mic: false, closed: "site" },
  "this visitor's free talking is used up": { mode: "backup", mic: false, closed: "visitor" },
  "a script answers, and listens": { mode: "backup", mic: true },
})) {
  inBrowser(`a caller who will hear nothing is told to read his answers: ${why}`, async (open) => {
    const closed = "closed" in ready && ready.closed !== "off" ? ready.closed : "";
    const page = await open({ api: { "/api/hours": { mic: !closed, why: closed, opens: "2026-12-26T00:00:00Z" } } });
    if (closed) await settles(page, () => (/read/.test(document.querySelector(".hero-copy .notice")?.textContent ?? "") ? "" : "the start page doesn't say so"));
    await startCall(page, ready);
    await says(page, part(0));
    await settles(page, () => {
      const told = document.querySelector(".call-panel .notice")?.textContent ?? "";
      return /read/.test(told) && !/out loud/.test(told) ? "" : `the notice is "${told}"`;
    });
  });
}

inBrowser("a call that ended while the phone was locked says so when the phone is opened", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2)]);
  await page.click(".quote-more"); // With the graph the call is taller than the window.
  await settles(page, () => (scrollY > 0 ? "" : "the call fits on the screen"));
  await says(page, [{ type: "ended", why: "line" }]);
  await settles(page, () => {
    const notice = document.querySelector(".hero-copy .notice");
    if (!/line dropped/.test(notice?.textContent ?? "")) return "the start page says nothing about it";
    return scrollY === 0 && notice!.getBoundingClientRect().bottom <= innerHeight ? "" : `it is out of sight, with the page scrolled by ${scrollY}`;
  });
  await pause(300);
  assert.equal(await page.evaluate(() => scrollY), 0);
});

for (const size of ["phone", "short phone", "phone on its side", "short phone on its side"] as const) {
  inBrowser(`what ended a call, or why he can't listen, can be read without scrolling, ${size}`, async (open) => {
    const reads = () => {
      const notice = document.querySelector(".hero-copy .notice")?.getBoundingClientRect();
      if (!notice) return "the start page says nothing";
      const button = document.querySelector(".start-row .primary")!.getBoundingClientRect();
      const apart = notice.top >= button.bottom || notice.left >= button.right;
      return scrollY === 0 && notice.bottom <= innerHeight && notice.right <= innerWidth && button.bottom <= innerHeight && apart ? "" : `the notice ends at ${Math.round(notice.bottom)} of ${innerHeight}`;
    };
    const page = await open({ size, api: { "/api/hours": { mic: false, why: "visitor", opens: "2026-12-26T00:00:00Z" } } });
    await settles(page, reads);
    for (const why of ["line", "manners"]) { // The two longest.
      await startCall(page);
      await says(page, [...part(0), ...part(1), ...part(2), { type: "ended", why }]);
      await settles(page, reads);
      await pause(600); // Sooner, it would be the second half of a double tap.
    }
  });
}

inBrowser("sound that the browser holds back until a touch is asked for, and doesn't keep the call from starting", async (open) => {
  const page = await open();
  await page.evaluate(() => {
    const Sound = window.AudioContext;
    let touched = false;
    window.AudioContext = class extends Sound {
      constructor() {
        super();
        void super.suspend();
      }
      resume() {
        return touched ? super.resume() : new Promise<void>(() => {}); // As the standard has it: no answer until the sound may start.
      }
    };
    (window as any).touch = () => {
      touched = true;
      document.body.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    };
  });
  const asks = () => (/tap/i.test(document.querySelector(".call-panel .notice")?.textContent ?? "") ? "" : "nothing on the page says that a tap brings the sound");
  await startCall(page);
  await says(page, part(0).slice(0, 2));
  await page.evaluate(() => (window as any).desk.speaks(3));
  await settles(page, asks);
  await page.evaluate(() => (window as any).touch());
  await settles(page, () => (document.querySelector(".call-panel .notice") ? "the line is still there with the sound on" : ""));
});

inBrowser("the page asks for the microphone only until it has an answer, and gives the turn only after his greeting", async (open) => {
  const page = await open();
  const shows = (what: string[]) => {
    const now = [".caption-text", ".state"].map((one) => document.querySelector(one)?.textContent);
    return now.join() === what.join() ? "" : `the page says "${now.join('" and "')}", not "${what.join('" and "')}"`;
  };
  await settles(page, () => (document.querySelector(".start-row .primary") ? "" : "there is no button to start a call"));
  await page.evaluate(() => ((window as any).desk.microphone = "asking"));
  await page.click(".start-row .primary");
  await settles(page, shows, ["Allow the microphone, or tap a line below.", "Waiting"]);
  await page.evaluate(() => (window as any).desk.allow());
  await settles(page, shows, ["Calling the desk…", "Waiting"]);
  await rings(page);
  await says(page, [{ type: "state", state: "listening" }, { type: "ready", mode: "live", mic: true }]);
  await settles(page, () => (document.querySelector(".live")?.textContent === "Live" ? "" : "he hasn't picked up"));
  await settles(page, shows, ["Calling the desk…", "Waiting"]);
  await says(page, part(0));
  await settles(page, () => (document.querySelector(".state")?.textContent === "Your turn" ? "" : "it isn't the caller's turn after the greeting"));
});

for (const how of ["tapped", "typed"]) {
  inBrowser(`a line that is ${how} while the browser asks for the microphone makes him pick up, and he gets it once`, async (open) => {
    const page = await open();
    await asks(page);
    await page.click(".start-row .primary");
    await settles(page, () => (/tap a line below/.test(document.querySelector(".caption-text")?.textContent ?? "") ? "" : "nothing says what else they can do"));
    await pause(600); // Sooner, it would be the second half of a double tap.
    assert.equal(await page.evaluate(() => (window as any).desk.sent.length), 0, "he isn't called before that");
    if (how === "tapped") await tap(page, SHOW);
    else {
      await page.fill("#caller-text", ID);
      await page.keyboard.press("Enter");
    }
    await settles(page, () => ((window as any).desk.sent[0]?.type === "start" ? "" : "he doesn't pick up"), undefined, 2);
    await settles(page, () => (document.querySelector(".caption-text")?.textContent === "Calling the desk…" ? "" : "the page doesn't say that he is being called"));
    await says(page, [READY, ...part(0), ...part(1)]);
    await settles(page, () => (/^Thank you/.test(document.querySelector(".caption-text")?.textContent ?? "") ? "" : "his answer isn't there"));
    assert.deepEqual(await lines(page), [ID]);
    await page.evaluate(() => (window as any).desk.allow());
    await settles(page, () => (document.querySelector("#caller-text")?.getAttribute("placeholder") === "Or type to him" ? "" : "the microphone doesn't open in the middle of the call"));
    assert.deepEqual(await page.evaluate(() => [(window as any).desk.asked, (window as any).desk.sent.filter((one: any) => one.type === "start").length]), [1, 1], "asked for once, and called once");
    assert.deepEqual(await lines(page), [ID]);
  });
}

inBrowser("a slip that is tried on a call from further down makes him pick up at once too", async (open) => {
  const page = await open();
  await asks(page);
  await page.click(".to-record");
  await settles(page, () => (document.querySelector(".slip button") ? "" : "there is no slip to try"), undefined, 8);
  await page.evaluate(() => {
    const button = document.querySelector<HTMLElement>(".slip button")!;
    button.click();
    setTimeout(() => button.click(), 100);
  });
  await settles(page, () => ((window as any).desk.sent[0]?.type === "start" ? "" : "he doesn't pick up"), undefined, 2);
  await pause(200);
  await says(page, [READY]);
  await settles(page, () => ((window as any).desk.sent.length > 1 ? "" : "the line isn't sent"));
  assert.deepEqual(await lines(page), [`${ID} Send 2,500 dollars to Maria Gonzalez in Panama.`]);
  await settles(page, offersId, false);
});

inBrowser("he picks up after ten seconds when nobody answers the question about the microphone", async (open) => {
  const page = await open();
  await asks(page);
  await page.evaluate(() => {
    const later = window.setTimeout;
    window.setTimeout = ((act: () => void, ms = 0, ...given: unknown[]) => later(act, ms / 10, ...given)) as typeof window.setTimeout; // Ten times as fast.
  });
  await page.click(".start-row .primary");
  await pause(500);
  assert.equal(await page.evaluate(() => (window as any).desk.sent.length), 0, "he waits a little, or he would greet a phone that is silent");
  await settles(page, () => ((window as any).desk.sent[0]?.type === "start" ? "" : "he doesn't pick up"), undefined, 1);
});

inBrowser("a line that is tapped again and again is sent once until he has answered it, and cuts him off once", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, part(0).slice(0, 2));
  await page.evaluate(() => (window as any).desk.speaks(3)); // His greeting is still to be heard.
  await pause(600);
  for (let taps = 0; taps < 3; taps++) await tap(page, SHOW);
  // What the cut brings is about his greeting: he hasn't answered anything yet.
  await says(page, [{ type: "flush" }, { type: "state", state: "listening" }, { type: "turn", n: 0 }, { type: "state", state: "listening" }]);
  await pause(100);
  await tap(page, SHOW);
  assert.deepEqual([await lines(page), await cuts(page)], [[ID], 1]);
  await says(page, part(1));
  const ask = { type: "you", text: "What's my balance?" }, thinks = { type: "state", state: "thinking" }, speaks = { type: "state", state: "speaking" };
  await tap(page, "What do I have?");
  await tap(page, "What do I have?");
  await says(page, [ask, thinks]);
  await pause(100);
  await tap(page, "What do I have?");
  await says(page, [{ type: "agent", text: "You have $3,000 in dollars." }, speaks]);
  await page.evaluate(() => (window as any).desk.speaks(1.5));
  await says(page, [{ type: "turn", n: 2 }]);
  await pause(300);
  await tap(page, "What do I have?");
  assert.deepEqual([await lines(page), await cuts(page)], [[ID, ask.text], 1], "he is thinking or talking, and has it already");
  await settles(page, () => ((window as any).desk.sent.at(-1).type === "played" ? "" : "he hasn't finished"));
  await says(page, [{ type: "state", state: "listening" }]);
  await pause(100);
  await tap(page, "What do I have?");
  assert.deepEqual(await lines(page), [ID, ask.text, ask.text], "once he has answered, it can be asked again");
  const waits = (label: string) => page.evaluate((label) => [...document.querySelectorAll(".suggest button")].find((one) => one.textContent === label)!.getAttribute("aria-disabled"), label);
  const other = await page.evaluate(() => [...document.querySelectorAll(".suggest button")].map((one) => one.textContent!).find((one) => one !== "What do I have?")!);
  await says(page, [ask, thinks]);
  await tap(page, other);
  await says(page, [{ type: "agent", text: "You have $3,000 in dollars." }, speaks, { type: "turn", n: 3 }]);
  await settles(page, () => ((window as any).desk.sent.at(-1).type === "played" ? "" : "he hasn't finished"));
  await pause(100);
  assert.deepEqual([await waits("What do I have?"), await waits(other)], ["false", "true"], "that was the answer to the first of two");
});

const WHY = ["Why this way?", "Why did you pick this way?", ""], CHANGE = ["Change something", "No, I want to change something.", "Make it 300 dollars."];
for (const [label, text, instead, how] of [[...WHY, "tapped"], [...CHANGE, "tapped"], [...CHANGE, "said over his last words"]]) {
  inBrowser(`"${label}" takes back a yes that was ${how} and waits, also if it was tapped before and he isn't done with it`, async (open) => {
    const page = await open();
    await startCall(page);
    await says(page, [...part(0), ...part(1), ...part(2)]);
    await settles(page, () => ((window as any).desk.sent.at(-1)?.type === "played" ? "" : "he hasn't finished"));
    await pause(600);
    /** He answers, and there's sound to come. */
    const answers = async (you: string, agent: string, n: number) => {
      await says(page, [{ type: "you", text: you }, { type: "state", state: "thinking" }, { type: "agent", text: agent }, { type: "state", state: "speaking" }]);
      await page.evaluate(() => (window as any).desk.speaks(2.5));
      await says(page, [{ type: "turn", n }]);
    };
    await tap(page, label);
    await answers(text, "That one keeps its promise most often. Shall I send it?", 4);
    if (instead) { // They cut him off, so he never finishes that answer.
      await page.fill("#caller-text", instead);
      await page.keyboard.press("Enter");
      await says(page, [{ type: "flush" }, { type: "state", state: "listening" }]);
      await answers(instead, "Please confirm: send $300 to Maria Gonzalez in Panama. Shall I send it?", 5);
    }
    if (how === "tapped") await tap(page, "Yes, send it");
    else await says(page, [{ type: "carry_on", nobody: false, yes: "Yes, send it." }]);
    await pause(100);
    await tap(page, label);
    await pause(3500); // Longer than he still had to say.
    assert.deepEqual(await lines(page), [text, ...(instead ? [instead] : []), text]);
  });
}

inBrowser("the button for the ID is gone once it is tapped, and is back only if he still doesn't know who is calling", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, part(0));
  await pause(600);
  await settles(page, offersId, true);
  await tap(page, SHOW);
  await settles(page, offersId, false);
  await says(page, [{ type: "you", text: ID }, { type: "state", state: "thinking" }, { type: "agent", text: "One second." }]);
  await settles(page, offersId, false);
  await says(page, [{ type: "agent", text: "I didn't get that." }, { type: "turn", n: 1 }, { type: "state", state: "listening" }]);
  await settles(page, offersId, true);
  await tap(page, SHOW);
  await says(page, part(1).slice(0, 4)); // He has checked it, and hasn't said a word yet.
  await settles(page, () => ([...document.querySelectorAll(".suggest button")].some((one) => /^Show my cards?$/.test(one.textContent!)) ? "it is still there" : ""));
  await says(page, part(1).slice(4));
  await settles(page, offersId, false);
});

inBrowser("somebody who only taps gets from the ID to a transfer that is sent, on a live call", async (open) => {
  const page = await open();
  const offers = (labels: string[]) => settles(page, (labels) => {
    const now = [...document.querySelectorAll(".suggest button")].map((one) => one.textContent).join(", ");
    return now === labels.join(", ") ? "" : `the buttons are ${now}`;
  }, labels);
  const who = [SHOW, "Ask the price", "Break the rules"];
  await asks(page);
  await page.click(".start-row .primary");
  await offers(who);
  await pause(600);
  await tap(page, SHOW);
  await settles(page, () => ((window as any).desk.sent[0]?.type === "start" ? "" : "he doesn't pick up"), undefined, 2);
  await says(page, [READY, ...part(0)]);
  await offers(who); // The same as before he picked up.
  await says(page, part(1));
  await offers(["Send $250 to Maria", "Send 500 USDT to Maria", "Add a zero by mistake", "What do I have?"]);
  await tap(page, "Add a zero by mistake");
  await says(page, part(2));
  await offers(["Yes, send it", "Change something", "Why this way?", "Trick him", "More"]);
  await tap(page, "Yes, send it");
  await says(page, part(3));
  await offers(["What do I have now?", "Goodbye"]);
  assert.deepEqual(await lines(page), [ID, "Send 2,500 dollars to Maria Gonzalez in Panama.", "Yes, send it."]);
});

inBrowser("beside a price a phone shows the yes and what doubts it, and the rest is one tap away", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, [...part(0), ...part(1), ...part(2)]);
  const shows = (labels: string[]) => settles(page, (labels) => {
    const now = [...document.querySelectorAll<HTMLElement>(".suggest button")].filter((one) => one.getClientRects().length).map((one) => one.textContent).join(", ");
    return now === labels.join(", ") ? "" : `it shows ${now}`;
  }, labels);
  await shows(["Yes, send it", "Change something", "More"]);
  await page.click(".suggest-more");
  await shows(["Yes, send it", "Change something", "Why this way?", "Trick him", "Less"]);
  await settles(page, offTheScreen);
  await says(page, part(3));
  await shows(["What do I have now?", "Goodbye"]);
});

inBrowser("the second half of a double tap on the start button says nothing for the caller", async (open) => {
  const page = await open();
  await asks(page);
  await page.click(".start-row .primary");
  await tap(page, "Ask the price");
  await pause(300);
  assert.equal(await page.evaluate(() => (window as any).desk.sent.length), 0);
});

// The server can say what it is in all, or not.
for (const [size, inAll] of (["wide screen", "laptop", "phone", "short phone", "small phone", "phone on its side"] as Size[]).flatMap((size) => [[size, ", so that's $252.68 in all"], [size, ""]] as const)) {
  inBrowser(`the read-back is in sight from its first word to its last, ${size}${inAll ? ", with what it is in all" : ""}`, async (open) => {
    const page = await open({ size });
    await startCall(page);
    const words = `You already sent Maria the same amount today, so this would be a second one. Check the country: your saved Maria Gonzalez is in Panama, not Nigeria. Please confirm: send $250 to Maria Gonzalez in Nigeria, the fee is $2.68${inAll}, and they receive 348,148.20 naira. Shall I send it?`;
    await says(page, [...part(0), ...part(1), ...part(2).map((one) => (one.type === "agent" ? { ...one, text: words } : one))]);
    await settles(page, () => (document.querySelector(".quote-ready") ? "" : "no price that waits for a yes"));
    if (size === "phone") await page.evaluate(() => matchMedia("(pointer: fine)").matches && document.querySelector<HTMLElement>("#caller-text")!.focus()); // A narrow window, and no keyboard on it.
    await pause(300);
    const box = await page.evaluate(() => { const box = document.querySelector(".captions")!, { top, bottom } = box.getBoundingClientRect(); return { cut: box.scrollHeight - box.clientHeight, text: box.textContent, top, bottom, high: innerHeight }; });
    assert.match(box.text!, /You already sent.*Shall I send it\?$/);
    assert.ok(box.cut <= 1 && box.top >= 0 && box.bottom <= box.high, JSON.stringify(box));
  });
}

inBrowser("the start of a long answer can be reached with the keyboard", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, [...part(0), ...part(1), { type: "agent", text: "I can send dollars to 27 countries, and four coins to people you have saved. ".repeat(5) }, { type: "state", state: "listening" }]);
  await settles(page, () => (document.querySelector(".captions")!.scrollTop > 0 ? "" : "the answer fits in its box"));
  await page.evaluate(() => (document.querySelector("#caller-text") as HTMLElement).focus());
  for (let tabs = 0; tabs < 12 && !(await page.evaluate(() => document.activeElement?.className.startsWith("captions"))); tabs++) await page.keyboard.press("Shift+Tab");
  assert.ok(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), "the box with his words can't be reached, or has no name");
  await page.keyboard.press("Home");
  await settles(page, () => (document.querySelector(".captions")!.scrollTop < 1 ? "" : "it doesn't scroll back to the start"));
});

for (const size of ["phone", "small phone", "phone on its side"] as Size[]) {
  inBrowser(`the notice that his voice is used up says until when, and pushes nothing off the screen, ${size}`, async (open) => {
    const page = await open({ size });
    await startCall(page);
    await says(page, [{ type: "no_voice", back: "2026-12-26T08:00:00Z" }, ...part(0)]);
    await settles(page, () => {
      const back = new Date("2026-12-26T08:00:00Z").toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); // On the visitor's own clock.
      const told = document.querySelector(".call-panel .notice")?.textContent ?? "";
      return told.includes(`It's back at ${back}`) ? "" : `the notice is "${told}"`;
    });
    await settles(page, offTheScreen);
  });
}

inBrowser("a double tap neither ends the call it began nor begins another", async (open) => {
  const page = await open({ size: "small phone" });
  const calls = () => (document.querySelector(".call-panel") ? "a call" : "no call");
  // The second tap lands on whatever has taken the button's place. On a small phone that is the other button.
  const twice = async (first: string, then: string) => {
    await page.click(first);
    await page.evaluate((what) => (document.querySelector(what) as HTMLElement).click(), then);
    await pause(100);
  };
  await settles(page, () => (document.querySelector(".start-row .primary") ? "" : "there is no button to start a call"));
  await twice(".start-row .primary", ".end");
  assert.equal(await page.evaluate(calls), "a call");
  await rings(page);
  await pause(600);
  await twice(".end", ".start-row .primary");
  assert.equal(await page.evaluate(calls), "no call");
  await pause(600);
  await startCall(page); // A single tap still works right after.
});

// A screen reader reads out what changes in a status, but often not a status that comes with its words already in it.
inBrowser("a notice changes a status that was there before it, on the start page and in a call", async (open) => {
  const page = await open();
  await settles(page, () => (document.querySelector(".start-row .primary") ? "" : "there is no button to start a call"));
  await page.evaluate(() => {
    (window as any).region = document.querySelector(".page [role=status]");
    (window as any).desk.microphone = "refused";
  });
  const reads = (words: string) => {
    const region: Element | null = (window as any).region;
    return region?.isConnected && region.textContent!.includes(words) ? "" : `a screen reader isn't told "${words}"`;
  };
  await startCall(page);
  await settles(page, reads, "He can't reach your microphone.");
  await says(page, [{ type: "ended", why: "time" }]);
  await settles(page, reads, "That call reached its time limit.");
  assert.equal(await page.evaluate(() => document.querySelectorAll("[role=status]").length), 1, "and it's read out once");
});

inBrowser("a phone's keyboard makes room when the price comes", async (open) => {
  const page = await open();
  await startCall(page);
  await says(page, [...part(0), ...part(1)]);
  await page.evaluate(() => (document.querySelector("#caller-text") as HTMLElement).focus());
  await says(page, part(2));
  await settles(page, offTheScreen, ".quote");
  const mouse = await page.evaluate(() => matchMedia("(pointer: fine)").matches); // Then no keyboard covers the page, and the caller types on.
  assert.equal(await page.evaluate(() => document.activeElement?.id === "caller-text"), mouse);
});
