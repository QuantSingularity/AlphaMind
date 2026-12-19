"""
Tests for app.services.backtest_runner.

Previously StrategyService.create_backtest only ever wrote a "pending" DB
row - nothing in the codebase ever actually ran a simulation, and nothing
in the backend ever imported ai_models at all. These tests exercise
run_backtest for real, for every strategy_type the Strategy model
supports, to prove the ai_models integration (rl_agent, ml_alpha) and the
BacktestEngine wiring (momentum, mean_reversion) both genuinely work end
to end - not mocked.
"""

from __future__ import annotations

import pytest
from app.services.backtest_runner import run_backtest, run_backtest_detailed

_RESULT_KEYS = {
    "final_capital",
    "total_return",
    "sharpe_ratio",
    "max_drawdown",
    "total_trades",
    "win_rate",
}


class TestRuleBasedBacktests:
    """momentum / mean_reversion - fast, no ML, deterministic given a seed."""

    def test_momentum_backtest_runs(self) -> None:
        result = run_backtest(
            strategy_type="momentum",
            parameters={
                "symbol": "AAPL",
                "lookback": 10,
                "threshold": 0.01,
                "seed": 42,
            },
            start_date="2023-01-01",
            end_date="2023-06-30",
            initial_capital=100_000.0,
        )
        assert _RESULT_KEYS.issubset(result.keys())
        assert result["final_capital"] > 0

    def test_mean_reversion_backtest_runs(self) -> None:
        result = run_backtest(
            strategy_type="mean_reversion",
            parameters={
                "symbol": "MSFT",
                "lookback": 15,
                "z_threshold": 1.2,
                "seed": 7,
            },
            start_date="2023-01-01",
            end_date="2023-06-30",
            initial_capital=50_000.0,
        )
        assert _RESULT_KEYS.issubset(result.keys())
        assert result["final_capital"] > 0

    def test_same_seed_is_deterministic(self) -> None:
        params = {"symbol": "AAPL", "lookback": 10, "threshold": 0.01, "seed": 99}
        r1 = run_backtest("momentum", params, "2023-01-01", "2023-04-01", 10_000.0)
        r2 = run_backtest("momentum", params, "2023-01-01", "2023-04-01", 10_000.0)
        assert r1 == r2

    def test_short_date_range_still_runs(self) -> None:
        """A short window with a lookback longer than the window shouldn't crash -
        signals should just come back "flat" until there's enough history."""
        result = run_backtest(
            strategy_type="momentum",
            parameters={"symbol": "AAPL", "lookback": 20, "seed": 1},
            start_date="2023-01-01",
            end_date="2023-01-15",
            initial_capital=10_000.0,
        )
        assert result["final_capital"] == pytest.approx(10_000.0, rel=0.05)


class TestRLAgentBacktest:
    """rl_agent - genuinely trains an ai_models.agents agent."""

    def test_ddpg_backtest_runs(self) -> None:
        result = run_backtest(
            strategy_type="rl_agent",
            parameters={
                "algorithm": "ddpg",
                "n_assets": 2,
                "episodes": 2,
                "max_steps": 15,
                "seed": 1,
            },
            start_date="2023-01-01",
            end_date="2023-03-01",
            initial_capital=10_000.0,
        )
        assert _RESULT_KEYS.issubset(result.keys())
        assert result["algorithm"] == "ddpg"
        assert result["final_capital"] > 0
        # Continuous rebalancing has no round trips to count (Task 7).
        assert result["total_trades"] is None
        assert result["win_rate"] is None

    def test_unknown_algorithm_falls_back_to_ddpg(self, monkeypatch) -> None:
        import builtins

        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "stable_baselines3" or name.startswith("stable_baselines3."):
                raise ImportError
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)

        result = run_backtest(
            strategy_type="rl_agent",
            parameters={
                "algorithm": "ppo",
                "n_assets": 2,
                "episodes": 1,
                "max_steps": 10,
                "seed": 1,
            },
            start_date="2023-01-01",
            end_date="2023-02-01",
            initial_capital=10_000.0,
        )
        assert result["algorithm"] == "ddpg"


