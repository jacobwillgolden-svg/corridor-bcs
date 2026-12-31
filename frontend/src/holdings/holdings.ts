/** Gold, silver and foreign money for App.tsx: one place for all three, whichever of them the server trades. With none of them it says nothing of any, and the page
 *  is as it always was. */

import { useCallback, useMemo } from "react";
import type { QuoteState } from "../call/QuoteCard";
import type { QuoteView } from "../decisions";
import { asTransfer as moneyAsTransfer, useCurrencies } from "../currencies/door";
import { isForeign } from "../currencies/money";
import { asTransfer as metalAsTransfer, isMetal, useMetals } from "../metals/door";
import { linesToSay, type Line } from "./lines";
import type { Said } from "./spoken";

/** What lies on the counter as soon as it's said. That's no step of his, so it stands in no list. */
export const isNoStep = ({ type }: Said) => type === "metal" || type === "currency";
/** A step of a trade, told as the step of a transfer that it's like. */
export const asTransfer = (event: Said): Said => moneyAsTransfer(metalAsTransfer(event));

export function useHoldings(onCall: boolean, quote: QuoteView | null) {
  const metals = useMetals(onCall), money = useCurrencies(onCall);
  const { hears: toMetals, forget: noMetals } = metals, { hears: toMoney, forget: noMoney } = money;
  /** Each hears of the other's price as of any other: then something else is on the counter. */
  const hears = useCallback((event: Said) => {
    const other = asTransfer(event), of = `${event.name}`;
    toMetals(of.endsWith("_currency") ? other : event);
    toMoney(of.endsWith("_metal") ? other : event);
  }, [toMetals, toMoney]);
  const forget = useCallback(() => (noMetals(), noMoney()), [noMetals, noMoney]);
  const Foreign = money.rest, desk = useMemo(() => Foreign?.deskAfter(money.said) ?? null, [Foreign, money.said]);
  const inMetal = isMetal(quote?.coin), inForeign = !!quote?.kind && isForeign(quote.coin);
  return {
    Metal: metals.rest, Foreign, metalSaid: metals.said, desk, inMetal, inForeign, hears, forget,
    /** Foreign money on the counter. Until its file is here nothing lies there, and the slip says it. */
    onTheCounter: (state: QuoteState) => Foreign?.onTheCounter(desk?.trade ?? null, state) ?? null,
    toSay: (row: string, live: boolean, usual: Line[]) =>
      linesToSay({ row, live, usual, metals: metals.traded, currencies: money.traded, metal: inMetal ? { gold: quote?.coin === "gold", sells: quote?.kind === "sell_coin" } : null, trade: inForeign ? asked(quote!) : null }),
  };
}

const asked = ({ kind, coin, coinAmount, fromCoin, fromAmount }: QuoteView) =>
  kind === "send_coin" ? { sends: true, code: coin, amount: coinAmount, gets: "" } : { sends: false, code: fromCoin, amount: fromAmount, gets: coin };
