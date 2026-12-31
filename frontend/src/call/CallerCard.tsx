import { CARD_WORD } from "../pieces";

/** Who the visitor is in this call. Any name will do when they say one. */
export const CUSTOMER = { name: "Alex Rivera", id: "CUST-1001", last4: "4412" };

/** The card's two numbers in writing. He asks for both, so they stay in sight until he has checked them. */
export function CallerCard({ small }: { small: boolean }) {
  return (
    <div className={`caller-card${small ? " small" : ""}`}>
      <p>
        {small ? `Your ${CARD_WORD}` : <><strong>Your {CARD_WORD} for this call.</strong> He asks for both numbers.</>}
      </p>
      <dl>
        <div>
          <dt>Customer ID</dt>
          <dd>{CUSTOMER.id}</dd>
        </div>
        <div>
          <dt>Phone ends in</dt>
          <dd>{CUSTOMER.last4}</dd>
        </div>
      </dl>
    </div>
  );
}
