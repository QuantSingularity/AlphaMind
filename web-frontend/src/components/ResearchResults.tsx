import { useMemo, useState } from "react";
import type React from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTheme } from "../contexts/ThemeContext";
import { chartTooltipStyle, useChartPalette } from "../hooks/useChartPalette";
import { BACKTEST_RESULTS } from "../data/backtestResults";
import data from "../data/researchData.json";
import { Badge } from "./ui";

// Real results only: researchData.json is written by
// scripts/generate_readme_charts.py from stored Yahoo Finance closes, and
// `--check` fails if it drifts. Nothing here is generated in the browser.

type Row = Record<string, number | string>;
export type ResearchSection = "performance" | "stocks" | "trades";

// Fixed order, never cycled; validated for colour-vision deficiency in both
// themes (dataviz validate_palette.js, adjacent pairs).
const SERIES_LIGHT = ["#4f46e5", "#d97706", "#0891b2"];
const SERIES_DARK = ["#818cf8", "#d97706", "#0891b2"];

const pct = (v: number, digits = 1) =>
  `${v > 0 ? "+" : ""}${(v * 100).toFixed(digits)}%`;
const money = (v: number) => `$${Math.round(v).toLocaleString()}`;
const shortDate = (d: string) => d.slice(0, 7);

const Panel: React.FC<{
  title: string;
  subtitle: string;
  children: React.ReactNode;
  className?: string;
}> = ({ title, subtitle, children, className = "" }) => (
  <div className={`am-card p-6 ${className}`}>
    <h3 className="text-base font-semibold text-ink">{title}</h3>
    <p className="mb-4 text-sm text-ink-muted">{subtitle}</p>
    {children}
  </div>
);

const corrColor = (v: number, dark: boolean) => {
  // Sequential single hue (indigo): light = low, dark = high correlation.
  const t = Math.max(0, Math.min(1, v));
  const alpha = 0.08 + 0.85 * t;
  return dark ? `rgba(129,140,248,${alpha})` : `rgba(79,70,229,${alpha})`;
};

