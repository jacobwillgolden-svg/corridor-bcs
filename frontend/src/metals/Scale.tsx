import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { createPortal } from "react-dom";
import type { QuoteState } from "../call/QuoteCard";
import { light as lightOf, type Gates } from "../hall/gates";
import { Piece } from "../hall/Piece";
import { SUN } from "../hall/pictures";
import { project } from "../scene/camera";
import { isStillNow, move, stop } from "../scene/frame";
import { tell } from "../scene/moments";
import { MATERIALS, Spring } from "../scene/time";
import { useReducedMotion } from "../ui/motion";
import { dollarsInThePan, inTheLeftPan, inTheRightPan, THINGS, type Lies } from "./lay";
import { ARM, FOOT, lean, LEFT, PHONE, PIVOT, RIGHT, sizeAt, WIDE, type Place } from "./place";
import { A_UNIT, deskAfter, type Desk, type Said } from "./trade";
import { dollarNotes, inGrams, milligrams } from "./weights";
import { Works, type Item } from "./works";

const PHONES = "(max-width: 899px)";
const FILES = import.meta.glob<string>("./pictures/*", { query: "?no-inline", import: "default", eager: true });

function Shot({ name, className, style }: { name: string; className: string; style: CSSProperties }) {
  return (
    <picture>
      <source type="image/avif" srcSet={FILES[`./pictures/${name}.avif`]} />
      <img src={FILES[`./pictures/${name}.webp`]} className={className} style={style} alt="" decoding="async" onError={({ currentTarget }) => (currentTarget.style.visibility = "hidden")} />
    </picture>
  );
}

/** One thing and its shadow, with the point it stands on at `x` and `y`. */
function Thing({ one, x, y, sun, order }: { one: Lies; x: number; y: number; sun: string; order: number }) {
  const { size, foot, shadow } = THINGS[one.name], k = one.size;
  const at = (px: [number, number], from: [number, number]) => ({ left: x + one.x - from[0] * k, top: y + one.y - one.high - from[1] * k, width: px[0] * k, height: px[1] * k });
  return (
    <div className="m-thing" data-i={one.key} data-mg={one.mg} style={{ zIndex: order }}>
      <Shot name={`${one.name}-shadow${sun}`} className="m-shadow" style={at(shadow.size, shadow.foot)} />
      <Shot name={`${one.name}${sun}`} className="m-it" style={at(size, foot)} />
    </div>
  );
}
/** From the back of the pan to its front, and in a pile from the lowest up. */
const orders = (all: Lies[]) => {
  const sorted = [...all].sort((a, b) => Math.round(a.y / 3) - Math.round(b.y / 3) || a.high - b.high);
  return new Map(sorted.map((one, i) => [one.key, i + 1]));
};
const Things = ({ all, at, sun }: { all: Lies[]; at: [number, number]; sun: string }) => {
  const order = orders(all);
  return all.map((one) => <Thing key={one.key} one={one} x={at[0]} y={at[1]} sun={sun} order={order.get(one.key)!} />);
};

const noteFile = (worth: number) => `usd-${worth}-${worth === 50 ? 1918 : 1890}-back-right`;
/** The dollars for a purchase, each note that it takes, in a pile that nobody has squared up. */
function Dollars({ sum, at, sun, paid }: { sum: number; at: [number, number]; sun: string; paid: boolean }) {
  const notes = useMemo(() => dollarNotes(sum).reverse(), [sum]);
  return (
    <div className={`m-dollars${paid ? " paid" : ""}`} style={{ left: at[0], top: at[1] }}>
      <div className="m-under" />
      {notes.map((worth, i) => (
        <div key={i} style={{ transform: `translate(${(Math.sin(i * 7.3) * 3.4).toFixed(1)}px, ${(-i * 1.05 + Math.sin(i * 3.1) * 1.4).toFixed(1)}px) rotate(${(Math.sin(i * 5.7 + 1) * 0.9).toFixed(2)}deg)` }}>
          <Piece name={`notes/${noteFile(worth)}${sun}`} />
        </div>
      ))}
    </div>
  );
}

type Shown = { works: Works; items: Item[]; place: Place; paid: { sum: number; gone: boolean } | null };

