"""Known-value tests for the shared metric formulas (Task 7)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from app.services import metrics


def test_daily_returns():
    assert metrics.daily_returns([100, 110, 99]).tolist() == pytest.approx([0.1, -0.1])
    assert len(metrics.daily_returns([100])) == 0


def test_sharpe_uses_sample_std_and_252_days():
    r = np.array([0.01, -0.005, 0.02, 0.0, 0.003])
    expected = r.mean() / r.std(ddof=1) * math.sqrt(252)
    assert metrics.sharpe_ratio(r) == pytest.approx(expected)


def test_sortino_uses_downside_deviation_over_all_days():
    r = np.array([0.02, -0.01, 0.03, -0.02])
    downside = math.sqrt((0.01**2 + 0.02**2) / 4)  # all four days count
    expected = r.mean() / downside * math.sqrt(252)
    assert metrics.sortino_ratio(r) == pytest.approx(expected)


def test_flat_series_has_no_sharpe_or_sortino():
    flat = np.zeros(10)
    assert metrics.sharpe_ratio(flat) is None
    assert metrics.sortino_ratio(np.full(10, 0.01)) is None  # no down days


def test_max_drawdown_is_peak_to_trough():
    assert metrics.max_drawdown([100, 120, 90, 130, 117]) == pytest.approx(0.25)
    assert metrics.max_drawdown([100, 101, 102]) == 0.0


def test_historical_var_and_cvar():
    r = np.linspace(-0.10, 0.09, 20)  # -10%, -9%, ... +9%
    q = np.quantile(r, 0.05)
    assert metrics.historical_var(r) == pytest.approx(-q)
    assert metrics.historical_cvar(r) == pytest.approx(-r[r <= q].mean())
    assert metrics.historical_cvar(r) >= metrics.historical_var(r)
    assert metrics.historical_var(r[:5]) is None  # too few days


def test_beta_and_alpha_against_benchmark():
    rng = np.random.default_rng(0)
    b = rng.normal(0.0005, 0.01, 300)
    r = 1.5 * b + 0.0002
    out = metrics.beta_alpha(r, b)
    assert out["beta"] == pytest.approx(1.5)
    assert out["alpha"] == pytest.approx(0.0002 * 252)


def test_trade_stats_over_round_trips():
    s = metrics.trade_stats([0.10, -0.05, 0.02, -0.01])
    assert s["totalTrades"] == 4
    assert s["winRate"] == 0.5
    assert s["profitFactor"] == pytest.approx(0.12 / 0.06)
    assert s["avgWin"] == pytest.approx(0.06)
    assert s["avgLoss"] == pytest.approx(-0.03)
    assert metrics.trade_stats(None)["totalTrades"] is None
    assert metrics.trade_stats([])["winRate"] is None


def test_annualised_return():
    v = 100 * (1.1 ** (np.arange(253) / 252))
    assert metrics.annualised_return(v) == pytest.approx(0.1)
