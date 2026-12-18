"""Tests for TradingService - order lifecycle: create, fetch, cancel."""

from __future__ import annotations

import pytest
from app.services.trading_service import OrderRejected, TradingService
from db.repositories.portfolio_repository import PortfolioRepository
from db.repositories.position_repository import PositionRepository
from tests.conftest import seed_positions


@pytest.mark.asyncio
class TestTradingService:

    async def test_market_order_with_price_is_filled_with_slippage(self, db_session):
        """MARKET order with a submitted price should be filled immediately with slippage."""
        svc = TradingService(db_session)
        order = await svc.create_order(
            ticker="AAPL",
            side="BUY",
            quantity=10.0,
            order_type="MARKET",
            price=175.0,
        )
        assert order["status"] == "filled"
        assert order["filledAt"] is not None
        assert order["filledPrice"] is not None
        assert order["filledPrice"] == pytest.approx(175.0 * 1.0005, rel=1e-6)

    async def test_market_order_without_any_price_is_refused(self, db_session):
        """No feed and no submitted price: refuse, never fill at a made-up price."""
        svc = TradingService(db_session)
        with pytest.raises(OrderRejected):
            await svc.create_order("AAPL", "BUY", 10.0, "MARKET", price=None)
        assert await svc.get_orders() == []

    async def test_limit_order_remains_pending(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order(
            ticker="MSFT",
            side="BUY",
            quantity=5.0,
            order_type="LIMIT",
            price=330.0,
        )
        assert order["status"] == "pending"
        assert order["filledAt"] is None
        assert order["filledPrice"] is None

    async def test_stop_order_remains_pending(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order(
            ticker="TSLA",
            side="SELL",
            quantity=5.0,
            order_type="STOP",
            price=700.0,
        )
        assert order["status"] == "pending"

    async def test_create_sell_order(self, db_session):
        await seed_positions(db_session)  # holds 30 TSLA
        svc = TradingService(db_session)
        order = await svc.create_order(
            ticker="TSLA",
            side="SELL",
            quantity=20.0,
            order_type="MARKET",
            price=740.0,
        )
        assert order["side"] == "SELL"
        assert order["status"] == "filled"

    async def test_get_order_by_id(self, db_session):
        svc = TradingService(db_session)
        created = await svc.create_order("AAPL", "BUY", 1.0, "LIMIT", 170.0)
        fetched = await svc.get_order(created["id"])
        assert fetched is not None
        assert fetched["id"] == created["id"]
        assert fetched["ticker"] == "AAPL"

    async def test_get_nonexistent_order_returns_none(self, db_session):
        svc = TradingService(db_session)
        result = await svc.get_order("ord-does-not-exist")
        assert result is None

    async def test_cancel_pending_order(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order("JPM", "BUY", 10.0, "LIMIT", 145.0)
        assert order["status"] == "pending"

        cancelled = await svc.cancel_order(order["id"])
        assert cancelled is not None
        assert cancelled["status"] == "cancelled"

    async def test_cancel_filled_order_returns_none(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order("AAPL", "BUY", 1.0, "MARKET", 175.0)
        assert order["status"] == "filled"
        result = await svc.cancel_order(order["id"])
        assert result is None

    async def test_cancel_nonexistent_order_returns_none(self, db_session):
        svc = TradingService(db_session)
        result = await svc.cancel_order("ord-ghost")
        assert result is None

    async def test_get_orders_returns_all(self, db_session):
        svc = TradingService(db_session)
        await svc.create_order("AAPL", "BUY", 1.0, "MARKET", 175.0)
        await svc.create_order("MSFT", "SELL", 2.0, "LIMIT", 340.0)
        await svc.create_order("TSLA", "BUY", 5.0, "STOP", 720.0)

        orders = await svc.get_orders()
        assert len(orders) == 3

    async def test_get_orders_filtered_by_status(self, db_session):
        svc = TradingService(db_session)
        await svc.create_order("AAPL", "BUY", 1.0, "MARKET", 175.0)  # filled
        await svc.create_order("MSFT", "BUY", 2.0, "LIMIT", 330.0)  # pending
        await svc.create_order("GOOGL", "BUY", 1.0, "LIMIT", 2900.0)  # pending

        pending = await svc.get_orders(status="pending")
        assert len(pending) == 2
        assert all(o["status"] == "pending" for o in pending)

        filled = await svc.get_orders(status="filled")
        assert len(filled) == 1
        assert filled[0]["ticker"] == "AAPL"

    async def test_order_ticker_and_side_uppercased(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order("aapl", "buy", 1.0, "MARKET", 175.0)
        assert order["ticker"] == "AAPL"
        assert order["side"] == "BUY"

    async def test_order_type_uppercased(self, db_session):
        svc = TradingService(db_session)
        order = await svc.create_order("AAPL", "BUY", 1.0, "limit", 170.0)
        assert order["orderType"] == "LIMIT"

    async def test_unique_order_ids(self, db_session):
        svc = TradingService(db_session)
        ids = {
            (await svc.create_order("NVDA", "BUY", 1.0, "MARKET", 87.0))["id"]
            for _ in range(10)
        }
        assert len(ids) == 10


class FakeMarket:
    """Latest prices set by the test, in place of the market data feed."""

    def __init__(self, **prices: float) -> None:
        self.prices = prices

    async def get_quote(self, ticker: str) -> dict:
        return {"ticker": ticker, "last": self.prices[ticker]}


async def new_account(session, cash: float = 10_000.0):
    account = await PortfolioRepository(session).get_or_create_for_user("trader")
    account.cash = account.initial_capital = cash
    return account


@pytest.mark.asyncio
class TestFillsMoveCashAndPositions:
    async def test_market_buy_uses_feed_price_and_spends_cash(self, db_session):
        account = await new_account(db_session)
        svc = TradingService(db_session, market=FakeMarket(AAPL=100.0))
        order = await svc.create_order("AAPL", "BUY", 10, "MARKET", 999.0, account.id)
        fill = 100.0 * 1.0005  # feed price wins over the submitted one
        assert order["status"] == "filled"
        assert order["filledPrice"] == pytest.approx(fill)
        assert account.cash == pytest.approx(10_000 - 10 * fill, abs=0.01)
        pos = await PositionRepository(db_session).get_by_ticker(account.id, "AAPL")
        assert pos.quantity == 10 and pos.entry_price == pytest.approx(fill)

    async def test_second_buy_averages_the_cost(self, db_session):
        account = await new_account(db_session)
        market = FakeMarket(AAPL=100.0)
        svc = TradingService(db_session, market=market)
        await svc.create_order("AAPL", "BUY", 10, "LIMIT", 100.0, account.id)
        market.prices["AAPL"] = 120.0
        await svc.create_order("AAPL", "BUY", 10, "LIMIT", 125.0, account.id)
        pos = await PositionRepository(db_session).get_by_ticker(account.id, "AAPL")
        assert pos.quantity == 20
        assert pos.entry_price == pytest.approx(110.0)
        assert account.cash == pytest.approx(10_000 - 1000 - 1200)

    async def test_sell_realises_pnl_and_closes_position(self, db_session):
        account = await new_account(db_session)
        market = FakeMarket(MSFT=100.0)
        svc = TradingService(db_session, market=market)
        await svc.create_order("MSFT", "BUY", 10, "LIMIT", 100.0, account.id)
        market.prices["MSFT"] = 110.0
        await svc.create_order("MSFT", "SELL", 4, "LIMIT", 105.0, account.id)
        repo = PositionRepository(db_session)
        pos = await repo.get_by_ticker(account.id, "MSFT")
        assert pos.quantity == 6 and pos.realized_pnl == pytest.approx(40.0)
        assert account.cash == pytest.approx(10_000 - 1000 + 440)
        await svc.create_order("MSFT", "SELL", 6, "LIMIT", 105.0, account.id)
        assert await repo.get_by_ticker(account.id, "MSFT") is None
        assert account.cash == pytest.approx(10_000 - 1000 + 1100)

    async def test_buy_without_enough_cash_is_refused(self, db_session):
        account = await new_account(db_session, cash=500.0)
        svc = TradingService(db_session, market=FakeMarket(NVDA=100.0))
        with pytest.raises(OrderRejected, match="Not enough cash"):
            await svc.create_order("NVDA", "BUY", 10, "MARKET", None, account.id)
        assert account.cash == 500.0

    async def test_selling_more_than_held_is_refused(self, db_session):
        account = await new_account(db_session)
        svc = TradingService(db_session, market=FakeMarket(TSLA=50.0))
        with pytest.raises(OrderRejected, match="no short selling"):
            await svc.create_order("TSLA", "SELL", 1, "MARKET", None, account.id)

    @pytest.mark.parametrize(
        "side,order_type,level,price_now,fills",
        [
            ("BUY", "LIMIT", 100.0, 101.0, False),
            ("BUY", "LIMIT", 100.0, 99.0, True),
            ("BUY", "STOP", 100.0, 99.0, False),
            ("BUY", "STOP", 100.0, 100.5, True),
            ("SELL", "LIMIT", 100.0, 99.0, False),
            ("SELL", "LIMIT", 100.0, 101.0, True),
            ("SELL", "STOP", 100.0, 101.0, False),
            ("SELL", "STOP", 100.0, 98.0, True),
        ],
    )
    async def test_pending_orders_fill_when_price_crosses(
        self, db_session, side, order_type, level, price_now, fills
    ):
        account = await new_account(db_session)
        market = FakeMarket(
            AMD=105.0 if side == "SELL" and order_type == "LIMIT" else 95.0
        )
        svc = TradingService(db_session, market=market)
        if side == "SELL":  # hold shares to sell
            market.prices["AMD"] = 50.0
            await svc.create_order("AMD", "BUY", 5, "MARKET", None, account.id)
        # Place the order while the price has not crossed yet.
        market.prices["AMD"] = {
            ("BUY", "LIMIT"): 105.0,
            ("BUY", "STOP"): 95.0,
            ("SELL", "LIMIT"): 95.0,
            ("SELL", "STOP"): 105.0,
        }[(side, order_type)]
        order = await svc.create_order("AMD", side, 5, order_type, level, account.id)
        assert order["status"] == "pending"
        market.prices["AMD"] = price_now
        assert await svc.process_pending(account.id) == (1 if fills else 0)
        after = await svc.get_order(order["id"], account.id)
        assert after["status"] == ("filled" if fills else "pending")
        if fills:
            assert after["filledPrice"] == price_now

    async def test_triggered_order_without_cash_is_rejected(self, db_session):
        account = await new_account(db_session, cash=1_000.0)
        market = FakeMarket(AAPL=200.0)
        svc = TradingService(db_session, market=market)
        order = await svc.create_order("AAPL", "BUY", 10, "LIMIT", 150.0, account.id)
        market.prices["AAPL"] = 149.0
        await svc.process_pending(account.id)
        assert (await svc.get_order(order["id"], account.id))["status"] == "rejected"
        assert account.cash == 1_000.0

    async def test_an_order_can_be_claimed_only_once(self, db_session):
        """Two matchers (one per worker) must not both fill one order."""
        account = await new_account(db_session)
        market = FakeMarket(AAPL=200.0)
        svc = TradingService(db_session, market=market)
        order = await svc.create_order("AAPL", "BUY", 1, "LIMIT", 150.0, account.id)
        row = (await svc._repo.get_pending(account.id))[0]
        assert row.id == order["id"]
        assert await svc._claim(row) is True
        assert await svc._claim(row) is False  # the second worker loses
        market.prices["AAPL"] = 149.0
        assert await svc.process_pending(account.id) == 0  # no longer pending

    async def test_limit_and_stop_orders_need_a_price(self, db_session):
        svc = TradingService(db_session)
        for order_type in ("LIMIT", "STOP"):
            with pytest.raises(OrderRejected):
                await svc.create_order("AAPL", "BUY", 1, order_type, None)


@pytest.mark.asyncio
class TestPositionLimit:
    async def test_buy_over_the_limit_is_refused(self, db_session, monkeypatch):
        monkeypatch.setenv("MAX_POSITION_PCT", "0.25")
        account = await new_account(db_session, cash=10_000.0)
        svc = TradingService(db_session, market=FakeMarket(AAPL=100.0))
        await svc.create_order("AAPL", "BUY", 20, "LIMIT", 100.0, account.id)  # 20%
        with pytest.raises(OrderRejected, match="Position limit"):
            await svc.create_order("AAPL", "BUY", 10, "LIMIT", 100.0, account.id)
        assert account.cash == 8_000.0

    async def test_limit_is_configurable(self, db_session, monkeypatch):
        monkeypatch.setenv("MAX_POSITION_PCT", "1.0")
        account = await new_account(db_session, cash=10_000.0)
        svc = TradingService(db_session, market=FakeMarket(AAPL=100.0))
        order = await svc.create_order("AAPL", "BUY", 90, "LIMIT", 100.0, account.id)
        assert order["status"] == "filled"


@pytest.mark.asyncio
class TestCommission:
    async def test_fee_is_charged_on_buy_and_sell(self, db_session, monkeypatch):
        monkeypatch.setenv("PAPER_COMMISSION_PCT", "0.001")
        monkeypatch.setenv("MAX_POSITION_PCT", "1.0")
        account = await new_account(db_session, cash=10_000.0)
        svc = TradingService(db_session, market=FakeMarket(AAPL=100.0))
        buy = await svc.create_order("AAPL", "BUY", 10, "LIMIT", 100.0, account.id)
        assert buy["fee"] == 1.0
        assert account.cash == 10_000.0 - 1_000.0 - 1.0
        sell = await svc.create_order("AAPL", "SELL", 10, "LIMIT", 100.0, account.id)
        assert sell["fee"] == 1.0
        assert account.cash == 10_000.0 - 2.0

    async def test_no_fee_by_default(self, db_session, monkeypatch):
        monkeypatch.delenv("PAPER_COMMISSION_PCT", raising=False)
        account = await new_account(db_session, cash=10_000.0)
        svc = TradingService(db_session, market=FakeMarket(AAPL=100.0))
        order = await svc.create_order("AAPL", "BUY", 10, "LIMIT", 100.0, account.id)
        assert order["fee"] == 0.0


@pytest.mark.asyncio
class TestBackgroundMatcher:
    async def test_matcher_fills_crossed_limit_orders(self, db_session, db_engine):
        from app.services.order_matcher import match_all_pending
        from db.models.order import Order
        from sqlalchemy.ext.asyncio import async_sessionmaker

        account = await new_account(db_session, cash=10_000.0)
        market = FakeMarket(AAPL=100.0)
        svc = TradingService(db_session, market=market)
        order = await svc.create_order("AAPL", "BUY", 5, "LIMIT", 90.0, account.id)
        assert order["status"] == "pending"
        await db_session.commit()

        factory = async_sessionmaker(db_engine, expire_on_commit=False)
        assert await match_all_pending(factory, market) == 0  # not crossed yet
        market.prices["AAPL"] = 89.0
        assert await match_all_pending(factory, market) == 1

        async with factory() as fresh:
            stored = await fresh.get(Order, order["id"])
            assert stored.status == "filled"
            assert stored.filled_price == 89.0
