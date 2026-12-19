"""Backtest strategies that have never been measured, once, at startup.

A strategy's card figures come only from a stored backtest, so a new
install showed N/A on every card until someone ran one by hand. At startup
this runs one backtest for each strategy with no completed, pending or
running backtest (a failed one is retried), on the market-data feed's daily
prices over the same window as the README's reference backtests. It runs in
the background, one strategy at a time, so the API starts at once.

AUTO_BACKTEST_UNMEASURED=0 turns it off (the test suite does).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, List

from app.services.strategy_service import (
    StrategyService,
    _beta_alpha_from_curve,
    run_backtest_in_background,
)
from db.repositories.backtest_repository import BacktestRepository
from db.repositories.strategy_repository import StrategyRepository

logger = logging.getLogger(__name__)

START_DATE = "2021-01-01"
END_DATE = "2025-12-31"
INITIAL_CAPITAL = 100_000.0


def enabled() -> bool:
    return os.getenv("AUTO_BACKTEST_UNMEASURED", "1") != "0"


async def fill_beta_alpha(session_factory: Any) -> List[str]:
    """Strategies measured before beta and alpha were stored get them from
    their latest run's stored equity curve; nothing is re-run."""
    filled = []
    async with session_factory() as session:
        strategies = StrategyRepository(session)
        backtests = BacktestRepository(session)
        for st in await strategies.list(limit=1000):
            if st.beta is not None:
                continue
            runs = [
                r
                for r in await backtests.get_by_strategy(st.id)
                if r.status == "completed" and r.equity_curve_json
            ]
            if not runs:
                continue
            latest = max(runs, key=lambda r: r.completed_at or r.created_at)
            values = _beta_alpha_from_curve(json.loads(latest.equity_curve_json))
            if values["beta"] is not None:
                await strategies.update(st.id, **values)
                filled.append(st.id)
        await session.commit()
    return filled


async def backtest_unmeasured(session_factory: Any, market: Any) -> List[str]:
    """Run one backtest for each unmeasured strategy. Returns their ids."""
    await fill_beta_alpha(session_factory)
    async with session_factory() as session:
        svc = StrategyService(session)
        todo = []
        for s in await svc.list_strategies():
            runs = await svc.get_backtests(s["id"])
            if not any(r["status"] != "failed" for r in runs):
                run = await svc.create_backtest(
                    s["id"], START_DATE, END_DATE, INITIAL_CAPITAL
                )
                todo.append((s["id"], run["id"]))
        await session.commit()

    for strategy_id, backtest_id in todo:
        logger.info("Backtesting unmeasured strategy %s", strategy_id)
        # Records 'completed' or 'failed' itself and never raises.
        await run_backtest_in_background(
            backtest_id=backtest_id,
            strategy_id=strategy_id,
            start_date=START_DATE,
            end_date=END_DATE,
            initial_capital=INITIAL_CAPITAL,
            session_factory=session_factory,
            market=market,
        )
    return [s for s, _ in todo]
