"""
Market data service tests.

The service tries Yahoo Finance (yfinance), then Polygon, then a deterministic
synthetic feed, and labels every quote and bar with its source. No test here
touches the network: the Yahoo call (``_yahoo_history_frame``) is replaced by
a fake that returns a DataFrame or raises, and time is driven by a fake clock.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
from app.services.market_data_service import (
    DATA_DELAYED,
    DATA_SYNTHETIC,
    SOURCE_SYNTHETIC,
    SOURCE_YAHOO,
    MarketDataService,
    MarketDataUnavailableError,
    TickerNotFoundError,
    _NoDataError,
    _ProviderError,
    _RateLimitedError,
)

QUOTE_FIELDS = [
    "ticker",
    "timestamp",
    "asOf",
    "last",
    "close",
    "open",
    "high",
    "low",
    "volume",
    "previousClose",
    "change",
    "changePercent",
    "bid",
    "ask",
    "source",
    "dataType",
]
BAR_FIELDS = ["timestamp", "open", "high", "low", "close", "volume"]


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make_frame(closes, start="2026-12-14", volume=1_000_000) -> pd.DataFrame:
    """A yfinance-shaped daily DataFrame (tz-aware New York index)."""
    idx = pd.bdate_range(start=start, periods=len(closes), tz="America/New_York")
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {
            "Open": closes - 1,
            "High": closes + 2,
            "Low": closes - 2,
            "Close": closes,
            "Volume": [volume] * len(closes),
            "Dividends": 0.0,
            "Stock Splits": 0.0,
        },
        index=idx,
    )


def yahoo_service(monkeypatch, behaviour, mode="auto"):
    """A service in *mode* whose Yahoo call is replaced by *behaviour*.

    *behaviour* is called with (symbol, start, end, interval) and returns a
    DataFrame or raises. Returns (service, clock, calls).
    """
    clock = FakeClock()
    svc = MarketDataService(mode=mode, clock=clock)
    svc._yahoo_installed = True
    svc._polygon_key = None
    calls = []

    def fake(symbol, start, end, interval):
        calls.append((symbol, start, end, interval))
        return behaviour(symbol, start, end, interval)

    monkeypatch.setattr(svc, "_yahoo_history_frame", fake)
    return svc, clock, calls


# ---------------------------------------------------------------------------
# Synthetic mode (what the rest of the test suite runs on)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_synthetic_quote_contract_and_labels():
    svc = MarketDataService(mode="synthetic")
    quote = await svc.get_quote("aapl")
    for field in QUOTE_FIELDS:
        assert field in quote, f"quote missing {field}"
    assert quote["ticker"] == "AAPL"
    assert quote["source"] == SOURCE_SYNTHETIC
    assert quote["dataType"] == DATA_SYNTHETIC
    assert quote["bid"] is None and quote["ask"] is None  # never invented
    assert quote["last"] > 0


@pytest.mark.asyncio
async def test_synthetic_history_has_weekdays_only_inside_window():
    svc = MarketDataService(mode="synthetic")
    bars = await svc.get_ohlcv("AAPL", days=30)
    assert bars, "synthetic history should not be empty for 30 days"
    today = datetime.now(timezone.utc).date()
    first_allowed = today - timedelta(days=29)
    dates = [datetime.strptime(b["timestamp"], "%Y-%m-%d").date() for b in bars]
    assert dates == sorted(dates)
    assert all(first_allowed <= d <= today for d in dates)
    assert all(d.weekday() < 5 for d in dates)
    assert 20 <= len(bars) <= 22  # 30 calendar days hold ~21 weekdays
    for bar in bars:
        for field in BAR_FIELDS:
            assert field in bar
        assert bar["source"] == SOURCE_SYNTHETIC
        assert bar["dataType"] == DATA_SYNTHETIC
        assert bar["low"] <= min(bar["open"], bar["close"])
        assert bar["high"] >= max(bar["open"], bar["close"])


def test_synthetic_is_deterministic_and_window_independent():
    """Same ticker and date give the same price, whatever the window."""
    a = MarketDataService._synthetic_ohlcv("AAPL", 10)
    b = MarketDataService._synthetic_ohlcv("AAPL", 10)
    long = MarketDataService._synthetic_ohlcv("AAPL", 90)
    assert [x["close"] for x in a] == [x["close"] for x in b]
    by_date = {x["timestamp"]: x["close"] for x in long}
    assert all(by_date[x["timestamp"]] == x["close"] for x in a)


@pytest.mark.asyncio
async def test_synthetic_quote_matches_latest_history_bar():
    svc = MarketDataService(mode="synthetic")
    quote = await svc.get_quote("MSFT")
    bars = await svc.get_ohlcv("MSFT", days=10)
    assert quote["last"] == bars[-1]["close"]
    assert quote["asOf"] == bars[-1]["timestamp"]
    assert quote["previousClose"] == bars[-2]["close"]


@pytest.mark.asyncio
async def test_synthetic_mode_never_calls_yahoo(monkeypatch):
    svc = MarketDataService(mode="synthetic")
    svc._yahoo_installed = True

    def boom(*args, **kwargs):
        raise AssertionError("network call in synthetic mode")

    monkeypatch.setattr(svc, "_yahoo_history_frame", boom)
    await svc.get_quote("AAPL")
    await svc.get_ohlcv("AAPL", days=30)


def test_unknown_mode_falls_back_to_auto():
    assert MarketDataService(mode="bogus").mode == "auto"


# ---------------------------------------------------------------------------
# Yahoo Finance path (fake provider, no network)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_yahoo_quote_uses_real_bar_values(monkeypatch):
    svc, _, calls = yahoo_service(
        monkeypatch, lambda *a: make_frame([100.0, 102.0, 105.0])
    )
    quote = await svc.get_quote("AAPL")
    assert quote["source"] == SOURCE_YAHOO
    assert quote["dataType"] == DATA_DELAYED  # never called real-time
    assert quote["last"] == 105.0 and quote["close"] == 105.0
    assert quote["open"] == 104.0
    assert quote["high"] == 107.0 and quote["low"] == 103.0
    assert quote["volume"] == 1_000_000
    assert quote["previousClose"] == 102.0
    assert quote["change"] == 3.0
    assert quote["changePercent"] == pytest.approx(2.9412, abs=1e-4)
    assert quote["asOf"] == "2026-12-16"
    assert quote["bid"] is None and quote["ask"] is None
    assert len(calls) == 1 and calls[0][3] == "1d"


@pytest.mark.asyncio
async def test_yahoo_symbol_uses_dash_for_share_classes(monkeypatch):
    svc, _, calls = yahoo_service(monkeypatch, lambda *a: make_frame([10.0, 20.0]))
    await svc.get_quote("BRK.B")
    assert calls[0][0] == "BRK-B"


@pytest.mark.asyncio
async def test_yahoo_history_returns_every_bar_in_window(monkeypatch):
    """Regression: real trading-day history must not be discarded.

    The old code asked for N calendar days, got ~0.69*N trading bars back and
    then threw them away because it expected exactly N bars.
    """
    frame = make_frame(np.linspace(100, 120, 21))
    svc, _, calls = yahoo_service(monkeypatch, lambda *a: frame)
    bars = await svc.get_ohlcv("AAPL", days=30)
    assert len(bars) == 21
    assert all(b["source"] == SOURCE_YAHOO for b in bars)
    assert all(b["dataType"] == DATA_DELAYED for b in bars)
    _, start, end, interval = calls[0]
    today = datetime.now(timezone.utc).date()
    assert start == today - timedelta(days=29)
    assert end == today + timedelta(days=1)
    assert interval == "1d"


@pytest.mark.asyncio
async def test_yahoo_history_cleans_missing_and_duplicate_rows(monkeypatch):
    frame = make_frame([100.0, 101.0, 102.0, 103.0])
    frame.iloc[1, frame.columns.get_loc("Close")] = np.nan  # missing observation
    frame.iloc[2, frame.columns.get_loc("Low")] = 0.0  # invalid price
    frame = frame.iloc[::-1]  # out of order
    # The provider repeats the last session with an updated close: keep the
    # row it sent last.
    frame = pd.concat([frame, frame.iloc[[0]].assign(Close=104.0)])
    svc, _, _ = yahoo_service(monkeypatch, lambda *a: frame)
    bars = await svc.get_ohlcv("AAPL", days=10)
    assert [b["timestamp"] for b in bars] == ["2026-12-14", "2026-12-17"]
    assert bars[-1]["close"] == 104.0  # latest duplicate kept


@pytest.mark.asyncio
async def test_yahoo_history_with_no_observations_is_empty(monkeypatch):
    def no_data(*a):
        raise _NoDataError("no price data found")

    svc, _, _ = yahoo_service(monkeypatch, no_data)
    assert await svc.get_ohlcv("AAPL", days=1) == []


@pytest.mark.asyncio
async def test_unknown_ticker_raises_not_found(monkeypatch):
    def no_data(*a):
        raise _NoDataError("possibly delisted")

    svc, _, _ = yahoo_service(monkeypatch, no_data)
    with pytest.raises(TickerNotFoundError):
        await svc.get_quote("NOTATICKER")


@pytest.mark.asyncio
async def test_bulk_quotes_skip_unknown_tickers(monkeypatch):
    def behaviour(symbol, *a):
        if symbol == "NOTATICKER":
            raise _NoDataError("possibly delisted")
        return make_frame([10.0, 11.0])

    svc, _, _ = yahoo_service(monkeypatch, behaviour)
    quotes = await svc.get_quotes(["AAPL", "NOTATICKER", "MSFT"])
    assert [q["ticker"] for q in quotes] == ["AAPL", "MSFT"]


@pytest.mark.asyncio
async def test_quotes_are_cached(monkeypatch):
    svc, clock, calls = yahoo_service(monkeypatch, lambda *a: make_frame([10.0, 20.0]))
    await svc.get_quote("AAPL")
    await svc.get_quote("AAPL")
    assert len(calls) == 1
    clock.now += svc.QUOTE_TTL + 1
    await svc.get_quote("AAPL")
    assert len(calls) == 2


# ---------------------------------------------------------------------------
# Failure handling
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_provider_error_falls_back_to_labelled_synthetic(monkeypatch):
    def down(*a):
        raise _ProviderError("ConnectionError: network unreachable")

    svc, _, _ = yahoo_service(monkeypatch, down)
    quote = await svc.get_quote("AAPL")
    assert quote["source"] == SOURCE_SYNTHETIC
    assert quote["dataType"] == DATA_SYNTHETIC
    bars = await svc.get_ohlcv("AAPL", days=30)
    assert bars and all(b["source"] == SOURCE_SYNTHETIC for b in bars)
    status = svc.status()
    assert status["yahooAvailable"] is False
    assert "network unreachable" in status["lastError"]


@pytest.mark.asyncio
async def test_cooldown_skips_yahoo_then_retries(monkeypatch):
    state = {"down": True}

    def flaky(*a):
        if state["down"]:
            raise _ProviderError("timeout")
        return make_frame([50.0, 51.0])

    svc, clock, calls = yahoo_service(monkeypatch, flaky)
    await svc.get_quote("AAPL")  # fails, starts the cool-down
    await svc.get_quote("MSFT")  # inside cool-down: Yahoo not called
    assert len(calls) == 1
    state["down"] = False
    clock.now += svc.ERROR_COOLDOWN + 1
    quote = await svc.get_quote("MSFT")
    assert quote["source"] == SOURCE_YAHOO
    assert len(calls) == 2
    assert svc.status()["yahooAvailable"] is True


@pytest.mark.asyncio
async def test_rate_limit_uses_longer_cooldown(monkeypatch):
    def limited(*a):
        raise _RateLimitedError("rate limited: Too Many Requests")

    svc, clock, calls = yahoo_service(monkeypatch, limited)
    await svc.get_quote("AAPL")
    clock.now += svc.ERROR_COOLDOWN + 1  # past the normal cool-down...
    await svc.get_quote("MSFT")
    assert len(calls) == 1  # ...but still inside the rate-limit cool-down
    clock.now += svc.RATE_LIMIT_COOLDOWN
    await svc.get_quote("NVDA")
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_yahoo_only_mode_refuses_synthetic_fallback(monkeypatch):
    def down(*a):
        raise _ProviderError("ConnectionError")

    svc, _, _ = yahoo_service(monkeypatch, down, mode="yahoo")
    with pytest.raises(MarketDataUnavailableError):
        await svc.get_quote("AAPL")
    with pytest.raises(MarketDataUnavailableError):
        await svc.get_ohlcv("AAPL", days=30)


@pytest.mark.asyncio
async def test_intraday_history_is_not_faked(monkeypatch):
    def down(*a):
        raise _ProviderError("ConnectionError")

    svc, _, _ = yahoo_service(monkeypatch, down)
    with pytest.raises(MarketDataUnavailableError):
        await svc.get_ohlcv("AAPL", days=5, interval="1h")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "days,interval", [(30, "1w"), (0, "1d"), (61, "5m"), (731, "1h")]
)
async def test_invalid_history_requests_are_rejected(days, interval):
    svc = MarketDataService(mode="synthetic")
    with pytest.raises(ValueError):
        await svc.get_ohlcv("AAPL", days=days, interval=interval)


def test_status_in_synthetic_mode():
    status = MarketDataService(mode="synthetic").status()
    assert status["mode"] == "synthetic"
    assert status["primarySource"] == SOURCE_SYNTHETIC
    assert status["yahooAvailable"] is False
