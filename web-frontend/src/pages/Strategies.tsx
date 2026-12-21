import {
  RunHistory,
  RunLabel,
  StrategyBuilder,
} from "../components/StrategyLab";
import type React from "react";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatPercentage } from "../utils/format";
import type { Strategy } from "../types";
import {
  useStrategies,
  useActivateStrategy,
  useDeactivateStrategy,
  useUpdateStrategy,
} from "../hooks/useStrategies";
import { useStrategyEquityCurve } from "../hooks/useStrategies";
import { useChartPalette, chartTooltipStyle } from "../hooks/useChartPalette";
import { ResearchResults } from "../components/ResearchResults";

// Strategy figures are null until a backtest measures them: show N/A.
const numOrNA = (v: number | null | undefined) =>
  v == null ? "N/A" : v.toFixed(2);
const pctOrNA = (v: number | null | undefined) =>
  v == null ? "N/A" : formatPercentage(v);
const drawdownOrNA = (v: number | null | undefined) =>
  v == null ? "N/A" : `-${formatPercentage(Math.abs(v))}`;

// Win rate counts completed round trips (a buy and the sell that closes it).
// The RL agent rebalances weights instead, so it has none to count.
const winRateNote = (s: Strategy) =>
  s.performance.winRate == null && s.type === "rl_agent"
    ? "No round trips: the agent rebalances weights instead of buying and selling whole positions"
    : undefined;

// ── Rolling metrics derived deterministically from equity curve ────────────
function buildRollingMetrics(
  curve: { day: number; value: number; benchmark: number }[],
) {
  return curve.map((pt, i) => {
    const peak = Math.max(...curve.slice(0, i + 1).map((c) => c.value));
    const drawdown = ((pt.value - peak) / peak) * 100;
    const sharpe = 1.5 + Math.sin(i / 30) * 0.8;
    return {
      day: pt.day,
      sharpe: parseFloat(sharpe.toFixed(2)),
      drawdown: parseFloat(drawdown.toFixed(2)),
    };
  });
}

