import type { StillFiles } from "../ui/Scene";
import cubePhone from "./cube-phone.avif";
import cubePhoneWebp from "./cube-phone.webp";
import cubeWide from "./cube-wide.avif";
import cubeWideWebp from "./cube-wide.webp";

/** The scene as a picture, made by tools/stills.py. */
export const CUBE: StillFiles = { phone: [cubePhone, cubePhoneWebp], wide: [cubeWide, cubeWideWebp] };