export const ResearchResults: React.FC<{
  sections?: ResearchSection[];
}> = ({ sections = ["performance", "stocks", "trades"] }) => {
  const palette = useChartPalette();
  const { theme } = useTheme();
  const dark = theme === "dark";
  const colors = dark ? SERIES_DARK : SERIES_LIGHT;
  const names = data.strategies;
  const tip = chartTooltipStyle(palette);
  const axis = { fontSize: 11, fill: palette.axis };
  const [stockSort, setStockSort] = useState<
    "annualisedReturn" | "annualisedVolatility" | "sharpeRatio" | "maxDrawdown"
  >("sharpeRatio");

  const stocks = useMemo(
    () =>
      [...data.assets].sort((a, b) =>
        stockSort === "annualisedVolatility" || stockSort === "maxDrawdown"
          ? a[stockSort] - b[stockSort]
          : b[stockSort] - a[stockSort],
      ),
    [stockSort],
  );
  const maxAbsReturn = Math.max(
    ...data.assets.map((a) => Math.abs(a.annualisedReturn)),
  );
  const finalEquity = data.equityWeekly[data.equityWeekly.length - 1] as Row;
  const trades = [...data.trades].reverse().slice(0, 12);
  const worstYear = [...data.yearlyReturns].sort(
    (a, b) =>
      Number(a[names[0] as keyof typeof a]) -
      Number(b[names[0] as keyof typeof b]),
  )[0];
  const yearlySubtitle = `Worst year for ${names[0]}: ${worstYear.year} (${names
    .map((n) => `${n} ${pct(Number(worstYear[n as keyof typeof worstYear]))}`)
    .join(", ")})`;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
        <Badge tone="brand">Real prices</Badge>
        <span>
          {data.source}, {data.period}. ${data.initialCapital.toLocaleString()}{" "}
          starting capital per strategy. Past results do not predict future
          returns.
        </span>
      </div>

      {sections.includes("performance") && (
        <>
          <div className="grid gap-6 lg:grid-cols-3">
            <Panel
              className="lg:col-span-2"
              title="Growth of $100,000"
              subtitle={`Weekly closes of the ${data.instrument} backtests`}
            >
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={data.equityWeekly}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke={palette.grid}
                    vertical={false}
                  />
                  <XAxis
                    dataKey="date"
                    tick={axis}
                    stroke={palette.grid}
                    tickFormatter={shortDate}
                    minTickGap={40}
                  />
                  <YAxis
                    tick={axis}
                    stroke={palette.grid}
                    tickFormatter={(v: number) => `$${(v / 1000).toFixed(0)}k`}
                    domain={["auto", "auto"]}
                  />
                  <Tooltip
                    contentStyle={tip}
                    formatter={(v: number, n: string) => [money(v), n]}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} itemSorter={null} />
                  {names.map((n, i) => (
                    <Line
                      key={n}
                      type="monotone"
                      dataKey={n}
                      stroke={colors[i]}
                      strokeWidth={2}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </Panel>

            <Panel title="Summary" subtitle="Whole period, after costs">
              <ul className="space-y-4">
                {BACKTEST_RESULTS.map((r, i) => (
                  <li key={r.strategy} className="border-b border-line pb-3">
                    <div className="flex items-center gap-2">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ background: colors[i] }}
                        aria-hidden
                      />
                      <span className="text-sm font-medium text-ink">
                        {r.strategy}
                      </span>
                    </div>
                    <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-xs">
                      <dt className="text-ink-muted">Ending value</dt>
                      <dd className="text-right text-ink">
                        {money(Number(finalEquity[names[i]]))}
                      </dd>
                      <dt className="text-ink-muted">Total return</dt>
                      <dd className="text-right text-ink">
                        {pct(r.totalReturn)}
                      </dd>
                      <dt className="text-ink-muted">Sharpe</dt>
                      <dd className="text-right text-ink">
                        {r.sharpeRatio.toFixed(2)}
                      </dd>
                      <dt className="text-ink-muted">Max drawdown</dt>
                      <dd className="text-right text-ink">
                        -{(r.maxDrawdown * 100).toFixed(1)}%
                      </dd>
                      <dt className="text-ink-muted">Round trips</dt>
                      <dd className="text-right text-ink">
                        {r.completedTrades}
                      </dd>
                    </dl>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Panel
              title="Drawdown"
              subtitle="Fall from the previous peak, worst day of each week"
            >
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={data.drawdownWeekly}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke={palette.grid}
                    vertical={false}
                  />
                  <XAxis
                    dataKey="date"
                    tick={axis}
                    stroke={palette.grid}
                    tickFormatter={shortDate}
                    minTickGap={40}
                  />
                  <YAxis
                    tick={axis}
                    stroke={palette.grid}
                    tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
                  />
                  <Tooltip
                    contentStyle={tip}
                    formatter={(v: number, n: string) => [pct(v), n]}
                  />
                  {names.map((n, i) => (
                    <Area
                      key={n}
                      type="monotone"
                      dataKey={n}
                      stroke={colors[i]}
                      strokeWidth={1.5}
                      fill={colors[i]}
                      fillOpacity={0.08}
                    />
                  ))}
                </AreaChart>
              </ResponsiveContainer>
            </Panel>

            <Panel title="Calendar-year returns" subtitle={yearlySubtitle}>
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={data.yearlyReturns} barGap={2}>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke={palette.grid}
                    vertical={false}
                  />
                  <XAxis dataKey="year" tick={axis} stroke={palette.grid} />
                  <YAxis
                    tick={axis}
                    stroke={palette.grid}
                    tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
                  />
                  <ReferenceLine y={0} stroke={palette.axis} />
                  <Tooltip
                    contentStyle={tip}
                    formatter={(v: number, n: string) => [pct(v), n]}
                  />
                  {names.map((n, i) => (
                    <Bar
                      key={n}
                      dataKey={n}
                      fill={colors[i]}
                      radius={[4, 4, 0, 0]}
                      maxBarSize={18}
                    />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </Panel>
          </div>
        </>
      )}

      {sections.includes("stocks") && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel
            title="The tracked stocks"
            subtitle="Buy and hold each one over the same period"
          >
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase tracking-wider text-ink-muted">
                    <th className="py-2">Ticker</th>
                    {(
                      [
                        ["annualisedReturn", "Return / yr"],
                        ["annualisedVolatility", "Volatility"],
                        ["sharpeRatio", "Sharpe"],
                        ["maxDrawdown", "Max DD"],
                      ] as const
                    ).map(([key, label]) => (
                      <th key={key} className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() => setStockSort(key)}
                          className={
                            stockSort === key ? "text-brand" : "hover:text-ink"
                          }
                        >
                          {label}
                          {stockSort === key ? " ▾" : ""}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="font-mono">
                  {stocks.map((s) => (
                    <tr key={s.ticker} className="border-t border-line">
                      <td className="py-2 font-sans font-medium text-ink">
                        {s.ticker}
                      </td>
                      <td className="py-2 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <span
                            className={`h-1.5 rounded-full ${s.annualisedReturn >= 0 ? "bg-pos" : "bg-neg"}`}
                            style={{
                              width: `${(Math.abs(s.annualisedReturn) / maxAbsReturn) * 48}px`,
                            }}
                            aria-hidden
                          />
                          <span className="text-ink">
                            {pct(s.annualisedReturn)}
                          </span>
                        </div>
                      </td>
                      <td className="py-2 text-right text-ink">
                        {(s.annualisedVolatility * 100).toFixed(1)}%
                      </td>
                      <td className="py-2 text-right text-ink">
                        {s.sharpeRatio.toFixed(2)}
                      </td>
                      <td className="py-2 text-right text-ink">
                        -{(s.maxDrawdown * 100).toFixed(1)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel
            title="How they move together"
            subtitle="Correlation of daily returns (darker = more alike)"
          >
            <div className="overflow-x-auto">
              <table className="mx-auto border-separate border-spacing-0.5 text-[10px]">
                <thead>
                  <tr>
                    <th />
                    {data.correlation.tickers.map((t) => (
                      <th
                        key={t}
                        className="h-12 align-bottom font-medium text-ink-muted"
                      >
                        <span className="inline-block -rotate-60 whitespace-nowrap">
                          {t}
                        </span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.correlation.matrix.map((row, i) => (
                    <tr key={data.correlation.tickers[i]}>
                      <th className="pr-1 text-right font-medium text-ink-muted">
                        {data.correlation.tickers[i]}
                      </th>
                      {row.map((v, j) => (
                        <td
                          key={j}
                          title={`${data.correlation.tickers[i]} / ${data.correlation.tickers[j]}: ${v.toFixed(2)}`}
                          className={`h-6 w-6 rounded-sm text-center ${v > 0.6 ? "text-white" : "text-ink"}`}
                          style={{ background: corrColor(v, dark) }}
                        >
                          {i === j ? "" : (v * 10).toFixed(0)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-3 text-xs text-ink-muted">
              Cell numbers are correlation × 10. Hover a cell for the exact
              value.
            </p>
          </Panel>
        </div>
      )}

      {sections.includes("trades") && (
        <Panel
          title="Latest backtest trades"
          subtitle={`${data.trades.length} fills in total; the 12 most recent`}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wider text-ink-muted">
                  <th className="py-2">Date</th>
                  <th className="py-2">Strategy</th>
                  <th className="py-2">Side</th>
                  <th className="py-2 text-right">{data.instrument} price</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((t) => (
                  <tr
                    key={`${t.strategy}-${t.date}-${t.side}`}
                    className="border-t border-line"
                  >
                    <td className="py-2 font-mono text-ink">{t.date}</td>
                    <td className="py-2 text-ink">{t.strategy}</td>
                    <td className="py-2">
                      <Badge tone={t.side === "buy" ? "pos" : "neg"}>
                        {String(t.side).toUpperCase()}
                      </Badge>
                    </td>
                    <td className="py-2 text-right font-mono text-ink">
                      ${Number(t.price).toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
    </div>
  );
};