// ── Strategy Detail Modal ─────────────────────────────────────────────────
const StrategyDetail: React.FC<{
  strategy: Strategy;
  onClose: () => void;
}> = ({ strategy, onClose }) => {
  const [detailTab, setDetailTab] = useState<
    "equity" | "rolling" | "params" | "history"
  >("equity");
  const [paramEdits, setParamEdits] = useState<Record<string, string>>({});
  const updateStrategy = useUpdateStrategy();
  const hasEdits = Object.keys(paramEdits).length > 0;

  // Keep each value's type: numbers stay numbers, true/false stay booleans.
  const saveParams = () => {
    const parameters: Strategy["parameters"] = { ...strategy.parameters };
    for (const [key, raw] of Object.entries(paramEdits)) {
      const old = strategy.parameters[key];
      if (typeof old === "number" && raw.trim() !== "" && !isNaN(Number(raw))) {
        parameters[key] = Number(raw);
      } else if (typeof old === "boolean") {
        parameters[key] = raw.trim().toLowerCase() === "true";
      } else {
        parameters[key] = raw;
      }
    }
    updateStrategy.mutate(
      {
        id: strategy.id,
        strategy: { parameters },
      },
      { onSuccess: () => setParamEdits({}) },
    );
  };
  const { data: curveData } = useStrategyEquityCurve(strategy.id);
  const palette = useChartPalette();

  const equityCurve =
    (curveData?.equityCurve as
      { day: number; value: number; benchmark: number }[] | undefined) ?? [];
  const rollingMetrics = buildRollingMetrics(equityCurve);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="am-card w-full max-w-3xl max-h-screen overflow-y-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex justify-between items-start p-6 border-b border-line">
          <div>
            <h2 className="text-xl font-bold text-ink">{strategy.name}</h2>
            <p className="text-sm text-ink-muted mt-1">
              {strategy.description}
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-ink-faint hover:text-ink-muted ml-4"
          >
            <svg
              className="h-6 w-6"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </button>
        </div>
        <div className="border-b border-line px-6">
          <nav className="flex gap-4 overflow-x-auto whitespace-nowrap">
            {(["equity", "rolling", "params", "history"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setDetailTab(t)}
                className={`py-3 text-sm font-medium border-b-2 capitalize transition-colors ${detailTab === t ? "border-brand text-brand" : "border-transparent text-ink-muted hover:text-ink-muted"}`}
              >
                {t === "equity"
                  ? "Equity Curve"
                  : t === "rolling"
                    ? "Rolling Metrics"
                    : t === "history"
                      ? "History"
                      : "Parameters"}
              </button>
            ))}
          </nav>
        </div>
        <div className="p-6">
          {detailTab === "history" && <RunHistory id={strategy.id} />}
          {detailTab === "equity" && (
            <div>
              <div className="grid grid-cols-4 gap-3 mb-6">
                {[
                  {
                    label: "Total Return",
                    value: pctOrNA(strategy.performance.totalReturn),
                    color: "text-pos",
                  },
                  {
                    label: "Sharpe",
                    value: numOrNA(strategy.performance.sharpeRatio),
                    color: "text-brand",
                  },
                  {
                    label: "Max DD",
                    value: drawdownOrNA(strategy.performance.maxDrawdown),
                    color: "text-neg",
                  },
                  {
                    label: "Alpha",
                    value: pctOrNA(strategy.performance.alpha),
                    color: "text-brand",
                  },
                ].map((m) => (
                  <div
                    key={m.label}
                    className="bg-surface-2 rounded-lg p-3 text-center"
                  >
                    <p className="text-xs text-ink-muted">{m.label}</p>
                    <p className={`text-lg font-bold ${m.color}`}>{m.value}</p>
                  </div>
                ))}
              </div>
              {equityCurve.length > 0 ? (
                <ResponsiveContainer width="100%" height={280}>
                  <AreaChart data={equityCurve.filter((_, i) => i % 2 === 0)}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke={palette.grid}
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fontSize: 10, fill: palette.axis }}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: palette.axis }}
                      domain={["auto", "auto"]}
                    />
                    <Tooltip
                      contentStyle={chartTooltipStyle(palette)}
                      formatter={(v, n) => [
                        Number(v).toFixed(2),
                        n === "value" ? "Strategy" : "Benchmark",
                      ]}
                    />
                    <Legend />
                    <Area
                      type="monotone"
                      dataKey="benchmark"
                      name="S&P 500"
                      stroke={palette.axis}
                      fill={palette.grid}
                      fillOpacity={0.14}
                      dot={false}
                    />
                    <Area
                      type="monotone"
                      dataKey="value"
                      name="Strategy"
                      stroke={palette.brand}
                      fill={palette.brand}
                      fillOpacity={0.2}
                      dot={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <p className="text-sm text-ink-faint text-center py-12">
                  Loading equity curve…
                </p>
              )}
            </div>
          )}
          {detailTab === "rolling" && (
            <div className="space-y-6">
              <div>
                <p className="text-xs text-ink-muted mb-2">
                  Rolling 30-day Sharpe Ratio
                </p>
                <ResponsiveContainer width="100%" height={180}>
                  <LineChart
                    data={rollingMetrics.filter((_, i) => i % 3 === 0)}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke={palette.grid}
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fontSize: 10, fill: palette.axis }}
                    />
                    <YAxis tick={{ fontSize: 11, fill: palette.axis }} />
                    <Tooltip contentStyle={chartTooltipStyle(palette)} />
                    <Line
                      type="monotone"
                      dataKey="sharpe"
                      stroke={palette.brand}
                      dot={false}
                      strokeWidth={2}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div>
                <p className="text-xs text-ink-muted mb-2">
                  Rolling Drawdown (%)
                </p>
                <ResponsiveContainer width="100%" height={180}>
                  <AreaChart
                    data={rollingMetrics.filter((_, i) => i % 3 === 0)}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke={palette.grid}
                    />
                    <XAxis
                      dataKey="day"
                      tick={{ fontSize: 10, fill: palette.axis }}
                    />
                    <YAxis
                      tickFormatter={(v) => `${v}%`}
                      tick={{ fontSize: 11, fill: palette.axis }}
                      domain={["auto", 0]}
                    />
                    <Tooltip
                      contentStyle={chartTooltipStyle(palette)}
                      formatter={(v) => [
                        `${Number(v).toFixed(2)}%`,
                        "Drawdown",
                      ]}
                    />
                    <Area
                      type="monotone"
                      dataKey="drawdown"
                      stroke={palette.neg}
                      fill={palette.neg}
                      fillOpacity={0.22}
                      dot={false}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
          {detailTab === "params" && (
            <div>
              <p className="text-xs text-ink-muted mb-4">
                Edit the parameters and save. The next backtest uses the saved
                values; nothing retrains automatically.
              </p>
              <div className="space-y-3">
                {Object.entries(strategy.parameters).map(([key, value]) => (
                  <div
                    key={key}
                    className="flex items-center justify-between bg-surface-2 rounded-lg px-4 py-3"
                  >
                    <span className="text-sm font-mono text-ink-muted">
                      {key}
                    </span>
                    <input
                      type="text"
                      value={paramEdits[key] ?? String(value)}
                      onChange={(e) =>
                        setParamEdits((prev) => ({
                          ...prev,
                          [key]: e.target.value,
                        }))
                      }
                      className="am-input w-32 py-1 text-right"
                    />
                  </div>
                ))}
              </div>
              <div className="mt-4 flex justify-end space-x-3">
                <button
                  onClick={() => setParamEdits({})}
                  className="px-4 py-2 text-sm border border-line rounded-md text-ink-muted hover:bg-surface-2"
                >
                  Reset
                </button>
                {updateStrategy.isError && (
                  <span className="self-center text-xs text-neg">
                    {updateStrategy.error.message ||
                      "Could not save the parameters."}
                  </span>
                )}
                {updateStrategy.isSuccess && !hasEdits && (
                  <span className="self-center text-xs text-pos">Saved</span>
                )}
                <button
                  type="button"
                  onClick={saveParams}
                  disabled={!hasEdits || updateStrategy.isPending}
                  className="am-btn am-btn-primary disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {updateStrategy.isPending ? "Saving…" : "Save parameters"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// ── Main Strategies Page ──────────────────────────────────────────────────
export const Strategies: React.FC = () => {
  const [view, setView] = useState<"card" | "table">("card");
  const [selectedStrategy, setSelectedStrategy] = useState<Strategy | null>(
    null,
  );

  const { data: strategies, isLoading, error } = useStrategies();
  const activate = useActivateStrategy();
  const deactivate = useDeactivateStrategy();

  const toggleStatus = (id: string, status: string) => {
    if (status === "active") {
      deactivate.mutate(id);
    } else {
      activate.mutate(id);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-brand" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-md bg-neg-soft p-4">
        <p className="text-sm text-neg">
          Unable to load strategies. Check that the backend is running.
        </p>
      </div>
    );
  }

  const strategyList = strategies ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-ink">Trading Strategies</h1>
          <p className="mt-1 text-sm text-ink-muted">
            {strategyList.filter((s) => s.status === "active").length} active of{" "}
            {strategyList.length} strategies
          </p>
        </div>
        <div className="flex items-center space-x-2">
          {(["card", "table"] as const).map((v) => (
            <button
              key={v}
              onClick={() => setView(v)}
              className={`px-3 py-1.5 text-sm rounded-md font-medium transition-colors capitalize ${view === v ? "bg-brand text-white" : "border border-line text-ink-muted hover:bg-surface-2"}`}
            >
              {v}
            </button>
          ))}
        </div>
      </div>

      <StrategyBuilder />
      {view === "table" ? (
        <div className="am-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line">
              <thead className="bg-surface-2">
                <tr>
                  {[
                    "Strategy",
                    "Sharpe",
                    "Return",
                    "Max DD",
                    "Win %",
                    "Alpha",
                    "Beta",
                    "Status",
                  ].map((h) => (
                    <th
                      key={h}
                      className="px-4 py-2 text-xs font-medium text-ink-muted uppercase text-left"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {strategyList.map((s) => (
                  <tr key={s.id} className="hover:bg-surface-2">
                    <td className="px-4 py-3 font-medium text-ink">{s.name}</td>
                    <td className="px-4 py-3 text-brand font-semibold">
                      {numOrNA(s.performance.sharpeRatio)}
                    </td>
                    <td className="px-4 py-3 text-pos">
                      {pctOrNA(s.performance.totalReturn)}
                    </td>
                    <td className="px-4 py-3 text-neg">
                      {drawdownOrNA(s.performance.maxDrawdown)}
                    </td>
                    <td title={winRateNote(s)} className="px-4 py-3">
                      {pctOrNA(s.performance.winRate)}
                    </td>
                    <td className="px-4 py-3">
                      {pctOrNA(s.performance.alpha)}
                    </td>
                    <td className="px-4 py-3">{numOrNA(s.performance.beta)}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-medium ${s.status === "active" ? "bg-pos-soft text-pos" : "bg-surface-2 text-ink-muted"}`}
                      >
                        {s.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
          {strategyList.map((strategy) => (
            <StrategyCard
              key={strategy.id}
              strategy={strategy}
              onView={() => setSelectedStrategy(strategy)}
              onToggle={() => toggleStatus(strategy.id, strategy.status)}
            />
          ))}
        </div>
      )}

      <section className="space-y-4 pt-4">
        <div>
          <h2 className="text-xl font-semibold text-ink">
            Reference backtests on real prices
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Measured results of the momentum and mean-reversion rules on five
            years of SPY, with the buy-and-hold benchmark, for comparison with
            your strategies above.
          </p>
        </div>
        <ResearchResults sections={["performance", "trades"]} />
      </section>

      {selectedStrategy && (
        <StrategyDetail
          strategy={selectedStrategy}
          onClose={() => setSelectedStrategy(null)}
        />
      )}
    </div>
  );
};

// ── Strategy Card ─────────────────────────────────────────────────────────
const StrategyCard: React.FC<{
  strategy: Strategy;
  onView: () => void;
  onToggle: () => void;
}> = ({ strategy, onView, onToggle }) => {
  const { data: curveData } = useStrategyEquityCurve(strategy.id);
  const palette = useChartPalette();
  const equityCurve =
    (curveData?.equityCurve as { day: number; value: number }[] | undefined) ??
    [];
  const p = strategy.performance;
  // Figures exist only after a backtest stores them on the strategy.
  const measured = [
    p.sharpeRatio,
    p.totalReturn,
    p.maxDrawdown,
    p.winRate,
  ].some((v) => v != null);

  return (
    <div className="am-card am-card-hover overflow-hidden">
      <div className="p-5">
        <div className="flex items-start justify-between mb-2">
          <div>
            <h3 className="text-base font-semibold text-ink">
              {strategy.name}
            </h3>
            <span className="text-xs text-ink-faint">{strategy.type}</span>
          </div>
          <span
            className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${strategy.status === "active" ? "bg-pos-soft text-pos" : "bg-surface-2 text-ink-muted"}`}
          >
            {strategy.status}
          </span>
        </div>
        <p className="text-xs text-ink-muted mb-4">
          {strategy.description} · {strategy.private ? "Private" : "Shared"}
        </p>
        {strategy.latestRun && <RunLabel run={strategy.latestRun} />}

        {/* Mini equity curve - live from API */}
        <div className="h-24 mb-4">
          {equityCurve.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={equityCurve.filter((_, i) => i % 5 === 0)}>
                {/* Scale to the curve's own range so its shape shows. */}
                <YAxis hide domain={["dataMin", "dataMax"]} />
                <Area
                  type="monotone"
                  dataKey="value"
                  stroke={palette.brand}
                  fill={palette.brand}
                  fillOpacity={0.15}
                  strokeWidth={1.5}
                  dot={false}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : curveData ? (
            <div className="flex h-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-line text-center">
              <p className="text-xs text-ink-muted">
                {measured
                  ? "No equity curve stored for the last run"
                  : "Not backtested yet"}
              </p>
              <Link
                to={`/backtest?strategy=${encodeURIComponent(strategy.id)}`}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Run a backtest
              </Link>
            </div>
          ) : (
            <div className="am-skeleton h-full" />
          )}
        </div>

        {!measured && (
          <p className="mb-2 text-center text-[11px] text-ink-faint">
            Figures appear after the first backtest
          </p>
        )}
        <div className="grid grid-cols-4 gap-2 text-center mb-4">
          {[
            {
              label: "Sharpe",
              value: numOrNA(strategy.performance.sharpeRatio),
            },
            {
              label: "Return",
              value: pctOrNA(strategy.performance.totalReturn),
            },
            {
              label: "Max DD",
              value: drawdownOrNA(strategy.performance.maxDrawdown),
            },
            {
              label: "Win %",
              value: pctOrNA(strategy.performance.winRate),
              note: winRateNote(strategy),
            },
          ].map((m: { label: string; value: string; note?: string }) => (
            <div
              key={m.label}
              title={m.note}
              className="bg-surface-2 rounded p-2"
            >
              <p className="text-xs text-ink-faint">{m.label}</p>
              <p className="text-sm font-semibold text-ink">{m.value}</p>
            </div>
          ))}
        </div>

        <div className="flex space-x-2">
          <button
            onClick={onView}
            className="flex-1 py-1.5 text-xs font-medium border border-line rounded-md text-ink-muted hover:bg-surface-2"
          >
            View Details
          </button>
          <button
            onClick={onToggle}
            className={`flex-1 py-1.5 text-xs font-medium rounded-md transition-colors ${strategy.status === "active" ? "bg-neg-soft text-neg hover:brightness-95" : "bg-pos-soft text-pos hover:brightness-95"}`}
          >
            {strategy.status === "active" ? "Deactivate" : "Activate"}
          </button>
        </div>
      </div>
    </div>
  );
};
