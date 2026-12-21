"""
Strategy service - CRUD for trading strategies and backtest lifecycle.

Strategy parameters are stored as a JSON blob in the DB. Backtests are
executed by app.services.backtest_runner (real simulations backed by
ai_models for rl_agent/ml_alpha strategy types, and a simple rule-based
BacktestEngine run for momentum/mean_reversion) via run_backtest_in_background,
which FastAPI's BackgroundTasks runs after create_backtest's response is
sent - see app/api/v1/routers/strategies.py.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from db.models.strategy import Strategy
from sqlalchemy import select, or_
from db.repositories.backtest_repository import BacktestRepository
from db.repositories.strategy_repository import StrategyRepository
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class StrategyService:
    """Manages trading strategy records and their backtest results."""

    def __init__(self, session: AsyncSession, owner_id: str | None = None) -> None:
        self.owner_id = owner_id
        self._strategy_repo = StrategyRepository(session)
        self._backtest_repo = BacktestRepository(session)

    # ------------------------------------------------------------------
    # Strategy CRUD
    # ------------------------------------------------------------------

    async def list_strategies(self) -> List[Dict[str, Any]]:
        query = (
            select(Strategy)
            .where(or_(Strategy.owner_id.is_(None), Strategy.owner_id == self.owner_id))
            .order_by(Strategy.created_at.desc())
            .limit(200)
        )
        strategies = (await self._strategy_repo.session.scalars(query)).all()
        # Fetch the newest completed run per visible card in one query.
        from db.models.backtest import BacktestRun
        from sqlalchemy import func

        ranked = (
            select(
                BacktestRun.id,
                func.row_number()
                .over(
                    partition_by=BacktestRun.strategy_id,
                    order_by=(BacktestRun.completed_at.desc(), BacktestRun.id.desc()),
                )
                .label("rank_no"),
            )
            .where(
                BacktestRun.status == "completed",
                BacktestRun.strategy_id.in_([s.id for s in strategies]),
            )
            .subquery()
        )
        runs = await self._strategy_repo.session.scalars(
            select(BacktestRun)
            .join(ranked, ranked.c.id == BacktestRun.id)
            .where(ranked.c.rank_no == 1)
        )
        latest = {r.strategy_id: self._backtest_to_dict(r) for r in runs}
        return [
            {**self._strategy_to_dict(s), "latestRun": latest.get(s.id)}
            for s in strategies
        ]

    async def _visible(self, strategy_id):
        row = await self._strategy_repo.get(strategy_id)
        return row if row and row.owner_id in (None, self.owner_id) else None

    async def _card(self, s):
        card = self._strategy_to_dict(s)
        latest = await self._backtest_repo.get_latest(s.id)
        card["latestRun"] = self._backtest_to_dict(latest) if latest else None
        return card

    async def get_strategy(self, strategy_id: str) -> Dict[str, Any] | None:
        s = await self._visible(strategy_id)
        return await self._card(s) if s else None

    async def get_performance(self, strategy_id: str) -> Dict[str, Any] | None:
        """Return just the performance metrics block for a strategy."""
        s = await self._visible(strategy_id)
        if not s:
            return None
        return self._strategy_to_dict(s)["performance"]

    async def get_equity_curve(
        self, strategy_id: str, days: int = 90
    ) -> Dict[str, Any] | None:
        """The equity curve of the strategy's latest completed backtest that
        stored one, as ``{day, value, benchmark}`` points. Empty, and says so,
        until a backtest has run. ``days`` is kept for API compatibility."""
        s = await self._visible(strategy_id)
        if not s:
            return None
        runs = [
            r
            for r in await self._backtest_repo.get_by_strategy(strategy_id)
            if r.status == "completed" and r.equity_curve_json
        ]
        if not runs:
            return {
                "strategyId": strategy_id,
                "equityCurve": [],
                "basis": "Not yet measured: run a backtest for an equity curve",
            }
        latest = max(runs, key=lambda r: r.completed_at or r.created_at)
        points = json.loads(latest.equity_curve_json)
        return {
            "strategyId": strategy_id,
            "equityCurve": [
                {
                    "day": p["date"],
                    "value": p["equity"],
                    "benchmark": p.get("benchmark"),
                }
                for p in points
            ],
            "basis": (f"Latest backtest, {latest.start_date} to {latest.end_date}"),
        }

    async def create_strategy(
        self,
        name: str,
        description: str,
        strategy_type: str,
        parameters: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        strategy = await self._strategy_repo.create(
            id=f"strat-{uuid.uuid4().hex[:8]}",
            owner_id=self.owner_id,
            name=name,
            description=description,
            strategy_type=strategy_type,
            parameters_json=json.dumps(parameters or {}),
            status="paused",
        )
        return self._strategy_to_dict(strategy)

    async def update_strategy(
        self, strategy_id: str, **kwargs: Any
    ) -> Dict[str, Any] | None:
        if not await self._visible(strategy_id):
            return None
        if "parameters" in kwargs:
            kwargs["parameters_json"] = json.dumps(kwargs.pop("parameters"))
        if "type" in kwargs:
            kwargs["strategy_type"] = kwargs.pop("type")
        kwargs["updated_at"] = datetime.now(timezone.utc)
        updated = await self._strategy_repo.update(strategy_id, **kwargs)
        return self._strategy_to_dict(updated) if updated else None

    async def delete_strategy(self, strategy_id: str) -> bool:
        if not await self._visible(strategy_id):
            return False
        return await self._strategy_repo.delete(strategy_id)

    async def activate_strategy(self, strategy_id: str) -> Dict[str, Any] | None:
        return await self.update_strategy(strategy_id, status="active")

    async def deactivate_strategy(self, strategy_id: str) -> Dict[str, Any] | None:
        return await self.update_strategy(strategy_id, status="paused")

    # ------------------------------------------------------------------
    # Backtest lifecycle
    # ------------------------------------------------------------------

    async def create_backtest(
        self,
        strategy_id: str,
        start_date: str,
        end_date: str,
        initial_capital: float,
    ) -> Dict[str, Any]:
        """
        Enqueue a new backtest run with status 'pending'.

        The caller (see app/api/v1/routers/strategies.py) is expected to
        schedule run_backtest_in_background as a FastAPI BackgroundTask
        right after this returns, which will move the run through
        'running' to 'completed'/'failed'.
        """
        run = await self._backtest_repo.create(
            id=f"bt-{uuid.uuid4().hex[:8]}",
            strategy_id=strategy_id,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
            status="pending",
        )
        return self._backtest_to_dict(run)

    async def get_backtests(self, strategy_id: str) -> List[Dict[str, Any]]:
        if not await self._visible(strategy_id):
            return []
        runs = await self._backtest_repo.get_by_strategy(strategy_id)
        return [self._backtest_to_dict(r) for r in runs]

    async def get_backtest(self, backtest_id: str) -> Dict[str, Any] | None:
        run = await self._backtest_repo.get(backtest_id)
        return (
            self._backtest_to_dict(run)
            if run and (self.owner_id is None or await self._visible(run.strategy_id))
            else None
        )

    async def detailed_results(self, strategy_id):
        if not await self._visible(strategy_id):
            return []
        runs = await self._backtest_repo.get_by_strategy(strategy_id)
        return [
            {
                **self._backtest_to_dict(r),
                "equityCurve": json.loads(r.equity_curve_json or "[]"),
            }
            for r in runs
            if r.status == "completed" and r.result_json
        ]

    async def complete_backtest(
        self,
        backtest_id: str,
        final_capital: float,
        total_return: float,
        sharpe_ratio: float | None,
        max_drawdown: float,
        total_trades: int | None,
        win_rate: float | None,
        equity_curve: List[Dict[str, Any]] | None = None,
        details: dict | None = None,
    ) -> Dict[str, Any] | None:
        """Mark a backtest as completed with its results."""
        curve_json = (
            json.dumps(
                [
                    {
                        "date": p["date"],
                        "equity": p["equity"],
                        "benchmark": p.get("benchmark"),
                        **({"drawdown": p["drawdown"]} if "drawdown" in p else {}),
                    }
                    for p in equity_curve
                ]
            )
            if equity_curve
            else None
        )
        updated = await self._backtest_repo.update(
            backtest_id,
            status="completed",
            equity_curve_json=curve_json,
            result_json=(
                json.dumps(
                    {k: v for k, v in details.items() if k != "equityCurve"},
                    allow_nan=False,
                )
                if details
                else None
            ),
            final_capital=final_capital,
            total_return=total_return,
            sharpe_ratio=sharpe_ratio,
            max_drawdown=max_drawdown,
            total_trades=total_trades,
            win_rate=win_rate,
            completed_at=datetime.now(timezone.utc),
        )
        if updated is not None:
            # The strategy card shows its latest measured backtest (feed
            # prices). Figures a backtest does not produce stay empty.
            await self._strategy_repo.update(
                updated.strategy_id,
                sharpe_ratio=sharpe_ratio,
                max_drawdown=max_drawdown,
                win_rate=win_rate,
                total_return=total_return,
                **_beta_alpha_from_curve(equity_curve),
            )
        return self._backtest_to_dict(updated) if updated else None

    async def mark_backtest_running(self, backtest_id: str) -> Dict[str, Any] | None:
        """Move a pending backtest to 'running' once execution actually starts."""
        updated = await self._backtest_repo.update(backtest_id, status="running")
        return self._backtest_to_dict(updated) if updated else None

    async def fail_backtest(
        self, backtest_id: str, error_message: str
    ) -> Dict[str, Any] | None:
        """Mark a backtest as failed, recording why."""
        updated = await self._backtest_repo.update(
            backtest_id,
            status="failed",
            error_message=error_message[:2000],
            completed_at=datetime.now(timezone.utc),
        )
        return self._backtest_to_dict(updated) if updated else None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _strategy_to_dict(s: Any) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        try:
            params = json.loads(s.parameters_json or "{}")
        except (json.JSONDecodeError, TypeError):
            pass
        return {
            "id": s.id,
            "private": s.owner_id is not None,
            "name": s.name,
            "description": s.description,
            "type": s.strategy_type,
            "status": s.status,
            "performance": {
                "sharpeRatio": s.sharpe_ratio,
                "maxDrawdown": s.max_drawdown,
                "profitFactor": s.profit_factor,
                "winRate": s.win_rate,
                "totalReturn": s.total_return,
                "volatility": s.volatility,
                "alpha": s.alpha,
                "beta": s.beta,
            },
            "parameters": params,
            "createdAt": s.created_at.isoformat() if s.created_at else None,
            "updatedAt": s.updated_at.isoformat() if s.updated_at else None,
        }

    @staticmethod
    def _backtest_to_dict(r: Any) -> Dict[str, Any]:
        return {
            **json.loads(r.result_json or "{}"),
            "id": r.id,
            "strategyId": r.strategy_id,
            "startDate": r.start_date,
            "endDate": r.end_date,
            "initialCapital": r.initial_capital,
            "finalCapital": r.final_capital,
            "totalReturn": r.total_return,
            "sharpeRatio": r.sharpe_ratio,
            "maxDrawdown": r.max_drawdown,
            "totalTrades": r.total_trades,
            "winRate": r.win_rate,
            "status": r.status,
            "errorMessage": getattr(r, "error_message", None),
            "createdAt": r.created_at.isoformat() if r.created_at else None,
            "completedAt": (
                (
                    r.completed_at
                    if r.completed_at.tzinfo
                    else r.completed_at.replace(tzinfo=timezone.utc)
                ).isoformat()
                if r.completed_at
                else None
            ),
        }


def _beta_alpha_from_curve(
    curve: List[Dict[str, Any]] | None,
) -> Dict[str, float | None]:
    """Beta and annualised alpha (0% risk-free rate) of the run's daily
    returns against its own benchmark: SPY buy-and-hold for single-asset
    strategies, an equal-weight buy-and-hold of the same stocks for rl_agent.
    None when the curve has no benchmark or too few days."""
    from app.services import metrics

    if not curve or any(p.get("benchmark") is None for p in curve):
        return {"beta": None, "alpha": None}
    r = metrics.daily_returns([p["equity"] for p in curve])
    b = metrics.daily_returns([p["benchmark"] for p in curve])
    out = metrics.beta_alpha(r, b)
    return {k: (None if v is None else round(v, 4)) for k, v in out.items()}


async def run_backtest_in_background(
    backtest_id: str,
    strategy_id: str,
    start_date: str,
    end_date: str,
    initial_capital: float,
    session_factory: Any = None,
    market: Any = None,
) -> None:
    """Actually run a backtest and write its result back to the DB.

    Intended to be scheduled as a FastAPI BackgroundTask right after
    StrategyService.create_backtest returns (see
    app/api/v1/routers/strategies.py). Runs in its own DB session, since
    the request-scoped session create_backtest used will already be
    closed by the time this executes - BackgroundTasks run after the
    response is sent.

    session_factory defaults to db.session.AsyncSessionLocal (the real
    production sessionmaker); tests pass their own so this can run
    against an isolated test database instead of whatever DATABASE_URL
    happens to be set to.
    """
    import asyncio

    from app.services.backtest_prices import FEED_STRATEGIES, run_on_feed
    from app.services.backtest_runner import run_backtest

    if session_factory is None:
        from db.session import AsyncSessionLocal as session_factory  # noqa: N813

    async with session_factory() as session:
        service = StrategyService(session)
        try:
            strategy = await service._strategy_repo.get(strategy_id)
            if strategy is None:
                await service.fail_backtest(
                    backtest_id, f"Strategy {strategy_id} no longer exists"
                )
                await session.commit()
                return

            await service.mark_backtest_running(backtest_id)
            await session.commit()

            strategy_type = strategy.strategy_type
            try:
                parameters = json.loads(strategy.parameters_json or "{}")
            except (json.JSONDecodeError, TypeError):
                parameters = {}

            if strategy_type in FEED_STRATEGIES:
                # Same feed prices as POST /api/v1/backtest/.
                if market is None:
                    from app.services import get_market_data_service

                    market = await get_market_data_service()
                feed = await run_on_feed(
                    market,
                    strategy_type,
                    parameters,
                    start_date,
                    end_date,
                    initial_capital,
                )
                full = feed["stats"]
                result = {
                    "final_capital": full["finalCapital"],
                    "total_return": full["totalReturn"],
                    "sharpe_ratio": full["sharpeRatio"],
                    "max_drawdown": full["maxDrawdown"],
                    "total_trades": full["totalTrades"],
                    "win_rate": full["winRate"],
                    "equity_curve": full.get("equityCurve"),
                }
            else:
                # run_backtest is synchronous and can run for tens of seconds
                # (RL training, forecaster training) - push it to a worker
                # thread so it doesn't block the event loop for other requests.
                result = await asyncio.to_thread(
                    run_backtest,
                    strategy_type=strategy_type,
                    parameters=parameters,
                    start_date=start_date,
                    end_date=end_date,
                    initial_capital=initial_capital,
                )

            await service.complete_backtest(
                backtest_id,
                final_capital=result["final_capital"],
                total_return=result["total_return"],
                sharpe_ratio=result["sharpe_ratio"],
                max_drawdown=result["max_drawdown"],
                total_trades=result["total_trades"],
                win_rate=result["win_rate"],
                equity_curve=result.get("equity_curve"),
                details=(
                    {
                        **full,
                        "symbol": feed["symbol"],
                        "priceSource": feed["priceSource"],
                    }
                    if strategy_type in FEED_STRATEGIES
                    else None
                ),
            )
            await session.commit()
        except Exception as exc:  # noqa: BLE001 - always record, never crash the worker
            logger.exception("Backtest %s failed", backtest_id)
            await session.rollback()
            async with session_factory() as fail_session:
                fail_service = StrategyService(fail_session)
                await fail_service.fail_backtest(backtest_id, str(exc))
                await fail_session.commit()
