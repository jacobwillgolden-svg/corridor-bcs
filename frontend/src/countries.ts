/** Where the desk sends dollars, and what the money there is called, as in backend/app/seed.py. */
export const CURRENCIES = {
  Panama: "balboas", Colombia: "pesos", Nigeria: "naira", India: "rupees", Argentina: "pesos", Australia: "dollars", Bhutan: "ngultrum",
  Brazil: "reais", Canada: "dollars", France: "euros", Georgia: "lari", Germany: "euros", Indonesia: "rupiah", Israel: "shekels", Japan: "yen",
  Pakistan: "rupees", Philippines: "pesos", Poland: "zloty", Rwanda: "francs", Singapore: "dollars", "South Africa": "rand",
  "South Korea": "won", Switzerland: "francs", Turkey: "lira", Ukraine: "hryvnias", "United Kingdom": "pounds", Vietnam: "dong",
};
export type Country = keyof typeof CURRENCIES;

export const countryFromName = (name: string): Country | null => (Object.hasOwn(CURRENCIES, name) ? (name as Country) : null);
