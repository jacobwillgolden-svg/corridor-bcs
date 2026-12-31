/** Foreign money, as far as the page itself has to know about it: the door to the rest of this folder, which is fetched once foreign money is spoken of. While
 *  the server doesn't trade it, it never says a word of it, and all of this does nothing.
 *
 *  An exchange goes through the same five gates as a transfer, and so does a send. So the page is told their steps in the words that it knows already, as gold and
 *  silver are (metals/door.ts), and only what is shown is another. */

import { useSpoken, type Said } from "../holdings/spoken";
import { NO } from "../metals/door";

const STEPS: Record<string, string> = { quote_currency: "get_quote", prepare_currency: "prepare_transfer", confirm_currency: "confirm_transfer" };
const NOT_THESE: Record<string, string> = { ...NO, scam: "It sounds like a scam, so he asks whose idea it is first." };

/** A step of a trade in foreign money, told as the step of a transfer or a swap that it's like. Whatever isn't one comes back as it was. */
export function asTransfer(event: Said): Said {
  const name = STEPS[String(event.name)], { direction, gives, gets, rate, place, ...result } = (event.result ?? {}) as Record<string, any>;
  if (!name) return event;
  const sends = direction === "send", main = sends ? gives : gets;
  return {
    ...event, name, reason: result.allowed ? event.reason : NOT_THESE[result.why] ?? event.reason,
    result: {
      ...result, kind: sends ? "send_coin" : "swap_coin", coin: main?.code, coin_amount: main?.amount, from_coin: sends ? "" : gives?.code, from_amount: sends ? 0 : gives?.amount,
      rate: rate?.number ?? 1, rate_source: rate?.source, rate_as_of: rate?.as_of, destination_name: place, eta_minutes: result.eta_minutes ?? 0, receive_amount: main?.amount ?? 0,
    },
  };
}

/** All that was said of foreign money in this call, and what shows it once it's here. */
export const useCurrencies = (onCall: boolean) =>
  useSpoken(onCall, () => import("./Currencies"), "currency", /currency|verify_caller|get_quote/, (event) => event.doing === "counting" || /_currency/.test(`${event.name}`));
