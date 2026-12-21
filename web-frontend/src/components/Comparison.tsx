import { useMutation } from "@tanstack/react-query";
import apiService from "../services/api";
import { formatPercentage } from "../utils/format";
import { RunLabel } from "./StrategyLab";

export function Comparison({
  startDate,
  endDate,
  initialCapital,
}: {
  startDate: string;
  endDate: string;
  initialCapital: number;
}) {
  const comparison = useMutation({
    mutationFn: apiService.compareSpy.bind(apiService),
  });
  const report = comparison.data;
  return (
    <details className="am-card p-5 text-ink">
      <summary className="cursor-pointer font-semibold">
        Compare SPY strategies
      </summary>
      <p className="mt-3 text-sm text-ink-muted">
        Uses the dates and capital above for all available SPY rules and
        buy-and-hold. Signals fill at the next close. This comparison leaves
        saved runs unchanged.
      </p>
      <form
        className="flex flex-wrap gap-3 items-end my-4 text-sm"
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          comparison.mutate({
            startDate,
            endDate,
            initialCapital,
            commissionBps: Number(form.get("commission")),
            slippageBps: Number(form.get("slippage")),
          });
        }}
      >
        <label>
          Commission (bp)
          <input
            type="number"
            className="am-input w-full"
            name="commission"
            defaultValue={10}
            min={0}
            max={200}
            step="any"
            required
          />
        </label>
        <label>
          Slippage (bp)
          <input
            type="number"
            className="am-input w-full"
            name="slippage"
            defaultValue={1}
            min={0}
            max={200}
            step="any"
            required
          />
        </label>
        <button
          className="am-btn am-btn-primary"
          disabled={comparison.isPending}
        >
          {comparison.isPending ? "Comparing…" : "Compare returns"}
        </button>
      </form>
      {comparison.isError && (
        <p role="alert" className="text-neg">
          {comparison.error.message}
        </p>
      )}
      {report && (
        <>
          <RunLabel run={report} />
          <p className="text-xs text-ink-muted">
            {report.commissionBps} bp commission · {report.slippageBps} bp
            slippage · Deterministic rules, no seed
          </p>
          <div className="overflow-x-auto mt-3">
            <table className="w-full text-sm text-right tabular-nums whitespace-nowrap">
              <thead>
                <tr>
                  {[
                    "Rank",
                    "Strategy",
                    "Return",
                    "Sharpe",
                    "Drawdown",
                    "Fills",
                    "Round trips",
                  ].map((label) => (
                    <th key={label} className="px-3 py-2">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {report.rows.map((row, i) => (
                  <tr key={i} className="border-t border-line">
                    <td>{i + 1}</td>
                    <td className="px-3 py-3">{row.name}</td>
                    <td
                      className={row.totalReturn < 0 ? "text-neg" : "text-pos"}
                    >
                      {formatPercentage(row.totalReturn)}
                    </td>
                    <td>{row.sharpeRatio?.toFixed(2) ?? "N/A"}</td>
                    <td>{formatPercentage(row.maxDrawdown)}</td>
                    <td>{row.fills}</td>
                    <td>{row.totalTrades ?? "N/A"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </details>
  );
}
