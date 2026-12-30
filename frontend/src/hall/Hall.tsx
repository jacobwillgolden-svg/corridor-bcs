import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Still, useScene, type StillFiles } from "../ui/Scene";
import { crop, PHONE, PICTURE, type Room } from "./crop";
import type { Light } from "./gates";
import { DARK, FIRST, LIT, LIT_TOP, SUN } from "./pictures";

const PHONES = "(max-width: 899px)";

/** One layer of the call's picture, on its place. A phone's file holds only the part that a phone can see. */
function Layer({ files, top = 0, height = PICTURE.height, onHere }: { files: StillFiles; top?: number; height?: number; onHere?: () => void }) {
  return (
    <picture>
      <source media={PHONES} type="image/avif" srcSet={files.phone[0]} />
      <source media={PHONES} srcSet={files.phone[1]} />
      <source type="image/avif" srcSet={files.wide![0]} />
      <source srcSet={files.wide![1]} />
      <img className="hall-layer" alt="" decoding="async" style={{ top, height }} onLoad={onHere} />
    </picture>
  );
}

/** The light of the great window on the counter. It is a window onto the same counter in the sun: the window moves, and what is behind it
 *  moves back by as much, so the counter stands still. Its shape changes on the way, so one fades into the next. */
function Sun({ light }: { light: Light }) {
  const last = useRef<Light>("dollars");
  if (light !== "off") last.current = light; // It goes out where it was.
  const middle = SUN.find((one) => one.light === last.current)!.middle;
  return SUN.map((one) => {
    const [left, top, width, height] = one.at, away = middle - one.middle;
    return (
      <div
        key={one.light}
        className={`sun${light === one.light ? " here" : ""}`}
        style={{ left, top, width, height, maskImage: `url(${one.file})`, WebkitMaskImage: `url(${one.file})`, transform: `translateX(${away}px)` }}
      >
        <div className="sun-behind" style={{ left: -left, top: -top, transform: `translateX(${-away}px)` }}>
          <Layer files={LIT} top={LIT_TOP} height={PICTURE.height - LIT_TOP} />
        </div>
      </div>
    );
  });
}

/** The part of the hall that no words of the call cover. */
function free(hall: DOMRect): Room {
  const room = { left: 0, right: hall.width, top: 0, bottom: hall.height };
  const words = document.querySelector(".call-panel")?.getBoundingClientRect();
  if (!words) return room;
  if (words.width > hall.width * 0.9) room.bottom = Math.max(1, words.top - hall.top);
  else if (words.left - hall.left > hall.width / 4) room.right = words.left - hall.left; // A phone on its side.
  else room.left = words.right - hall.left;
  return room;
}

/** The marble hall behind the first screen and the call. The words and the button never wait for it: at first there is only a shadow of it,
 *  which the page brings along, then a picture. The call has its own, with the receiver off the hook, and they come only when the
 *  connection has room for them. Without them the first picture stays, and the call works just the same. */
export function Hall({ onCall, light }: { onCall: boolean; light: Light }) {
  const hall = useRef<HTMLDivElement>(null);
  const picture = useRef<HTMLDivElement>(null);
  const [up, setUp] = useState(false);
  const [first, setFirst] = useState(false); // The first screen's picture is here.
  const [here, setHere] = useState(false); // The call's is.
  const { draw } = useScene(up && (first || onCall), here);
  const answered = onCall && here;

  useEffect(() => setUp(true), []);

  useLayoutEffect(() => {
    const box = hall.current;
    if (!onCall || !box) return;
    const place = () => {
      const seen = box.getBoundingClientRect(), phone = window.matchMedia(PHONES).matches;
      const { scale, x, y } = crop(seen, free(seen), phone);
      if (picture.current) picture.current.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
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
  }, [onCall, draw]);

  return (
    <div className={`hall${answered ? " answered" : ""}`} ref={hall}>
      <div className="hero-soft" />
      {up ? <Still files={FIRST} className="first" alt={onCall ? "" : "A red telephone on the marble counter of a banking hall"} away={answered} onDone={() => setFirst(true)} /> : null}
      {draw ? (
        <div className="hall-call" aria-hidden="true">
          <div className="hall-picture" ref={picture}>
            <Layer files={DARK} onHere={() => setHere(true)} />
            {onCall ? <Sun light={light} /> : null}
          </div>
        </div>
      ) : null}
    </div>
  );
}
