import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { fetched } from "../ui/room";
import { Still, useScene } from "../ui/Scene";
import type { Clocks } from "./Clocks";
import type { Card, Counter, OnCounter } from "./Counter";
import { PIECES } from "../pieces";
import { CARD_ENDS, crop, PHONE, PHONE_ENDS, PICTURE, SEEN, WITH_TILL, type Room } from "./crop";
import type { Gates } from "./gates";
import { FIRST } from "./first";
import { useLight } from "../scene/light";

const PHONES = "(max-width: 899px)", ROOMY = "(min-width: 1200px)";
/** Without the register and the globe. The customer's card reaches further to the right than the money. */
const CARD_WHOLE = { left: SEEN.left, right: WITH_TILL.right };
/** With them. The same from the start of a call, so that the picture stays where it is when they come. */
const WIDE = { left: PIECES.register ? WITH_TILL.left : SEEN.left, right: PIECES.globe ? WITH_TILL.right : SEEN.right };

/** The part of the hall that no words of the call cover. */
function free(hall: DOMRect): Room {
  const room = { left: 0, right: hall.width, top: 0, bottom: hall.height };
  const words = document.querySelector(".call-panel")?.getBoundingClientRect();
  if (!words) return room;
  if (words.width > hall.width * 0.9) room.bottom = Math.max(1, words.top - hall.top);
  else if (words.left - hall.left > hall.width / 4) room.right = words.left - hall.left; // A phone on its side.
  else [room.left, room.bottom] = [words.right - hall.left, hall.height - 40]; // The line under it says that it's simulated.
  return room;
}

/** The marble hall behind the first screen and the call. The words and the button never wait for it: at first there is only a shadow of it,
 *  which the page brings along, then a picture. The call has its own, with the receiver off the hook, and they come only when the
 *  connection has room for them. Without them the first picture stays, and the call works just the same. */
export function Hall({ onCall, gates, on, card, speaks, swings, onClocks }: {
  onCall: boolean; gates: Gates; on: OnCounter | null; card: Card; speaks: boolean; swings: boolean; onClocks: () => void;
}) {
  const hall = useRef<HTMLDivElement>(null);
  const picture = useRef<HTMLDivElement>(null);
  const [up, setUp] = useState(false);
  const [first, setFirst] = useState(false); // The first screen's picture is here.
  const [here, setHere] = useState(false); // The call's is.
  const { draw } = useScene(up && (first || onCall), here);
  const answered = onCall && here;
  const [Inside, setInside] = useState<typeof Counter | null>(null);
  const notes = answered && !!on && on.kind !== "swap_coin" && on.dollars >= 1;
  const lone = PIECES.card && !on; // Only the card lies there.
  const [Hands, setHands] = useState<typeof Clocks | null>(null);

  useEffect(() => {
    if (draw && !Inside) fetched(() => import("./Counter")).then((found) => setInside(() => found.Counter), (cause) => console.warn("The hall stays as it was.", cause));
  }, [draw, Inside]);

  useEffect(() => setUp(true), []);
  const light = useLight(first);

  // The first screen's picture has clocks on a computer only. Their hands come right after it, and not while a call needs the line.
  useEffect(() => {
    if (!first || onCall || Hands) return;
    const phones = window.matchMedia(PHONES);
    const get = () => {
      if (!phones.matches) fetched(() => import("./Clocks")).then((found) => setHands(() => found.Clocks), (cause) => console.warn("The clocks have no hands.", cause));
    };
    get();
    phones.addEventListener("change", get); // A window that somebody makes wider.
    return () => phones.removeEventListener("change", get);
  }, [first, onCall, Hands]);

  useEffect(() => {
    if (Hands || here) onClocks();
  }, [Hands, here, onClocks]);

  useLayoutEffect(() => {
    const box = hall.current;
    if (!onCall || !box) return;
    const place = () => {
      const seen = box.getBoundingClientRect(), phone = window.matchMedia(PHONES).matches;
      const { scale, x, y } = crop(seen, free(seen), phone, document.querySelector(".folded") ? 0 : undefined, phone ? (lone ? CARD_ENDS : PHONE_ENDS) : undefined, phone ? undefined : window.matchMedia(ROOMY).matches ? WIDE : CARD_WHOLE); // The whole tube, while the capsule goes.
      if (picture.current) picture.current.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
      box.style.setProperty("--scale", `${scale}`);
      box.style.setProperty("--x", `${x}px`);
      box.style.setProperty("--ends", `${y + PICTURE.height * scale}px`);
      box.style.setProperty("--from", `${phone ? PHONE.from : 0}px`);
      box.style.setProperty("--wide", `${phone ? PHONE.to - PHONE.from : PICTURE.width}px`);
    };
    place();
    const sized = new ResizeObserver(place);
    sized.observe(box);
    const words = document.querySelector(".call-panel");
    if (words) sized.observe(words);
    return () => sized.disconnect();
  }, [onCall, draw, lone]);

  return (
    <div className={`hall${answered ? " answered" : ""}${swings ? "" : " at-rest"}${light}`} ref={hall}>
      <div className="view first-view">
        <div className="far">
          <div className="hero-soft" />
          {up ? <Still files={FIRST} className="first" alt={onCall ? "" : "A red telephone on the marble counter of a banking hall"} away={answered} onDone={() => setFirst(true)} /> : null}
          {Hands ? <div className={`hall-clocks first-clocks${answered ? "" : " here"}`} aria-hidden="true"><Hands where="first" /></div> : null}
        </div>
        <div className="near" aria-hidden="true" />
        <div className="lights"><i /><i /><i /><i /></div>
      </div>
      {draw ? (
        <div className="hall-call" aria-hidden="true">
          <div className="call-view">
            <div className="hall-picture" ref={picture}>
              {Inside ? <Inside onCall={onCall} here={here} gates={gates} on={on} card={card} speaks={speaks} still={!swings} onHere={() => setHere(true)} /> : null}
            </div>
          </div>
        </div>
      ) : null}
      {onCall ? (
        <p className="simulated">
          <span className="wide-only">{notes ? "Simulated money. Historic notes, shown for the currency, not their value." : "Simulated money"}</span>
          <span className="narrow-only">{notes ? "Simulated, old notes for show" : "Simulated"}</span>
        </p>
      ) : null}
    </div>
  );
}
