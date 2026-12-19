import type React from "react";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { PieLabelRenderProps } from "recharts";
import {
  usePortfolio,
  usePositions,
  useClosePosition,
} from "../hooks/usePortfolio";
import { usePortfolioPerformance } from "../hooks/usePortfolioPerformance";
import {
  formatCurrency,
  formatPercentage,
  getColorForValue,
} from "../utils/format";
import { useChartPalette, chartTooltipStyle } from "../hooks/useChartPalette";

const LABEL = ({
  cx,
  cy,
  midAngle,
  innerRadius,
  outerRadius,
  percent,
}: PieLabelRenderProps) => {
  if (
    !cx ||
    !cy ||
    !midAngle ||
    !innerRadius ||
    !outerRadius ||
    !percent ||
    Number(percent) < 0.05
  )
    return null;
  const RADIAN = Math.PI / 180;
  const radius =
    Number(innerRadius) + (Number(outerRadius) - Number(innerRadius)) * 0.5;
  const x = Number(cx) + radius * Math.cos(-Number(midAngle) * RADIAN);
  const y = Number(cy) + radius * Math.sin(-Number(midAngle) * RADIAN);
  return (
    <text
      x={x}
      y={y}
      fill="white"
      textAnchor="middle"
      dominantBaseline="central"
      fontSize={11}
      fontWeight={600}
    >
      {`${(Number(percent) * 100).toFixed(0)}%`}
    </text>
  );
};

