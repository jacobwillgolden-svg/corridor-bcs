import assert from "node:assert/strict";
import { test } from "node:test";
import { balancesFromTool, decisionFromTool, isStranger, receiptFromTool } from "../src/decisions.ts";

test("nothing of an account is on the page while he doesn't know who is calling", () => {
  for (const stage of ["greeting", "verification"]) assert.equal(isStranger(stage), true, stage);
  for (const stage of ["verified", "quoting", "readback", "awaiting_yes", "confirmed", "refused", "status", "handed_off"]) {
    assert.equal(isStranger(stage), false, stage);
  }
});

test("a request before the ID shows no balance, and why he doesn't quote it yet", () => {
  const event = {
    type: "tool", name: "get_quote", reason: "First he asks who is calling. What they asked for is kept.",
    result: { allowed: false, needs_person: false },
  };
  assert.equal(balancesFromTool(event), null);
  assert.deepEqual(decisionFromTool(event), {
    asked: "Look up a quote", decided: "refused", why: "First he asks who is calling. What they asked for is kept.", moved: false,
  });
});

const sent = (receipt?: object, allowed = true) => ({ type: "tool", name: "confirm_transfer", result: { allowed, ...(receipt ? { receipt } : {}) } });
const DOLLARS = { amount_usd: 200, fee_usd: 1.95, reference: "PAY-24020", sent_at: 1798300800, to: "Camila Torres", simulated: true };

test("the receipt has the payment's number and when it was sent, and of a swap what it brought", () => {
  assert.deepEqual(receiptFromTool(sent(DOLLARS)), { number: "PAY-24020", at: 1798300800000, got: "" });
  assert.equal(receiptFromTool(sent({ ...DOLLARS, kind: "swap_coin", coin: "ETH", coin_amount: 0.15 }))!.got, "0.15 ETH");
  assert.equal(receiptFromTool(sent({ ...DOLLARS, kind: "sell_coin", coin: "ETH", coin_amount: 0.15 }))!.got, "$198.05");
  assert.equal(receiptFromTool(sent({ ...DOLLARS, kind: "send_coin", coin: "ETH", coin_amount: 0.15 }))!.got, "");
});

test("without a receipt from the server, or without its number, there is none", () => {
  assert.equal(receiptFromTool(sent()), null);
  assert.equal(receiptFromTool(sent({ ...DOLLARS, reference: "" })), null);
  assert.equal(receiptFromTool(sent(DOLLARS, false)), null);
});
