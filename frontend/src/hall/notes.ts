/** The old money on the counter: which notes make a sum, and which one lies there for the other country. Where the pictures come from and
 *  what may be shown of them: design/notes.md. */
import type { Country } from "../countries.ts";

type At = [left: number, top: number, width: number, height: number];
export type Note = { file: string; name: string; at: At };

/** Backs of United States notes, from the largest down. Nothing above a hundred: nobody knows those today. */
export const DOLLARS: { worth: number; year: number; file: string; at: At }[] = [
  { worth: 100, year: 1890, file: "usd-100-1890-back", at: [841, 768, 336, 129] },
  { worth: 50, year: 1918, file: "usd-50-1918-back", at: [841, 768, 336, 129] },
  { worth: 20, year: 1890, file: "usd-20-1890-back", at: [841, 768, 336, 129] },
  { worth: 10, year: 1890, file: "usd-10-1890-back", at: [841, 768, 336, 129] },
  { worth: 1, year: 1890, file: "usd-1-1890-back", at: [841, 768, 336, 129] },
];

/** Hundreds with a paper band round them and three loose ones on top, as thick as so many notes are. */
export const BUNDLES: { many: number; file: string; at: At }[] = [
  { many: 10, file: "usd-100-bundle-10", at: [821, 748, 389, 168] },
  { many: 25, file: "usd-100-bundle-25", at: [814, 744, 397, 186] },
  { many: 50, file: "usd-100-bundle-50", at: [806, 738, 408, 217] },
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

/** The same places in front of the cash register, a little to the left. */
export const IN_FRONT: Record<string, At> = Object.fromEntries([...DOLLARS, ...BUNDLES].map(({ file, at: [left, top, width, height] }) => [file, [left - 96, top + 50, width, height]]));

/** Which picture of the open drawer holds exactly this sum, if there is one: one note, a few hundreds or a bundle of them. */
export function inDrawer(sum: number): string {
  if (sum >= 1000) return sum % 100 ? "" : "bundle";
  return { 300: "three", 250: "two-fifty", 200: "two", 100: "100", 50: "50", 20: "20", 10: "10", 1: "1" }[sum] ?? "";
}

/** How many of each note make the sum. Cents stay over. */
function change(sum: number): { note: (typeof DOLLARS)[number]; many: number }[] {
  let left = Math.floor(sum + 1e-6);
  return DOLLARS.map((note) => {
    const many = Math.floor(left / note.worth);
    left -= many * note.worth;
    return { note, many };
  }).filter(({ many }) => many > 0);
}

const LOOSE = 3; // So many of one kind lie loose, each with its number in sight. More of them are a stack, and the words count it.
const STACK = 7;
const BANDED = 8; // From so many hundreds on they're a bundle.
const HORIZON = 655; // From a note's place up to where the counter would end. What lies further back is smaller by as much.

/** The dollar notes that make a sum, from the lowest up: the hundreds in front, the small ones behind them. At most `room` px upwards, and
 *  `aside` times as far to the left. */
export function fan(sum: number, room = 92, places?: Record<string, At>, aside = 0.55): { file: string; worth: number; at: At }[] {
  const piles = change(sum).reverse().flatMap(({ note, many }) => (many > LOOSE ? [{ note, many: Math.min(many, STACK) }] : Array.from({ length: many }, () => ({ note, many: 1 }))));
  const step = Math.min(room / 2, room / Math.max(1, piles.length - 1));
  const hundreds = Math.floor(sum / 100 + 1e-6);
  return piles.flatMap(({ note: { file, worth, at }, many }, pile) => {
    if (worth === 100 && hundreds >= BANDED) {
      const { file, at } = BUNDLES.reduce((best, one) => (Math.abs(one.many - hundreds) < Math.abs(best.many - hundreds) ? one : best));
      return [{ file, worth, at: places?.[file] ?? at }]; // The largest, so it lies in front.
    }
    const back = (piles.length - 1 - pile) * step, size = 1 - back / HORIZON;
    const [left, top, width, height] = places?.[file] ?? at;
    return Array.from({ length: many }, (_, i) => ({
      file, worth,
      at: [left - back * aside + (many > 1 ? ((i * 5) % 7) - 3 : 0), top + height * (1 - size) - back - i * 2.4, width * size, height * size].map((x) => Math.round(x * 10) / 10) as unknown as At,
    }));
  });
}

/** "12 × $100, 2 × $20, 50¢": the same notes counted, so that a stack can be added up. */
export function counted(sum: number): string {
  const cents = Math.round((sum - Math.floor(sum + 1e-6)) * 100);
  return [...change(sum).map(({ note, many }) => `${many > 1 ? `${many.toLocaleString("en-US")} × ` : ""}$${note.worth}`), ...(cents > 0 ? [`${cents}¢`] : [])].join(", ");
}

/** "Dollars, 1918 and 1890": the years of the notes. */
export function dollarName(notes: { file: string }[]): string {
  const years = [...new Set(notes.map(({ file }) => DOLLARS.find((note) => file.startsWith(`usd-${note.worth}-`))!.year))].sort((a, b) => b - a);
  return years.length ? `Dollars, ${years.length > 1 ? `${years.slice(0, -1).join(", ")} and ${years.at(-1)}` : years[0]}` : "";
}
