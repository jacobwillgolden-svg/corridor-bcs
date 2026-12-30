/** Which shot of the story this is. It's worked out from what the server has decided and from nothing else. */
import type { Gates } from "../hall/gates.ts";
import type { Moment } from "./moments.ts";

export type Shot = Extract<Moment, "waiting" | "who" | "known" | "amount" | "holds" | "read-back" | "heard" | "yes" | "sent" | "refused" | "ran-out" | "held">;

export function shotOf({ onCall, gates, speaks }: { onCall: boolean; gates: Gates; speaks: boolean }): Shot {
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

/** In these nothing calls for the eye but the slip. */
export const isCalm = (shot: Shot) => shot === "read-back";
