"""
Portfolio service - portfolio summary, positions and performance for one
paper portfolio.

Cash and starting capital come from the ``portfolios`` table; positions from
the ``positions`` table. When a MarketDataService is supplied, open positions
are revalued at the latest price from the market data feed (delayed or end of
day for Yahoo Finance, labelled synthetic when the feed is unavailable) and
the new prices are saved. Without one, the stored prices are used.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services.market_data_service import MarketDataError, MarketDataService
from db.models.portfolio import Portfolio
from db.repositories.portfolio_repository import (
    DEMO_PORTFOLIO_ID,
    PortfolioRepository,
)
from db.repositories.position_repository import PositionRepository
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

_DEFAULT_PORTFOLIO_ID = DEMO_PORTFOLIO_ID
# Calendar days of history per performance timeframe.
_TIMEFRAME_DAYS = {"1W": 7, "1M": 30, "3M": 90, "6M": 182, "1Y": 365}
STORED_PRICES = "stored"


class PortfolioService:
    """Encapsulates all portfolio-level read/write operations."""

    def __init__(
        self, session: AsyncSession, market: Optional[MarketDataService] = None
    ) -> None:
        self._repo = PositionRepository(session)
        self._portfolios = PortfolioRepository(session)
        self._market = market

    async def _account(self, portfolio_id: str) -> Portfolio:
        if portfolio_id == DEMO_PORTFOLIO_ID:
            return await self._portfolios.get_or_create_demo()
        account = await self._portfolios.get(portfolio_id)
        if account is None:
            raise LookupError(f"Portfolio {portfolio_id} not found")
        return account

    async def _open_positions(self, portfolio_id: str):
        """Open positions revalued at the latest price, if a feed is set.

        Returns (positions, previous closes by ticker, price info)."""
        positions = list(await self._repo.get_open_positions(portfolio_id))
        prev_close: Dict[str, float] = {}
        info: Dict[str, Any] = {"priceSource": STORED_PRICES, "pricesAsOf": None}
        if self._market is not None and positions:
            try:
                quotes = await self._market.get_quotes(
                    sorted({p.ticker for p in positions})
                )
            except MarketDataError as exc:
                logger.warning("Using stored prices: %s", exc)
                quotes = []
            by_ticker = {q["ticker"]: q for q in quotes}
            sources, dates = set(), set()
            for p in positions:
                q = by_ticker.get(p.ticker)
                if q is None or not q.get("last"):
                    continue
                p.current_price = float(q["last"])
                p.unrealized_pnl = round(
                    (p.current_price - p.entry_price) * p.quantity, 2
                )
                if q.get("previousClose"):
                    prev_close[p.ticker] = float(q["previousClose"])
                sources.add(f"{q['source']} ({q['dataType']})")
                dates.add(q.get("asOf"))
            if sources:
                info = {
                    "priceSource": ", ".join(sorted(sources)),
                    "pricesAsOf": max(d for d in dates if d) if any(dates) else None,
                }
        total = sum(p.quantity * p.current_price for p in positions)
        for p in positions:
            p.weight = round(p.quantity * p.current_price / total, 6) if total else 0.0
        return positions, prev_close, info

    # ------------------------------------------------------------------
    # Portfolio summary
    # ------------------------------------------------------------------

    async def get_portfolio(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Dict[str, Any]:
        """Return a portfolio summary dict suitable for the API response."""
        account = await self._account(portfolio_id)
        positions, prev_close, info = await self._open_positions(portfolio_id)
        total_pos_value = sum(p.quantity * p.current_price for p in positions)
        total_value = total_pos_value + account.cash
        total_pnl = sum(p.unrealized_pnl for p in positions)
        # Today's change needs a previous close for every holding; without
        # one it is not known, so it is reported as missing, not as zero.
        daily_pnl = None
        if positions and all(p.ticker in prev_close for p in positions):
            daily_pnl = round(
                sum(
                    p.quantity * (p.current_price - prev_close[p.ticker])
                    for p in positions
                ),
                2,
            )
        elif not positions:
            daily_pnl = 0.0

        allocation = [
            {
                "ticker": p.ticker,
                "value": round(p.quantity * p.current_price, 2),
                "percentage": (
                    round((p.quantity * p.current_price / total_value) * 100, 2)
                    if total_value
                    else 0.0
                ),
            }
            for p in positions
        ]

        return {
            "id": account.id,
            "name": account.name,
            "totalValue": round(total_value, 2),
            "cash": round(account.cash, 2),
            "initialCapital": account.initial_capital,
            "dailyPnL": daily_pnl,
            "totalPnL": round(total_pnl, 2),
            "allocation": allocation,
            **info,
        }

    # ------------------------------------------------------------------
    # Holdings (simplified - used by mobile)
    # ------------------------------------------------------------------

    async def get_holdings(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> List[Dict[str, Any]]:
        positions, _, _ = await self._open_positions(portfolio_id)
        return [
            {
                "symbol": p.ticker,
                "shares": p.quantity,
                "value": round(p.quantity * p.current_price, 2),
                "weight": round(p.weight * 100, 2),
            }
            for p in positions
        ]

    # ------------------------------------------------------------------
    # Positions CRUD
    # ------------------------------------------------------------------

    async def get_positions(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> List[Dict[str, Any]]:
        positions, _, _ = await self._open_positions(portfolio_id)
        return [self._position_to_dict(p) for p in positions]

    async def get_position(
        self, position_id: str, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Dict[str, Any] | None:
        pos = await self._repo.get(position_id)
        if pos is None or pos.portfolio_id != portfolio_id:
            return None
        return self._position_to_dict(pos)

    async def close_position(
        self, position_id: str, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Dict[str, Any] | None:
        pos = await self._repo.get(position_id)
        if pos is None or pos.status != "open" or pos.portfolio_id != portfolio_id:
            return None
        # Sell everything at the latest known price: proceeds go to cash.
        positions, _, _ = await self._open_positions(portfolio_id)
        pos = next(p for p in positions if p.id == position_id)
        account = await self._account(portfolio_id)
        realized = round((pos.current_price - pos.entry_price) * pos.quantity, 2)
        account.cash = round(account.cash + pos.quantity * pos.current_price, 2)
        updated = await self._repo.update(
            position_id,
            status="closed",
            quantity=0.0,
            realized_pnl=round(pos.realized_pnl + realized, 2),
            unrealized_pnl=0.0,
            closed_at=datetime.now(timezone.utc),
        )
        if updated is None:
            return None
        return {
            "message": f"Position {position_id} closed successfully",
            "realizedPnL": realized,
        }

    # ------------------------------------------------------------------
    # Performance
    # ------------------------------------------------------------------

    async def get_performance(
        self,
        timeframe: str = "1M",
        portfolio_id: str = _DEFAULT_PORTFOLIO_ID,
    ) -> Dict[str, Any]:
        """Value of the current holdings plus cash at each daily close of the
        timeframe. This shows how today's portfolio would have moved; it is
        not a record of past trading (there is no trade history yet)."""
        days = _TIMEFRAME_DAYS.get(timeframe, 30)
        account = await self._account(portfolio_id)
        positions, _, info = await self._open_positions(portfolio_id)
        basis = "Current holdings valued at past daily closes, plus current cash"
        equity_curve: List[Dict[str, Any]] = []
        if self._market is not None:
            try:
                equity_curve = await self._holdings_curve(positions, account.cash, days)
            except MarketDataError as exc:
                logger.warning("No price history for the equity curve: %s", exc)
        total_value = account.cash + sum(
            p.quantity * p.current_price for p in positions
        )
        metrics = self._compute_metrics(equity_curve)
        if metrics:
            metrics["totalReturn"] = round(
                (total_value - account.initial_capital) / account.initial_capital, 4
            )
        return {
            "equityCurve": equity_curve,
            "metrics": metrics,
            "basis": basis if equity_curve else "Not yet measured: no price history",
            **info,
        }

    async def _holdings_curve(
        self, positions: List[Any], cash: float, days: int
    ) -> List[Dict[str, Any]]:
        if not positions:
            return []
        closes: Dict[str, Dict[str, float]] = {}
        for p in positions:
            bars = await self._market.get_ohlcv(p.ticker, days=days)
            closes[p.ticker] = {b["timestamp"][:10]: b["close"] for b in bars}
        # Only dates where every holding has a close; never fill gaps.
        dates = sorted(set.intersection(*(set(c) for c in closes.values())))
        return [
            {
                "timestamp": d,
                "value": round(
                    cash + sum(p.quantity * closes[p.ticker][d] for p in positions), 2
                ),
            }
            for d in dates
        ]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _position_to_dict(p: Any) -> Dict[str, Any]:
        return {
            "id": p.id,
            "ticker": p.ticker,
            "sector": p.sector,
            "quantity": p.quantity,
            "entryPrice": p.entry_price,
            "currentPrice": p.current_price,
            "unrealizedPnL": p.unrealized_pnl,
            "realizedPnL": p.realized_pnl,
            "weight": p.weight,
            "beta": p.beta,
            "sharpeContrib": p.sharpe_contrib,
            "var95": p.var_95,
            "timestamp": p.opened_at.isoformat() if p.opened_at else None,
        }

    @staticmethod
    def _compute_metrics(equity_curve: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compute risk-adjusted performance metrics from the equity curve."""
        values = [p["value"] for p in equity_curve]
        if len(values) < 2:
            return {}

        returns = [
            (values[i] - values[i - 1]) / values[i - 1] for i in range(1, len(values))
        ]
        n = len(returns)
        mean_r = sum(returns) / n
        variance = sum((r - mean_r) ** 2 for r in returns) / max(n - 1, 1)
        std_r = math.sqrt(variance) if variance > 0 else 1e-9

        # Annualised figures
        ann_return = mean_r * 252
        ann_vol = std_r * math.sqrt(252)
        sharpe = (ann_return - 0.05) / ann_vol if ann_vol else 0.0

        # Max drawdown
        peak = values[0]
        max_dd = 0.0
        for v in values:
            if v > peak:
                peak = v
            dd = (v - peak) / peak
            if dd < max_dd:
                max_dd = dd

        # Downside deviation for Sortino
        downside = [r for r in returns if r < 0]
        down_std = (
            math.sqrt(sum(r**2 for r in downside) / max(len(downside), 1))
            * math.sqrt(252)
            if downside
            else 1e-9
        )
        sortino = (ann_return - 0.05) / down_std

        win_rate = len([r for r in returns if r > 0]) / n

        return {
            "sharpeRatio": round(sharpe, 4),
            "sortinoRatio": round(sortino, 4),
            "maxDrawdown": round(max_dd, 4),
            "annualisedReturn": round(ann_return, 4),
            "volatility": round(ann_vol, 4),
            "alpha": round(ann_return - 0.08 * 0.88, 4),  # simplified CAPM alpha
            "beta": 0.88,
            "winRate": round(win_rate, 4),
        }
