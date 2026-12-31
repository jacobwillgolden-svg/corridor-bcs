import { money } from "../decisions";
import { useCount } from "../ui/motion";
import { deskAfter, short, type Held, type Said } from "./trade";
import type { Metal } from "./weights";

const dollars = (value: number) => money(value, "USD").replace(/\.00$/, "");

function One({ metal, held }: { metal: Metal; held: NonNullable<Held[Metal]> }) {
  const amount = useCount(held.amount), worth = useCount(held.worth ?? 0);
  return (
    <>
      <dt>{metal === "gold" ? "Gold" : "Silver"}</dt>
      <dd>
        {held.grams ? (
          <>
            <span className="held">
              <span className="held-figure" aria-hidden="true">{short({ ...held, amount })}</span>
              <span className="sr-only">{held.said || short(held)}</span>
            </span>
            {held.worth === null ? null : <span className="metal-worth">worth <span aria-hidden="true">{dollars(Math.round(worth * 100) / 100)}</span><span className="sr-only">{dollars(held.worth)}</span> today</span>}
          </>
        ) : <span className="metal-worth">none yet</span>}
      </dd>
    </>
  );
}

/** Gold and silver, under the dollars and the coins: how much, and what it's worth at today's price. */
export function Owned({ said }: { said: Said[] }) {
  const { held } = deskAfter(said);
  if (!held) return null;
  return (
    <dl className="wallet metal-held" aria-label="Your gold and silver">
      {(["gold", "silver"] as const).map((metal) => held[metal] && <One key={metal} metal={metal} held={held[metal]} />)}
    </dl>
  );
}
