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
