/**
 * Helpers for labelling market data from GET /api/v1/market-data/*.
 */

// Day change vs the previous close; falls back to change since the open.
export const dayChangePercent = (q) => {
  if (q.changePercent != null) return q.changePercent;
  if (q.previousClose)
    return ((q.last - q.previousClose) / q.previousClose) * 100;
  if (q.open) return ((q.last - q.open) / q.open) * 100;
  return null;
};

// Where the prices came from. Yahoo Finance data is delayed, never "live".
export const describeSource = (source, dataType) => {
  if (!source || source === "synthetic" || dataType === "synthetic") {
    return "Synthetic demo data (not real market prices)";
  }
  const provider =
    source === "yahoo_finance"
      ? "Yahoo Finance"
      : source === "polygon"
        ? "Polygon"
        : source;
  return dataType === "end_of_day"
    ? `End of day · ${provider}`
    : `Delayed · ${provider}`;
};

// Describe the backend's market data provider from GET /market-data/status.
// Mirrors web-frontend/src/utils/marketDataSource.ts (describeStatus).
// tone: "brand" (delayed real data) | "warn" (synthetic) | "neutral".
export const describeStatus = (status, isError = false) => {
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
  const { primarySource: source, primaryDataType: dataType } = status;
  if (!source || source === "synthetic" || dataType === "synthetic") {
    return {
      label: "Synthetic demo data",
      description:
        "Generated prices for demonstration. Not real market data; a live provider was unavailable or disabled.",
      tone: "warn",
    };
  }
  const label = describeSource(source, dataType);
  return {
    label,
    description:
      dataType === "end_of_day"
        ? "Previous session's prices."
        : "Delayed quotes. Not real-time; outside trading hours this is the last session.",
    tone: dataType === "end_of_day" ? "neutral" : "brand",
  };
};
