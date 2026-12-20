"""Backtesting router - run and retrieve backtest results.

POST /api/v1/backtest/ is the endpoint the web/mobile frontends actually
call. It used to return entirely canned numbers from a hardcoded
per-strategy lookup table (_STRATEGY_PERF below) - no simulation of any
kind ran, and ai_models was never touched. It's now backed by
app.services.backtest_runner.run_backtest_detailed, which genuinely
simulates the strategy (training a real ai_models agent/forecaster for
rl_agent/ml_alpha, or running rule-based logic for momentum/mean_reversion)
and returns real results, including the equityCurve the frontend's
Backtest page charts (see BacktestResult below - equityCurve was missing
from this model entirely, so even though the old canned implementation
computed one via _generate_equity_curve, FastAPI's response_model
filtering silently dropped it from every response and the chart never had
data).
"""

from typing import Optional, List

from app.services import (
    StrategyService,
    get_market_data_service,
    get_strategy_service,
)
from app.services.backtest_prices import (
    FEED_STRATEGIES,
    SIMULATED_SOURCE,
    run_on_feed,
)
from app.services.backtest_runner import run_backtest_detailed
from app.services.market_data_service import MarketDataError, MarketDataService
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


class BacktestRequest(BaseModel):
    strategyId: str
    startDate: str
    endDate: str
    initialCapital: float = Field(gt=0, allow_inf_nan=False)
    benchmark: str = "SPY"
    # Costs are fixed in the engine (0.1% commission, 1 bp slippage); any
    # transactionCost / slippage sent by older clients is ignored.


class TradeRecord(BaseModel):
    date: str
    ticker: str
    side: str
    qty: float
    price: float
    pnl: float


class EquityPoint(BaseModel):
    date: str
    equity: float
    benchmark: float
    drawdown: float


class BacktestResult(BaseModel):
    id: str
    strategyId: str
    startDate: str
    endDate: str
    initialCapital: float
    finalCapital: float
    totalReturn: float
    annualisedReturn: float
    # None means "cannot be measured" (for example no price movement, no
    # losing trade for a profit factor, or no round trips for rl_agent).
    sharpeRatio: Optional[float] = None
    sortinoRatio: Optional[float] = None
    calmarRatio: Optional[float] = None
    maxDrawdown: float  # positive fraction
    maxDrawdownDuration: int = 0  # default so older callers don't break
    # Over completed round trips (a buy and the sell that closes it).
    winRate: Optional[float] = None
    profitFactor: Optional[float] = None
    totalTrades: Optional[int] = None
    avgWin: Optional[float] = None
    avgLoss: Optional[float] = None
    bestMonth: Optional[float] = None
    worstMonth: Optional[float] = None
    equityCurve: List[EquityPoint] = []
    validationReturn: Optional[float] = None
    testStart: Optional[str] = None
    testEnd: Optional[str] = None
    seed: Optional[int] = None
    episodes: Optional[int] = None
    maxSteps: Optional[int] = None
    completedAt: Optional[str] = None
    symbol: Optional[str] = None
    priceSource: Optional[str] = None


