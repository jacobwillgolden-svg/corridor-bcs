// From frontend/: npm test. What the page takes from the server's words about foreign money, and what it offers to tap.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { bothSides, HOMES, inWords, isForeign, short, whole, type Foreign } from "../src/currencies/money.ts";
import { deskAfter, holdsAfter, type Said } from "../src/currencies/trade.ts";
import { linesToSay, type Line } from "../src/holdings/lines.ts";

const root = (path: string) => join(import.meta.dirname, "../..", path);
const CALLS: Record<string, Said[]> = JSON.parse(readFileSync(join(import.meta.dirname, "page/currencies.json"), "utf8"));
const upTo = (call: string, name: string) => CALLS[call].slice(0, CALLS[call].findIndex((one) => one.name === name) + 1);

test("the nine currencies are those of the server, each with a country", () => {
  const server = readFileSync(root("backend/app/currencies/money.py"), "utf8"), held = /^HELD = \(([^)]+)\)/m.exec(server)![1].split(", ");
  assert.deepEqual(Object.keys(HOMES).sort(), [...held].sort());
  for (const code of held) {
    const names = new RegExp(`${code}: \\("([^"]+)", "([^"]+)"\\)`).exec(server)!;
    assert.equal(inWords({ code: code as Foreign, amount: 2 }), `2 ${names[2]}`);
  }
  assert.ok(isForeign("USD") && !isForeign("USDT") && !isForeign("gold") && !isForeign(undefined) && !isForeign("toString"));
});

test("a sum is short where it stands large, and whole beside it", () => {
  assert.deepEqual(["50 Canadian dollars", "258 euros", "$300", "1,850 Mexican pesos"].map(short), ["50 dollars", "258 euros", "$300", "1,850 pesos"]);
  assert.deepEqual(["50 Canadian dollars", "258 euros", "$300"].map(whole), ["Canadian dollars", "", ""]);
  assert.deepEqual([inWords({ code: "EUR", amount: 897.85 }), inWords({ code: "USD", amount: 2698.5 }), inWords({ code: "COP", amount: 150364 }), inWords({ code: "GBP", amount: 180 })], ["897.85 euros", "$2,698.50", "150,364 Colombian pesos", "180 pounds"]);
  assert.deepEqual(bothSides("0.86 euros to the dollar"), ["1 dollar", "0.86 euros"]);
  assert.deepEqual(bothSides("3,007.29 Colombian pesos to the Canadian dollar"), ["1 Canadian dollar", "3,007.29 Colombian pesos"]);
});

test("an exchange: what goes, what comes, and what they have then is what the server says they have", () => {
  const before = deskAfter(upTo("changes", "prepare_currency")), { trade, held } = before;
  assert.ok(trade && !trade.done && !trade.sends);
  assert.deepEqual([trade.gives.said, trade.gets!.code, trade.rate!.source], ["$300", "EUR", "simulated"]);
  assert.ok(trade.until! > 1e9, "the second when the price runs out comes with the quote, and stays at the read-back");
  const done = CALLS.changes.find((one) => one.name === "confirm_currency")!.result as Record<string, any>;
  assert.deepEqual(holdsAfter(held, 3000, trade), [{ code: "EUR", amount: done.currencies.EUR.amount }, { code: "USD", amount: done.balances.USD }]);
  const after = deskAfter(CALLS.changes);
  assert.ok(after.trade!.done && after.held!.EUR!.amount === done.currencies.EUR.amount);
  assert.equal(deskAfter([...CALLS.changes, { type: "dropped" }]).trade!.done, true, "what is done isn't taken back");
});

