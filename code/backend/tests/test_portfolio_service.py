"""Tests for PortfolioService - summary, holdings, positions, performance."""

from __future__ import annotations

import pytest
from app.services.market_data_service import MarketDataService
from app.services.portfolio_service import PortfolioService
from db.repositories.portfolio_repository import PortfolioRepository
from tests.conftest import seed_positions


@pytest.mark.asyncio
class TestPortfolioService:

    async def test_get_portfolio_returns_summary(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        portfolio = await svc.get_portfolio()

        assert portfolio["id"] == "port-001"
        assert portfolio["totalValue"] > 0
        assert portfolio["cash"] > 0
        assert isinstance(portfolio["allocation"], list)
        assert len(portfolio["allocation"]) == 3

    async def test_portfolio_total_value_equals_positions_plus_cash(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        portfolio = await svc.get_portfolio()

        # AAPL: 100*175.5 + MSFT: 50*338 + TSLA: 30*742 = 56710, plus cash
        expected_pos_val = 100.0 * 175.5 + 50.0 * 338.0 + 30.0 * 742.0
        expected_total = round(expected_pos_val + 25_430.50, 2)
        assert portfolio["totalValue"] == pytest.approx(expected_total, rel=1e-4)

    async def test_allocation_percentages_less_than_100(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        portfolio = await svc.get_portfolio()

        total_pct = sum(a["percentage"] for a in portfolio["allocation"])
        # Positions don't include cash, so allocation < 100 %
        assert total_pct < 100.0
        assert total_pct > 50.0

    async def test_get_holdings(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        holdings = await svc.get_holdings()

        assert len(holdings) == 3
        tickers = {h["symbol"] for h in holdings}
        assert tickers == {"AAPL", "MSFT", "TSLA"}

    async def test_get_positions_returns_open_only(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        positions = await svc.get_positions()

        assert len(positions) == 3
        pos = next(p for p in positions if p["ticker"] == "AAPL")
        assert pos["entryPrice"] == 150.0
        assert pos["currentPrice"] == 175.5
        assert pos["unrealizedPnL"] == 2550.0

    async def test_get_position_by_id(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        pos = await svc.get_position("pos-001")

        assert pos is not None
        assert pos["ticker"] == "AAPL"

    async def test_get_position_not_found_returns_none(self, db_session):
        svc = PortfolioService(db_session)
        pos = await svc.get_position("nonexistent-id")
        assert pos is None

    async def test_close_position_realises_pnl(self, db_session):
        """Closing a position should realise its PnL and remove it from open positions."""
        await seed_positions(db_session)
        svc = PortfolioService(db_session)

        result = await svc.close_position("pos-002")
        assert result is not None
        assert result["realizedPnL"] == 1900.0

        open_positions = await svc.get_positions()
        open_ids = [p["id"] for p in open_positions]
        assert "pos-002" not in open_ids

    async def test_close_position_leaves_others_open(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        await svc.close_position("pos-002")

        open_positions = await svc.get_positions()
        assert len(open_positions) == 2
        tickers = {p["ticker"] for p in open_positions}
        assert "AAPL" in tickers
        assert "TSLA" in tickers

    async def test_close_nonexistent_position_returns_none(self, db_session):
        svc = PortfolioService(db_session)
        result = await svc.close_position("ghost-id")
        assert result is None

    async def test_close_already_closed_position_returns_none(self, db_session):
        await seed_positions(db_session)
        svc = PortfolioService(db_session)
        # Close once - should succeed
        r1 = await svc.close_position("pos-001")
        assert r1 is not None
        # Close again - should return None (not open)
        r2 = await svc.close_position("pos-001")
        assert r2 is None

    async def test_performance_without_a_feed_is_not_measured(self, db_session):
        await seed_positions(db_session)
        perf = await PortfolioService(db_session).get_performance(timeframe="1M")
        assert perf["equityCurve"] == []
        assert perf["metrics"] == {}
        assert perf["basis"].startswith("Not yet measured")

    async def test_performance_values_holdings_at_past_closes(self, db_session):
        await seed_positions(db_session)
        market = MarketDataService(mode="synthetic")
        svc = PortfolioService(db_session, market=market)
        perf = await svc.get_performance(timeframe="1M")
        curve = perf["equityCurve"]
        assert 15 <= len(curve) <= 23  # trading days in 30 calendar days
        bars = {
            t: {b["timestamp"][:10]: b["close"] for b in await market.get_ohlcv(t, 30)}
            for t in ("AAPL", "MSFT", "TSLA")
        }
        day = curve[0]["timestamp"]
        expected = (
            25_430.50
            + 100 * bars["AAPL"][day]
            + 50 * bars["MSFT"][day]
            + 30 * bars["TSLA"][day]
        )
        assert curve[0]["value"] == pytest.approx(expected, abs=0.01)
        for key in ("sharpeRatio", "maxDrawdown", "volatility", "totalReturn", "beta"):
            assert key in perf["metrics"]
        assert perf["metrics"]["maxDrawdown"] >= 0
        assert perf["benchmark"] == "SPY"
        assert perf["priceSource"] == "synthetic (synthetic)"

    async def test_positions_revalued_at_feed_price(self, db_session):
        await seed_positions(db_session)
        market = MarketDataService(mode="synthetic")
        svc = PortfolioService(db_session, market=market)
        summary = await svc.get_portfolio()
        quote = await market.get_quote("AAPL")
        pos = next(p for p in await svc.get_positions() if p["ticker"] == "AAPL")
        assert pos["currentPrice"] == quote["last"]
        assert pos["unrealizedPnL"] == pytest.approx(
            (quote["last"] - 150.0) * 100, abs=0.01
        )
        assert summary["dailyPnL"] is not None
        assert summary["priceSource"] == "synthetic (synthetic)"
        assert summary["pricesAsOf"]

    async def test_without_feed_prices_are_stored_and_daily_change_unknown(
        self, db_session
    ):
        await seed_positions(db_session)
        summary = await PortfolioService(db_session).get_portfolio()
        assert summary["priceSource"] == "stored"
        assert summary["dailyPnL"] is None

    async def test_new_user_portfolio_has_paper_cash_and_no_positions(self, db_session):
        repo = PortfolioRepository(db_session)
        account = await repo.get_or_create_for_user("user-a")
        again = await repo.get_or_create_for_user("user-a")
        assert again.id == account.id
        summary = await PortfolioService(db_session).get_portfolio(account.id)
        assert summary["cash"] == 100_000.0
        assert summary["totalValue"] == 100_000.0
        assert summary["allocation"] == []
        assert summary["dailyPnL"] == 0.0

    async def test_positions_of_other_portfolios_are_hidden(self, db_session):
        await seed_positions(db_session)
        other = await PortfolioRepository(db_session).get_or_create_for_user("user-b")
        svc = PortfolioService(db_session)
        assert await svc.get_positions(other.id) == []
        assert await svc.get_position("pos-001", other.id) is None
        assert await svc.close_position("pos-001", other.id) is None
        assert await svc.get_position("pos-001") is not None

    async def test_unknown_portfolio_raises(self, db_session):
        with pytest.raises(LookupError):
            await PortfolioService(db_session).get_portfolio("nope")

    async def test_empty_portfolio_returns_cash_only(self, db_session):
        svc = PortfolioService(db_session)
        portfolio = await svc.get_portfolio()
        assert portfolio["totalValue"] == pytest.approx(25_430.50, rel=1e-4)
        assert portfolio["allocation"] == []
