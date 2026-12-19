#!/usr/bin/env python3
"""Regenerate the README charts and the strategy table from real market data.

Data: daily split- and dividend-adjusted closes from Yahoo Finance (via
yfinance, free, no API key) for the tickers below, over a fixed, completed
window so the output is reproducible. The downloaded dataset and its
provenance are stored in docs/assets/charts/data/, so the charts can be
rebuilt offline and byte-for-byte.

Usage (from the repository root, with code/backend/requirements.txt installed):

    python scripts/generate_readme_charts.py            # rebuild from the stored dataset
    python scripts/generate_readme_charts.py --refresh  # download again from Yahoo Finance
    python scripts/generate_readme_charts.py --check    # verify only, write nothing

The strategies are backtested with the application's own code
(app.services.backtest_runner.run_rule_based_on_prices): same rules, engine,
costs and metric formulas as the /api/v1/backtest endpoint. These are
backtests on historical data, not a record of real trading.

The script exits with status 1 and a clear message when data is missing,
invalid, or no longer matches what the README shows.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "code" / "backend"
OUT_DIR = ROOT / "docs" / "assets" / "charts"
DATA_DIR = OUT_DIR / "data"
PRICES_CSV = DATA_DIR / "prices_close.csv"
EQUITY_CSV = DATA_DIR / "strategy_equity.csv"
METRICS_JSON = DATA_DIR / "metrics.json"
PROVENANCE_JSON = DATA_DIR / "provenance.json"
README = ROOT / "README.md"
SEED_SOURCE = BACKEND / "app" / "main.py"

# The app's tracked universe (Yahoo writes BRK.B as BRK-B) plus SPY as the
# market benchmark.
TICKERS = [
    "SPY",
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "NVDA",
    "META",
    "TSLA",
    "JPM",
    "V",
    "BRK-B",
]
BENCHMARK = "SPY"
START = "2021-01-01"  # inclusive
END = "2025-12-31"  # inclusive
INITIAL_CAPITAL = 100_000.0
TRADING_DAYS = 252
ROLLING_WINDOW = 63  # about three months of trading days

# Strategy parameters are the defaults app/services/backtest_runner.py uses.
STRATEGIES = {
    "momentum": {
        "label": "Momentum",
        "params": {"lookback": 20, "threshold": 0.02},
        "rule": "20-day return above +2% buys, below -2% sells",
    },
    "mean_reversion": {
        "label": "Mean reversion",
        "params": {"lookback": 20, "z_threshold": 1.0},
        "rule": "20-day z-score below -1 buys, above +1 sells",
    },
}
NOT_MEASURED = {
    "rl_agent": "runs on real prices in the app, but training is random, so it is not in this reproducible table",
    "ml_alpha": "runs on real prices in the app, but training is random, so it is not in this reproducible table",
}

TRADES_CSV = DATA_DIR / "strategy_trades.csv"
# Compact copy of the same real data for the web app's research charts.
WEB_DATA_JSON = ROOT / "web-frontend" / "src" / "data" / "researchData.json"
TABLE_START = "<!-- generated:strategy-table:start -->"
TABLE_END = "<!-- generated:strategy-table:end -->"


def rel(path: Path) -> str:
    """Path relative to the repository root, for messages."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


class DataError(Exception):
    """Required data is missing or invalid; the script stops."""


# ---------------------------------------------------------------------------
# Data: fetch, store, validate
# ---------------------------------------------------------------------------


