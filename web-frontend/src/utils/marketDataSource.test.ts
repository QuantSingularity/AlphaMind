import { describe, expect, it } from "vitest";
import type { MarketDataStatus } from "../types";
import { describeSource, describeStatus } from "./marketDataSource";

const status = (over: Partial<MarketDataStatus> = {}): MarketDataStatus => ({
  mode: "auto",
  primarySource: "yahoo_finance",
  primaryDataType: "delayed",
  yahooInstalled: true,
  yahooAvailable: true,
  polygonConfigured: false,
  ...over,
});

describe("describeSource", () => {
  it("labels Yahoo Finance as delayed, never live", () => {
    const { label, description } = describeSource("yahoo_finance", "delayed");
    expect(label).toBe("Delayed · Yahoo Finance");
    expect(`${label} ${description}`.toLowerCase()).not.toContain("live");
    expect(description).toContain("Not real-time");
  });

  it("labels synthetic data as demo data", () => {
    expect(describeSource("synthetic", "synthetic").label).toBe(
      "Synthetic demo data",
    );
    expect(describeSource(undefined, undefined).label).toBe(
      "Synthetic demo data",
    );
  });

  it("labels Polygon previous-day data as end of day", () => {
    expect(describeSource("polygon", "end_of_day").label).toBe(
      "End of day · Polygon",
    );
  });
});

describe("describeStatus", () => {
  it("shows Yahoo Finance when it is healthy", () => {
    expect(describeStatus(status()).label).toBe("Delayed · Yahoo Finance");
  });

  it("shows synthetic data while Yahoo Finance is cooling down", () => {
    const result = describeStatus(
      status({ yahooAvailable: false, lastError: "timeout" }),
    );
    expect(result.label).toBe("Synthetic demo data");
    expect(result.description).toContain("timeout");
  });

  it("shows synthetic mode", () => {
    expect(
      describeStatus(
        status({
          mode: "synthetic",
          primarySource: "synthetic",
          primaryDataType: "synthetic",
          yahooAvailable: false,
        }),
      ).label,
    ).toBe("Synthetic demo data");
  });

  it("says when the backend cannot be reached", () => {
    expect(describeStatus(undefined, true).label).toBe("Market data offline");
  });
});
