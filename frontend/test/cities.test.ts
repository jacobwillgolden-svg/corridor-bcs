import assert from "node:assert/strict";
import test from "node:test";
import { CURRENCIES } from "../src/countries.ts";
import { CLOCKS, hands, onTheWall, untilNextMinute } from "../src/hall/cities.ts";

const at = (zone: string, time: string) => hands(zone, new Date(time));

test("the hands show the real time in each city, in winter and in summer", () => {
  assert.deepEqual(at("America/New_York", "2026-12-30T17:00:00Z"), { hour: 0, minute: 0 });
  assert.deepEqual(at("America/New_York", "2027-07-01T16:00:00Z"), { hour: 0, minute: 0 });
  assert.deepEqual(at("Europe/London", "2026-12-30T15:00:00Z"), { hour: 90, minute: 0 });
  assert.deepEqual(at("Europe/London", "2027-07-01T14:00:00Z"), { hour: 90, minute: 0 });
  assert.deepEqual(at("Asia/Kolkata", "2026-12-30T00:30:00Z"), { hour: 180, minute: 0 });
  assert.deepEqual(at("Australia/Sydney", "2026-12-30T16:15:00Z"), { hour: 97.5, minute: 90 });
});

test("the hour hand goes on between the hours, and midnight is at the top", () => {
  assert.deepEqual(at("Europe/London", "2026-12-30T00:00:00Z"), { hour: 0, minute: 0 });
  assert.deepEqual(at("Europe/London", "2026-12-30T23:59:00Z"), { hour: 359.5, minute: 354 });
});

test("no two dials look alike on any day of the coming three years", () => {
  for (let hour = 0; hour < 24 * 365 * 3; hour += 12) {
    const now = new Date(Date.UTC(2026, 11, 30, hour));
    const seen = CLOCKS.map(({ zone }) => hands(zone, now)!.hour);
    assert.equal(new Set(seen).size, CLOCKS.length, `${now.toISOString()}: ${seen}`);
  }
});

test("dollars go to every city but the one they start in", () => {
  const IN: Record<string, string> = { "São Paulo": "Brazil", London: "United Kingdom", Mumbai: "India", Sydney: "Australia" };
  for (const { city } of CLOCKS.slice(1)) assert.ok(Object.hasOwn(CURRENCIES, IN[city]), city);
});

test("a zone that the browser doesn't know gets no hands", () => assert.equal(hands("Nowhere/Land", new Date()), null));

test("the hands move on with the minute", () => {
  assert.equal(untilNextMinute(new Date("2026-12-30T10:00:59.250Z")), 750);
  assert.equal(untilNextMinute(new Date("2026-12-30T10:00:00.000Z")), 60_000);
});

test("a dial that faces us only gets its size and place, and one on a side wall is narrower", () => {
  assert.equal(onTheWall([500, 300], [500, 250], [550, 300]), "matrix(0.5, 0, 0, 0.5, 500, 300)");
  assert.equal(onTheWall([500, 300], [500, 250], [520, 310]), "matrix(0.2, 0.1, 0, 0.5, 500, 300)");
});
