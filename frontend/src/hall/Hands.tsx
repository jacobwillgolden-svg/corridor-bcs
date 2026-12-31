import { useEffect, useRef, type PointerEvent } from "react";
import type { Bender } from "./bend";

type At = readonly number[];
/** Where a hand can touch paper money: nothing to be seen, and one place for each note. What it does to the notes is in bend.ts, which is fetched when a
 *  hand first comes near. A finger bends them too, and up or down it still moves the page. */
export function Hands({ over }: { over: At[] }) {
  const all = useRef<HTMLDivElement>(null), bends = useRef<Promise<Bender | null> | null>(null), wants = useRef<[number, number] | null>(null);
  useEffect(() => () => void bends.current?.then((one) => one?.dispose()), []);
  const get = () => (bends.current ??= import("./bend").then(({ bender }) => (all.current ? bender(all.current.parentElement!) : null), () => (bends.current = null)));
  const touch = ({ nativeEvent: { offsetX, offsetY } }: PointerEvent, [left, top]: At) => {
    const first = !wants.current;
    wants.current = [left + offsetX, top + offsetY];
    if (first || bends.current) void get().then((one) => wants.current && one?.over(...wants.current));
  };
  const leave = () => {
    wants.current = null;
    void bends.current?.then((one) => wants.current || one?.leave());
  };
  return (
    <div ref={all}>
      {over.map((at, i) => {
        const [left, top, width, height] = at;
        return <div key={i} className="paper-hand" style={{ left, top, width, height }} onPointerMove={(event) => touch(event, at)} onPointerDown={(event) => touch(event, at)} onPointerLeave={leave} onPointerCancel={leave} />;
      })}
    </div>
  );
}