def fetch_from_yahoo() -> tuple[pd.DataFrame, dict]:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise DataError(
            "yfinance is not installed: pip install -r code/backend/requirements.txt"
        ) from exc

    end_exclusive = (pd.Timestamp(END) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        raw = yf.download(
            TICKERS,
            start=START,
            end=end_exclusive,
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False,
        )
    except Exception as exc:  # network errors, rate limits, provider changes
        raise DataError(f"Download from Yahoo Finance failed: {exc}") from exc
    if raw is None or raw.empty or "Close" not in raw:
        raise DataError(
            "Yahoo Finance returned no data (network problem or rate limit?). "
            "Try again later, or run without --refresh to use the stored dataset."
        )
    close = raw["Close"]
    missing = [t for t in TICKERS if t not in close or close[t].isna().all()]
    if missing:
        raise DataError(f"Yahoo Finance returned no prices for: {', '.join(missing)}")
    close = close[TICKERS].copy()
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    close.index.name = "date"
    close = close.round(4)
    provenance = {
        "provider": "Yahoo Finance",
        "library": f"yfinance {yf.__version__}",
        "retrievedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tickers": TICKERS,
        "requestedStart": START,
        "requestedEnd": END,
        "interval": "1d",
        "field": "Close, adjusted for splits and dividends (auto_adjust=True)",
        "currency": "USD",
        "notes": [
            "End-of-day data from a free, unofficial source; not real-time.",
            "Yahoo revises adjusted history after new dividends and splits, so a "
            "later --refresh can shift past values slightly.",
            "Missing values are never filled; the script stops instead.",
        ],
    }
    return close, provenance


def validate_prices(df: pd.DataFrame) -> None:
    problems = []
    if not isinstance(df.index, pd.DatetimeIndex):
        raise DataError("Price index is not a date index")
    if df.index.has_duplicates:
        problems.append(f"{int(df.index.duplicated().sum())} duplicate dates")
    if not df.index.is_monotonic_increasing:
        problems.append("dates are not in increasing order")
    absent = [t for t in TICKERS if t not in df.columns]
    if absent:
        problems.append(f"missing tickers: {', '.join(absent)}")
    else:
        nan_counts = df[TICKERS].isna().sum()
        for ticker, n in nan_counts[nan_counts > 0].items():
            first = df.index[df[ticker].isna()][0].date()
            problems.append(f"{ticker}: {n} missing values (first on {first})")
        if (df[TICKERS] <= 0).any().any():
            problems.append("non-positive prices")
    if len(df):
        if (df.index[0] - pd.Timestamp(START)).days > 7:
            problems.append(f"data starts late: {df.index[0].date()}")
        if (pd.Timestamp(END) - df.index[-1]).days > 7:
            problems.append(f"data ends early: {df.index[-1].date()}")
        gaps = df.index.to_series().diff().dt.days.dropna()
        if len(gaps) and gaps.max() > 6:
            where = gaps.idxmax().date()
            problems.append(f"gap of {int(gaps.max())} days before {where}")
        years = (pd.Timestamp(END) - pd.Timestamp(START)).days / 365.25
        if len(df) < 245 * years:
            problems.append(f"only {len(df)} trading days for {years:.1f} years")
    else:
        problems.append("no rows")
    if problems:
        raise DataError("Price data failed validation: " + "; ".join(problems))


def csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    df.to_csv(buf, date_format="%Y-%m-%d", float_format="%.4f", lineterminator="\n")
    return buf.getvalue().encode()


def load_stored() -> tuple[pd.DataFrame, dict]:
    if not PRICES_CSV.exists() or not PROVENANCE_JSON.exists():
        raise DataError(
            f"Stored dataset not found ({rel(PRICES_CSV)}). "
            "Run with --refresh to download it from Yahoo Finance."
        )
    provenance = json.loads(PROVENANCE_JSON.read_text())
    digest = hashlib.sha256(PRICES_CSV.read_bytes()).hexdigest()
    if digest != provenance.get("sha256"):
        raise DataError(
            f"{rel(PRICES_CSV)} does not match the checksum in "
            f"{rel(PROVENANCE_JSON)}; it was edited by hand. "
            "Run with --refresh to download clean data."
        )
    df = pd.read_csv(PRICES_CSV, index_col="date", parse_dates=["date"])
    return df, provenance


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


@dataclass
class Analysis:
    prices: pd.DataFrame
    provenance: dict
    equity: pd.DataFrame  # columns: strategy labels + "Buy and hold SPY"
    metrics: dict
    allocation: pd.DataFrame
    trades: pd.DataFrame  # date, strategy, side, price


def seeded_positions() -> list[dict]:
    """Read the demo portfolio positions from app/main.py's seed function."""
    tree = ast.parse(SEED_SOURCE.read_text())
    positions = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", None) == "Position"
            and node.keywords
        ):
            kw = {k.arg: k.value for k in node.keywords}
            if {"ticker", "quantity", "current_price", "weight"} <= kw.keys():
                positions.append(
                    {
                        key: ast.literal_eval(kw[key])
                        for key in ("ticker", "quantity", "current_price", "weight")
                    }
                )
    if not positions:
        raise DataError(f"No seeded positions found in {rel(SEED_SOURCE)}")
    return positions


