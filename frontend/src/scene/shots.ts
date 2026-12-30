/** Which shot of the story this is. It's worked out from what the server has decided and from nothing else. */
import type { Gates } from "../hall/gates.ts";
import type { Moment } from "./moments.ts";

export type Shot = Extract<Moment, "waiting" | "who" | "known" | "amount" | "holds" | "read-back" | "heard" | "yes" | "sent" | "refused" | "ran-out" | "held">;

export type Seen = { onCall: boolean; gates: Gates; speaks: boolean };

export function shotOf({ onCall, gates, speaks }: Seen): Shot {
  if (!onCall) return "waiting";
  if (gates.sent) return "sent";
  if (gates.held) return "held";
  if (gates.stopped) return "refused";
  if (gates.ranOut) return "ran-out";
  if (gates.yes) return "yes";
  if (gates.heard) return "heard";
  if (gates.allowed) return speaks ? "read-back" : "holds";
  if (gates.priced) return "amount";
  return gates.known ? "known" : "who";
}

/** What is new, in the order of the story. The server can say several things in one breath: the price, and that it holds. Then each still has its moment,
 *  or the cash register would miss the sum. */
export function newsOf(was: Seen, now: Seen): Moment[] {
  const before = shotOf(was), shot = shotOf(now), news: Moment[] = [];
  if (now.onCall !== was.onCall) news.push(now.onCall ? "lifting" : "hanging-up");
  if (now.onCall && now.gates.known && !(was.onCall && was.gates.known)) news.push("known");
  if (now.onCall && now.gates.priced && (!was.onCall || !was.gates.priced || (was.gates.sent && !now.gates.sent))) news.push("amount");
  if (shot !== before && !news.includes(shot)) news.push(shot);
  return news;
}

/** In these nothing calls for the eye but the slip. */
export const isCalm = (shot: Shot) => shot === "read-back";
