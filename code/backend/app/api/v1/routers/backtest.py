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

import uuid
from typing import Optional, List

import pandas as pd
from app.services import (
    StrategyService,
    get_market_data_service,
    get_strategy_service,
)
from app.services.backtest_runner import (
    run_backtest_detailed,
    run_rule_based_on_prices,
)
from app.services.market_data_service import MarketDataError, MarketDataService
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()


class BacktestRequest(BaseModel):
    strategyId: str
    startDate: str
    endDate: str
    initialCapital: float
    benchmark: str = "SPY"
    transactionCost: float = 0.0005
    slippage: float = 0.0002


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
    # Instrument and price source; rl_agent and ml_alpha still simulate.
    symbol: Optional[str] = None
    priceSource: Optional[str] = None


_BACKTEST_STORE: List[dict] = []


async def _daily_prices(market: MarketDataService, symbol: str, start: str, end: str):
    """Daily bars for start..end from the market data feed, as a DataFrame
    with a DatetimeIndex, plus a label of where they came from."""
    start_d, end_d = pd.Timestamp(start), pd.Timestamp(end)
    if end_d <= start_d:
        raise ValueError("endDate must be after startDate")
    days = (pd.Timestamp.now().normalize() - start_d).days + 5
    bars = await market.get_ohlcv(symbol, days=max(days, 10))
    frame = pd.DataFrame(bars)
    if frame.empty:
        raise ValueError(f"No price history for {symbol}")
    frame.index = pd.to_datetime(frame["timestamp"].str[:10])
    frame = frame[(frame.index >= start_d) & (frame.index <= end_d)]
    if len(frame) < 30:
        raise ValueError(
            f"Only {len(frame)} trading days of {symbol} in that range; need 30"
        )
    first = frame.iloc[0]
    source = f"{first['source']} ({first['dataType']})"
    return frame[["open", "high", "low", "close", "volume"]].astype(float), source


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

    price_info = {"symbol": None, "priceSource": "synthetic (simulated prices)"}
    try:
        if strategy["type"] in ("momentum", "mean_reversion"):
            # Rule-based strategies run on the market data feed's daily
            # closes (delayed Yahoo Finance; labelled synthetic if the feed
            # falls back), not on generated prices.
            symbol = str(strategy["parameters"].get("symbol") or payload.benchmark)
            prices, source = await _daily_prices(
                market, symbol, payload.startDate, payload.endDate
            )
            out = run_rule_based_on_prices(
                strategy["type"],
                strategy["parameters"],
                prices,
                payload.initialCapital,
                symbol=symbol,
            )
            metrics = out["stats"]
            price_info = {"symbol": symbol, "priceSource": source}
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

    result = {
        "id": f"bt-{uuid.uuid4().hex[:8]}",
        "strategyId": payload.strategyId,
        "startDate": payload.startDate,
        "endDate": payload.endDate,
        "initialCapital": payload.initialCapital,
        **metrics,
        **price_info,
    }
    _BACKTEST_STORE.append(result)
    return result


@router.get("/{strategy_id}", response_model=List[BacktestResult])
async def get_backtest_results(strategy_id: str):
    """Return all backtest results for a strategy."""
    return [r for r in _BACKTEST_STORE if r["strategyId"] == strategy_id]
