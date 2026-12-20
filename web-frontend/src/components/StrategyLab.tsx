import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useCreateStrategy } from "../hooks/useStrategies";
import apiService from "../services/api";
import type { RunSummary, Strategy } from "../types";
import { formatCurrency, formatPercentage } from "../utils/format";

const rules = {
  momentum: "Momentum",
  mean_reversion: "Mean reversion",
  trend: "Moving average trend",
  rl_agent: "DDPG portfolio",
};
type Rule = keyof typeof rules;
export function StrategyBuilder() {
  const create = useCreateStrategy();
  const [rule, setRule] = useState<Rule>("momentum");
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState("");
  const rl = rule === "rl_agent";
  const trend = rule === "trend";
  return (
    <section className="am-card p-5">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="font-semibold text-ink">Strategy builder</h2>
          <p className="text-sm text-ink-muted">
            Save a private strategy and test it on historical prices.
          </p>
        </div>
        <button
          className="am-btn am-btn-primary"
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
            setSaved("");
            create.reset();
          }}
        >
          {open ? "Close" : "New strategy"}
        </button>
      </div>
      {saved && (
        <Link className="text-brand" to={"/backtest?strategy=" + saved}>
          Strategy saved · Run a backtest →
        </Link>
      )}
      {open && (
        <form
          className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 text-sm text-ink"
          onSubmit={(event) => {
            event.preventDefault();
            const form = new FormData(event.currentTarget);
            const parameters: Strategy["parameters"] = {};
            for (const [key, value] of form.entries()) {
              if (key !== "name")
                parameters[key] =
                  key === "symbol"
                    ? String(value).trim().toUpperCase()
                    : Number(value);
            }
            create.mutate(
              {
                name: String(form.get("name")).trim(),
                type: rule,
                description: rules[rule],
                parameters,
              },
              {
                onSuccess: (s) => {
                  setOpen(false);
                  setSaved(s.id);
                },
              },
            );
          }}
        >
          <label>
            Name
            <input
              className="am-input w-full"
              name="name"
              required
              maxLength={128}
              placeholder="Strategy name"
            />
          </label>
          <label>
            Method
            <select
              className="am-input w-full"
              value={rule}
              onChange={(e) => setRule(e.target.value as Rule)}
            >
              {Object.entries(rules).map(([v, label]) => (
                <option key={v} value={v}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          {rl ? (
            <>
              <label>
                Seed
                <input
                  name="seed"
                  className="am-input w-full"
                  type="number"
                  min={0}
                  max={4294967295}
                  defaultValue={42}
                  required
                />
              </label>
              <label>
                Training episodes
                <input
                  name="episodes"
                  className="am-input w-full"
                  type="number"
                  min={1}
                  max={500}
                  defaultValue={25}
                  required
                />
              </label>
              <p className="text-ink-muted">
                60 steps per episode. The final 20% of dates are reserved for
                evaluation.
              </p>
            </>
          ) : (
            <>
              <label>
                Ticker
                <input
                  name="symbol"
                  className="am-input w-full"
                  required
                  defaultValue="SPY"
                  maxLength={15}
                />
              </label>
              <label>
                Lookback (trading days)
                <input
                  name="lookback"
                  className="am-input w-full"
                  type="number"
                  min={2}
                  max={1000}
                  defaultValue={20}
                  required
                />
              </label>
              {trend ? (
                <p className="text-ink-muted">
                  Buy after a close above the moving average. Exit after a close
                  at or below it. Orders fill at the next close.
                </p>
              ) : (
                <label key={rule}>
                  {rule === "momentum"
                    ? "Return threshold (0.02 = 2%)"
                    : "Z-score threshold"}
                  <input
                    name={rule === "momentum" ? "threshold" : "z_threshold"}
                    className="am-input w-full"
                    type="number"
                    min={0}
                    max={rule === "momentum" ? 1 : 20}
                    step="any"
                    defaultValue={rule === "momentum" ? 0.02 : 1}
                    required
                  />
                </label>
              )}
            </>
          )}
          <button
            type="submit"
            disabled={create.isPending}
            className="am-btn am-btn-primary self-end"
          >
            {create.isPending ? "Saving…" : "Save strategy"}
          </button>
          {create.isError && (
            <p role="alert" className="text-neg">
              {create.error.message}
            </p>
          )}
        </form>
      )}
    </section>
  );
}

export function RunLabel({
  run,
}: {
  run: Pick<
    RunSummary,
    | "startDate"
    | "endDate"
    | "initialCapital"
    | "symbol"
    | "completedAt"
    | "priceSource"
    | "seed"
    | "episodes"
    | "maxSteps"
    | "validationReturn"
    | "testStart"
    | "testEnd"
  >;
}) {
  return (
    <div className="text-xs text-ink-muted leading-relaxed mb-3">
      <p>
        {run.startDate} – {run.endDate} · {formatCurrency(run.initialCapital)}
      </p>
      <p>
        Run {run.completedAt?.slice(0, 10) ?? "N/A"} · {run.symbol ?? "N/A"} ·{" "}
        {run.priceSource ?? "Source unavailable"}
      </p>
      {run.testStart && (
        <p>
          Validation {formatPercentage(run.validationReturn)} · Test{" "}
          {run.testStart} – {run.testEnd}
        </p>
      )}
      {run.seed != null && (
        <p>
          Seed {run.seed} · {run.episodes} episodes × {run.maxSteps} steps
        </p>
      )}
    </div>
  );
}

function exportRuns(rows: RunSummary[]) {
  const columns = [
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
  ] as const;
  const csv = [
    columns.join(","),
    ...rows.map((row) =>
      columns
        .map((k) => {
          const val = row[k] ?? "";
          const safe =
            typeof val === "string" && /^[=+@-]/.test(val) ? "'" + val : val;
          return '"' + String(safe).replaceAll('"', '""') + '"';
        })
        .join(","),
    ),
  ].join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  link.download = "backtest-runs.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export function RunHistory({ id }: { id: string }) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["run-history", id],
    queryFn: () => apiService.getRunHistory(id),
  });
  if (isLoading) return <p>Loading runs…</p>;
  if (isError) return <p role="alert">Could not load run history.</p>;
  const runs = (data ?? []).filter((r) => r.status === "completed");
  if (!runs.length) return <p>No completed runs yet.</p>;
  const scale = Math.max(...runs.map((r) => Math.abs(r.totalReturn)), 0.0001);
  return (
    <section className="space-y-4 text-ink">
      <div className="flex justify-between">
        <h3 className="font-semibold">Total return by run</h3>
        <button className="text-brand text-sm" onClick={() => exportRuns(runs)}>
          Export CSV
        </button>
      </div>
      <p className="text-xs text-ink-muted">
        Zero is at the center. Compare runs with the same dates, instruments and
        price source. Model returns cover the held-out period only.
      </p>
      {runs.map((r) => (
        <article key={r.id} className="border-t border-line pt-3">
          <RunLabel run={r} />
          <div className="flex gap-4 items-center">
            <div
              aria-hidden
              className="relative flex-1 h-3 bg-surface-2 rounded"
            >
              <div className="absolute left-1/2 border-l border-ink-muted h-full" />
              <div
                className={
                  "absolute h-full rounded-sm " +
                  (r.totalReturn < 0 ? "bg-neg" : "bg-pos")
                }
                style={{
                  width: (Math.abs(r.totalReturn) * 50) / scale + "%",
                  [r.totalReturn < 0 ? "right" : "left"]: "50%",
                }}
              />
            </div>
            <strong>{formatPercentage(r.totalReturn)}</strong>
          </div>
          <p className="text-xs text-ink-muted">
            Sharpe {r.sharpeRatio?.toFixed(2) ?? "N/A"} · Drawdown{" "}
            {formatPercentage(r.maxDrawdown)} · Round trips{" "}
            {r.totalTrades ?? "N/A"}
          </p>
        </article>
      ))}
    </section>
  );
}
