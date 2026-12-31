import light from "./light.json";

/** The light between the blocks, at the end of the page and in the cube: one setting, light.json. After a change of it the pictures have to be
 *  made again, with tools/bridge_pictures.py. `core` is its brightest, `glow` what it gives to the things around it, from 0 to 1. In the cube, as
 *  light is added up (linear): a face is `bright` at the joint and `deep` further off, and what is left of white light there is `drowns`. */
const LIGHTS = {
  amber: { core: [1, 0.94, 0.84], glow: [1, 0.62, 0.22], bright: [1, 0.6, 0.17], deep: [0.72, 0.2, 0], drowns: [0.8, 0.4, 0.12] },
  green: { core: [0.95, 1, 0.92], glow: [0.4, 0.8, 0.52], bright: [0.62, 1, 0.62], deep: [0.03, 0.27, 0.09], drowns: [0.3, 0.62, 0.4] },
};
export const LIGHT = LIGHTS[light.glow as keyof typeof LIGHTS];
/** For CSS: "255 158 56". */
export const css = (color: number[]) => color.map((one) => Math.round(one * 255)).join(" ");
