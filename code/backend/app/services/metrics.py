"""
One set of performance and risk formulas, used by the portfolio, risk and
backtest services so the same equity curve gives the same numbers on every
page (Task 7).

Conventions
-----------
- Inputs are daily values (an equity curve) or daily simple returns.
- 252 trading days a year; the risk-free rate is 0% everywhere, so Sharpe
  and Sortino measure return per unit of risk, not excess over cash.
- Volatility uses the sample standard deviation (ddof=1).
- Sortino divides by the downside deviation: the root mean square of the
  returns below 0, taken over all days (days above 0 count as 0).
- VaR and CVaR are historical, one-day, 95%: VaR is the loss at the 5th
  percentile of daily returns; CVaR is the average loss on the days at or
  beyond it. Both are returned as positive fractions of the starting value.
- Max drawdown is the largest peak-to-trough fall, a positive fraction.
- Beta and alpha are measured against a benchmark's daily returns; alpha is
  annualised.

Every function returns None when there is not enough data, never a
made-up default.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

import numpy as np

TRADING_DAYS = 252
RISK_FREE_RATE = 0.0
CONFIDENCE = 0.95


def daily_returns(values: Sequence[float]) -> np.ndarray:
    v = np.asarray(values, dtype=float)
    if len(v) < 2:
        return np.array([])
    prev = v[:-1]
    return np.where(prev != 0, np.diff(v) / np.where(prev == 0, 1, prev), 0.0)


def _enough(r: np.ndarray, n: int = 2) -> bool:
    return len(r) >= n


def annualised_volatility(r: np.ndarray) -> Optional[float]:
    if not _enough(r):
        return None
    return float(np.std(r, ddof=1) * math.sqrt(TRADING_DAYS))


def annualised_return(values: Sequence[float]) -> Optional[float]:
    """Compound annual growth rate of an equity curve."""
    v = np.asarray(values, dtype=float)
    if len(v) < 2 or v[0] <= 0:
        return None
    growth = v[-1] / v[0]
    if growth <= 0:
        return -1.0
    return float(growth ** (TRADING_DAYS / (len(v) - 1)) - 1)


def sharpe_ratio(r: np.ndarray) -> Optional[float]:
    if not _enough(r):
        return None
    sd = np.std(r, ddof=1)
    if sd == 0:
        return None
    excess = np.mean(r) - RISK_FREE_RATE / TRADING_DAYS
    return float(excess / sd * math.sqrt(TRADING_DAYS))


def sortino_ratio(r: np.ndarray) -> Optional[float]:
    if not _enough(r):
        return None
    excess = r - RISK_FREE_RATE / TRADING_DAYS
    downside = math.sqrt(float(np.mean(np.minimum(excess, 0.0) ** 2)))
    if downside == 0:
        return None
    return float(np.mean(excess) / downside * math.sqrt(TRADING_DAYS))


def drawdowns(values: Sequence[float]) -> np.ndarray:
    """Fall from the running peak on each day (0 or negative fractions)."""
    v = np.asarray(values, dtype=float)
    if not len(v):
        return np.array([])
    peak = np.maximum.accumulate(v)
    return np.where(peak > 0, (v - peak) / np.where(peak == 0, 1, peak), 0.0)


def max_drawdown(values: Sequence[float]) -> Optional[float]:
    dd = drawdowns(values)
    if len(dd) < 2:
        return None
    return float(-dd.min())


def historical_var(r: np.ndarray) -> Optional[float]:
    if not _enough(r, 20):
        return None
    return float(max(-np.quantile(r, 1 - CONFIDENCE), 0.0))


def historical_cvar(r: np.ndarray) -> Optional[float]:
    if not _enough(r, 20):
        return None
    cutoff = np.quantile(r, 1 - CONFIDENCE)
    tail = r[r <= cutoff]
    return float(max(-tail.mean(), 0.0))


def beta_alpha(r: np.ndarray, benchmark: np.ndarray) -> Dict[str, Optional[float]]:
    if len(r) != len(benchmark) or not _enough(r, 20):
        return {"beta": None, "alpha": None}
    var_b = np.var(benchmark, ddof=1)
    if var_b == 0:
        return {"beta": None, "alpha": None}
    beta = float(np.cov(r, benchmark, ddof=1)[0, 1] / var_b)
    alpha = float((np.mean(r) - beta * np.mean(benchmark)) * TRADING_DAYS)
    return {"beta": beta, "alpha": alpha}


def trade_stats(trade_returns: Optional[Sequence[float]]) -> Dict[str, Optional[float]]:
    """Win rate, profit factor and average win/loss over completed round
    trips (one buy and the sell that closes it), each given as its return."""
    if trade_returns is None:
        return {
            "totalTrades": None,
            "winRate": None,
            "profitFactor": None,
            "avgWin": None,
            "avgLoss": None,
        }
    t = np.asarray(trade_returns, dtype=float)
    wins, losses = t[t > 0], t[t < 0]
    return {
        "totalTrades": int(len(t)),
        "winRate": float(len(wins) / len(t)) if len(t) else None,
        "profitFactor": (
            float(wins.sum() / -losses.sum()) if len(losses) and len(wins) else None
        ),
        "avgWin": float(wins.mean()) if len(wins) else None,
        "avgLoss": float(losses.mean()) if len(losses) else None,
    }


def curve_metrics(
    values: Sequence[float], benchmark_values: Optional[Sequence[float]] = None
) -> Dict[str, Optional[float]]:
    """The shared metric set for one daily equity curve."""
    r = daily_returns(values)
    out: Dict[str, Optional[float]] = {
        "annualisedReturn": annualised_return(values),
        "volatility": annualised_volatility(r),
        "sharpeRatio": sharpe_ratio(r),
        "sortinoRatio": sortino_ratio(r),
        "maxDrawdown": max_drawdown(values),
        "var95": historical_var(r),
        "cvar95": historical_cvar(r),
        "beta": None,
        "alpha": None,
    }
    if benchmark_values is not None:
        out.update(beta_alpha(r, daily_returns(benchmark_values)))
    return out


def rounded(
    d: Dict[str, Optional[float]], digits: int = 4
) -> Dict[str, Optional[float]]:
    return {k: (round(v, digits) if isinstance(v, float) else v) for k, v in d.items()}


__all__: List[str] = [
    "TRADING_DAYS",
    "RISK_FREE_RATE",
    "daily_returns",
    "annualised_volatility",
    "annualised_return",
    "sharpe_ratio",
    "sortino_ratio",
    "drawdowns",
    "max_drawdown",
    "historical_var",
    "historical_cvar",
    "beta_alpha",
    "trade_stats",
    "curve_metrics",
    "rounded",
]
