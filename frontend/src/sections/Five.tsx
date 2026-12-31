import { useEffect, useRef, useState } from "react";
import type { Cube } from "../cube/scene";
import { CUBE } from "../stills";
import { useNear } from "../ui/motion";
import { Scene, Still } from "../ui/Scene";
import { useWay } from "./way";

/** Where the walk past the five shutters leads: a cube of printed blocks, which closes as the fifth check holds, and its light runs through
 *  the joints. three.js is fetched only when it comes near. Its picture stands there with less motion, on a poor line, without WebGL and
 *  where the device is too slow for it. */
export function Five({ still }: { still: boolean }) {
  const { ref, near } = useNear<HTMLDivElement>("700px");
  const cube = useRef<Cube | null>(null);
  const way = useRef(0);
  const [tired, setTired] = useState(false); // It was too much for this device.
  useEffect(() => {
    const element = ref.current, stop = () => setTired(true);
    element?.addEventListener("tired", stop);
    return () => element?.removeEventListener("tired", stop);
  }, [ref]);
  useWay(
    ref,
    // From where its upper edge comes into the window until it stands in the middle of it.
    ({ top, height }) => Math.min(1, Math.max(0, (window.innerHeight * 0.92 - top) / (window.innerHeight * 0.92 - (window.innerHeight - height) * 0.5 - 24))),
    (at) => cube.current?.progress((way.current = at)),
    still,
  );
  return (
    <div className="five" ref={ref}>
      {still || tired ? (
        <div className="scene five-scene" aria-hidden="true">{near ? <Still files={CUBE} /> : null}</div>
      ) : (
        <Scene
          still={CUBE}
          scene={() => import("../cube/scene").then((found) => found.createCube)}
          near={near}
          className="five-scene"
          onScene={(scene) => (cube.current = scene)?.progress(way.current)}
        />
      )}
      <div className="five-words">
        <h3>All five are true. Now our code sends it.</h3>
        <p>The model could only ask.</p>
      </div>
    </div>
  );
}