for (const [call, name] of [["between", "prepare_currency"], ["sells", "prepare_currency"], ["sends", "prepare_currency"]]) {
  test(`then they have what the slip said: ${call}`, () => {
    const list = CALLS[call], last = list.findLastIndex((one) => one.name === name), { trade, held } = deskAfter(list.slice(0, last + 1));
    const done = list.find((one) => one.name === "confirm_currency")?.result as Record<string, any> | undefined;
    const then = holdsAfter(held, 3000, trade!);
    assert.ok(then.every(({ amount }) => amount >= 0));
    if (done) for (const { code, amount } of then) assert.equal(amount, code === "USD" ? done.balances.USD : done.currencies[code].amount, code);
    if (call === "between") assert.deepEqual(then.map(({ code }) => code), ["EUR", "GBP"], "of dollars only the fee goes, and the slip has that already");
  });
}

test("a send has no rate, and a refused one leaves nothing on the counter", () => {
  const { trade } = deskAfter(upTo("sends", "prepare_currency"));
  assert.ok(trade!.sends && trade!.rate === null && trade!.gets === null);
  assert.deepEqual([trade!.to, trade!.place, trade!.gives.said, trade!.eta > 0], ["Priya Shah", "India", "200 euros", true]);
  assert.equal(deskAfter(CALLS.between).trade, null, "never mind");
  const short = CALLS.short, refused = short.findIndex((one) => /_currency$/.test(`${one.name}`) && !(one.result as any).allowed);
  assert.equal(deskAfter(short.slice(0, refused + 1)).trade, null);
});

const USUAL: Record<string, Line[]> = {
  who: [["Show my cards"], ["Ask the price"], ["Break the rules"]].map(([label]) => ({ label, text: label })), money: [["Send $250 to Maria"], ["Add a zero by mistake"]].map(([label]) => ({ label, text: label })),
  again: [{ label: "Get a new price", text: "Get me a new price, please." }], yes: [{ label: "Yes, send it", text: "Yes, send it." }], swap: [{ label: "Yes, swap it", text: "Yes, swap it." }], sent: [{ label: "Goodbye", text: "Goodbye" }], offer: [{ label: "Yes, please", text: "Yes, please." }],
};
const euros = { sends: false, code: "USD", amount: 300, gets: "EUR" };
const taps = (row: string, more: object) => linesToSay({ row, live: false, usual: USUAL[row], metals: true, currencies: true, metal: null, trade: null, ...more }).map(({ label }) => label);

test("with neither of them, what he offers to tap is what it always was", () => {
  for (const [row, usual] of Object.entries(USUAL)) assert.equal(linesToSay({ row, live: true, usual, metals: false, currencies: false, metal: null, trade: null }), usual);
});

test("few to tap, and each about what lies there", () => {
  for (const row of Object.keys(USUAL)) for (const metals of [true, false]) for (const currencies of [true, false]) assert.ok(taps(row, { metals, currencies }).length <= 5, row);
  assert.deepEqual(taps("swap", { trade: euros }), ["Yes, change it", "Make it $100", "Never mind", "Trick him"]);
  assert.deepEqual(taps("yes", { trade: { sends: true, code: "EUR", amount: 200, gets: "" } }), ["Yes, send it", "Make it 100 euros", "Never mind", "Trick him"]);
  assert.deepEqual(taps("swap", { metal: { gold: true, sells: false } }), ["Yes, buy it", "Make it 5 grams", "Never mind", "Trick him"]);
  assert.deepEqual(taps("again", { trade: euros }), ["Get a new price", "Never mind"]);
  assert.deepEqual(taps("sent", {}), ["Goodbye"], "after a transfer nothing changes");
});

test("half of it is a round figure, less than there is, and more than nothing", () => {
  for (const amount of [10, 11, 25, 50, 66.4, 99, 100, 250, 300, 640, 1850, 300000]) {
    const { text } = linesToSay({ row: "swap", live: true, usual: [], metals: false, currencies: true, metal: null, trade: { ...euros, code: "MXN", amount } })[1], many = Number(/[\d,]+/.exec(text)![0].replaceAll(",", ""));
    assert.ok(many > 0 && many <= amount / 2 + 1 && many >= amount / 4, `${amount}: ${text}`);
  }
});
