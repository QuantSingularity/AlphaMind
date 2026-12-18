"""Run rule-based backtests on the market data feed's daily closes.

Shared by POST /api/v1/backtest/ and the background strategy backtests, so
both use the same prices and the same labels. rl_agent and ml_alpha still
train on simulated prices and are labelled SIMULATED_SOURCE.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import pandas as pd
from app.services.backtest_runner import run_rule_based_on_prices
from app.services.market_data_service import MarketDataService

RULE_BASED = ("momentum", "mean_reversion")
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
    """Full stats for a rule-based strategy on feed prices, plus the symbol
    and price source used."""
    symbol = str(parameters.get("symbol") or default_symbol).upper()
    prices, source = await daily_prices(market, symbol, start, end)
    out = run_rule_based_on_prices(
        strategy_type, parameters, prices, initial_capital, symbol=symbol
    )
    return {"stats": out["stats"], "symbol": symbol, "priceSource": source}
