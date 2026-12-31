/** Gold and silver, as far as the page itself has to know about them: the door to the rest of this folder, which is fetched once metal is spoken of. While
 *  the server doesn't trade metal it never says a word of it, and all of this does nothing.
 *
 *  A trade in metal goes through the same five gates as a transfer. So the page is told its steps in the words that it knows already, and only what is
 *  shown is another. */

import { useSpoken, type Said } from "../holdings/spoken";

const STEPS: Record<string, string> = { quote_metal: "get_quote", prepare_metal: "prepare_transfer", confirm_metal: "confirm_transfer" };
/** A no, in the sentence by which hall/gates.ts finds its gate. The others belong to none. */
export const NO: Record<string, string> = {
  who: "First he asks who is calling. What they asked for is kept.", limit: "That's over this account's limit.", limit_today: "That's over this account's limit.",
  balance: "There isn't enough in the account for that and the fee.", small: "Ten dollars' worth is the smallest amount.", changed: "The details changed, so it has to be read back again.",
  expired: "That quote ran out, so it needs a new one.", not_heard: "The caller hasn't heard the whole read-back.", no_yes: "The caller hasn't given a clear yes.",
};

/** A step of a trade, told as the step of a transfer that it's like. Whatever isn't one comes back as it was. */
export function asTransfer(event: Said): Said {
  const name = STEPS[String(event.name)], { direction, metal, price, weight, ...result } = (event.result ?? {}) as Record<string, any>;
  if (!name) return event;
  return {
    ...event, name, reason: result.allowed ? event.reason : NO[result.why] ?? event.reason,
    result: { ...result, kind: direction === "buy" ? "buy_coin" : "sell_coin", coin: metal, coin_amount: weight?.amount, rate: price?.usd, rate_source: price?.source, rate_as_of: price?.as_of, eta_minutes: 0, receive_amount: 0 },
  };
}
export const isMetal = (coin?: string) => coin === "gold" || coin === "silver";

/** All that was said of gold and silver in this call, and what shows it once it's here. */
export const useMetals = (onCall: boolean) =>
  useSpoken(onCall, () => import("./Metals"), "metal", /metal|verify_caller|get_quote/, (event) => event.doing === "weighing" || /_metal/.test(`${event.name}`));
