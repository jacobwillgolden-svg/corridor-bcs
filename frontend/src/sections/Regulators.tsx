import { useState } from "react";
import { countryFromName } from "../countries";
import { CHECKED, GROUPS, PLACES, type Place } from "../regulators";
import { usePhone, useReveal } from "../ui/motion";

const ISRAEL = PLACES.find((place) => place.iso === "ISR") ?? PLACES[0];

function Details({ place }: { place: Place }) {
  const phone = usePhone();
  const [open, setOpen] = useState(false);
  return (
    <article className="regulator" key={place.iso}>
      <h3>{place.place}</h3>
      <ul className="bodies">
        {place.bodies.map((body) => <li key={body}>{body}</li>)}
      </ul>
      {phone ? (
        <button type="button" className="more" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Hide the details" : "What each one does"}
        </button>
      ) : null}
      <ul className="facts" hidden={phone && !open}>
        {place.facts.map((fact) => (
          <li key={fact.text}>
            {fact.text}{" "}
            <a href={fact.source} target="_blank" rel="noreferrer">
              Source<span className="sr-only"> for this, in a new tab</span>
            </a>
          </li>
        ))}
      </ul>
      <p className="regulator-note">
        {place.iso === "USA"
          ? "Every transfer in this demo starts here."
          : countryFromName(place.place)
            ? "The demo sends here."
            : "The demo doesn't send here."}{" "}
        Checked {CHECKED}.
      </p>
    </article>
  );
}

/** Who regulates payments, on a slip like the one in the call. */
export function Regulators() {
  const [place, setPlace] = useState<Place>(ISRAEL);
  const head = useReveal<HTMLDivElement>();

  return (
    <section className="band regulators" id="regulators" aria-labelledby="regulators-heading">
      <div>
        <div className={`section-head reveal${head.seen ? " in" : ""}`} ref={head.ref}>
          <p className="section-tag">Who makes the rules</p>
          <h2 id="regulators-heading">Every country has its own regulator</h2>
          <p className="lede">Pick a country to see who regulates payments there.</p>
        </div>
        <label className="country-select">
          Country
          <select value={place.iso} onChange={(event) => setPlace(PLACES.find((one) => one.iso === event.target.value) ?? ISRAEL)}>
            {GROUPS.map(({ name, places }) => (
              <optgroup key={name} label={name}>
                {places.map((one) => <option key={one.iso} value={one.iso}>{one.place}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <div className="country-groups">
          {GROUPS.map(({ name, places }) => (
            <div key={name} className="country-group" role="group" aria-label={name}>
              {name === "Israel" ? null : <p>{name}</p>}
              <div>
                {places.map((one) => (
                  <button key={one.iso} type="button" aria-pressed={place.iso === one.iso} onClick={() => setPlace(one)}>
                    {one.place}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="regulator-slot" aria-live="polite">
        <Details place={place} />
      </div>
    </section>
  );
}
