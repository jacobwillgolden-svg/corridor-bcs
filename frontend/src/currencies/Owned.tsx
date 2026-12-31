import { useCount } from "../ui/motion";
import type { Sum } from "./money";
import type { Held } from "./trade";

function One({ sum }: { sum: Sum }) {
  const shown = useCount(sum.amount), cents = Number.isInteger(sum.amount) ? 0 : 2;
  return (
    <span className="held">
      <span className="held-figure">
        <span aria-hidden="true">{(Math.round(shown * 100) / 100).toLocaleString("en-US", { minimumFractionDigits: cents, maximumFractionDigits: cents })}</span>
        <span className="sr-only">{sum.said}</span>
      </span>
      <span className="held-name" aria-hidden="true">{sum.code}</span>
    </span>
  );
}

/** Foreign money, in one line under the dollars and the coins, in the letters that coins have there. Only what is there: nine noughts would say nothing. */
export function Owned({ held }: { held: Held | null }) {
  if (!held) return null;
  const there = Object.values(held).filter((sum) => sum.amount > 0);
  return (
    <dl className="wallet money-held" aria-label="Your foreign money">
      <dt>Foreign</dt>
      <dd>{there.length ? there.map((sum) => <One key={sum.code} sum={sum} />) : <span className="money-none">none</span>}</dd>
    </dl>
  );
}
