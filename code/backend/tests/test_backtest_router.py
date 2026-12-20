"""
HTTP-level tests for the rewritten POST /api/v1/backtest/.

test_api.py and test_frontend_contracts.py already cover the happy path
against the seeded demo strategies; these tests cover the error paths and
the equity-curve field that previously existed in the response dict but
was silently dropped by FastAPI's response_model filtering (BacktestResult
didn't declare an equityCurve field) - the exact bug that made the
frontend's Backtest page chart always render empty.
"""

import os
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.main import app  # noqa: E402

client = TestClient(app)


class TestBacktestErrorPaths:
    def test_unknown_strategy_returns_404(self) -> None:
        response = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": "does-not-exist",
                "startDate": "2023-01-01",
                "endDate": "2023-06-30",
                "initialCapital": 100000.0,
            },
        )
        assert response.status_code == 404

    def test_unsupported_strategy_type_returns_422(self) -> None:
        create = client.post(
            "/api/v1/strategies/",
            json={
                "name": "Bogus Strategy",
                "description": "test",
                "type": "not_a_real_type",
                "parameters": {},
            },
        )
        assert create.status_code in (200, 201), create.text
        strategy_id = create.json()["id"]

        response = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": strategy_id,
                "startDate": "2023-01-01",
                "endDate": "2023-06-30",
                "initialCapital": 100000.0,
            },
        )
        assert response.status_code == 422


class TestBacktestEquityCurve:
    def test_response_includes_equity_curve(self) -> None:
        """The exact regression this fixes: the response used to compute
        an equity curve but never actually returned it to the client."""
        strategies = client.get("/api/v1/strategies/").json()
        momentum_strategy = next(s for s in strategies if s["type"] == "momentum")

        response = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": momentum_strategy["id"],
                "startDate": "2023-01-01",
                "endDate": "2023-06-30",
                "initialCapital": 100000.0,
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert "equityCurve" in body
        assert len(body["equityCurve"]) > 0
        point = body["equityCurve"][0]
        assert {"date", "equity", "benchmark", "drawdown"} == set(point.keys())


class TestBacktestUsesFeedPrices:
    """Rule-based API backtests run on the market data feed (synthetic in
    tests, delayed Yahoo Finance in the app) and say which."""

    def test_momentum_backtest_is_labelled_with_symbol_and_source(self) -> None:
        response = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": "strat-001",
                "startDate": "2024-01-01",
                "endDate": "2024-12-31",
                "initialCapital": 100000.0,
            },
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["symbol"] == "SPY"
        assert body["priceSource"] == "synthetic (synthetic)"
        assert body["equityCurve"][0]["date"] >= "2024-01-01"

    def test_backtest_result_is_saved_to_the_strategy(self) -> None:
        """The strategy card shows the latest measured backtest, not N/A."""
        body = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": "strat-001",
                "startDate": "2024-01-01",
                "endDate": "2024-12-31",
                "initialCapital": 100000.0,
            },
        ).json()
        perf = client.get("/api/v1/strategies/strat-001").json()["performance"]
        assert perf["totalReturn"] == body["totalReturn"]
        assert perf["maxDrawdown"] == body["maxDrawdown"]
        # Beta and alpha are measured against the run's benchmark.
        assert perf["beta"] is not None and perf["alpha"] is not None
        curve = client.get("/api/v1/strategies/strat-001/equity-curve").json()
        assert len(curve["equityCurve"]) == len(body["equityCurve"])
        assert curve["equityCurve"][-1]["value"] == body["equityCurve"][-1]["equity"]
        assert curve["basis"].startswith("Latest backtest")
        runs = client.get("/api/v1/strategies/strat-001/backtests")
        if runs.status_code == 200:
            assert any(r["id"] == body["id"] for r in runs.json())

    def test_too_short_range_returns_422(self) -> None:
        response = client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": "strat-001",
                "startDate": "2024-01-01",
                "endDate": "2024-01-10",
                "initialCapital": 100000.0,
            },
        )
        assert response.status_code == 422


class TestModelStrategiesUseFeedPrices:
    def _strategy(self, kind: str, parameters: dict) -> str:
        created = client.post(
            "/api/v1/strategies/",
            json={
                "name": f"Tiny {kind}",
                "description": "test",
                "type": kind,
                "parameters": parameters,
            },
        )
        assert created.status_code in (200, 201), created.text
        return created.json()["id"]

    def _run(self, strategy_id: str):
        return client.post(
            "/api/v1/backtest/",
            json={
                "strategyId": strategy_id,
                "startDate": "2023-01-01",
                "endDate": "2023-12-31",
                "initialCapital": 100000.0,
            },
        )

    def test_rl_agent_runs_on_feed_prices_of_its_tickers(self) -> None:
        sid = self._strategy(
            "rl_agent", {"n_assets": 2, "episodes": 1, "max_steps": 10}
        )
        response = self._run(sid)
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["seed"] == 0
        assert body["episodes"] == 1
        assert isinstance(body["validationReturn"], float)
        assert body["testStart"] == body["equityCurve"][0]["date"]
        assert body["testEnd"] == body["equityCurve"][-1]["date"]
        assert self._run(sid).json()["equityCurve"] == body["equityCurve"]
        assert body["symbol"] == "AAPL,MSFT"
        assert body["priceSource"] == "synthetic (synthetic)"
        # Evaluated only on the held-out last 20% of the year.
        assert body["equityCurve"][0]["date"] >= "2023-10-01"

    def test_ml_alpha_runs_on_feed_prices(self) -> None:
        sid = self._strategy(
            "ml_alpha",
            {"symbol": "MSFT", "epochs": 1, "d_model": 8, "dff": 16, "num_layers": 1},
        )
        response = self._run(sid)
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["symbol"] == "MSFT"
        assert body["priceSource"] == "synthetic (synthetic)"


def test_compare_spy_uses_common_costs_and_labels():
    body = {
        "initialCapital": 100000,
        "startDate": "2023-01-01",
        "endDate": "2023-12-31",
        "commissionBps": 0,
        "slippageBps": 0,
    }

    def compare(cost):
        response = client.post(
            "/api/v1/backtest/compare", json={**body, "commissionBps": cost}
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert "synthetic" in result["priceSource"]
        assert len(result["rows"]) >= 3
        assert result["rows"] == sorted(result["rows"], key=lambda r: -r["totalReturn"])
        benchmark = next(r for r in result["rows"] if r["name"] == "Buy and hold SPY")
        assert benchmark["fills"] == 1
        return benchmark["totalReturn"]

    assert compare(0) > compare(100)
