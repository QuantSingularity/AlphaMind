import { describe, expect, it } from "vitest";
import { BACKTEST_RESULTS } from "./backtestResults";
import data from "./researchData.json";

// researchData.json is generated with metrics.json by
// scripts/generate_readme_charts.py (its --check compares both); here we make
// sure the two agree inside the web app too.
describe("research chart data", () => {
  it("ends at the same values as the backtest table", () => {
    const last = data.equityWeekly[data.equityWeekly.length - 1] as Record<
      string,
      number | string
    >;
    BACKTEST_RESULTS.forEach((r, i) => {
      const final = Number(last[data.strategies[i]]);
      expect(final / data.initialCapital - 1).toBeCloseTo(r.totalReturn, 4);
    });
  });

  it("compounds calendar years to the total return", () => {
    data.strategies.forEach((name, i) => {
      const growth = data.yearlyReturns.reduce(
        (acc, y) => acc * (1 + Number(y[name as keyof typeof y])),
        1,
      );
      expect(growth - 1).toBeCloseTo(BACKTEST_RESULTS[i].totalReturn, 2);
    });
  });

  it("has a symmetric correlation matrix with ones on the diagonal", () => {
    const m = data.correlation.matrix;
    m.forEach((row, i) => {
      expect(row[i]).toBe(1);
      row.forEach((v, j) => expect(v).toBe(m[j][i]));
    });
  });
});
