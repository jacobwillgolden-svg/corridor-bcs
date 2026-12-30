import type { StillFiles } from "../ui/Scene";
import darkPhone from "./pictures/dark-phone.avif";
import darkPhoneWebp from "./pictures/dark-phone.webp";
import darkWide from "./pictures/dark-wide.avif";
import darkWideWebp from "./pictures/dark-wide.webp";
import firstPhone from "./pictures/first-phone.avif";
import firstPhoneWebp from "./pictures/first-phone.webp";
import firstWide from "./pictures/first-wide.avif";
import firstWideWebp from "./pictures/first-wide.webp";
import litPhone from "./pictures/lit-phone.avif";
import litPhoneWebp from "./pictures/lit-phone.webp";
import litWide from "./pictures/lit-wide.avif";
import litWideWebp from "./pictures/lit-wide.webp";
import sunDollars from "./pictures/sun-dollars.webp?no-inline";
import sunPesos from "./pictures/sun-pesos.webp?no-inline";
import sunRate from "./pictures/sun-rate.webp?no-inline";
import type { Light } from "./gates";

/** The hall, as tools/hall_pictures.py makes it. The first picture is on the first screen. The others come for the call: the counter
 *  in shadow, and the same counter in the sun, which is seen only where the light of the window falls. */
export const FIRST: StillFiles = { phone: [firstPhone, firstPhoneWebp], wide: [firstWide, firstWideWebp] };
export const DARK: StillFiles = { phone: [darkPhone, darkPhoneWebp], wide: [darkWide, darkWideWebp] };
export const LIT: StillFiles = { phone: [litPhone, litPhoneWebp], wide: [litWide, litWideWebp] };
export const LIT_TOP = 604; // Only the counter gets the sun.

/** The window's shape on the counter, at the three places where it rests. It slants more to the right, so each has its own.
 *  `at`: left, top, width and height in the picture. `middle`: from left to right, half-way down the counter. */
export const SUN: { light: Light; file: string; at: [number, number, number, number]; middle: number }[] = [
  { light: "dollars", file: sunDollars, at: [691, 649, 534, 416], middle: 961 },
  { light: "rate", file: sunRate, at: [1065, 649, 536, 416], middle: 1315 },
  { light: "other", file: sunPesos, at: [1316, 649, 604, 416], middle: 1660 },
];
