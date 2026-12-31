/** What the server has said about foreign money in this call, as one trade: what goes, what comes, at which rate, and what became of it. The page reckons nothing
 *  here but what the account holds afterwards. The events, with an example of each: handover/foreign-money.md. */

import { isForeign, type Code, type Foreign, type Sum } from "./money.ts";

export type Said = Record<string, unknown>;
export type Held = Partial<Record<Foreign, Sum>>;
export type Rate = { said: string; source: string; asOf: string };
export type Trade = {
  sends: boolean; // To somebody, as it is. Otherwise it's changed into something else.
  gives: Sum;
  gets: Sum | null;
  rate: Rate | null;
  fee: number; // In dollars.
  total: string; // Of the dollars in it, with the fee: "$301.50" to pay, "$149.25" to get. Of the fee alone between two foreign currencies.
  usd: number; // What it is worth.
  to: string;
  place: string;
  eta: number;
  slips: string[]; // What he has pointed out.
  until: number | null; // The second when the price runs out.
  done: boolean;
};
export type Desk = { trade: Trade | null; held: Held | null };

const NOTHING: Desk = { trade: null, held: null };

const text = (value: unknown) => (typeof value === "string" ? value : "");
const number = (value: unknown) => (typeof value === "number" && Number.isFinite(value) ? value : 0);
const thing = (value: unknown) => (value && typeof value === "object" ? (value as Said) : null);

function sumOf(value: unknown): Sum | null {
  const found = thing(value), code = text(found?.code);
  return found && isForeign(code) && typeof found.amount === "number" ? { code, amount: found.amount, said: text(found.said) } : null;
}
function heldOf(value: unknown): Held | null {
  const found = thing(value);
  if (!found) return null;
  const held: Held = {};
  for (const one of Object.values(found)) {
    const sum = sumOf(one);
    if (sum && sum.code !== "USD") held[sum.code] = sum;
  }
  return held;
}
function rateOf(value: unknown, before?: Rate | null): Rate | null {
  const found = thing(value);
  if (!found || !text(found.said)) return before ?? null;
  return { said: text(found.said), source: text(found.source) || before?.source || "", asOf: text(found.as_of) || before?.asOf || "" };
}
const alike = (one: Sum | null, two: Sum | null) => one?.code === two?.code && one?.amount === two?.amount;

export function after(desk: Desk, event: Said): Desk {
  const result = thing(event.result) ?? {}, name = text(event.name), allowed = result.allowed === true;
  // What is done isn't taken back: it stays in writing until something else is.
  if (event.type === "dropped") return desk.trade?.done ? desk : { ...desk, trade: null };
  if (event.type !== "tool") return desk;
  const held = heldOf(result.currencies) ?? desk.held;
  switch (name) {
    case "verify_caller":
      return allowed ? { ...desk, held } : desk;
    case "quote_currency":
    case "prepare_currency":
    case "confirm_currency": {
      if (!allowed) return name === "quote_currency" ? { ...desk, trade: null } : desk;
      const gives = sumOf(result.gives), gets = sumOf(result.gets);
      if (result.idempotent || !gives) return desk; // Done before, and nothing moved again.
      const before = desk.trade && alike(desk.trade.gives, gives) && alike(desk.trade.gets, gets) ? desk.trade : null;
      return {
        held,
        trade: {
          sends: result.direction === "send", gives, gets, rate: rateOf(result.rate, before?.rate), fee: number(result.fee_usd), total: text(result.total_said), usd: number(result.amount_usd),
          to: text(result.to), place: text(result.place) || before?.place || "", eta: number(result.eta_minutes) || before?.eta || 0,
          slips: Array.isArray(result.slips) ? result.slips.map(text) : [], until: number(result.expires_at) || before?.until || null, done: name === "confirm_currency",
        },
      };
    }
    case "get_quote":
      return allowed ? { ...desk, trade: null } : desk; // Something else is on the counter now.
    default:
      return desk;
  }
}

export const deskAfter = (events: readonly Said[]): Desk => events.reduce(after, NOTHING);

/** What they have of the currencies in it once this has gone through, so that nobody has to reckon. Of dollars too, unless only the fee goes out of them.
 *  `usd`: their dollars now. */
export function holdsAfter(held: Held | null, usd: number | null, { gives, gets, total, fee, sends }: Trade): { code: Code; amount: number }[] {
  const dollars = Number(total.replace(/[^0-9.]/g, "")) || 0;
  const cents = (amount: number) => Math.round(amount * 100) / 100;
  const found: { code: Code; amount: number }[] = [];
  if (gives.code !== "USD") found.push({ code: gives.code, amount: cents((held?.[gives.code]?.amount ?? 0) - gives.amount) });
  if (!sends && gets && gets.code !== "USD") found.push({ code: gets.code, amount: cents((held?.[gets.code]?.amount ?? 0) + gets.amount) });
  if (usd !== null && found.length < 2) found.push({ code: "USD", amount: cents(usd + (gives.code === "USD" ? -dollars : gets?.code === "USD" ? dollars : -fee)) });
  return found;
}