def analyse(prices: pd.DataFrame, provenance: dict) -> Analysis:
    # Same import roots the backend tests use (code/backend/conftest.py).
    for path in (str(BACKEND.parent), str(BACKEND)):
        if path not in sys.path:
            sys.path.insert(0, path)
    from app.services.backtest_runner import run_rule_based_on_prices

    spy = pd.DataFrame({"close": prices[BENCHMARK]})
    first, last = prices.index[0].date(), prices.index[-1].date()
    period = f"{first} to {last}"
    rows, curves, trades = [], {}, []
    benchmark_stats = None
    for key, spec in STRATEGIES.items():
        result = run_rule_based_on_prices(
            key, spec["params"], spy, INITIAL_CAPITAL, symbol=BENCHMARK
        )
        traj = result["trajectory"]
        idx = pd.to_datetime(traj["dates"])
        curves[spec["label"]] = pd.Series(traj["equity"], index=idx)
        curves["Buy and hold SPY"] = pd.Series(traj["benchmark"], index=idx)
        benchmark_stats = result["benchmarkStats"]
        s = result["stats"]
        trades += [{"strategy": spec["label"], **t} for t in result["trades"]]
        rows.append(
            {
                "strategy": spec["label"],
                "type": key,
                "rule": spec["rule"],
                "parameters": spec["params"],
                "totalReturn": round(s["totalReturn"], 6),
                "annualisedReturn": round(s["annualisedReturn"], 6),
                "annualisedVolatility": round(annual_vol(curves[spec["label"]]), 6),
                "sharpeRatio": round(s["sharpeRatio"], 6),
                "maxDrawdown": round(s["maxDrawdown"], 6),
                "completedTrades": result["completedTrades"],
                "openPositionAtEnd": result["openPositionAtEnd"],
            }
        )
    rows.insert(
        0,
        {
            "strategy": "Buy and hold SPY (benchmark)",
            "type": "benchmark",
            "rule": "Buy on the first day, hold to the end, no costs",
            "parameters": {},
            "totalReturn": round(benchmark_stats["totalReturn"], 6),
            "annualisedReturn": round(benchmark_stats["annualisedReturn"], 6),
            "annualisedVolatility": round(annual_vol(curves["Buy and hold SPY"]), 6),
            "sharpeRatio": round(benchmark_stats["sharpeRatio"], 6),
            "maxDrawdown": round(benchmark_stats["maxDrawdown"], 6),
            "completedTrades": 0,
            "openPositionAtEnd": True,
        },
    )
    equity = pd.DataFrame(curves)[
        ["Buy and hold SPY", *[s["label"] for s in STRATEGIES.values()]]
    ]

    positions = seeded_positions()
    real_close = prices.iloc[-1]
    alloc = pd.DataFrame(positions).set_index("ticker")
    seed_value = alloc["quantity"] * alloc["current_price"]
    real_value = alloc["quantity"] * pd.Series(
        {t: real_close[t.replace(".", "-")] for t in alloc.index}
    )
    allocation = pd.DataFrame(
        {
            "Weight field stored in the seed": alloc["weight"] / alloc["weight"].sum(),
            "By seed prices": seed_value / seed_value.sum(),
            f"By Yahoo close on {last}": real_value / real_value.sum(),
        }
    )

    metrics = {
        "period": period,
        "instrument": BENCHMARK,
        "initialCapital": INITIAL_CAPITAL,
        "costs": "0.1% commission and 1 bp slippage per trade (strategies only)",
        "execution": "Signals use each day's close; orders fill at that close",
        "sharpe": "Annualised mean daily return / annualised volatility, risk-free rate 0",
        "strategies": rows,
        "demoPortfolioAllocation": {
            col: {t: round(float(v), 6) for t, v in allocation[col].items()}
            for col in allocation.columns
        },
        "notMeasured": NOT_MEASURED,
    }
    trade_frame = pd.DataFrame(trades, columns=["strategy", "date", "side", "price"])
    return Analysis(prices, provenance, equity, metrics, allocation, trade_frame)


def annual_vol(equity: pd.Series) -> float:
    """Annualised volatility of daily returns, as in backtest_runner."""
    returns = equity.pct_change().dropna()
    return float(returns.std(ddof=0) * np.sqrt(TRADING_DAYS))


# ---------------------------------------------------------------------------
# README table
# ---------------------------------------------------------------------------