export const Portfolio: React.FC = () => {
  const [timeframe, setTimeframe] = useState("1M");
  const { data: portfolio, isLoading: portfolioLoading } = usePortfolio();
  const { data: positions, isLoading: positionsLoading } = usePositions();
  const { data: performance, isLoading: perfLoading } =
    usePortfolioPerformance(timeframe);
  const closePosition = useClosePosition();
  const palette = useChartPalette();

  if (portfolioLoading || positionsLoading || perfLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-brand" />
      </div>
    );
  }

  if (!portfolio) {
    return (
      <div className="rounded-md bg-neg-soft p-4">
        <p className="text-sm text-neg">
          Unable to load portfolio. Check that the backend is running.
        </p>
      </div>
    );
  }

  const openPositions = positions ?? [];
  const allocation = portfolio.allocation ?? [];
  const perfData = performance as
    | {
        equityCurve: { timestamp: string; value: number }[];
        metrics: Record<string, number | null>;
      }
    | undefined;
  const metrics = perfData?.metrics;

  const sectorData = openPositions.reduce<Record<string, number>>((acc, p) => {
    const sector = (p as { sector?: string }).sector ?? "Other";
    acc[sector] = (acc[sector] ?? 0) + p.currentPrice * p.quantity;
    return acc;
  }, {});
  const sectorChartData = Object.entries(sectorData).map(([name, value]) => ({
    name,
    value: Math.round(value),
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-ink">Portfolio</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Holdings, allocation, and attribution
        </p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          {
            label: "Total Value",
            value: formatCurrency(portfolio.totalValue),
            color: "text-ink",
          },
          {
            label: "Cash",
            value: formatCurrency(portfolio.cash),
            color: "text-ink",
          },
          {
            label: "Daily P&L",
            value:
              portfolio.dailyPnL == null
                ? "N/A"
                : formatCurrency(portfolio.dailyPnL),
            color:
              portfolio.dailyPnL == null
                ? "text-ink"
                : getColorForValue(portfolio.dailyPnL),
          },
          {
            label: "Total P&L",
            value: formatCurrency(portfolio.totalPnL),
            color: getColorForValue(portfolio.totalPnL),
          },
        ].map(({ label, value, color }) => (
          <div key={label} className="am-card p-4">
            <p className="text-xs text-ink-muted">{label}</p>
            <p className={`text-xl font-bold mt-1 ${color}`}>{value}</p>
          </div>
        ))}
      </div>

      {/* Performance metrics */}
      {metrics && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {[
            {
              label: "Sharpe ratio",
              value:
                metrics.sharpeRatio == null
                  ? "N/A"
                  : metrics.sharpeRatio.toFixed(2),
            },
            {
              label: "Max drawdown",
              value:
                metrics.maxDrawdown == null
                  ? "N/A"
                  : `-${(metrics.maxDrawdown * 100).toFixed(1)}%`,
            },
            // Windows under a year are not annualised: show the window's
            // own return instead.
            metrics.annualisedReturn == null
              ? {
                  label: "Return over period",
                  value: formatPercentage(metrics.periodReturn),
                }
              : {
                  label: "Annualised return",
                  value: formatPercentage(metrics.annualisedReturn),
                },
            {
              label: "Volatility",
              value: formatPercentage(metrics.volatility),
            },
          ].map(({ label, value }) => (
            <div key={label} className="am-card p-4">
              <p className="text-xs text-ink-muted">{label}</p>
              <p className="text-xl font-bold text-brand mt-1">{value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Charts row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Allocation pie */}
        <div className="am-card p-6">
          <h2 className="text-base font-semibold text-ink mb-4">
            Allocation by Asset
          </h2>
          {allocation.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={allocation as unknown as Record<string, unknown>[]}
                  cx="50%"
                  cy="50%"
                  outerRadius={100}
                  dataKey="value"
                  nameKey="ticker"
                  labelLine={false}
                  label={LABEL}
                >
                  {allocation.map((_, i) => (
                    <Cell
                      key={i}
                      fill={palette.series[i % palette.series.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(v) => [formatCurrency(Number(v)), "Value"]}
                  contentStyle={chartTooltipStyle(palette)}
                />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-ink-faint text-center py-12">
              No allocation data.
            </p>
          )}
        </div>

        {/* Sector bar */}
        <div className="am-card p-6">
          <h2 className="text-base font-semibold text-ink mb-4">
            Allocation by Sector
          </h2>
          {sectorChartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={sectorChartData} layout="vertical">
                <CartesianGrid
                  strokeDasharray="3 3"
                  horizontal={false}
                  stroke={palette.grid}
                />
                <XAxis
                  type="number"
                  tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`}
                  tick={{ fontSize: 11, fill: palette.axis }}
                  stroke={palette.grid}
                />
                <YAxis
                  dataKey="name"
                  type="category"
                  width={120}
                  tick={{ fontSize: 11, fill: palette.axis }}
                  stroke={palette.grid}
                />
                <Tooltip
                  formatter={(v) => [formatCurrency(Number(v)), "Value"]}
                  contentStyle={chartTooltipStyle(palette)}
                />
                <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                  {sectorChartData.map((_, i) => (
                    <Cell
                      key={i}
                      fill={palette.series[i % palette.series.length]}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="text-sm text-ink-faint text-center py-12">
              No sector data.
            </p>
          )}
        </div>
      </div>

      {/* Timeframe selector */}
      <div className="flex items-center space-x-2">
        <span className="text-sm text-ink-muted">Timeframe:</span>
        {["1W", "1M", "3M", "6M", "1Y"].map((t) => (
          <button
            key={t}
            onClick={() => setTimeframe(t)}
            className={`px-3 py-1 text-xs rounded-md font-medium transition-colors ${timeframe === t ? "bg-brand text-white" : "border border-line text-ink-muted hover:bg-surface-2"}`}
          >
            {t}
          </button>
        ))}
      </div>

      {/* Positions table */}
      <div className="am-card overflow-hidden">
        <div className="px-6 py-4 border-b border-line">
          <h2 className="text-base font-semibold text-ink">
            Open Positions ({openPositions.length})
          </h2>
        </div>
        {openPositions.length === 0 ? (
          <p className="px-6 py-8 text-sm text-ink-faint">No open positions.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line text-sm">
              <thead className="bg-surface-2">
                <tr>
                  {[
                    "Ticker",
                    "Sector",
                    "Qty",
                    "Entry",
                    "Current",
                    "Unrealised P&L",
                    "Weight",
                    "Beta",
                    "VaR 95%",
                    "",
                  ].map((h) => (
                    <th
                      key={h}
                      className="px-4 py-3 text-left text-xs font-medium text-ink-muted uppercase tracking-wider last:text-right"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {openPositions.map((pos) => {
                  const p = pos as typeof pos & {
                    sector?: string;
                    weight?: number;
                    beta?: number;
                    var95?: number;
                  };
                  return (
                    <tr key={pos.id} className="hover:bg-surface-2">
                      <td className="px-4 py-3 font-medium text-ink">
                        {pos.ticker}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {p.sector ?? "-"}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {pos.quantity}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {formatCurrency(pos.entryPrice)}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {formatCurrency(pos.currentPrice)}
                      </td>
                      <td
                        className={`px-4 py-3 font-medium ${getColorForValue(pos.unrealizedPnL)}`}
                      >
                        {formatCurrency(pos.unrealizedPnL)}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {p.weight ? `${(p.weight * 100).toFixed(1)}%` : "-"}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {p.beta?.toFixed(2) ?? "-"}
                      </td>
                      <td className="px-4 py-3 text-ink-muted">
                        {p.var95 ? formatCurrency(p.var95) : "-"}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => closePosition.mutate(pos.id)}
                          disabled={closePosition.isPending}
                          className="rounded text-xs text-neg hover:underline disabled:opacity-40"
                        >
                          Close
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
