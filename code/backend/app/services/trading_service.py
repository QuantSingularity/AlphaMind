"""
Trading service - paper-trading orders for one portfolio.

Simulation only: no broker is connected and no real order is ever sent.

- MARKET orders fill at once at the latest feed price (or, without a feed, the
  price sent with the order), plus 0.05% slippage against the trader. With no
  price at all the order is refused rather than filled at a made-up price.
- LIMIT and STOP orders stay pending until the latest price crosses them:
  BUY LIMIT fills when the price is at or below the limit, SELL LIMIT at or
  above it; BUY STOP fills when the price is at or above the stop, SELL STOP
  at or below it. Pending orders are checked whenever the portfolio or its
  orders are read (``process_pending``).
- A fill moves cash and positions: a BUY needs enough cash and adds to (or
  opens) a position at the average cost; a SELL needs enough shares (no short
  selling), adds the proceeds to cash and realises the profit or loss.
  An order that can no longer be paid for when it triggers is "rejected".
"""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services.market_data_service import MarketDataError, MarketDataService
from db.models.order import Order
from db.repositories.order_repository import OrderRepository
from db.repositories.portfolio_repository import (
    DEMO_PORTFOLIO_ID,
    PortfolioRepository,
)
from db.repositories.position_repository import PositionRepository
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_DEFAULT_PORTFOLIO_ID = DEMO_PORTFOLIO_ID
_SLIPPAGE = 0.0005  # 0.05 % market-order slippage


def commission_pct() -> float:
    """Paper commission per fill as a fraction of its value
    (PAPER_COMMISSION_PCT, default 0 = no fee)."""
    return float(os.getenv("PAPER_COMMISSION_PCT", "0"))


def max_position_pct() -> float:
    """Largest share of portfolio value one holding may reach through a BUY
    (MAX_POSITION_PCT, default 0.25 = 25%). Positions already larger are not
    forced down; they just cannot grow."""
    return float(os.getenv("MAX_POSITION_PCT", "0.25"))


class OrderRejected(ValueError):
    """The order cannot be placed or filled (no price, cash or shares)."""


