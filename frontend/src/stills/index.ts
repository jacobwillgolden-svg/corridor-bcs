import type { StillFiles } from "../ui/Scene";
import cubePhone from "./cube-phone.avif";
import cubePhoneWebp from "./cube-phone.webp";
import cubeWide from "./cube-wide.avif";
import cubeWideWebp from "./cube-wide.webp";
import globePhone from "./globe-phone.avif";
import globePhoneWebp from "./globe-phone.webp";
import globeWide from "./globe-wide.avif";
import globeWideWebp from "./globe-wide.webp";

/** The scenes as photographs. tools/stills.mjs takes them again when a scene has changed. */
export const CUBE: StillFiles = { phone: [cubePhone, cubePhoneWebp], wide: [cubeWide, cubeWideWebp] };
export const GLOBE: StillFiles = { phone: [globePhone, globePhoneWebp], wide: [globeWide, globeWideWebp] };
