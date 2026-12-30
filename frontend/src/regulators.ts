import data from "./regulators.json" with { type: "json" };

export type Place = {
  iso: string;
  place: string;
  group: string;
  bodies: string[];
  facts: { text: string; source: string }[];
};

export const CHECKED = "19 December 2026";
export const PLACES = data as Place[];
export const GROUPS = [...new Set(PLACES.map((place) => place.group))].map((name) => ({
  name,
  places: PLACES.filter((place) => place.group === name),
}));