class TradingService:
    """Handles order creation, fills, retrieval and cancellation."""

    def __init__(
        self, session: AsyncSession, market: Optional[MarketDataService] = None
    ) -> None:
        self._session = session
        self._repo = OrderRepository(session)
        self._positions = PositionRepository(session)
        self._portfolios = PortfolioRepository(session)
        self._market = market

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    async def get_orders(
        self,
        portfolio_id: str = _DEFAULT_PORTFOLIO_ID,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        orders = await self._repo.get_by_portfolio(
            portfolio_id, limit=200, status=status
        )
        return [self._order_to_dict(o) for o in orders]

    async def get_order(
        self, order_id: str, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Optional[Dict[str, Any]]:
        order = await self._repo.get(order_id)
        if order is None or order.portfolio_id != portfolio_id:
            return None
        return self._order_to_dict(order)

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    async def create_order(
        self,
        ticker: str,
        side: str,
        quantity: float,
        order_type: str,
        price: Optional[float] = None,
        portfolio_id: str = _DEFAULT_PORTFOLIO_ID,
    ) -> Dict[str, Any]:
        """Place an order. MARKET orders fill now; LIMIT and STOP orders fill
        now if the price has already crossed, else stay pending.

        Raises OrderRejected when a MARKET order has no price or cannot be
        paid for, or a LIMIT/STOP order has no positive price."""
        ticker, side, order_type = ticker.upper(), side.upper(), order_type.upper()
        if order_type != "MARKET" and (price is None or price <= 0):
            raise OrderRejected(f"A {order_type} order needs a positive price")

        now = datetime.now(timezone.utc)
        order = Order(
            id=f"ord-{uuid.uuid4().hex[:8]}",
            portfolio_id=portfolio_id,
            ticker=ticker,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            filled_price=None,
            status="pending",
            created_at=now,
            updated_at=now,
        )

        last = await self._latest_price(ticker)
        if order_type == "MARKET":
            reference = last if last is not None else price
            if reference is None:
                raise OrderRejected(
                    f"No price available for {ticker}; send a price with the order"
                )
            slip = 1 + _SLIPPAGE if side == "BUY" else 1 - _SLIPPAGE
            await self._fill(order, round(reference * slip, 4))  # raises if unpaid
        elif last is not None:
            fill_price = self._trigger_price(order, last)
            if fill_price is not None:
                await self._fill(order, fill_price)

        self._session.add(order)
        await self._session.flush()
        return self._order_to_dict(order)

    async def process_pending(self, portfolio_id: str) -> int:
        """Fill or reject pending orders whose price has been crossed.
        Returns how many orders changed. Without a price feed, nothing does."""
        if self._market is None:
            return 0
        changed = 0
        for order in sorted(
            await self._repo.get_pending(portfolio_id), key=lambda o: o.created_at
        ):
            last = await self._latest_price(order.ticker)
            fill_price = None if last is None else self._trigger_price(order, last)
            if fill_price is None:
                continue
            if not await self._claim(order):
                continue  # another worker's matcher took it first
            try:
                await self._fill(order, fill_price)
            except OrderRejected as exc:
                logger.info("Order %s rejected: %s", order.id, exc)
                order.status = "rejected"
                order.updated_at = datetime.now(timezone.utc)
            changed += 1
        if changed:
            await self._session.flush()
        return changed

    async def cancel_order(
        self, order_id: str, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Optional[Dict[str, Any]]:
        """Cancel a pending order. None if it is missing, not the caller's,
        or no longer pending."""
        order = await self._repo.get(order_id)
        if (
            order is None
            or order.status != "pending"
            or order.portfolio_id != portfolio_id
        ):
            return None
        updated = await self._repo.update(
            order_id,
            status="cancelled",
            updated_at=datetime.now(timezone.utc),
        )
        if updated is None:
            return None
        return self._order_to_dict(updated)

    # ------------------------------------------------------------------
    # Fills
    # ------------------------------------------------------------------

    async def _latest_price(self, ticker: str) -> Optional[float]:
        if self._market is None:
            return None
        try:
            quote = await self._market.get_quote(ticker)
        except MarketDataError as exc:
            logger.warning("No price for %s: %s", ticker, exc)
            return None
        return float(quote["last"]) if quote.get("last") else None

    @staticmethod
    def _trigger_price(order: Order, last: float) -> Optional[float]:
        """The fill price if *last* crosses the order's price, else None."""
        limit = order.price
        if order.order_type == "LIMIT":
            if order.side == "BUY" and last <= limit:
                return last
            if order.side == "SELL" and last >= limit:
                return last
        elif order.order_type == "STOP":
            if order.side == "BUY" and last >= limit:
                return last
            if order.side == "SELL" and last <= limit:
                return last
        return None

    async def _claim(self, order: Order) -> bool:
        """Mark a pending order as being filled, only if it is still pending.
        With several workers each running the matcher, the database lets just
        one of them win; the rest see 0 rows and skip the order. The claim is
        part of this transaction, so a failed fill rolls it back."""
        result = await self._session.execute(
            update(Order)
            .where(Order.id == order.id, Order.status == "pending")
            .values(status="filling")
            .execution_options(synchronize_session=False)
        )
        return result.rowcount == 1

    async def _fill(self, order: Order, fill_price: float) -> None:
        """Apply a fill to cash and positions, or raise OrderRejected."""
        account = await self._account(order.portfolio_id)
        position = await self._positions.get_by_ticker(order.portfolio_id, order.ticker)
        if position is not None and position.status != "open":
            position = None
        value = order.quantity * fill_price
        fee = round(value * commission_pct(), 2)
        now = datetime.now(timezone.utc)

        if order.side == "BUY":
            if value + fee > account.cash + 1e-9:
                raise OrderRejected(
                    f"Not enough cash: order costs {value + fee:,.2f}"
                    f"{f' including a {fee:,.2f} fee' if fee else ''}, "
                    f"cash is {account.cash:,.2f}"
                )
            await self._check_position_limit(order, position, account, fill_price)
            account.cash = round(account.cash - value - fee, 2)
            if position is None:
                await self._positions.create(
                    id=f"pos-{uuid.uuid4().hex[:8]}",
                    portfolio_id=order.portfolio_id,
                    ticker=order.ticker,
                    quantity=order.quantity,
                    entry_price=fill_price,
                    current_price=fill_price,
                    unrealized_pnl=0.0,
                    realized_pnl=0.0,
                    status="open",
                    opened_at=now,
                )
            else:
                qty = position.quantity + order.quantity
                position.entry_price = round(
                    (position.quantity * position.entry_price + value) / qty, 4
                )
                position.quantity = qty
                position.current_price = fill_price
                position.unrealized_pnl = round(
                    (fill_price - position.entry_price) * qty, 2
                )
        else:  # SELL
            held = position.quantity if position is not None else 0.0
            if order.quantity > held + 1e-9:
                raise OrderRejected(
                    f"Not enough shares: selling {order.quantity:g} "
                    f"{order.ticker}, holding {held:g} (no short selling)"
                )
            account.cash = round(account.cash + value - fee, 2)
            position.realized_pnl = round(
                position.realized_pnl
                + (fill_price - position.entry_price) * order.quantity,
                2,
            )
            position.quantity = held - order.quantity
            position.current_price = fill_price
            if position.quantity <= 1e-9:
                position.quantity = 0.0
                position.unrealized_pnl = 0.0
                position.status = "closed"
                position.closed_at = now
            else:
                position.unrealized_pnl = round(
                    (fill_price - position.entry_price) * position.quantity, 2
                )

        order.status = "filled"
        order.filled_price = round(fill_price, 4)
        order.fee = fee
        order.filled_at = now
        order.updated_at = now

    async def _check_position_limit(self, order, position, account, fill_price):
        held = list(await self._positions.get_open_positions(order.portfolio_id))
        total = account.cash + sum(p.quantity * p.current_price for p in held)
        after = ((position.quantity if position else 0.0) + order.quantity) * fill_price
        limit = max_position_pct()
        if total > 0 and after > limit * total + 1e-6:
            raise OrderRejected(
                f"Position limit: {order.ticker} would be {after / total:.0%} of "
                f"the portfolio; the limit is {limit:.0%} (MAX_POSITION_PCT)"
            )

    async def _account(self, portfolio_id: str):
        if portfolio_id == DEMO_PORTFOLIO_ID:
            return await self._portfolios.get_or_create_demo()
        account = await self._portfolios.get(portfolio_id)
        if account is None:
            raise LookupError(f"Portfolio {portfolio_id} not found")
        return account

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _order_to_dict(o: Any) -> Dict[str, Any]:
        return {
            "id": o.id,
            "ticker": o.ticker,
            "side": o.side,
            "quantity": o.quantity,
            "orderType": o.order_type,
            "price": o.price,
            "filledPrice": o.filled_price,
            "fee": o.fee,
            "status": o.status,
            "timestamp": o.created_at.isoformat() if o.created_at else None,
            "filledAt": o.filled_at.isoformat() if o.filled_at else None,
        }
