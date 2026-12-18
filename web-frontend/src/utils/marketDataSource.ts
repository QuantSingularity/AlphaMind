import type {
  MarketDataSource,
  MarketDataStatus,
  MarketDataType,
} from "../types";

export type SourceTone = "brand" | "warn" | "neutral";

export interface SourceLabel {
  /** Short label, e.g. "Delayed · Yahoo Finance". */
  label: string;
  /** One-sentence explanation for a tooltip. */
  description: string;
  tone: SourceTone;
}

const PROVIDER_NAMES: Record<MarketDataSource, string> = {
  yahoo_finance: "Yahoo Finance",
  polygon: "Polygon",
  synthetic: "Synthetic",
};

/**
 * Describe where a quote or bar came from. Never calls delayed data "live":
 * Yahoo Finance's free feed is delayed, and synthetic data is demo data.
 */
export function describeSource(
  source?: MarketDataSource | null,
  dataType?: MarketDataType | null,
): SourceLabel {
  if (!source || source === "synthetic" || dataType === "synthetic") {
    return {
      label: "Synthetic demo data",
      description:
        "Generated prices for demonstration. Not real market data; a live provider was unavailable or disabled.",
      tone: "warn",
    };
  }
  const provider = PROVIDER_NAMES[source] ?? source;
  if (dataType === "end_of_day") {
    return {
      label: `End of day · ${provider}`,
      description: `Previous session's prices from ${provider}.`,
      tone: "neutral",
    };
  }
  return {
    label: `Delayed · ${provider}`,
    description: `Delayed quotes from ${provider}. Not real-time; outside trading hours this is the last session.`,
    tone: "brand",
  };
}

/** Describe the backend's market data provider from GET /market-data/status. */
export function describeStatus(
  status?: MarketDataStatus | null,
  isError = false,
): SourceLabel {
  if (isError) {
    return {
      label: "Market data offline",
      description: "The backend's market data service could not be reached.",
      tone: "neutral",
    };
  }
  if (!status) {
    return {
      label: "Checking data source…",
      description: "Asking the backend which market data provider is active.",
      tone: "neutral",
    };
  }
  if (status.primarySource === "yahoo_finance" && !status.yahooAvailable) {
    return {
      label: "Synthetic demo data",
      description: `Yahoo Finance is temporarily unavailable, so prices are generated demo data.${
        status.lastError ? ` Last error: ${status.lastError}` : ""
      }`,
      tone: "warn",
    };
  }
  return describeSource(status.primarySource, status.primaryDataType);
}