class TestMLAlphaBacktest:
    """ml_alpha - genuinely trains ai_models.forecasting.AdvancedTimeSeriesForecaster."""

    def test_ml_alpha_backtest_runs(self) -> None:
        result = run_backtest(
            strategy_type="ml_alpha",
            parameters={
                "symbol": "GOOG",
                "input_seq_length": 10,
                "epochs": 1,
                "d_model": 8,
                "num_heads": 2,
                "num_layers": 1,
                "dff": 16,
                "seed": 3,
            },
            start_date="2023-01-01",
            end_date="2023-08-01",
            initial_capital=100_000.0,
        )
        assert _RESULT_KEYS.issubset(result.keys())
        assert result["final_capital"] > 0

    def test_ml_alpha_one_prediction_per_test_day(self, monkeypatch) -> None:
        """Regression (Task 6): predict returned the whole output sequence,
        so ml_alpha paired input_seq_length times too many predictions with
        its trading dates. Each out-of-sample window must give one signal."""
        from ai_models.forecasting import AdvancedTimeSeriesForecaster

        calls = []
        original = AdvancedTimeSeriesForecaster.predict

        def recording_predict(self, x):
            out = original(self, x)
            calls.append((x.shape, out.shape))
            return out

        monkeypatch.setattr(AdvancedTimeSeriesForecaster, "predict", recording_predict)
        run_backtest(
            strategy_type="ml_alpha",
            parameters={"epochs": 1, "input_seq_length": 10, "seed": 3},
            start_date="2023-01-01",
            end_date="2023-06-30",
            initial_capital=100_000,
        )
        (x_shape, out_shape) = calls[-1]
        assert out_shape == (x_shape[0], 1)

    def test_ml_alpha_too_short_range_raises(self) -> None:
        with pytest.raises(ValueError):
            run_backtest(
                strategy_type="ml_alpha",
                parameters={"symbol": "AAPL", "input_seq_length": 60},
                start_date="2023-01-01",
                end_date="2023-01-20",
                initial_capital=10_000.0,
            )


class TestUnsupportedStrategyType:
    def test_unknown_type_raises(self) -> None:
        with pytest.raises(ValueError):
            run_backtest(
                strategy_type="not_a_real_type",
                parameters={},
                start_date="2023-01-01",
                end_date="2023-06-01",
                initial_capital=10_000.0,
            )


class TestRunBacktestDetailed:
    """run_backtest_detailed - the full field set + equity curve that
    POST /api/v1/backtest/ (app/api/v1/routers/backtest.py) returns."""

    _FULL_KEYS = {
        "finalCapital",
        "totalReturn",
        "annualisedReturn",
        "sharpeRatio",
        "sortinoRatio",
        "calmarRatio",
        "maxDrawdown",
        "maxDrawdownDuration",
        "winRate",
        "profitFactor",
        "totalTrades",
        "avgWin",
        "avgLoss",
        "bestMonth",
        "worstMonth",
        "equityCurve",
    }

    def test_momentum_detailed_has_all_fields(self) -> None:
        result = run_backtest_detailed(
            strategy_type="momentum",
            parameters={"symbol": "AAPL", "lookback": 10, "seed": 1},
            start_date="2023-01-01",
            end_date="2023-06-30",
            initial_capital=100_000.0,
        )
        assert self._FULL_KEYS.issubset(result.keys())
        assert len(result["equityCurve"]) > 0
        point = result["equityCurve"][0]
        assert {"date", "equity", "benchmark", "drawdown"} == set(point.keys())

    def test_rl_agent_detailed_has_equity_curve(self) -> None:
        result = run_backtest_detailed(
            strategy_type="rl_agent",
            parameters={"n_assets": 2, "episodes": 2, "max_steps": 15, "seed": 1},
            start_date="2023-01-01",
            end_date="2023-03-01",
            initial_capital=10_000.0,
        )
        assert self._FULL_KEYS.issubset(result.keys())
        assert len(result["equityCurve"]) > 0
        assert result["equityCurve"][0]["equity"] == pytest.approx(10_000.0, rel=0.01)

    def test_equity_curve_first_point_is_initial_capital(self) -> None:
        result = run_backtest_detailed(
            strategy_type="mean_reversion",
            parameters={"symbol": "MSFT", "lookback": 10, "seed": 2},
            start_date="2023-01-01",
            end_date="2023-04-01",
            initial_capital=50_000.0,
        )
        assert result["equityCurve"][0]["equity"] == pytest.approx(50_000.0, abs=1.0)

    def test_default_rl_parameters_stay_fast(self) -> None:
        """The demo 'rl_agent' strategy seeded by app.main has no
        episodes/max_steps in its parameters at all - the defaults must be
        small enough that this still runs synchronously in a reasonable
        time inside an HTTP request."""
        import time

        t0 = time.time()
        run_backtest_detailed(
            strategy_type="rl_agent",
            parameters={"actor_lr": 0.0001, "critic_lr": 0.001, "gamma": 0.99},
            start_date="2023-01-01",
            end_date="2023-12-31",
            initial_capital=100_000.0,
        )
        assert time.time() - t0 < 15.0


