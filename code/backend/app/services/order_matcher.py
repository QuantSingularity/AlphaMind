"""Background matcher for pending LIMIT and STOP paper orders.

Every ORDER_MATCH_INTERVAL_SECONDS (default 60; 0 turns it off) it checks
each portfolio's pending orders against the latest feed price and fills the
ones whose price was crossed, so orders no longer wait for someone to open
the portfolio. Paper trading only: nothing is sent to a broker.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from app.services.trading_service import TradingService
from db.repositories.order_repository import OrderRepository

logger = logging.getLogger(__name__)


def match_interval() -> float:
    return float(os.getenv("ORDER_MATCH_INTERVAL_SECONDS", "60"))


async def match_all_pending(session_factory: Any, market: Any) -> int:
    """One pass over every portfolio with pending orders. Returns how many
    orders were filled or rejected."""
    changed = 0
    async with session_factory() as session:
        ids = await OrderRepository(session).portfolios_with_pending()
    for portfolio_id in ids:
        async with session_factory() as session:
            try:
                n = await TradingService(session, market=market).process_pending(
                    portfolio_id
                )
                await session.commit()
                changed += n
            except Exception:  # noqa: BLE001 - one portfolio must not stop the rest
                await session.rollback()
                logger.exception("Order matching failed for %s", portfolio_id)
    return changed


async def run_matcher(session_factory: Any, market: Any, interval: float) -> None:
    """Loop until cancelled."""
    while True:
        await asyncio.sleep(interval)
        try:
            n = await match_all_pending(session_factory, market)
            if n:
                logger.info("Order matcher: %d order(s) filled or rejected", n)
        except Exception:  # noqa: BLE001 - keep the loop alive
            logger.exception("Order matcher pass failed")
