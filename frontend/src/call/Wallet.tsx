import { SmallCoin } from "../coins/Coin";
import { coins, money, type Balances } from "../decisions";
import { useCount } from "../ui/motion";

/** The coins he can hold, in this order. */
const COINS = ["USDT", "USDC", "BTC", "ETH"];

function Held({ what, amount }: { what: string; amount: number }) {
  const shown = useCount(amount);
  const figure = (value: number) => (what === "USD" ? money(value, "USD").replace(/\.00$/, "") : coins(value, what).replace(` ${what}`, ""));
  const places = what.startsWith("USD") ? 100 : 1e6;
  return (
    <span className="held">
      <SmallCoin what={what} />
      <span className="held-figure">
        <span aria-hidden="true">{figure(Math.round(shown * places) / places)}</span>
        <span className="sr-only">{what === "USD" ? money(amount, "USD") : coins(amount, what)}</span>
      </span>
      {what === "USD" ? null : (
        <span className="held-name" aria-hidden="true">
          {what}
        </span>
      )}
    </span>
  );
}

/** What the caller has, once he knows who they are, in two pockets that don't pay for each other. It changes when money or coins move. */
export function Wallet({ balances, bank }: { balances: Balances; bank: boolean }) {
  return (
    <dl className="wallet" aria-label="Your account">
      <dt>Dollars</dt>
      <dd>
        <Held what="USD" amount={balances.USD ?? 0} />
        {bank ? <span className="wallet-bank">or your bank, by ACH</span> : null}
      </dd>
      <dt>Crypto</dt>
      <dd>
        {COINS.filter((what) => what in balances).map((what) => (
          <Held key={what} what={what} amount={balances[what]} />
        ))}
      </dd>
    </dl>
  );
}