@router.post("/", response_model=BacktestResult, status_code=201)
async def run_backtest(
    payload: BacktestRequest,
    svc: StrategyService = Depends(get_strategy_service),
    market: MarketDataService = Depends(get_market_data_service),
):
    """Run a backtest for a strategy.

    This is synchronous - training a small ai_models agent/forecaster for
    rl_agent/ml_alpha strategies takes anywhere from under a second to
    tens of seconds depending on the strategy's `episodes`/`epochs`
    parameters, so this call can be slow. For a fire-and-forget flow with
    polling instead, see POST /api/v1/strategies/backtest.
    """
    strategy = await svc.get_strategy(payload.strategyId)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")

    price_info = {"symbol": None, "priceSource": SIMULATED_SOURCE}
    try:
        if strategy["type"] in FEED_STRATEGIES:
            # Every strategy type runs on the market data feed's daily
            # closes (delayed Yahoo Finance; labelled synthetic if the feed
            # falls back), not on generated prices.
            out = await run_on_feed(
                market,
                strategy["type"],
                strategy["parameters"],
                payload.startDate,
                payload.endDate,
                payload.initialCapital,
                default_symbol=payload.benchmark,
            )
            metrics = out["stats"]
            price_info = {"symbol": out["symbol"], "priceSource": out["priceSource"]}
        else:
            metrics = run_backtest_detailed(
                strategy_type=strategy["type"],
                parameters=strategy["parameters"],
                start_date=payload.startDate,
                end_date=payload.endDate,
                initial_capital=payload.initialCapital,
            )
    except (ValueError, MarketDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Store the run so the strategy card shows its latest measured figures
    # (before, results lived only in this process's memory and the cards
    # stayed N/A). The full result, equity curve included, is returned here.
    run = await svc.create_backtest(
        payload.strategyId,
        payload.startDate,
        payload.endDate,
        payload.initialCapital,
    )
    completed = await svc.complete_backtest(
        run["id"],
        final_capital=metrics["finalCapital"],
        total_return=metrics["totalReturn"],
        sharpe_ratio=metrics.get("sharpeRatio"),
        max_drawdown=metrics["maxDrawdown"],
        total_trades=metrics.get("totalTrades"),
        win_rate=metrics.get("winRate"),
        equity_curve=metrics.get("equityCurve"),
        details={**metrics, **price_info},
    )

    result = {
        "id": run["id"],
        "strategyId": payload.strategyId,
        "startDate": payload.startDate,
        "endDate": payload.endDate,
        "initialCapital": payload.initialCapital,
        **metrics,
        **price_info,
    }
    result["completedAt"] = completed["completedAt"]
    return result


@router.get("/{strategy_id}", response_model=List[BacktestResult])
async def get_backtest_results(
    strategy_id: str, svc: StrategyService = Depends(get_strategy_service)
):
    """Return all backtest results for a strategy."""
    return await svc.detailed_results(strategy_id)


class ComparisonRequest(BaseModel):
    startDate: str
    endDate: str
    initialCapital: float = Field(gt=0, allow_inf_nan=False)
    commissionBps: float = Field(default=10, ge=0, le=200)
    slippageBps: float = Field(default=1, ge=0, le=200)


@router.post("/compare")
async def compare_spy(
    payload: ComparisonRequest,
    svc: StrategyService = Depends(get_strategy_service),
    market: MarketDataService = Depends(get_market_data_service),
):
    """Run a fresh comparison on a single SPY snapshot without changing cards."""
    import asyncio
    from datetime import datetime, timezone
    from app.services.backtest_prices import daily_prices, RULE_BASED
    from app.services.backtest_runner import run_rule_based_on_prices

    try:
        prices, source = await daily_prices(
            market, "SPY", payload.startDate, payload.endDate
        )
    except (ValueError, MarketDataError) as exc:
        raise HTTPException(422, str(exc)) from exc
    entries = [("Buy and hold SPY", "buy_hold", {})]
    for strategy in await svc.list_strategies():
        params = strategy["parameters"]
        if (
            strategy["type"] in RULE_BASED
            and str(params.get("symbol", "SPY")).upper() == "SPY"
        ):
            entries.append((strategy["name"], strategy["type"], params))
    if len(entries) > 31:
        raise HTTPException(422, "Comparison supports up to 30 SPY strategies")

    def evaluate():
        rows = []
        for name, kind, params in entries:
            result = run_rule_based_on_prices(
                kind,
                params,
                prices.copy(),
                payload.initialCapital,
                symbol="SPY",
                commission=payload.commissionBps / 10000,
                slippage=payload.slippageBps / 10000,
                signal_lag=1,
            )
            stats = result["stats"]
            rows.append(
                {
                    "name": name,
                    "fills": len(result["trades"]),
                    **{
                        key: stats[key]
                        for key in (
                            "totalReturn",
                            "maxDrawdown",
                            "sharpeRatio",
                            "totalTrades",
                        )
                    },
                }
            )
        return sorted(rows, key=lambda r: r["totalReturn"], reverse=True)

    rows = await asyncio.to_thread(evaluate)
    return {
        **payload.model_dump(),
        "startDate": str(prices.index.min().date()),
        "endDate": str(prices.index.max().date()),
        "completedAt": datetime.now(timezone.utc).isoformat(),
        "priceSource": source,
        "symbol": "SPY",
        "rows": rows,
    }
