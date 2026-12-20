"""Run backtests on the market data feed's daily closes.

Shared by POST /api/v1/backtest/ and the background strategy backtests, so
both use the same prices and the same labels. All five strategy types run on
feed prices (delayed Yahoo Finance, or labelled synthetic if the feed falls
back); SIMULATED_SOURCE remains for callers that still simulate.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import pandas as pd
import asyncio

from app.services.backtest_runner import (
    run_ml_alpha_on_prices,
    run_rl_agent_on_prices,
    run_rule_based_on_prices,
)
from app.services.market_data_service import MarketDataService

RULE_BASED = ("momentum", "mean_reversion", "trend")
FEED_STRATEGIES = RULE_BASED + ("ml_alpha", "rl_agent")
# rl_agent default universe: the first n_assets of these tracked stocks.
RL_DEFAULT_TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "JPM", "V"]
SIMULATED_SOURCE = "synthetic (simulated prices)"
MIN_TRADING_DAYS = 30


async def daily_prices(
    market: MarketDataService, symbol: str, start: str, end: str
) -> Tuple[pd.DataFrame, str]:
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
    if len(frame) < MIN_TRADING_DAYS:
        raise ValueError(
            f"Only {len(frame)} trading days of {symbol} in that range; need {MIN_TRADING_DAYS}"
        )
    first = frame.iloc[0]
    source = f"{first['source']} ({first['dataType']})"
    return frame[["open", "high", "low", "close", "volume"]].astype(float), source


async def run_on_feed(
    market: MarketDataService,
    strategy_type: str,
    parameters: Dict[str, Any],
    start: str,
    end: str,
    initial_capital: float,
    default_symbol: str = "SPY",
) -> Dict[str, Any]:
    """Full stats for a strategy on feed prices, plus the symbol(s) and
    price source used. Model training runs in a worker thread."""
    if strategy_type == "rl_agent":
        tickers = (
            parameters.get("tickers")
            or RL_DEFAULT_TICKERS[: int(parameters.get("n_assets", 5))]
        )
        tickers = [str(t).upper() for t in tickers]
        frames = [await daily_prices(market, t, start, end) for t in tickers]
        closes = pd.concat(
            {t: f["close"] for t, (f, _) in zip(tickers, frames)}, axis=1
        ).dropna()
        volumes = pd.concat(
            {t: f["volume"] for t, (f, _) in zip(tickers, frames)}, axis=1
        )
        out = await asyncio.to_thread(
            run_rl_agent_on_prices, parameters, closes, volumes, initial_capital
        )
        return {
            "stats": out["stats"],
            "symbol": ",".join(tickers),
            "priceSource": ", ".join(sorted({source for _, source in frames})),
        }

    symbol = str(parameters.get("symbol") or default_symbol).upper()
    prices, source = await daily_prices(market, symbol, start, end)
    if strategy_type == "ml_alpha":
        out = await asyncio.to_thread(
            run_ml_alpha_on_prices, parameters, prices, initial_capital, symbol
        )
    elif strategy_type in RULE_BASED:
        out = run_rule_based_on_prices(
            strategy_type, parameters, prices, initial_capital, symbol=symbol
        )
    else:
        raise ValueError(f"Unsupported strategy_type: {strategy_type}")
    return {"stats": out["stats"], "symbol": symbol, "priceSource": source}