/** Everything on the marble, once in the shade and once in the sun. */
function Counter({ sun = "", shown: { works, items, place, paid } }: { sun?: "" | "-sun"; shown: Shown }) {
  const [x, y] = place.foot, { size } = place;
  return (
    <div className="m-counter">
      {paid && place.dollars ? <Dollars sum={paid.sum} at={place.dollars} sun={sun} paid={paid.gone} /> : null}
      <div className="m-balance">
        <div className="m-place" style={{ transform: `translate(${x - FOOT[0] * size}px, ${y - FOOT[1] * size}px) scale(${size})` }}>
          <div className="m-foot-shade" />
          <div className="m-pan-shade left" />
          <div className="m-pan-shade right" />
          <Piece name={`balance/stand${sun}`} />
          <div className="m-beam" style={{ transformOrigin: `${PIVOT[0]}px ${PIVOT[1]}px` }}><Piece name={`balance/beam${sun}`} /></div>
          <div className="m-pan left">
            <Piece name={`balance/pan-left${sun}`} />
            <Things all={items.filter((one) => one.side === "left")} at={LEFT} sun={sun} />
          </div>
          <div className="m-pan right">
            <Piece name={`balance/pan-right${sun}`} />
            <Things all={items.filter((one) => one.side === "right")} at={RIGHT} sun={sun} />
          </div>
        </div>
      </div>
      {works.gone ? <div className="m-gone"><Things all={works.gone.items} at={[0, 0]} sun={sun} /></div> : null}
    </div>
  );
}

const ease = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2);
const LEANS = 920; // Milliseconds until the camera is over the balance, as metals.css has it.
const LIFT = 78; // How high the metal is carried on its way.

/** Puts the numbers of works.ts on the page, past React: transforms and opacity, and only what has changed. */
function painter(box: HTMLElement, works: Works, come: Spring) {
  const was = new WeakMap<Element, string>();
  const set = (one: HTMLElement | null, transform: string, opacity: number) => {
    const next = `${transform}|${opacity.toFixed(3)}`;
    if (!one || was.get(one) === next) return;
    was.set(one, next);
    one.style.transform = transform;
    one.style.opacity = opacity > 0.996 ? "1" : opacity.toFixed(3);
  };
  // What is on the page stays the same until it's drawn again, and then there's a new painter.
  const copies = [...box.querySelectorAll<HTMLElement>(".m-counter")].map((copy) => {
    const found = new Map<string, HTMLElement | null>();
    return (what: string) => found.get(what) ?? (found.set(what, copy.querySelector<HTMLElement>(what)), found.get(what)!);
  });
  return (place: Place) => {
    const { angle } = works.beam, down = ARM * Math.sin(angle), here = Math.max(0, Math.min(1, come.value));
    for (const find of copies) {
      set(find(".m-balance"), `translate3d(${((1 - come.value) * -230).toFixed(2)}px, ${((1 - come.value) * -34).toFixed(2)}px, 0)`, Math.min(1, here * 5));
      set(find(".m-beam"), `rotate(${((-angle * 180) / Math.PI).toFixed(3)}deg)`, 1);
      set(find(".m-pan.left"), `translate3d(0, ${down.toFixed(2)}px, 0)`, 1);
      set(find(".m-pan.right"), `translate3d(0, ${(-down).toFixed(2)}px, 0)`, 1);
      // The lower a pan hangs, the darker and smaller its shadow on the marble.
      set(find(".m-pan-shade.left"), `scale(${(1.06 - down / 220).toFixed(3)})`, 0.62 + down / 42);
      set(find(".m-pan-shade.right"), `scale(${(1.06 + down / 220).toFixed(3)})`, 0.62 - down / 42);
      for (const one of works.items) {
        const [shadow, it] = [find(`.m-pan [data-i="${one.key}"] .m-shadow`), find(`.m-pan [data-i="${one.key}"] .m-it`)];
        set(it, `translate3d(0, ${(-one.above).toFixed(2)}px, 0)`, Math.max(0, one.seen));
        set(shadow, "none", Math.max(0, one.seen * (1 - one.above / 46)));
      }
      const gone = find(".m-gone");
      if (gone && works.gone) {
        const { way, to, from } = works.gone, t = ease(way), end = place[to], { size, foot } = place;
        const start = [foot[0] + (LEFT[0] - FOOT[0]) * size, foot[1] + (LEFT[1] + ARM * Math.sin(from) - FOOT[1]) * size];
        const up = LIFT * Math.sin(Math.PI * t), k = size + (sizeAt(place, end[1]) - size) * t;
        const [x, y] = [start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t];
        set(gone, `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0) scale(${k.toFixed(4)})`, 1);
        gone.style.zIndex = to === "banker" && t > 0.55 ? "0" : "3"; // Behind the balance from there on.
        for (const thing of gone.querySelectorAll<HTMLElement>(".m-it")) set(thing, `translate3d(0, ${(-up / k).toFixed(2)}px, 0)`, 1);
        for (const shadow of gone.querySelectorAll<HTMLElement>(".m-shadow")) set(shadow, "none", 1 - 0.75 * Math.sin(Math.PI * t));
      }
    }
  };
}

