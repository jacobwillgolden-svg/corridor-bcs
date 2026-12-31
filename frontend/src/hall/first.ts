import type { StillFiles } from "../ui/Scene";
import firstPhone from "./pictures/first-phone.avif";
import firstPhoneWebp from "./pictures/first-phone.webp";
import firstPhoneLarge from "./pictures/first-phone-large.avif";
import firstWide from "./pictures/first-wide.avif";
import firstWideWebp from "./pictures/first-wide.webp";
import firstWideLarge from "./pictures/first-wide-large.avif";

/** The first screen's picture of the hall. It fills the window, so on a high phone it's wider than the phone. */
export const FIRST: StillFiles = {
  phone: [firstPhone, firstPhoneWebp],
  wide: [firstWide, firstWideWebp],
  sharp: {
    phone: { avif: firstPhoneLarge, widths: [720, 1290], sizes: "max(100vw, 58.8svh)" }, // 720 by 1226.
    wide: { avif: firstWideLarge, widths: [1760, 2880], sizes: "max(100vw, 177.8svh)" },
  },
};
