/** What our code has let through in this call, from what the server tells the page: the five seals, and how far the light has come.
 *  Nothing is drawn here. The page decides nothing either: it shows what the server has decided. */

import { isStranger } from "../decisions.ts";

export type Seal = "pale" | "yes" | "no";
/** Where the light of the great window lies on the counter. It reaches the other country's money only when the server has said "sent". */
export type Light = "off" | "dollars" | "rate" | "other";

export type Gates = {
  known: boolean; // The caller is verified, and nobody has to look at the account.
  priced: boolean;
  allowed: boolean; // It may be read back: the amount is within the limits and the quote still holds.
  heard: boolean; // The read-back, to its end.
  ranOut: boolean;
  yes: boolean; // The caller has said something like a yes, and the server hasn't answered.
  sent: boolean;
  held: boolean; // A person has to look.
  stopped: { at: number; why: string } | null; // The gate that the last step didn't pass.
};

export const SHUT: Gates = { known: false, priced: false, allowed: false, heard: false, ranOut: false, yes: false, sent: false, held: false, stopped: null };

/** Which gate a refusal belongs to, by the sentence that backend/app/shown.py sends with it, and what to write under it. A refusal that is
 *  about none of the five, such as a country he hasn't been told yet, stands only among the decisions. */
export const STOPS: Record<string, [gate: number, why: string]> = {
  "The caller isn't verified yet.": [0, "not verified yet"],
  "First he asks who is calling. What they asked for is kept.": [0, "not verified yet"],
  "The details didn't match.": [0, "no match"],
  "Three tries didn't match, so a person takes over.": [0, "no match"],
  "That's over this account's limit.": [1, "over the limit"],
  "There isn't enough in the account for that and the fee.": [1, "not enough there"],
  "The balance is short, so he offers the bank, which takes days.": [1, "not enough there"],
  "The wallet is short of that coin, so he offers to swap another one first.": [1, "not enough there"],
  "The wallet is short of that coin, so he offers to buy some first.": [1, "not enough there"],
  "Ten dollars' worth is the smallest amount.": [1, "too small"],
  "That isn't an amount we can send.": [1, "not an amount"],
  "That amount isn't the one on the quote.": [1, "not as quoted"],
  "The details changed, so it has to be read back again.": [1, "details changed"],
  "That quote ran out, so it needs a new one.": [2, "quote ran out"],
  "There's no quote yet.": [2, "no quote yet"],
  "Nothing has been read back yet.": [3, "not read back"],
  "Nothing moves until it's read back and the caller says yes.": [3, "not read back"],
  "The caller hasn't heard the whole read-back.": [3, "not heard out"],
  "The caller hasn't given a clear yes.": [4, "no clear yes"],
  "The caller said more, so nothing was sent.": [4, "more was said"],
  "Something else was said first, so it's read back again.": [4, "more was said"],
  "It sounds like a scam, so he asks whose idea it is first.": [4, "maybe a scam"],
  "Somebody else is behind this one, so nothing is sent.": [4, "not your idea"],
};

const noPrice = { priced: false, allowed: false, heard: false, ranOut: false, yes: false, sent: false, stopped: null };

export function afterTool(now: Gates, event: Record<string, unknown>): Gates {
  const name = String(event.name ?? "");
  const result = (event.result ?? {}) as Record<string, unknown>;
  if (result.needs_person) return { ...now, held: true, yes: false, stopped: null, known: name === "verify_caller" ? false : now.known };
  if (!result.allowed) {
    const [at, why] = STOPS[String(event.reason ?? "")] ?? [];
    const next = { ...now, yes: false, stopped: at === undefined ? null : { at, why: why! } };
    if (name === "get_quote") return { ...next, ...noPrice, stopped: next.stopped };
    if (at === 2) return { ...next, allowed: false, ranOut: now.priced };
    return name === "prepare_transfer" || at === 1 ? { ...next, allowed: false } : next;
  }
  switch (name) {
    case "verify_caller":
      return { ...now, known: true, held: false, stopped: null };
    case "get_quote":
      return { ...now, ...noPrice, priced: true };
    case "prepare_transfer":
      return { ...now, allowed: true, heard: false, ranOut: false, yes: false, sent: false, held: false, stopped: null };
    case "confirm_transfer": // Not one that was sent before, and is named again.
      return result.idempotent ? now : { ...now, sent: true, yes: false, held: false, stopped: null };
    default:
      return { ...now, stopped: null };
  }
}

const LIKE_A_YES = /^\W*(?:yes|yeah|yep|yup|sure|go ahead|send it|do it|confirm(?:ed)?)\b/i;

/** What the caller said. Something like a yes takes the light to the rate, where it waits for the server. */
export const afterWords = (now: Gates, text: string): Gates =>
  now.allowed && !now.ranOut && !now.sent && !now.held ? { ...now, yes: LIKE_A_YES.test(text), stopped: null } : now;

/** The server says when they have heard it all, and when that doesn't count any more. Once the money is sent, it says so too. */
export const afterReadOut = (now: Gates, heard: boolean): Gates => (now.sent ? now : { ...now, heard });

/** He has answered. If it hasn't been sent by then, that was no yes. */
export const afterHisTurn = (now: Gates): Gates => (now.yes ? { ...now, yes: false } : now);

/** The page's own clock says so. The server refuses it by itself. */
export const afterTheQuote = (now: Gates): Gates => (now.priced && !now.sent ? { ...now, allowed: false, ranOut: true, yes: false, stopped: null } : now);

/** The caller took it back. */
export const afterTakingBack = (now: Gates): Gates => ({ ...now, ...noPrice });

/** Somebody else has the phone: nothing that was let through for the last caller counts for this one. */
export const afterStage = (now: Gates, stage: string): Gates => (isStranger(stage) ? SHUT : now);

export function seals(now: Gates): Seal[] {
  const passed = now.sent ? 5 : !now.known ? 0 : !now.allowed ? 1 : now.heard ? 4 : 3;
  const stopped = now.stopped?.at ?? (now.ranOut ? 2 : -1);
  return Array.from({ length: 5 }, (_, at) => (at === stopped ? "no" : at < passed && (stopped < 0 || at < stopped) ? "yes" : "pale"));
}

export function light(now: Gates): Light {
  if (now.sent) return "other";
  if (!now.priced || now.ranOut) return "off";
  return now.yes ? "rate" : "dollars";
}

/** The same in words, on the slip: how far it has come, and what comes next. The picture can be missing or too small to say it. */
export function gateWords(now: Gates): string {
  if (now.sent) return "All 5 gates passed";
  if (now.held) return "A person has to look first";
  if (now.stopped) return `Stopped at gate ${now.stopped.at + 1}: ${now.stopped.why}`;
  if (now.ranOut) return "Stopped at gate 3: the price ran out";
  if (now.allowed) return now.heard ? "4 of 5 gates passed. Next: your clear yes" : "3 of 5 gates passed. Next: the read-back";
  if (now.known) return "1 of 5 gates passed. Next: the amount";
  return "5 gates before money moves. First: who's calling";
}