def strategy_table(metrics: dict) -> str:
    header = [
        "Strategy",
        "Backtest period",
        "Total return",
        "Sharpe ratio",
        "Maximum drawdown",
        "Completed trades",
    ]
    right = [False, False, True, True, True, True]
    rows = []
    period = f"{metrics['period']}, {metrics['instrument']} daily"
    for r in metrics["strategies"]:
        trades = str(r["completedTrades"])
        if r["type"] == "benchmark":
            trades = "0 (held throughout)"
        elif r["openPositionAtEnd"]:
            trades += " (+1 open)"
        rows.append(
            [
                r["strategy"],
                period,
                f"{r['totalReturn'] * 100:+.1f}%",
                f"{r['sharpeRatio']:.2f}",
                f"{-r['maxDrawdown'] * 100:.1f}%",
                trades,
            ]
        )
    labels = {"rl_agent": "RL agent (`rl_agent`)", "ml_alpha": "ML alpha (`ml_alpha`)"}
    for key, reason in metrics["notMeasured"].items():
        rows.append([labels[key], f"Not yet measured: {reason}"] + ["N/A"] * 4)
    return markdown_table(header, rows, right)


def markdown_table(header: list, rows: list, right: list) -> str:
    """A Markdown table padded the way Prettier pads it, so formatting the
    README leaves it unchanged."""
    widths = [max(3, len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(header)]

    def line(cells):
        padded = [
            c.rjust(w) if right[i] else c.ljust(w)
            for i, (c, w) in enumerate(zip(cells, widths))
        ]
        return "| " + " | ".join(padded) + " |"

    rule = [
        ("-" * (w - 1) + ":") if right[i] else (":" + "-" * (w - 1))
        for i, w in enumerate(widths)
    ]
    return "\n".join([line(header), "| " + " | ".join(rule) + " |", *map(line, rows)])


def normalise_table(text: str) -> str:
    """Compare tables without caring about cell padding."""
    import re

    return "\n".join(
        re.sub(r"-{3,}", "---", re.sub(r"\s*\|\s*", "|", line.strip()))
        for line in text.strip().splitlines()
    )


def readme_table(text: str) -> str:
    if TABLE_START not in text or TABLE_END not in text:
        raise DataError(f"README.md is missing the {TABLE_START} / {TABLE_END} markers")
    return text.split(TABLE_START, 1)[1].split(TABLE_END, 1)[0]


def readme_with_table(text: str, table: str) -> str:
    if TABLE_START not in text or TABLE_END not in text:
        raise DataError(f"README.md is missing the {TABLE_START} / {TABLE_END} markers")
    head, rest = text.split(TABLE_START, 1)
    _, tail = rest.split(TABLE_END, 1)
    return f"{head}{TABLE_START}\n\n{table}\n\n{TABLE_END}{tail}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def web_dataset(a: Analysis) -> dict:
    """Everything the web research charts draw, from the same analysis as
    the README charts: weekly equity and drawdown, calendar-year returns,
    per-stock statistics, return correlations and every trade."""
    eq = a.equity
    weekly = eq.resample("W-FRI").last().dropna()
    dd = (eq / eq.cummax() - 1).resample("W-FRI").min().dropna()

    def rows(frame: pd.DataFrame, digits: int) -> list[dict]:
        return [
            {
                "date": str(idx.date()),
                **{c: round(float(v), digits) for c, v in r.items()},
            }
            for idx, r in frame.iterrows()
        ]

    year_end = eq.groupby(eq.index.year).last()
    start = pd.concat([eq.iloc[[0]], year_end.iloc[:-1]]).set_axis(year_end.index)
    yearly = [
        {"year": int(y), **{c: round(float(v), 4) for c, v in r.items()}}
        for y, r in (year_end / start - 1).iterrows()
    ]

    rets = a.prices.pct_change().dropna()
    days = len(rets)
    assets = []
    for t in a.prices.columns:
        px = a.prices[t]
        total = px.iloc[-1] / px.iloc[0] - 1
        ann = (1 + total) ** (252 / days) - 1
        vol = rets[t].std(ddof=1) * np.sqrt(252)
        assets.append(
            {
                "ticker": t,
                "totalReturn": round(float(total), 4),
                "annualisedReturn": round(float(ann), 4),
                "annualisedVolatility": round(float(vol), 4),
                "sharpeRatio": round(
                    float(rets[t].mean() / rets[t].std(ddof=1) * np.sqrt(252)), 3
                ),
                "maxDrawdown": round(float(-(px / px.cummax() - 1).min()), 4),
            }
        )
    corr = rets.corr()
    return {
        "source": f"{a.provenance['provider']} daily closes (delayed, adjusted)",
        "period": a.metrics["period"],
        "instrument": a.metrics["instrument"],
        "initialCapital": a.metrics["initialCapital"],
        "strategies": list(eq.columns),
        "equityWeekly": rows(weekly, 0),
        "drawdownWeekly": rows(dd, 4),
        "yearlyReturns": yearly,
        "assets": assets,
        "correlation": {
            "tickers": list(corr.columns),
            "matrix": [[round(float(v), 2) for v in row] for row in corr.values],
        },
        "trades": [
            {k: (round(float(v), 2) if k == "price" else str(v)) for k, v in r.items()}
            for r in a.trades.to_dict("records")
        ],
    }


def web_json(a: Analysis) -> str:
    return json.dumps(web_dataset(a), separators=(",", ":")) + "\n"


def write_outputs(a: Analysis, fresh_prices: bool) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if fresh_prices:
        data = csv_bytes(a.prices)
        PRICES_CSV.write_bytes(data)
        a.provenance.update(
            {
                "rows": len(a.prices),
                "firstDate": str(a.prices.index[0].date()),
                "lastDate": str(a.prices.index[-1].date()),
                "file": str(rel(PRICES_CSV)),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
        PROVENANCE_JSON.write_text(json.dumps(a.provenance, indent=2) + "\n")
    EQUITY_CSV.write_bytes(csv_bytes(a.equity.rename_axis("date")))
    TRADES_CSV.write_text(
        a.trades.to_csv(index=False, float_format="%.4f", lineterminator="\n")
    )
    METRICS_JSON.write_text(json.dumps(a.metrics, indent=2) + "\n")
    WEB_DATA_JSON.write_text(web_json(a))
    README.write_text(readme_with_table(README.read_text(), strategy_table(a.metrics)))


def check(a: Analysis) -> list[str]:
    errors = []
    if not METRICS_JSON.exists() or json.loads(METRICS_JSON.read_text()) != a.metrics:
        errors.append(f"{rel(METRICS_JSON)} is out of date")
    if not WEB_DATA_JSON.exists() or WEB_DATA_JSON.read_text() != web_json(a):
        errors.append(f"{rel(WEB_DATA_JSON)} is out of date")
    current = normalise_table(readme_table(README.read_text()))
    if current != normalise_table(strategy_table(a.metrics)):
        errors.append(
            "The strategy table in README.md does not match the computed metrics"
        )
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from readme_chart_plots import CHART_NAMES

    for name in CHART_NAMES:
        path = OUT_DIR / f"{name}.svg"
        if not path.exists():
            errors.append(f"missing chart {rel(path)}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--refresh",
        action="store_true",
        help="download the dataset again from Yahoo Finance",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="verify the stored data, metrics and README table; write nothing",
    )
    args = parser.parse_args(argv)
    try:
        if args.refresh:
            prices, provenance = fetch_from_yahoo()
        else:
            prices, provenance = load_stored()
        validate_prices(prices)
        analysis = analyse(prices, provenance)
        if args.check:
            errors = check(analysis)
            if errors:
                raise DataError(
                    "; ".join(errors)
                    + ". Run scripts/generate_readme_charts.py to update."
                )
            print("OK: dataset, metrics and README strategy table are consistent.")
            return 0
        write_outputs(analysis, fresh_prices=args.refresh)
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from readme_chart_plots import draw_all

        written = draw_all(analysis, OUT_DIR, INITIAL_CAPITAL, BENCHMARK)
    except DataError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"Dataset: {len(prices)} trading days, {prices.index[0].date()} to {prices.index[-1].date()}"
    )
    for row in analysis.metrics["strategies"]:
        print(
            f"  {row['strategy']:<30} return {row['totalReturn'] * 100:+7.1f}%  "
            f"Sharpe {row['sharpeRatio']:5.2f}  max DD {row['maxDrawdown'] * 100:5.1f}%  "
            f"trades {row['completedTrades']}"
        )
    print(f"Wrote {len(written)} charts to {rel(OUT_DIR)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
