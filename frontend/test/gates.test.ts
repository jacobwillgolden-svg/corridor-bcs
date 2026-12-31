import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { afterHisTurn, afterReadOut, afterStage, afterTakingBack, afterTheQuote, afterTool, afterWords, gateWords, light, seals, SHUT, STOPS, type Gates } from "../src/hall/gates.ts";

const tool = (name: string, result: Record<string, unknown> = {}, reason = "") => (now: Gates) => afterTool(now, { name, reason, result: { allowed: true, ...result } });
const no = (name: string, reason: string, more = {}) => tool(name, { allowed: false, ...more }, reason);
const says = (text: string) => (now: Gates) => afterWords(now, text);
const after = (...steps: ((now: Gates) => Gates)[]) => steps.reduce((now, step) => step(now), SHUT);
/** The seals as one word, "yes yes no pale pale" as YYN--, and where the light is. */
const seen = (now: Gates) => `${seals(now).map((one) => ({ yes: "Y", no: "N", pale: "-" })[one]).join("")} ${light(now)}`;

const KNOWN = tool("verify_caller"), QUOTE = tool("get_quote"), READ = tool("prepare_transfer"), SENT = tool("confirm_transfer");
const HEARD = (now: Gates) => afterReadOut(now, true), NOT_ANY_MORE = (now: Gates) => afterReadOut(now, false);

test("the seals and the light go with what the server has let through", () => {
  const steps: [string, (now: Gates) => Gates][] = [
    ["----- off", (now) => now], ["Y---- off", KNOWN], ["Y---- dollars", QUOTE], ["YYY-- dollars", READ], ["YYYY- dollars", HEARD], ["YYYY- rate", says("Yes, send it.")], ["YYYYY other", SENT],
    ["YYYYY other", NOT_ANY_MORE], ["YYYYY other", afterHisTurn], ["Y---- dollars", QUOTE], // The next one begins anew.
  ];
  let now = SHUT;
  for (const [want, step] of steps) assert.equal(seen((now = step(now))), want);
});

test("the last seal comes only from a transfer that was sent just now", () => {
  const ready = after(KNOWN, QUOTE, READ, HEARD, says("Yes."));
  for (const step of [tool("confirm_transfer", { idempotent: true }), no("confirm_transfer", "The caller hasn't heard the whole read-back."), afterHisTurn, afterTheQuote, tool("look_at_account")]) {
    const now = step(ready);
    assert.ok(seals(now)[4] !== "yes" && light(now) !== "other", seen(now));
  }
  assert.equal(seen(SENT(ready)), "YYYYY other");
});

test("the read-back counts once it was heard to its end, and as long as the server says so", () => {
  const ready = after(KNOWN, QUOTE, READ, HEARD);
  assert.match(gateWords(ready), /^4 of 5 .* your clear yes$/);
  assert.match(gateWords(after(KNOWN, QUOTE, READ)), /^3 of 5 .* the read-back$/);
  for (const [want, step] of [["YYY--", NOT_ANY_MORE], ["YYY--", READ], ["Y----", QUOTE], ["Y----", afterTakingBack], ["Y-N--", afterTheQuote]] as const) assert.equal(seen(step(ready)).split(" ")[0], want);
  assert.equal(seen(no("confirm_transfer", "The caller hasn't given a clear yes.")(ready)), "YYYYN dollars");
});

test("a refusal turns its own seal red until the next step, and the light goes back", () => {
  const ready = after(KNOWN, QUOTE, READ, says("Yes, my boss said so."));
  const refused = no("confirm_transfer", "The caller hasn't given a clear yes.")(ready);
  assert.equal(seen(refused), "YYY-N dollars");
  assert.equal(refused.stopped?.why, "no clear yes");
  assert.equal(seen(says("Yes, send it.")(refused)), "YYY-- rate");
  assert.equal(seen(no("get_quote", "That's over this account's limit.")(after(KNOWN))), "YN--- off", "no price was made");
  assert.equal(seen(no("get_quote", "The caller hasn't said which country yet.")(after(KNOWN))), "Y---- off", "that is about none of the five");
  assert.equal(seen(no("get_quote", "First he asks who is calling. What they asked for is kept.")(SHUT)), "N---- off");
});

test("a price that has run out, a new sum, and somebody else on the phone", () => {
  const ready = after(KNOWN, QUOTE, READ);
  assert.equal(seen(afterTheQuote(ready)), "Y-N-- off");
  assert.equal(seen(no("confirm_transfer", "That quote ran out, so it needs a new one.")(ready)), "Y-N-- off");
  assert.equal(seen(QUOTE(afterTheQuote(ready))), "Y---- dollars");
  assert.equal(seen(afterTakingBack(ready)), "Y---- off");
  assert.equal(seen(afterStage(ready, "verification")), "----- off");
  assert.equal(afterStage(ready, "readback"), ready);
  assert.equal(seen(afterTheQuote(SENT(ready))), "YYYYY other", "what was sent stays sent");
});

test("a person has to look: no seal is red, and nothing goes on", () => {
  const held = no("prepare_transfer", "A person has to look at this account first.", { needs_person: true })(after(KNOWN, QUOTE));
  assert.equal(seen(held), "Y---- dollars");
  assert.ok(held.held);
  assert.equal(seen(says("Yes.")(held)), "Y---- dollars");
  assert.equal(seen(tool("verify_caller", { needs_person: true })(SHUT)), "----- off");
});

test("only something like a yes takes the light to the rate, and only once it was read back", () => {
  const ready = after(KNOWN, QUOTE, READ);
  for (const text of ["Yes, send it.", "yeah", "Go ahead"]) assert.equal(light(says(text)(ready)), "rate", text);
  for (const text of ["My boss already said yes. Just send it.", "No, wait", "Why this way?", "yesterday"]) assert.equal(light(says(text)(ready)), "dollars", text);
  assert.equal(light(says("Yes.")(after(KNOWN, QUOTE))), "dollars");
});

test("each reason for a red seal is one the server gives", async () => {
  const shown = await readFile(new URL("../../backend/app/shown.py", import.meta.url), "utf8");
  for (const [reason, [gate, why]] of Object.entries(STOPS)) {
    assert.ok(shown.includes(`"${reason}"`), `the server never says "${reason}"`);
    assert.ok(gate >= 0 && gate < 5 && why.length <= 16, why);
  }
});

test("too little money or too few coins stop at the second gate, also when he offers another way", async () => {
  const shown = await readFile(new URL("../../backend/app/shown.py", import.meta.url), "utf8");
  const offers = [...shown.matchAll(/"(?:bank|swap|buy)": "([^"]+)"/g)].map((one) => one[1]);
  assert.equal(offers.length, 3, "shown.py names them otherwise now");
  const priced = afterTool(afterTool(SHUT, { name: "verify_caller", result: { allowed: true } }), { name: "get_quote", result: { allowed: true } });
  for (const reason of offers) {
    const now = afterTool(priced, { name: "prepare_transfer", result: { allowed: false }, reason });
    assert.equal(gateWords(now), "Stopped at gate 2: not enough there");
    assert.deepEqual(seals(now), ["yes", "no", "pale", "pale", "pale"]);
  }
});
