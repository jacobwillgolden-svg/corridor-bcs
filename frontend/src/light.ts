import light from "./light.json";

/** The light between the blocks, at the end of the page and in the cube: one setting, light.json. After a change of it the pictures have to be
 *  made again, with tools/bridge_pictures.py. `core` is its brightest, `glow` what it gives to the things around it, from 0 to 1. */
const LIGHTS = {
  amber: { core: [1, 0.94, 0.84], glow: [1, 0.62, 0.22] },
  green: { core: [0.9, 0.98, 0.86], glow: [0.4, 0.8, 0.52] },
};
export const LIGHT = LIGHTS[light.glow as keyof typeof LIGHTS];
/** For CSS: "255 158 56". */
export const css = (color: number[]) => color.map((one) => Math.round(one * 255)).join(" ");