class TestRuleBasedOnSuppliedPrices:
    """run_rule_based_on_prices - the path the README charts use with real
    Yahoo Finance history (scripts/generate_readme_charts.py)."""

    @staticmethod
    def _rise_then_fall():
        import numpy as np
        import pandas as pd

        dates = pd.bdate_range("2024-01-01", periods=80)
        close = np.concatenate([np.linspace(100, 150, 40), np.linspace(150, 90, 40)])
        return pd.DataFrame({"close": close}, index=dates)

    def test_momentum_completes_one_round_trip(self) -> None:
        from app.services.backtest_runner import run_rule_based_on_prices

        prices = self._rise_then_fall()
        result = run_rule_based_on_prices(
            "momentum", {"lookback": 5, "threshold": 0.02}, prices, 100_000.0
        )
        # Buys on the way up, sells once the 5-day return turns negative.
        assert result["completedTrades"] == 1
        assert result["openPositionAtEnd"] is False
        sides = [t["side"] for t in result["trades"]]
        assert sides == ["buy", "sell"]
        assert result["trades"][0]["date"] < result["trades"][1]["date"]
        assert len(result["trajectory"]["dates"]) == len(prices)

    def test_benchmark_is_buy_and_hold_of_the_series(self) -> None:
        from app.services.backtest_runner import run_rule_based_on_prices

        prices = self._rise_then_fall()
        result = run_rule_based_on_prices(
            "mean_reversion", {"lookback": 10, "z_threshold": 1.0}, prices, 1_000.0
        )
        expected = prices["close"].iloc[-1] / prices["close"].iloc[0] - 1
        assert result["benchmarkStats"]["totalReturn"] == pytest.approx(expected)
        assert result["benchmarkStats"]["maxDrawdown"] == pytest.approx(0.4)

    def test_rejects_unsupported_input(self) -> None:
        import pandas as pd
        from app.services.backtest_runner import run_rule_based_on_prices

        prices = self._rise_then_fall()
        with pytest.raises(ValueError):
            run_rule_based_on_prices("rl_agent", {}, prices, 1_000.0)
        with pytest.raises(ValueError):
            run_rule_based_on_prices(
                "momentum", {}, prices.reset_index(drop=True), 1_000.0
            )
        with pytest.raises(ValueError):
            run_rule_based_on_prices(
                "momentum", {}, pd.DataFrame({"open": [1.0, 2.0]}), 1_000.0
            )


class TestTask7Consistency:
    """Trade counts are round trips; the engine honours both date bounds."""

    def test_total_trades_counts_round_trips_not_days(self) -> None:
        import numpy as np
        import pandas as pd
        from app.services.backtest_runner import run_rule_based_on_prices

        idx = pd.bdate_range("2023-01-02", periods=120)
        close = 100 + 10 * np.sin(np.arange(120) / 6)
        prices = pd.DataFrame(
            {"open": close, "high": close, "low": close, "close": close, "volume": 1e6},
            index=idx,
        )
        out = run_rule_based_on_prices(
            "mean_reversion", {"lookback": 10, "z_threshold": 1.0}, prices, 10_000.0
        )
        stats = out["stats"]
        assert stats["totalTrades"] == out["completedTrades"]
        assert stats["totalTrades"] < len(idx) / 2
        sells = [t for t in out["trades"] if t["side"] == "sell"]
        assert len(sells) == out["completedTrades"]
        if stats["totalTrades"]:
            assert 0 <= stats["winRate"] <= 1

    def test_engine_keeps_start_date_when_end_date_given(self) -> None:
        import pandas as pd
        from backend.market_data.backtesting import BacktestEngine

        idx = pd.bdate_range("2023-01-02", periods=60)
        df = pd.DataFrame({"close": range(60)}, index=idx)
        engine = BacktestEngine(
            {"X": df}, initial_cash=1000, start_date="2023-02-01", end_date="2023-02-28"
        )
        engine._prepare_data("2023-02-01", "2023-02-28")
        assert engine.dates[0] >= pd.Timestamp("2023-02-01")
        assert engine.dates[-1] <= pd.Timestamp("2023-02-28")
