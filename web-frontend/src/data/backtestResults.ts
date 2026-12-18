/**
 * Backtest results shown on the public Home page. Copied from
 * docs/assets/charts/data/metrics.json, which scripts/generate_readme_charts.py
 * computes from stored Yahoo Finance prices with the app's own backtest code.
 * src/data/backtestResults.test.ts fails if this copy drifts from that file.
 * Past backtest results do not predict future returns.
 */
export const BACKTEST_PERIOD = "2021-01-04 to 2025-12-31";
export const BACKTEST_INSTRUMENT = "SPY";

export interface BacktestRow {
  strategy: string;
  totalReturn: number; // fraction
  sharpeRatio: number;
  maxDrawdown: number; // positive fraction
  completedTrades: number;
}

export const BACKTEST_RESULTS: BacktestRow[] = [
  {
    strategy: "Buy and hold SPY (benchmark)",
    totalReturn: 0.980847,
    sharpeRatio: 0.888281,
    maxDrawdown: 0.244964,
    completedTrades: 0,
  },
  {
    strategy: "Momentum",
    totalReturn: 0.38062,
    sharpeRatio: 0.651041,
    maxDrawdown: 0.226578,
    completedTrades: 15,
  },
  {
    strategy: "Mean reversion",
    totalReturn: 0.183465,
    sharpeRatio: 0.328425,
    maxDrawdown: 0.181155,
    completedTrades: 26,
  },
];
