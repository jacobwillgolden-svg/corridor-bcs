/** The old money on the counter: which notes make a sum, and which one lies there for the other country. Where the pictures come from and
 *  what may be shown of them: design/notes.md. */
import type { Country } from "../countries.ts";

type At = [left: number, top: number, width: number, height: number];
export type Note = { file: string; name: string; at: At };

/** Backs of United States notes, from the largest down. */
export const DOLLARS: { worth: number; year: number; file: string; at: At }[] = [
  { worth: 1000, year: 1890, file: "usd-1000-1890-back", at: [841, 769, 336, 127] },
  { worth: 500, year: 1869, file: "usd-500-1869-back", at: [841, 770, 336, 124] },
  { worth: 100, year: 1890, file: "usd-100-1890-back", at: [841, 768, 336, 129] },
  { worth: 50, year: 1918, file: "usd-50-1918-back", at: [841, 768, 336, 129] },
  { worth: 20, year: 1890, file: "usd-20-1890-back", at: [841, 768, 336, 129] },
  { worth: 10, year: 1890, file: "usd-10-1890-back", at: [841, 768, 336, 129] },
  { worth: 1, year: 1890, file: "usd-1-1890-back", at: [841, 768, 336, 129] },
];

export const OTHERS: Partial<Record<Country, Note>> = {
  Argentina: { file: "ars-200pesos-1895-front", name: "200 pesos, 1895", at: [1448, 749, 336, 95] },
  Australia: { file: "aud-1pound-1918-back", name: "1 pound, 1918", at: [1448, 749, 336, 95] },
  Brazil: { file: "brl-1000milreis-1923-back", name: "1,000 mil-réis, 1923", at: [1449, 753, 332, 86] },
  Canada: { file: "cad-5dollars-1859-front", name: "5 dollars, 1859", at: [1449, 754, 331, 84] },
  Colombia: { file: "cop-100-1900-front", name: "100 pesos, 1900", at: [1463, 744, 303, 107] },
  France: { file: "eur-france-1000francs-1926-front", name: "1,000 francs, 1926", at: [1447, 746, 339, 102] },
  Germany: { file: "eur-germany-100mark-1920-back", name: "100 mark, 1920", at: [1468, 744, 294, 103] },
  India: { file: "inr-10rupees-1910-front", name: "10 rupees, 1910", at: [1454, 745, 323, 102] },
  Indonesia: { file: "idr-100rupiah-1947-back", name: "100 rupiah, 1947", at: [1448, 750, 336, 93] },
  Japan: { file: "jpy-100mon-1868-front", name: "100 mon, 1868", at: [1452, 765, 307, 58] },
  Philippines: { file: "php-1peso-1924-front", name: "1 peso, 1924", at: [1449, 754, 331, 84] },
  Poland: { file: "pln-100zlotych-1932-front", name: "100 zlotych, 1932", at: [1447, 745, 341, 104] },
  Switzerland: { file: "chf-100-2nd-series-front", name: "100 francs, 1947", at: [1462, 744, 307, 104] },
  Ukraine: { file: "uah-100hryvnia-1918-front", name: "100 hryvnia, 1918", at: [1467, 744, 297, 103] },
  "United Kingdom": { file: "gbp-20pounds-1838-front", name: "20 pounds, 1838", at: [1457, 744, 318, 104] },
};

/** Where our own paper lies for a country without a note: its corners, clockwise from the top left. */
export const PAPER: [number, number][] = [[1463, 745], [1705, 759], [1764, 841], [1486, 822]];

/** How far each of the notes under the top one lies from its place, from the lowest up. Up to three fan out wide, more of them closer. */
const WIDE = [[-65, -31], [-32, -17]];
const CLOSE = [[-65, -31], [-57, -28], [-49, -24], [-41, -20], [-33, -17], [-25, -13], [-17, -9], [-8, -4]];
const MOST = CLOSE.length + 1;

/** Dollar notes that never add up to more than the sum, the smallest at the bottom of the fan. What notes can't show, 99 cents or a tenth
 *  note, stands on the slip only. */
export function fan(sum: number): { file: string; worth: number; at: At }[] {
  const notes: typeof DOLLARS = [];
  let left = sum;
  for (const note of DOLLARS) {
    for (; left >= note.worth && notes.length < MOST; left -= note.worth) notes.push(note);
  }
  const under = notes.length > 3 ? CLOSE : WIDE;
  return notes.reverse().map(({ file, worth, at }, i) => {
    const [x, y] = under[under.length - (notes.length - 1) + i] ?? [0, 0];
    return { file, worth, at: [at[0] + x, at[1] + y, at[2], at[3]] };
  });
}

/** Beside the balance, at the right of the counter: the largest single note that isn't worth more than the coin. For less than a dollar none. */
export const beside = (sum: number): (typeof DOLLARS)[number] | undefined => DOLLARS.find((note) => note.worth <= sum);

/** "Dollars, 1890 and 1869": the years of the notes in the fan. */
export function dollarName(notes: { file: string }[]): string {
  const years = [...new Set(notes.map(({ file }) => DOLLARS.find((note) => note.file === file)!.year))].sort((a, b) => b - a);
  return years.length ? `Dollars, ${years.length > 1 ? `${years.slice(0, -1).join(", ")} and ${years.at(-1)}` : years[0]}` : "";
}