/** What a screen reader is told, each once. */
function inWords(desk: Desk, heard: { lies: boolean; level: boolean; over: boolean }): string {
  const { trade } = desk;
  if (!trade?.metal || !trade.weight) return "";
  const what = `${trade.weight.said} of ${trade.metal}`;
  if (trade.state === "refused") return "The balance is empty again.";
  if (trade.state === "done") return !heard.over ? "" : trade.buys ? `${what} now lie on your side of the counter.` : `The ${trade.metal} is on the teller's side. ${money(trade.total)} in notes lie in its place.`;
  if (heard.level) return `The balance is level at ${inGrams(milligrams(trade.weight.grams))}.`;
  return heard.lies ? `In the left pan: ${what}.` : "";
}
const money = (value: number) => `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** The banker's balance during a trade. It comes on to the counter when metal is spoken of, weighs what they say, and goes again. `busy`: something else
 *  needs its place on the counter. */
export function Scale({ said, gates, state, still, busy }: { said: Said[]; gates: Gates; state: QuoteState; still: boolean; busy: boolean }) {
  const desk = useMemo(() => deskAfter(said), [said]), { trade } = desk;
  const [host, setHost] = useState<HTMLElement | null>(null);
  const [place, setPlace] = useState<Place>(() => (window.matchMedia(PHONES).matches ? PHONE : WIDE));
  const [, drawn] = useState(0);
  const [stays, setStays] = useState(false); // A moment longer, so that it can go.
  const [heard, setHeard] = useState({ lies: false, level: false, over: false });
  const [weighs, setWeighs] = useState(0); // Milligrams of brass in the right pan.
  const less = useReducedMotion();
  const here = !!trade && gates.known; // Until he knows who is calling, the customer's cards lie there, and he asks for them.

  const works = useRef<Works | null>(null);
  works.current ??= new Works(({ what, mg }) => {
    const hard = Math.min(1, 0.15 + Math.log10(1 + mg / 1000) / 4);
    if (what === "metal") tell("metal-set", 0, hard);
    if (what === "weight") tell("weight-set", mg, hard);
    if (what === "level") tell("beam-level", mg, 0.1);
    if (what === "over") tell("metal-over", 0, hard);
    const it = works.current!;
    setWeighs(it.lies("right"));
    setHeard((was) => ({ lies: was.lies || (what === "metal" && it.items.every((one) => one.side !== "left" || one.state === "lies")), level: was.level || what === "level", over: was.over || what === "over" }));
  });
  const come = useRef(new Spring(0, MATERIALS.wood));

  // Its box stands before the telephone and the tube, since it's nearer to us. The hall can come later than the first word of metal.
  useEffect(() => {
    const hall = document.querySelector<HTMLElement>(".hall");
    if (!hall) return;
    const box = Object.assign(document.createElement("div"), { className: "metal-box" });
    box.dataset.depth = "metal";
    const enter = () => {
      const tube = hall.querySelector('[data-depth="tube"]');
      if (!tube || box.previousElementSibling === tube) return;
      tube.after(box);
      setHost(box);
    };
    enter();
    const looks = new MutationObserver(enter);
    looks.observe(hall, { childList: true, subtree: true });
    return () => {
      looks.disconnect();
      box.remove();
    };
  }, []);
  // When they hang up it doesn't vanish: what lies there goes dark while the camera travels back.
  useLayoutEffect(() => () => {
    if (!host?.isConnected || isStillNow()) return;
    const last = host.cloneNode(true) as HTMLElement;
    host.after(last);
    last.getBoundingClientRect(); // Or it would begin where it ends.
    last.classList.add("leaves");
    setTimeout(() => last.remove(), 500);
  }, [host]);

  const phones = useRef(window.matchMedia(PHONES));
  useEffect(() => {
    const turned = () => setPlace(phones.current.matches ? PHONE : WIDE);
    phones.current.addEventListener("change", turned);
    return () => phones.current.removeEventListener("change", turned);
  }, []);

  // What ought to lie on it, from what the server has said and from nothing else.
  const weight = trade?.weight ? `${trade.metal} ${milligrams(trade.weight.grams)} ${trade.weight.unit}` : "";
  const priced = trade?.state === "priced", done = trade?.state === "done", refused = trade?.state === "refused";
  const truth = useMemo(() => {
    if (!trade?.metal || !trade.weight || refused) return { left: [], right: [], goes: "" as const };
    if (done) return { left: trade.buys ? [] : dollarsInThePan(trade.total), right: [], goes: trade.buys ? ("caller" as const) : ("banker" as const) };
    return { left: inTheLeftPan(trade.metal, trade.weight), right: priced ? inTheRightPan(milligrams(trade.weight.grams)) : [], goes: "" as const };
  }, [weight, priced, done, refused, trade?.buys]);

  const paint = useRef<ReturnType<typeof painter> | null>(null);
  const now = useRef(place);
  now.current = place;
  const mover = useRef({
    step(seconds: number) {
      const it = works.current!, turn = it.turn;
      const moves = [come.current.step(seconds, 0.001), it.step(seconds)].some(Boolean);
      paint.current?.(now.current);
      if (it.turn !== turn) drawn((n) => n + 1);
      return moves;
    },
    rest() {
      const it = works.current!, turn = it.turn;
      come.current.rest();
      it.rest();
      paint.current?.(now.current);
      if (it.turn !== turn) drawn((n) => n + 1);
    },
  });
  useEffect(() => {
    const it = works.current!;
    setHeard({ lies: false, level: false, over: false });
    if (here || !it.gone) it.want(truth); // What has gone over to somebody stays there until the balance goes.
    setWeighs(it.lies("right"));
    drawn((n) => n + 1);
  }, [truth]);
  // It comes, and goes when nobody speaks of metal any more. First one sees that the pan is empty.
  useEffect(() => {
    if (!host) return;
    host.classList.remove("leaves", "at-once");
    if (here) {
      come.current.target = 1;
      return setStays(true);
    }
    if (!stays) return;
    const quick = isStillNow() || busy;
    const goes = setTimeout(() => {
      host.classList.add("leaves");
      host.classList.toggle("at-once", quick);
      come.current.target = 0;
      move(mover.current);
    }, quick ? 0 : 700);
    const gone = setTimeout(() => {
      works.current!.want({ left: [], right: [], goes: "" });
      works.current!.rest();
      come.current.rest();
      setStays(false);
    }, isStillNow() ? 0 : quick ? 260 : 1250);
    return () => (clearTimeout(goes), clearTimeout(gone));
  }, [host, here, stays, busy]);
  useLayoutEffect(() => {
    if (!host) return;
    paint.current = painter(host, works.current!, come.current);
    paint.current(now.current);
    move(mover.current);
  });
  useEffect(() => void (still || less ? move(mover.current) : null), [still, less]);
  useEffect(() => () => stop(mover.current), []);

  const showing = here || stays;
  // The hall's own box for the counter moves a little with the cursor. This one goes along, as its foot does.
  useEffect(() => {
    const counter = host?.parentElement?.querySelector<HTMLElement>('[data-depth="counter"]');
    if (!host || !counter || !showing) return;
    const follow = () => {
      const matrix = counter.style.transform, [x, y] = now.current.foot;
      if (!matrix.startsWith("matrix(")) return void (host.style.transform = "");
      const [u, v] = project(matrix, [x, y]);
      host.style.transform = `translate3d(${(u - x).toFixed(2)}px, ${(v - y).toFixed(2)}px, 0)`;
    };
    follow();
    const looks = new MutationObserver(follow);
    looks.observe(counter, { attributes: true, attributeFilter: ["style"] });
    return () => looks.disconnect();
  }, [host, showing]);

  // On a phone the camera leans over the balance while metal is spoken of, and goes back afterwards.
  useEffect(() => {
    const hall = host?.closest<HTMLElement>(".hall"), picture = host?.closest<HTMLElement>(".hall-picture");
    if (!hall || !picture || !here) return;
    hall.dataset.metal = "";
    if (place === WIDE) return () => void delete hall.dataset.metal;
    let was = "";
    const there = setTimeout(() => (hall.dataset.metal = "there"), LEANS);
    const look = () => {
      const words = document.querySelector(".call-panel")?.getBoundingClientRect(), box = hall.getBoundingClientRect();
      const [, x, y, scale] = /translate\(([-\d.]+)px, ([-\d.]+)px\) scale\(([\d.]+)\)/.exec(picture.style.transform)?.map(Number) ?? [];
      if (!words || !scale) return;
      const beside = words.width < box.width * 0.9; // A phone on its side.
      const to = lean({ scale, x, y }, { width: beside ? words.left - box.left : box.width, height: beside ? box.height - 26 : words.top - box.top });
      const next = [`${to.x.toFixed(1)}px ${to.y.toFixed(1)}px`, to.scale.toFixed(4)];
      if (was === next.join()) return; // It hears of its own changes too.
      was = next.join();
      [picture.style.translate, picture.style.scale] = next;
      hall.style.setProperty("--metal-ends", `${(to.y + (y + 1080 * scale) * to.scale).toFixed(1)}px`);
      hall.style.setProperty("--lean", to.scale.toFixed(4));
    };
    look();
    const placed = new MutationObserver(look), sized = new ResizeObserver(look);
    placed.observe(picture, { attributes: true, attributeFilter: ["style"] });
    sized.observe(hall);
    const words = document.querySelector(".call-panel");
    if (words) sized.observe(words);
    return () => {
      clearTimeout(there);
      placed.disconnect();
      sized.disconnect();
      picture.style.translate = picture.style.scale = "";
      hall.style.removeProperty("--metal-ends");
      hall.style.removeProperty("--lean");
      delete hall.dataset.metal;
    };
  }, [host, here, place]);

  // The light of the great window: as for a transfer, but what they get for their metal lies in the pan, so it comes back to that.
  const sold = done && trade?.buys === false;
  const light = sold ? "dollars" : lightOf(gates);
  useEffect(() => {
    const suns = host?.parentElement?.querySelectorAll<HTMLElement>(".sun");
    if (!suns || !sold) return;
    suns.forEach((sun, i) => {
      sun.dataset.sold = ""; // Not a class: the hall writes those anew.
      sun.style.setProperty("--home", `${SUN[0].middle - SUN[i].middle}px`);
    });
    return () => suns.forEach((sun) => void delete sun.dataset.sold);
  }, [host, sold]);

  // Old notes lie there, so the line that says what is simulated says that too.
  const notes = here && ((priced || done) && trade.buys ? !!place.dollars && !done : sold);
  const hall = host?.closest<HTMLElement>(".hall");
  useEffect(() => {
    if (!hall || !notes) return;
    hall.dataset.notes = "";
    return () => void delete hall.dataset.notes;
  }, [hall, notes]);

  const works_ = works.current;
  const shown: Shown = { works: works_, items: works_.items, place, paid: trade?.buys && (priced || done) ? { sum: trade.total, gone: done } : null };
  const news = here ? inWords(desk, heard) : "";
  const price = trade?.price ?? (desk.price && desk.price.metal === trade?.metal ? desk.price : null);
  const brass = weighs ? inGrams(weighs) : "";
  const last = useRef<(typeof SUN)[number]>(SUN[0]);
  last.current = SUN.find((one) => one.light === light) ?? last.current;

  return (
    <>
      <p className="sr-only" aria-live="polite">{news}</p>
      {hall && notes ? createPortal(
        <p className="simulated with-notes m-simulated">
          <span className="wide-only">Simulated money and metal. Historic notes, shown for the currency, not their value.</span>
          <span className="narrow-only">Simulated, old notes for show</span>
        </p>,
        hall,
      ) : null}
      {host && showing ? createPortal(
        <>
          <Counter shown={shown} />
          {SUN.map((one) => {
            const [left, top, width, height] = one.at, away = last.current.middle - one.middle, mask = `url(${one.file})`;
            return (
              <div key={one.light} className={`m-sun${light === one.light ? " here" : ""}`} style={{ left, top, width, height, maskImage: mask, WebkitMaskImage: mask, transform: `translateX(${away}px)` }}>
                <div className="m-behind" style={{ left: -left, top: -top, transform: `translateX(${-away}px)` }}><Counter sun="-sun" shown={shown} /></div>
              </div>
            );
          })}
          {here && price && place.rate && state !== "expired" && !refused ? (
            <p className={`stone-rate m-rate${light === "rate" ? " lit" : ""}${done ? " done" : ""}`} style={{ left: place.rate[0], top: place.rate[1], fontSize: Math.min(41, 697 / (10 + money(price.usd).length)) }}>
              {A_UNIT[price.a].replace(/^a (troy )?/, "1 ")} <i>=</i> {money(price.usd)}
            </p>
          ) : null}
          {here && trade.weight && trade.metal ? (
            <div className="m-names" style={{ top: place.names }}>
              <span className="m-left" style={{ left: place.left ?? place.foot[0] + (LEFT[0] - FOOT[0]) * place.size }}>{refused || done ? (sold && heard.over ? `${money(trade.total)} for you` : "") : `${trade.weight.said} of ${trade.metal}`}</span>
              <span style={{ left: place.foot[0] + (RIGHT[0] - FOOT[0]) * place.size }}>{brass}</span>
              {heard.over && done && !sold ? <span className="m-yours" style={{ left: place.caller[0], top: place.caller[1] + 40 - place.names }}>{place.dollars ? `${trade.weight.said} of ${trade.metal}, yours` : "yours"}</span> : null}
            </div>
          ) : null}
        </>,
        host,
      ) : null}
    </>
  );
}

