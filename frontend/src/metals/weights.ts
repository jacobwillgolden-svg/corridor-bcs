/** The banker's brass weights, and what gold and silver look like at a weight. Everything is counted in whole milligrams, so what lies in the right pan
 *  adds up to what was said, and not nearly. Which picture belongs to which piece: manifest.json. */

export type Metal = "gold" | "silver";
export type Unit = "gram" | "kilogram" | "troy_ounce";
export type Weight = { grams: number; amount: number; unit: Unit; said: string };

export const milligrams = (grams: number) => Math.round(grams * 1000);

/** One set in its wooden box: 5, 2, 2 and 1 of each size. Below a gram they are small plates with a corner to hold them by. */
export const SET = [1_000_000, 500_000, 200_000, 200_000, 100_000, 50_000, 20_000, 20_000, 10_000, 5_000, 2_000, 2_000, 1_000, 500, 200, 200, 100, 50, 20, 20, 10, 5, 2, 2, 1];
/** The most this balance carries. What is heavier isn't put on it (nor traded: the limits are far below). */
export const CARRIES = SET.slice(0, 13).reduce((all, one) => all + one, 999);

/** Which weights go into the pan, the heaviest first, as a banker does it. None for nothing, and for more than it carries. */
export function brass(mg: number): number[] {
  if (mg <= 0 || mg > CARRIES) return [];
  let left = mg;
  return SET.filter((one) => one <= left && ((left -= one), true));
}

const OUNCE = 31_103.4768;
/** A piece of metal: its picture, what it weighs, and for grains how much larger or smaller the picture has to be for that weight. */
export type Lump = { name: string; mg: number; size: number };

const HEAPS = [200, 500, 1000, 2000, 3000, 4000, 5000];
export const GRAINS = 5_000; // Up to this it's grains.

function grains(metal: Metal, mg: number): Lump[] {
  if (mg < 1) return [];
  const near = HEAPS.reduce((best, one) => (Math.abs(Math.log(one / mg)) < Math.abs(Math.log(best / mg)) ? one : best));
  return [{ name: `${metal}-grains-${String(near / 1000).replace(".", "_")}g`, mg, size: Math.max(0.55, Math.cbrt(mg / near)) }];
}

/** Up to 5 g grains. Up to 50 g small bars, said in ounces up to one of them a round. More: several, and for silver by the pound poured bars. Whatever no
 *  piece has the stamp for lies beside them as grains, so no stamp ever says more than the truth. */
export function pieces(metal: Metal, { grams, unit }: Pick<Weight, "grams" | "unit">): Lump[] {
  const whole = milligrams(grams);
  if (whole <= 0 || whole > CARRIES) return [];
  if (whole <= GRAINS) return grains(metal, whole);
  const kinds: [string, number][] = unit === "troy_ounce"
    ? [["loaf-10oz", 10], ["round-1oz", 1], ["round-1-2oz", 0.5], ["round-1-4oz", 0.25], ["round-1-10oz", 0.1]].map(([name, ounces]) => [name as string, (ounces as number) * OUNCE])
    : [100, 50, 20, 10, 5].map((one) => [`bar-${one}g`, one * 1000]);
  const lumps: Lump[] = [];
  let left = whole;
  for (const [name, mg] of kinds) {
    for (; left >= mg - 0.6; left -= mg) lumps.push({ name: `${metal}-${name}`, mg, size: 1 }); // What came over the wire is rounded to a milligram.
  }
  if (left >= 1) lumps.push(...grains(metal, Math.round(left)));
  lumps[0].mg += whole - lumps.reduce((sum, one) => sum + one.mg, 0); // An ounce isn't a whole number of milligrams, and the beam would feel it.
  return lumps;
}

/** "10 g" and "7.776 g": no zeros that say nothing. */
export const inGrams = (mg: number) => `${(mg / 1000).toLocaleString("en-US", { maximumFractionDigits: 3 })} g`;

/** Dollar notes for a sum, the largest first. There is nothing above a hundred, and cents stand on the slip. */
export function dollarNotes(sum: number): number[] {
  const notes: number[] = [];
  let left = Math.floor(sum + 0.004);
  for (const one of [100, 50, 20, 10, 1]) for (; left >= one; left -= one) notes.push(one);
  return notes;
}
