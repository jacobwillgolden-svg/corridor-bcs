/** The hall's pendulum clocks: the real time where the dollars start and in four places they go to. Two of these dials never look alike,
 *  in summer or in winter, which New York and Bogotá do for months. */
export const CLOCKS = [
  { key: "new-york", city: "New York", zone: "America/New_York" },
  { key: "sao-paulo", city: "São Paulo", zone: "America/Sao_Paulo" },
  { key: "london", city: "London", zone: "Europe/London" },
  { key: "mumbai", city: "Mumbai", zone: "Asia/Kolkata" },
  { key: "sydney", city: "Sydney", zone: "Australia/Sydney" },
] as const;

/** How far the hands have turned from twelve, in degrees. Null where the browser doesn't know the zone: better no hands than a wrong time. */
export function hands(zone: string, now: Date): { hour: number; minute: number } | null {
  try {
    const parts = new Intl.DateTimeFormat("en-GB", { timeZone: zone, hour: "numeric", minute: "numeric", hourCycle: "h23" }).formatToParts(now);
    const [hour, minute] = ["hour", "minute"].map((type) => Number(parts.find((part) => part.type === type)?.value));
    if (Number.isNaN(hour + minute)) return null;
    return { hour: (hour % 12) * 30 + minute / 2, minute: minute * 6 };
  } catch {
    return null;
  }
}

/** Milliseconds until the hands move on. Every zone's minute begins at the same moment. */
export const untilNextMinute = (now: Date) => 60_000 - (now.getTime() % 60_000);

export type Point = readonly [x: number, y: number];

/** Lays a flat dial, 100 to its edge and its centre at 0, onto the wall: where its centre, its twelve and its three lie in the picture. */
export function onTheWall(centre: Point, twelve: Point, three: Point): string {
  const across = [(three[0] - centre[0]) / 100, (three[1] - centre[1]) / 100];
  const down = [(centre[0] - twelve[0]) / 100, (centre[1] - twelve[1]) / 100];
  return `matrix(${[...across, ...down, ...centre].map((n) => Number(n.toFixed(4))).join(", ")})`;
}
