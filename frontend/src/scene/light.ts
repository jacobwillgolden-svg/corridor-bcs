import { useEffect, useState } from "react";

const BEEN_HERE = "been in the hall";

/** The light comes up once the hall's picture is here (arrive.css). Gives the class names for it. The browser remembers a visitor's first time, and nothing else. */
export function useLight(here: boolean): string {
  const [light, setLight] = useState("");
  useEffect(() => {
    if (!here) return;
    let again = false;
    try {
      again = !!localStorage.getItem(BEEN_HERE);
      localStorage.setItem(BEEN_HERE, "1");
    } catch {
      // Some browsers let a page keep nothing.
    }
    setLight(again ? " lit again" : " lit");
  }, [here]);
  return light;
}
