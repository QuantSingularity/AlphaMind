"""Tests for RiskService - measured from a year of (synthetic, in tests)
daily closes with the shared formulas (Task 7)."""

from __future__ import annotations

import numpy as np
import pytest
from app.services import metrics
from app.services.market_data_service import MarketDataService
from app.services.portfolio_service import PortfolioService
from app.services.risk_service import RiskService
from tests.conftest import seed_positions

KEYS = {
    "var",
    "cvar",
    "sharpeRatio",
    "sortinoRatio",
    "maxDrawdown",
    "beta",
    "correlation",
    "volatility",
}


def market() -> MarketDataService:
    return MarketDataService(mode="synthetic")


@pytest.mark.asyncio
class TestRiskService:
    async def test_metrics_are_measured_from_holdings_history(self, db_session):
        await seed_positions(db_session)
        m = await RiskService(db_session, market=market()).get_risk_metrics()
        assert set(m) == KEYS
        assert all(v is not None for v in m.values())
        assert m["cvar"] >= m["var"] > 0
        assert m["maxDrawdown"] >= 0
        assert m["volatility"] > 0
        assert -1 <= m["correlation"] <= 1

    async def test_risk_matches_portfolio_1y_metrics(self, db_session):
        """Same curve, same formulas: the two pages must agree."""
        await seed_positions(db_session)
        mk = market()
        risk = await RiskService(db_session, market=mk).get_risk_metrics()
        perf = await PortfolioService(db_session, market=mk).get_performance("1Y")
        for key in ("sharpeRatio", "sortinoRatio", "maxDrawdown", "volatility", "beta"):
            assert risk[key] == perf["metrics"][key], key
        assert risk["var"] == pytest.approx(perf["metrics"]["var95"] * 100, abs=1e-3)

    async def test_var_matches_the_formula_on_the_curve(self, db_session):
        await seed_positions(db_session)
        mk = market()
        h = await PortfolioService(db_session, market=mk).holdings_history(
            "port-001", 365
        )
        r = metrics.daily_returns(h["curve"])
        expected = -np.quantile(r, 0.05) * 100
        m = await RiskService(db_session, market=mk).get_risk_metrics()
        assert m["var"] == pytest.approx(expected, abs=1e-3)

    async def test_without_feed_or_positions_nothing_is_invented(self, db_session):
        assert set((await RiskService(db_session).get_risk_metrics()).values()) == {
            None
        }
        await seed_positions(db_session)
        assert set((await RiskService(db_session).get_risk_metrics()).values()) == {
            None
        }

    async def test_stress_scenarios_apply_shock_to_holdings(self, db_session):
        await seed_positions(db_session)
        scenarios = await RiskService(db_session).get_stress_scenarios()
        assert len(scenarios) == 6
        nav = 100 * 175.5 + 50 * 338.0 + 30 * 742.0
        covid = next(s for s in scenarios if "COVID" in s["name"])
        assert covid["pnl"] == pytest.approx(nav * -0.339, abs=0.01)

    async def test_correlation_matrix_from_returns(self, db_session):
        await seed_positions(db_session)
        matrix = await RiskService(db_session, market=market()).get_correlation_matrix()
        assert [row["asset"] for row in matrix] == ["AAPL", "MSFT", "TSLA"]
        for row in matrix:
            assert row[row["asset"]] == pytest.approx(1.0)
            assert all(-1 <= row[t] <= 1 for t in ("AAPL", "MSFT", "TSLA"))
        assert matrix[0]["MSFT"] == matrix[1]["AAPL"]

    async def test_correlation_matrix_empty_without_history(self, db_session):
        await seed_positions(db_session)
        assert await RiskService(db_session).get_correlation_matrix() == []

    async def test_risk_radar(self, db_session):
        await seed_positions(db_session)
        radar = await RiskService(db_session, market=market()).get_risk_radar()
        assert len(radar) == 6
        for item in radar:
            assert item["value"] is None or 0 <= item["value"] <= 100
