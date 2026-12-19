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
        # Performance rounds VaR as a fraction to 4 decimals (0.01 percentage points),
        # so the two can differ by up to half of that step.
        assert risk["var"] == pytest.approx(perf["metrics"]["var95"] * 100, abs=5e-3)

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
        # No price feed: beta is not measured, so falls apply one for one.
        scenarios = await RiskService(db_session).get_stress_scenarios()
        assert len(scenarios) == 5
        holdings = 100 * 175.5 + 50 * 338.0 + 30 * 742.0
        covid = next(s for s in scenarios if "COVID" in s["name"])
        assert covid["pnl"] == pytest.approx(holdings * -0.339, abs=0.01)
        assert covid["basis"].startswith("Beta not measured")
        assert covid["recovery"] is None

    async def test_stress_scenarios_scale_by_measured_beta(self, db_session):
        await seed_positions(db_session)
        svc = RiskService(db_session, market=market())
        beta = (await svc.get_risk_metrics())["beta"]
        scenarios = await svc.get_stress_scenarios()
        covid = next(s for s in scenarios if "COVID" in s["name"])
        assert covid["holdingsImpact"] == pytest.approx(-33.9 * beta, abs=0.1)
        assert any(s["name"] == "Three-sigma down day" for s in scenarios)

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


class TestLiquidityScore:
    """Days to sell the least liquid holding at 10% of its average daily
    dollar volume; 1 day or more scores 100."""

    class P:
        def __init__(self, ticker, quantity, price):
            self.ticker, self.quantity, self.current_price = ticker, quantity, price

    def score(self, positions, adv):
        return RiskService._liquidity_score(
            {"positions": positions, "dollarVolume": adv}
        )

    def test_small_position_in_liquid_stock_scores_low(self):
        # $10,000 against $100M a day: 0.001 days at 10% participation.
        assert self.score([self.P("AAPL", 100, 100.0)], {"AAPL": 1e8}) == 0.1

    def test_least_liquid_holding_decides_and_caps_at_100(self):
        positions = [self.P("AAPL", 100, 100.0), self.P("TINY", 1000, 50.0)]
        assert self.score(positions, {"AAPL": 1e8, "TINY": 2e5}) == 100.0

    def test_missing_volume_is_not_measured(self):
        assert self.score([self.P("AAPL", 1, 1.0)], {}) is None


@pytest.mark.asyncio
async def test_radar_measures_liquidity_from_feed_volume(db_session):
    await seed_positions(db_session)
    radar = await RiskService(db_session, market=market()).get_risk_radar()
    by_name = {r["metric"]: r["value"] for r in radar}
    assert by_name["Liquidity Risk"] is not None
    assert by_name["Counterparty"] is None
