"""Offline sensitivity check using the repository's verified daily closes."""

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone

from generate_readme_charts import BACKEND, load_stored, validate_prices


def evaluate(seeds, episodes, verify_repeat):
    sys.path[:0] = [str(BACKEND), str(BACKEND.parent)]
    import torch
    from app.services.backtest_runner import run_rl_agent_on_prices

    torch.set_num_threads(1)
    prices, _ = load_stored()
    validate_prices(prices)
    closes = prices[["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA"]]
    # The checked-in data contain no volumes. Never fabricate a volume signal.
    volumes = closes * 0.0

    def run(seed):
        return run_rl_agent_on_prices(
            {"seed": seed, "episodes": episodes, "max_steps": 60},
            closes,
            volumes,
            100000.0,
        )["stats"]

    rows = []
    for seed in seeds:
        stats = run(seed)
        if verify_repeat and not rows and stats != run(seed):
            raise RuntimeError("Repeated first seed produced different results")
        rows.append(
            {
                k: stats[k]
                for k in (
                    "seed",
                    "validationReturn",
                    "totalReturn",
                    "sharpeRatio",
                    "maxDrawdown",
                    "totalTrades",
                )
            }
        )
    test = prices.loc[stats["testStart"] : stats["testEnd"]]
    returns = [row["totalReturn"] for row in rows]
    return {
        "ranAt": datetime.now(timezone.utc).isoformat(),
        "source": "Stored Yahoo Finance adjusted closes, no volume feature",
        "testStart": stats["testStart"],
        "testEnd": stats["testEnd"],
        "episodes": episodes,
        "stepsPerEpisode": 60,
        "assets": list(closes.columns),
        "firstSeedRepeatVerified": verify_repeat,
        "meanTestReturn": statistics.mean(returns),
        "sampleStdDev": statistics.stdev(returns) if len(rows) > 1 else None,
        "spyGrossReturn": float(test.SPY.iloc[-1] / test.SPY.iloc[0] - 1),
        "equalWeightGrossReturn": float(
            (test[closes.columns].iloc[-1] / test[closes.columns].iloc[0]).mean() - 1
        ),
        "runs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 42, 99])
    parser.add_argument("--episodes", type=int, default=25)
    parser.add_argument("--verify-repeat", action="store_true")
    args = parser.parse_args()
    if len(set(args.seeds)) != len(args.seeds):
        parser.error("Use distinct seeds")
    print(
        json.dumps(
            evaluate(args.seeds, args.episodes, args.verify_repeat),
            allow_nan=False,
            indent=2,
        )
    )
