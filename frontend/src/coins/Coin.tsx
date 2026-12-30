import { ART } from "./art";

/** A coin in a line of text. The letters beside it say what it is, also when its picture gets lost. */
export function SmallCoin({ what }: { what: string }) {
  const art = ART[what];
  return art ? <img key={what} className="coin-small" src={art} alt="" width={18} height={18} draggable={false} onError={(event) => void (event.currentTarget.hidden = true)} /> : null;
}
