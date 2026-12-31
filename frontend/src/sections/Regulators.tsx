import { useState } from "react";
import { countryFromName } from "../countries";
import { CHECKED, PLACES, type Place } from "../regulators";
import { usePhone, useReveal } from "../ui/motion";
import { curly } from "./curly";
import "./drawers.css";
import { LibraryGlobe } from "./LibraryGlobe";

/** As in a card index, from A to Z. */
const DRAWERS = [...PLACES].sort((a, b) => a.place.localeCompare(b.place, "en"));
const SENDS_TO = PLACES.filter(({ place }) => countryFromName(place)).length;

function Card({ place }: { place: Place }) {
  const facts = (
    <ul className="facts">
      {place.facts.map((fact) => (
        <li key={fact.text}>
          {curly(fact.text)}{" "}
          <a href={fact.source} target="_blank" rel="noreferrer">
            Source<span className="sr-only"> for this, in a new tab</span>
          </a>
        </li>
      ))}
    </ul>
  );
  return (
    <article className="index-card" key={place.iso}>
      <div>
        <h3>{place.place}</h3>
        <ul className="bodies">
          {place.bodies.map((body) => <li key={body}>{curly(body)}</li>)}
        </ul>
        <p className="card-note">
          {place.iso === "USA" ? "Every transfer in this demo starts here." : countryFromName(place.place) ? "The demo sends here." : "The demo doesn’t send here."}
        </p>
      </div>
      {usePhone() ? (
        <details>
          <summary>What {place.bodies.length > 1 ? "each one does" : "it does"}</summary>
          {facts}
        </details>
      ) : facts}
    </article>
  );
}

/** A wall of drawers, one for each country. The one that is picked slides out, and its card lies in front of it. A phone has one large drawer,
 *  with the list in its label. */
export function Regulators({ still }: { still: boolean }) {
  const [iso, setIso] = useState("ISR");
  const { ref, seen } = useReveal<HTMLDivElement>(0.3);
  const place = PLACES.find((one) => one.iso === iso) ?? PLACES[0];

  return (
    <section className="drawers" id="regulators" aria-labelledby="regulators-heading">
      <div className="room drawers-head">
        <h2 id="regulators-heading">Every country has its own regulator</h2>
        <p className="room-lead">
          {PLACES.length} drawers, one for each place, with who watches over payments there. The teller sends to the {SENDS_TO} that have a brass
          knob. Checked on {CHECKED}. This is information, not legal advice.
        </p>
        <LibraryGlobe iso={iso} still={still} onPick={setIso} />
      </div>

      <div className={`cabinet${seen ? " seen" : ""}`} ref={ref}>
        <fieldset className="drawer-wall">
          <legend className="sr-only">Country</legend>
          {DRAWERS.map((one) => (
            <label key={one.iso} className={`drawer${countryFromName(one.place) ? " knob" : ""}`}>
              <input type="radio" name="country" value={one.iso} checked={one.iso === iso} onChange={() => setIso(one.iso)} />
              <span className="drawer-front">
                <span className="drawer-label">{one.place}</span>
              </span>
            </label>
          ))}
        </fieldset>
        <label className="one-drawer">
          <span className="sr-only">Country</span>
          <select value={iso} onChange={(event) => setIso(event.target.value)}>
            {DRAWERS.map((one) => <option key={one.iso} value={one.iso}>{one.place}</option>)}
          </select>
        </label>
        <div className="card-place" aria-live="polite">
          <Card key={iso} place={place} />
        </div>
      </div>
    </section>
  );
}
