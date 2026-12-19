import fs from "fs";
import path from "path";
import {
  BACKTEST_INSTRUMENT,
  BACKTEST_PERIOD,
  BACKTEST_RESULTS,
} from "../../constants/backtestResults";

describe("Home screen backtest results", () => {
  it("match the generated metrics.json exactly", () => {
    const metrics = JSON.parse(
      fs.readFileSync(
        path.join(__dirname, "../../../docs/assets/charts/data/metrics.json"),
        "utf-8",
      ),
    );
    expect(BACKTEST_PERIOD).toBe(metrics.period);
    expect(BACKTEST_INSTRUMENT).toBe(metrics.instrument);
    expect(BACKTEST_RESULTS).toEqual(
      metrics.strategies.map((s) => ({
        strategy: s.strategy,
        totalReturn: s.totalReturn,
        sharpeRatio: s.sharpeRatio,
        maxDrawdown: s.maxDrawdown,
        completedTrades: s.completedTrades,
      })),
    );
  });
});
