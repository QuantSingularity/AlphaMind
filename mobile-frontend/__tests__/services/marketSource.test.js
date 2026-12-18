import { dayChangePercent, describeSource } from "../../services/marketSource";

describe("dayChangePercent", () => {
  it("uses the backend's changePercent when present", () => {
    expect(dayChangePercent({ changePercent: 1.5, last: 1, open: 2 })).toBe(
      1.5,
    );
  });

  it("falls back to the previous close, then the open", () => {
    expect(dayChangePercent({ last: 110, previousClose: 100 })).toBeCloseTo(10);
    expect(dayChangePercent({ last: 99, open: 100 })).toBeCloseTo(-1);
  });

  it("returns null when it cannot be computed", () => {
    expect(dayChangePercent({ last: 100 })).toBeNull();
  });
});

describe("describeSource", () => {
  it("labels Yahoo Finance as delayed, never live", () => {
    const label = describeSource("yahoo_finance", "delayed");
    expect(label).toBe("Delayed · Yahoo Finance");
    expect(label.toLowerCase()).not.toContain("live");
  });

  it("labels synthetic data clearly", () => {
    expect(describeSource("synthetic", "synthetic")).toMatch(/synthetic/i);
    expect(describeSource(undefined, undefined)).toMatch(/synthetic/i);
  });

  it("labels Polygon previous-day data as end of day", () => {
    expect(describeSource("polygon", "end_of_day")).toBe(
      "End of day · Polygon",
    );
  });
});
