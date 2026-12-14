import { describe, expect, it } from "vitest";
import { formatUtc, localTimeNote, readoutTime, zoneCity } from "@/lib/pair-trading/time";

const T = Date.UTC(2026, 11, 11, 16, 0, 5);

describe("time.ts (UI-60, UI spec 5.4)", () => {
  it("prints UTC with the suffix", () => {
    expect(formatUtc(T)).toBe("2026-12-11 16:00 UTC");
    expect(formatUtc(T, { seconds: true })).toBe("2026-12-11 16:00:05 UTC");
    expect(formatUtc(Number.NaN)).toBe("no time");
  });

  it("adds the device's local time with its zone's city", () => {
    expect(localTimeNote(T, "Europe/Brussels")).toBe("17:00 Brussels");
    expect(localTimeNote(Date.UTC(2026, 6, 1, 16, 0), "Europe/Brussels")).toBe("18:00 Brussels");
    expect(localTimeNote(T, "America/Argentina/Buenos_Aires")).toBe("13:00 Buenos Aires");
    expect(readoutTime(T, "Europe/Brussels")).toBe("16:00 UTC · 17:00 Brussels");
  });

  it("a device on UTC or with no zone gets the UTC time alone", () => {
    expect(localTimeNote(T, "UTC")).toBeNull();
    expect(localTimeNote(T, null)).toBeNull();
    expect(readoutTime(T, "Etc/UTC")).toBe("16:00 UTC");
  });

  it("names the city of a zone", () => {
    expect(zoneCity("Asia/Ho_Chi_Minh")).toBe("Ho Chi Minh");
  });
});
