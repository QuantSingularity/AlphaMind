/// <reference types="node" />
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  BACKTEST_INSTRUMENT,
  BACKTEST_PERIOD,
  BACKTEST_RESULTS,
} from "./backtestResults";

// Tests run from web-frontend/ (jsdom gives import.meta.url an http scheme).
const metricsPath = resolve(
  process.cwd(),
  "../docs/assets/charts/data/metrics.json",
);

describe("Home page backtest results", () => {
  it("match the generated metrics.json exactly", () => {
    const metrics = JSON.parse(readFileSync(metricsPath, "utf-8"));
    expect(BACKTEST_PERIOD).toBe(metrics.period);
    expect(BACKTEST_INSTRUMENT).toBe(metrics.instrument);
    const expected = metrics.strategies.map((s: Record<string, unknown>) => ({
      strategy: s.strategy,
      totalReturn: s.totalReturn,
      sharpeRatio: s.sharpeRatio,
      maxDrawdown: s.maxDrawdown,
      completedTrades: s.completedTrades,
    }));
    expect(BACKTEST_RESULTS).toEqual(expected);
  });
});
