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
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.services import metrics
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
# Benchmark for beta and alpha.
BENCHMARK_TICKER = "SPY"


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
        not a record of past trading (there is no trade history yet).
        Metrics come from app.services.metrics, the same formulas the risk
        page and backtests use."""
        days = _TIMEFRAME_DAYS.get(timeframe, 30)
        account = await self._account(portfolio_id)
        history = await self.holdings_history(portfolio_id, days)
        curve = history["curve"]
        equity_curve = [
            {"timestamp": d, "value": round(v, 2)}
            for d, v in zip(history["dates"], curve)
        ]
        metrics_out: Dict[str, Any] = {}
        if len(curve) >= 2:
            metrics_out = metrics.rounded(
                metrics.curve_metrics(curve, history["benchmark"])
            )
            metrics_out["totalReturn"] = round(
                (history["totalValue"] - account.initial_capital)
                / account.initial_capital,
                4,
            )
            # Return over the window shown; annualising a window shorter
            # than a year would extrapolate a few weeks into a yearly figure.
            metrics_out["periodReturn"] = round(curve[-1] / curve[0] - 1, 4)
            if days < 365:
                metrics_out["annualisedReturn"] = None
        return {
            "equityCurve": equity_curve,
            "metrics": metrics_out,
            "basis": (
                "Current holdings valued at past daily closes, plus current cash"
                if equity_curve
                else "Not yet measured: no price history"
            ),
            "benchmark": BENCHMARK_TICKER if history["benchmark"] else None,
            **history["priceInfo"],
        }

    async def holdings_history(self, portfolio_id: str, days: int) -> Dict[str, Any]:
        """Daily closes of each holding over the last *days* calendar days,
        the portfolio value on each of those days (current quantities plus
        current cash) and the benchmark's closes on the same days. Only days
        on which every holding has a close are used; gaps are never filled."""
        account = await self._account(portfolio_id)
        positions, _, info = await self._open_positions(portfolio_id)
        total_value = account.cash + sum(
            p.quantity * p.current_price for p in positions
        )
        empty = {
            "dates": [],
            "curve": [],
            "benchmark": None,
            "closes": {},
            "dollarVolume": {},
            "positions": positions,
            "totalValue": total_value,
            "priceInfo": info,
        }
        if self._market is None or not positions:
            return empty
        try:
            closes: Dict[str, Dict[str, float]] = {}
            dollar_volume: Dict[str, float] = {}
            for ticker in sorted({p.ticker for p in positions}):
                bars = await self._market.get_ohlcv(ticker, days=days)
                closes[ticker] = {b["timestamp"][:10]: b["close"] for b in bars}
                # Average daily dollar volume over the last 20 bars with volume.
                traded = [
                    b["close"] * b["volume"] for b in bars[-20:] if b.get("volume")
                ]
                if traded:
                    dollar_volume[ticker] = sum(traded) / len(traded)
        except MarketDataError as exc:
            logger.warning("No price history: %s", exc)
            return empty
        dates = sorted(set.intersection(*(set(c) for c in closes.values())))
        curve = [
            account.cash + sum(p.quantity * closes[p.ticker][d] for p in positions)
            for d in dates
        ]
        benchmark = None
        try:
            bench_bars = await self._market.get_ohlcv(BENCHMARK_TICKER, days=days)
            bench = {b["timestamp"][:10]: b["close"] for b in bench_bars}
            if all(d in bench for d in dates):
                benchmark = [bench[d] for d in dates]
        except MarketDataError as exc:
            logger.warning("No benchmark history: %s", exc)
        return {
            **empty,
            "dates": dates,
            "curve": curve,
            "benchmark": benchmark,
            "closes": {t: [c[d] for d in dates] for t, c in closes.items()},
            "dollarVolume": dollar_volume,
        }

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
