// CSV export for backtest run history. Same columns and the same
// spreadsheet-formula guard as exportRuns in the web StrategyLab.

export const RUN_COLUMNS = [
  "id",
  "startDate",
  "endDate",
  "completedAt",
  "symbol",
  "priceSource",
  "initialCapital",
  "totalReturn",
  "sharpeRatio",
  "maxDrawdown",
  "totalTrades",
  "seed",
  "episodes",
  "maxSteps",
  "validationReturn",
  "testStart",
  "testEnd",
];

export function runsToCsv(rows) {
  const cell = (value) => {
    const raw = value ?? "";
    // A leading = + @ - would be run as a formula by a spreadsheet.
    const safe =
      typeof raw === "string" && /^[=+@-]/.test(raw) ? `'${raw}` : raw;
    return `"${String(safe).replaceAll('"', '""')}"`;
  };
  return [
    RUN_COLUMNS.join(","),
    ...rows.map((row) => RUN_COLUMNS.map((key) => cell(row[key])).join(",")),
  ].join("\r\n");
}
