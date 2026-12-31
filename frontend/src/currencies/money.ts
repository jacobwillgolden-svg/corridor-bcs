/** The nine currencies that can be held beside dollars, and where each is at home: whose old note lies on the counter for it, and where the globe turns.
 *  As in backend/app/currencies/money.py. */
import type { Place } from "../countries.ts";

export const HOMES = {
  EUR: "France", GBP: "United Kingdom", ILS: "Israel", CHF: "Switzerland", MXN: "Mexico", COP: "Colombia", INR: "India", CAD: "Canada", AUD: "Australia",
} as const satisfies Record<string, Place>;
export type Foreign = keyof typeof HOMES;
export type Code = Foreign | "USD";

export const isForeign = (code?: string): code is Code => code === "USD" || Object.hasOwn(HOMES, code ?? "");

/** So much of one currency, as the server says it: "258 euros", "$300". */
export type Sum = { code: Code; amount: number; said: string };

/** The figure and what everybody calls it: "50 dollars" of "50 Canadian dollars". The whole name stands beside it. */
export function short(said: string): string {
  const words = said.split(" ");
  return words.length > 2 ? `${words[0]} ${words.at(-1)}` : said;
}

/** "Canadian dollars" of "50 Canadian dollars". Nothing of "$50" or "50 euros", where the short one says it all. */
export function whole(said: string): string {
  const words = said.split(" ");
  return words.length > 2 ? words.slice(1).join(" ") : "";
}

export const NAMES: Record<Foreign, string> = {
  EUR: "euros", GBP: "pounds", ILS: "shekels", CHF: "Swiss francs", MXN: "Mexican pesos", COP: "Colombian pesos", INR: "Indian rupees", CAD: "Canadian dollars", AUD: "Australian dollars",
};

/** "897.85 euros" and "$2,698.50". No cents where there are none. */
export function inWords({ code, amount }: { code: Code; amount: number }): string {
  const cents = Number.isInteger(amount) || code === "COP" ? 0 : 2;
  const figure = amount.toLocaleString("en-US", { minimumFractionDigits: cents, maximumFractionDigits: cents });
  return code === "USD" ? `$${figure}` : `${figure} ${NAMES[code]}`;
}

/** "1 dollar" and "0.86 euros", of "0.86 euros to the dollar": the one price between the two, as he says it. */
export function bothSides(said: string): [string, string] | null {
  const [many, one] = said.split(" to the ");
  return many && one ? [`1 ${one}`, many] : null;
}
