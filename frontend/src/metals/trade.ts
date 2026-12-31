/** What the server has said about gold and silver in this call, as one trade: what lies on the balance, at what price, and what became of it. The page
 *  reckons nothing here but what the account holds afterwards. The events, with an example of each: handover/gold-and-silver.md. */

import { milligrams, type Metal, type Unit, type Weight } from "./weights.ts";

export type Said = Record<string, unknown>;
export type Held = Partial<Record<Metal, Weight & { worth: number | null }>>; // `worth`: in dollars, at the price of the moment when it was told.
export type Price = { usd: number; a: Unit; source: string; asOf: string };
export type Trade = {
  metal: Metal | null;
  buys: boolean | null; // Null: they haven't said.
  weight: Weight | null;
  /** asked: it lies on the balance. priced: with a price, and the weights on the other side. refused: a limit or their account is in the way, or they let it go. */
  state: "asked" | "priced" | "refused" | "done";
  price: Price | null;
  amount: number;
  fee: number;
  total: number;
  far: boolean; // He has pointed out that the weight is far from what they usually trade.
};
/** `slip`: the last one that had a price. It stays in writing when the balance is empty again. `price`: the last one he told. */
export type Desk = { trade: Trade | null; slip: Trade | null; held: Held | null; price: (Price & { metal: Metal }) | null };

const NOTHING: Desk = { trade: null, slip: null, held: null, price: null };
const LETS_GO = /^(limit|limit_today|balance|small)$/; // After these there's nothing left to weigh. After the others he still asks something.

const text = (value: unknown) => (typeof value === "string" ? value : "");
const number = (value: unknown) => (typeof value === "number" && Number.isFinite(value) ? value : 0);
const metalOf = (value: unknown): Metal | null => (value === "gold" || value === "silver" ? value : null);
const buysOf = (value: unknown) => (value === "buy" ? true : value === "sell" ? false : null);
const thing = (value: unknown) => (value && typeof value === "object" ? (value as Said) : null);

function weightOf(value: unknown): Weight | null {
  const found = thing(value);
  return found && number(found.grams) > 0 ? { grams: number(found.grams), amount: number(found.amount), unit: text(found.unit) as Unit, said: text(found.said) } : null;
}
function heldOf(value: unknown): Held | null {
  const found = thing(value);
  if (!found) return null;
  const held: Held = {};
  for (const metal of ["gold", "silver"] as const) {
    const one = thing(found[metal]);
    if (one) held[metal] = { ...(weightOf(one) ?? { grams: 0, amount: 0, unit: "gram", said: "none" }), worth: typeof one.worth_usd === "number" ? one.worth_usd : null };
  }
  return held;
}
function priceOf(value: unknown, before?: Price | null): Price | null {
  const found = thing(value);
  if (!found || !number(found.usd)) return before ?? null;
  return { usd: number(found.usd), a: text(found.a) as Unit, source: text(found.source) || before?.source || "", asOf: text(found.as_of) || before?.asOf || "" };
}
const same = (one: Trade | null, metal: Metal | null, buys: boolean | null, weight: Weight | null) =>
  !!one && one.metal === metal && one.buys === buys && milligrams(one.weight?.grams ?? 0) === milligrams(weight?.grams ?? 0);

export function after(desk: Desk, event: Said): Desk {
  const { trade } = desk, result = thing(event.result) ?? {}, name = text(event.name), allowed = result.allowed === true;
  if (event.type === "metal") {
    if (event.doing !== "weighing") return { ...desk, trade: null };
    const [metal, buys, weight] = [metalOf(event.metal), buysOf(event.direction), weightOf(event.weight)];
    if (same(trade, metal, buys, weight) && trade!.state !== "done" && trade!.state !== "refused") return desk;
    return { ...desk, trade: { metal, buys, weight, state: "asked", price: null, amount: 0, fee: 0, total: 0, far: false } };
  }
  // What they want instead has been said before this. If they haven't said any, they let it go, and it's taken off the balance.
  if (event.type === "dropped") return trade?.state === "priced" ? { ...desk, trade: { ...trade, state: "refused", price: null, far: false } } : desk;
  if (event.type !== "tool") return desk;
  const held = heldOf(result.metals) ?? desk.held;
  switch (name) {
    case "verify_caller":
      return { ...desk, held: allowed ? held : desk.held };
    case "price_metal": {
      const metal = metalOf(result.metal), prices = thing(result.prices);
      const price = metal === "silver" ? priceOf({ ...prices, usd: prices?.troy_ounce, a: "troy_ounce" }) : priceOf({ ...prices, usd: prices?.gram, a: "gram" });
      return metal && price ? { ...desk, price: { ...price, metal } } : desk;
    }
    case "quote_metal":
    case "prepare_metal":
    case "confirm_metal": {
      const metal = metalOf(result.metal) ?? trade?.metal ?? null, weight = weightOf(result.weight) ?? trade?.weight ?? null;
      const before = same(trade, metal, buysOf(result.direction), weight) ? trade : null;
      if (!allowed) return trade && LETS_GO.test(text(result.why)) ? { ...desk, trade: { ...trade, state: "refused", price: null } } : desk;
      if (result.idempotent) return desk; // Done before, and nothing moved again.
      const price = priceOf(result.price, before?.price);
      const next: Trade = {
        metal, buys: buysOf(result.direction), weight, state: name === "confirm_metal" ? "done" : "priced", price,
        amount: number(result.amount_usd), fee: number(result.fee_usd), total: number(result.total_usd),
        far: Array.isArray(result.slips) ? result.slips.length > 0 : name === "prepare_metal" ? false : !!before?.far,
      };
      return { trade: next, slip: next, held, price: metal && price ? { ...price, metal } : desk.price };
    }
    case "get_quote":
      return allowed ? { ...desk, trade: null } : desk; // Something else is on the counter now.
    default:
      return desk;
  }
}

export const deskAfter = (events: readonly Said[]): Desk => events.reduce(after, NOTHING);

const GRAMS: Record<Unit, number> = { gram: 1, kilogram: 1000, troy_ounce: 31.1034768 };

/** What they will hold once this has gone through. */
export function holdsAfter(held: Held | null, { metal, weight, buys }: Trade): Weight | null {
  const now = metal && held?.[metal];
  if (!now || !weight) return null;
  const grams = Math.max(0, milligrams(now.grams) + (buys ? 1 : -1) * milligrams(weight.grams)) / 1000;
  const unit = now.grams ? now.unit : weight.unit;
  return { grams, amount: grams / GRAMS[unit], unit, said: "" };
}

const SHORT: Record<Unit, string> = { gram: "g", kilogram: "kg", troy_ounce: "oz" };
/** "20 g" and "10 oz", to a thousandth. */
export const short = ({ amount, unit }: Pick<Weight, "amount" | "unit">) => `${amount.toLocaleString("en-US", { maximumFractionDigits: 3 })} ${SHORT[unit] ?? "g"}`;
export const A_UNIT: Record<Unit, string> = { gram: "a gram", kilogram: "a kilogram", troy_ounce: "a troy ounce" };
