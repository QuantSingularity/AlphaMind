"""
Market data service - quotes and OHLCV history with clear source labelling.

Providers, in the order they are tried (``MARKET_DATA_SOURCE=auto``):

  1. Yahoo Finance via ``yfinance`` - free, no API key. Prices are labelled
     ``delayed``: Yahoo's free feed can lag the market and, outside trading
     hours, shows the last session. It is never presented as real-time.
  2. Polygon.io - only when ``POLYGON_API_KEY`` is set. Uses the free
     previous-day aggregate endpoint, so quotes are labelled ``end_of_day``.
  3. Synthetic - deterministic generated prices, labelled ``synthetic``.
     Used when the providers above are unavailable, so the app keeps working
     offline. It is demo data, not market data.

``MARKET_DATA_SOURCE`` modes:

  * ``auto`` (default) - Yahoo, then Polygon, then synthetic.
  * ``yahoo``          - Yahoo only; raises ``MarketDataUnavailableError``
                         (HTTP 503) instead of falling back to synthetic data.
  * ``synthetic``      - never touches the network (used by the test suite).

Every quote and every OHLCV bar carries ``source`` (``yahoo_finance``,
``polygon`` or ``synthetic``) and ``dataType`` (``delayed``, ``end_of_day`` or
``synthetic``) so clients can always tell what they are showing.

Resilience: responses are cached briefly (quotes 60 s, daily history 15 min)
to stay well inside Yahoo's informal rate limits; each provider call has a
timeout; after a provider error Yahoo is skipped for a cool-down period
(60 s, or 5 min after a rate-limit response) so requests fail over quickly
instead of waiting on a broken provider. An unknown ticker is reported as
``TickerNotFoundError`` (HTTP 404) rather than being given made-up prices.
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------

SOURCE_YAHOO = "yahoo_finance"
SOURCE_POLYGON = "polygon"
SOURCE_SYNTHETIC = "synthetic"

DATA_DELAYED = "delayed"
DATA_END_OF_DAY = "end_of_day"
DATA_SYNTHETIC = "synthetic"

VALID_MODES = ("auto", "yahoo", "synthetic")

# Supported bar intervals -> the longest window (calendar days) Yahoo serves
# for that interval (None = no practical limit).
SUPPORTED_INTERVALS: Dict[str, Optional[int]] = {"1d": None, "1h": 730, "5m": 60}

# ---------------------------------------------------------------------------
# Reference data for the synthetic fallback only. These are demo anchors, not
# market prices, and every value derived from them is labelled "synthetic".
# ---------------------------------------------------------------------------

_REFERENCE_PRICES: Dict[str, float] = {
    "AAPL": 175.5,
    "MSFT": 338.0,
    "GOOGL": 2950.0,
    "TSLA": 742.0,
    "JPM": 148.25,
    "AMZN": 3420.0,
    "NVDA": 875.0,
    "META": 485.0,
    "BRK.B": 382.0,
    "V": 268.0,
}

_VOL_MAP: Dict[str, float] = {
    "AAPL": 0.018,
    "MSFT": 0.016,
    "GOOGL": 0.017,
    "TSLA": 0.038,
    "JPM": 0.014,
    "AMZN": 0.019,
    "NVDA": 0.034,
    "META": 0.022,
    "V": 0.013,
}
_DEFAULT_VOL = 0.020


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class MarketDataError(Exception):
    """Base class for market data errors surfaced to the API layer."""


class TickerNotFoundError(MarketDataError):
    """The provider answered, but has no data for this ticker (HTTP 404)."""


class MarketDataUnavailableError(MarketDataError):
    """No acceptable provider could serve the request (HTTP 503)."""


class _ProviderError(Exception):
    """Transient provider failure (network, timeout, bad response)."""


class _RateLimitedError(_ProviderError):
    """The provider rejected the request because of rate limiting."""


class _NoDataError(Exception):
    """The provider returned no observations for the request."""


def _yahoo_symbol(ticker: str) -> str:
    """Yahoo writes share classes with a dash (BRK-B), not a dot (BRK.B)."""
    return ticker.replace(".", "-")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MarketDataService:
    """Market data with a Yahoo -> Polygon -> synthetic waterfall."""

    QUOTE_TTL = 60.0  # seconds
    HISTORY_TTL = 900.0  # seconds, daily bars
    INTRADAY_TTL = 60.0  # seconds, intraday bars
    ERROR_COOLDOWN = 60.0  # seconds Yahoo is skipped after an error
    RATE_LIMIT_COOLDOWN = 300.0  # seconds Yahoo is skipped after a 429
    REQUEST_TIMEOUT = 10.0  # seconds per provider call
    MAX_CONCURRENCY = 4  # parallel provider calls for bulk quotes

    def __init__(
        self,
        mode: Optional[str] = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        raw = (mode or os.getenv("MARKET_DATA_SOURCE", "auto")).strip().lower()
        if raw not in VALID_MODES:
            logger.warning(
                "Unknown MARKET_DATA_SOURCE=%r; using 'auto'. Valid: %s",
                raw,
                ", ".join(VALID_MODES),
            )
            raw = "auto"
        self.mode: str = raw
        self._yahoo_installed: bool = self._check_yahoo()
        self._polygon_key: Optional[str] = os.getenv("POLYGON_API_KEY") or None
        self._clock = clock
        self._cache: Dict[Tuple[Any, ...], Tuple[float, Any]] = {}
        self._yahoo_down_until: float = 0.0
        self._last_success: Optional[str] = None
        self._last_error: Optional[str] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_quote(self, ticker: str) -> Dict[str, Any]:
        """Return the latest quote for *ticker*, labelled with its source."""
        ticker = self._normalise(ticker)
        key = ("quote", ticker)
        cached = self._cache_get(key)
        if cached is not None:
            return dict(cached)

        if self._yahoo_usable():
            try:
                quote = await self._yahoo_quote(ticker)
                self._mark_success()
                self._cache_put(key, quote, self.QUOTE_TTL)
                return dict(quote)
            except _ProviderError as exc:
                self._mark_failure(exc)
        if self.mode == "yahoo":
            raise MarketDataUnavailableError(self._unavailable_reason())

        if self.mode == "auto" and self._polygon_key:
            quote = await self._polygon_quote(ticker)
            if quote is not None:
                self._cache_put(key, quote, self.QUOTE_TTL)
                return dict(quote)

        return self._synthetic_quote(ticker)

    async def get_quotes(self, tickers: List[str]) -> List[Dict[str, Any]]:
        """Return quotes for *tickers*; unknown tickers are skipped."""
        results: List[Dict[str, Any]] = []
        for i in range(0, len(tickers), self.MAX_CONCURRENCY):
            chunk = tickers[i : i + self.MAX_CONCURRENCY]
            outcomes = await asyncio.gather(
                *(self.get_quote(t) for t in chunk), return_exceptions=True
            )
            for ticker, outcome in zip(chunk, outcomes):
                if isinstance(outcome, TickerNotFoundError):
                    logger.info("Skipping unknown ticker %s in bulk quotes", ticker)
                    continue
                if isinstance(outcome, BaseException):
                    raise outcome
                results.append(outcome)
        return results

    async def get_all_quotes(self) -> List[Dict[str, Any]]:
        """Return quotes for the tracked reference tickers."""
        return await self.get_quotes(list(_REFERENCE_PRICES.keys()))

    async def get_ohlcv(
        self,
        ticker: str,
        days: int = 90,
        interval: str = "1d",
    ) -> List[Dict[str, Any]]:
        """Return OHLCV bars covering the last *days* calendar days.

        Markets trade on weekdays only, so a 30-day window holds about 21
        daily bars. Bars are sorted oldest first; rows with missing prices
        are dropped. An empty list means the provider had no observations
        in the window (for example a one-day window on a weekend).
        """
        ticker = self._normalise(ticker)
        if interval not in SUPPORTED_INTERVALS:
            raise ValueError(
                f"Unsupported interval {interval!r}; use one of "
                f"{', '.join(SUPPORTED_INTERVALS)}"
            )
        if days < 1:
            raise ValueError("days must be at least 1")
        limit = SUPPORTED_INTERVALS[interval]
        if limit is not None and days > limit:
            raise ValueError(
                f"Interval {interval} supports at most {limit} days of history"
            )

        key = ("ohlcv", ticker, days, interval)
        cached = self._cache_get(key)
        if cached is not None:
            return [dict(b) for b in cached]

        if self._yahoo_usable():
            try:
                bars = await self._yahoo_ohlcv(ticker, days, interval)
                self._mark_success()
                ttl = self.HISTORY_TTL if interval == "1d" else self.INTRADAY_TTL
                self._cache_put(key, bars, ttl)
                return [dict(b) for b in bars]
            except _ProviderError as exc:
                self._mark_failure(exc)
        if self.mode == "yahoo":
            raise MarketDataUnavailableError(self._unavailable_reason())
        if interval != "1d":
            # The synthetic feed only models daily bars; inventing intraday
            # bars would be misleading, so say plainly that none are available.
            raise MarketDataUnavailableError(
                "Intraday history needs Yahoo Finance, which is unavailable: "
                + self._unavailable_reason()
            )
        return self._synthetic_ohlcv(ticker, days)

    def status(self) -> Dict[str, Any]:
        """Describe the configured providers and Yahoo's recent health."""
        now = self._clock()
        cooling = now < self._yahoo_down_until
        if self.mode == "synthetic" or not self._yahoo_installed:
            primary, data_type = SOURCE_SYNTHETIC, DATA_SYNTHETIC
        else:
            primary, data_type = SOURCE_YAHOO, DATA_DELAYED
        cooldown_until = None
        if cooling:
            remaining = self._yahoo_down_until - now
            cooldown_until = (
                datetime.now(timezone.utc) + timedelta(seconds=remaining)
            ).isoformat()
        return {
            "mode": self.mode,
            "primarySource": primary,
            "primaryDataType": data_type,
            "yahooInstalled": self._yahoo_installed,
            "yahooAvailable": self._yahoo_installed
            and self.mode != "synthetic"
            and not cooling,
            "polygonConfigured": self._polygon_key is not None,
            "fallback": SOURCE_SYNTHETIC if self.mode == "auto" else None,
            "cooldownUntil": cooldown_until,
            "lastSuccess": self._last_success,
            "lastError": self._last_error,
        }

    # ------------------------------------------------------------------
    # Provider health and cache
    # ------------------------------------------------------------------

    @staticmethod
    def _normalise(ticker: str) -> str:
        cleaned = (ticker or "").strip().upper()
        if not cleaned:
            raise ValueError("ticker must not be empty")
        return cleaned

    def _yahoo_usable(self) -> bool:
        return (
            self.mode in ("auto", "yahoo")
            and self._yahoo_installed
            and self._clock() >= self._yahoo_down_until
        )

    def _unavailable_reason(self) -> str:
        if self.mode == "synthetic":
            return "MARKET_DATA_SOURCE is 'synthetic'"
        if not self._yahoo_installed:
            return "yfinance is not installed"
        if self._clock() < self._yahoo_down_until:
            return f"Yahoo Finance is cooling down after an error ({self._last_error})"
        return self._last_error or "Yahoo Finance did not respond"

    def _mark_success(self) -> None:
        self._last_success = _utc_now_iso()

    def _mark_failure(self, exc: _ProviderError) -> None:
        cooldown = (
            self.RATE_LIMIT_COOLDOWN
            if isinstance(exc, _RateLimitedError)
            else self.ERROR_COOLDOWN
        )
        self._yahoo_down_until = self._clock() + cooldown
        self._last_error = f"{_utc_now_iso()} {exc}"
        logger.warning(
            "Yahoo Finance unavailable (%s); skipping it for %.0f s", exc, cooldown
        )

    def _cache_get(self, key: Tuple[Any, ...]) -> Any:
        entry = self._cache.get(key)
        if entry is None:
            return None
        expires, value = entry
        if self._clock() >= expires:
            self._cache.pop(key, None)
            return None
        return value

    def _cache_put(self, key: Tuple[Any, ...], value: Any, ttl: float) -> None:
        self._cache[key] = (self._clock() + ttl, value)

    # ------------------------------------------------------------------
    # Yahoo Finance (yfinance, no API key)
    # ------------------------------------------------------------------

    @staticmethod
    def _check_yahoo() -> bool:
        try:
            import yfinance  # noqa: F401

            return True
        except ImportError:
            return False

    def _yahoo_history_frame(
        self, symbol: str, start: date, end: date, interval: str
    ) -> Any:
        """Blocking yfinance call; returns a DataFrame or raises.

        Kept as its own method so tests can replace it without network access.
        """
        import yfinance as yf
        from yfinance import exceptions as yfe

        try:
            return yf.Ticker(symbol).history(
                start=start.isoformat(),
                end=end.isoformat(),
                interval=interval,
                auto_adjust=True,
                raise_errors=True,
                timeout=self.REQUEST_TIMEOUT,
            )
        except (
            yfe.YFPricesMissingError,
            yfe.YFTickerMissingError,
            yfe.YFTzMissingError,
        ) as exc:
            raise _NoDataError(str(exc)) from exc
        except yfe.YFRateLimitError as exc:
            raise _RateLimitedError(f"rate limited: {exc}") from exc
        except Exception as exc:  # network errors, bad JSON, ...
            raise _ProviderError(f"{type(exc).__name__}: {exc}") from exc

    async def _yahoo_frame(
        self, ticker: str, start: date, end: date, interval: str
    ) -> Any:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._yahoo_history_frame,
                    _yahoo_symbol(ticker),
                    start,
                    end,
                    interval,
                ),
                timeout=self.REQUEST_TIMEOUT + 5,
            )
        except asyncio.TimeoutError as exc:
            raise _ProviderError("Yahoo Finance request timed out") from exc

    async def _yahoo_quote(self, ticker: str) -> Dict[str, Any]:
        today = datetime.now(timezone.utc).date()
        try:
            frame = await self._yahoo_frame(
                ticker, today - timedelta(days=10), today + timedelta(days=1), "1d"
            )
        except _NoDataError as exc:
            raise TickerNotFoundError(f"No market data for {ticker}") from exc
        bars = self._frame_to_bars(frame, "1d", SOURCE_YAHOO, DATA_DELAYED)
        if not bars:
            raise TickerNotFoundError(f"No market data for {ticker}")
        last = bars[-1]
        prev_close = bars[-2]["close"] if len(bars) >= 2 else None
        return self._build_quote(
            ticker,
            open_=last["open"],
            high=last["high"],
            low=last["low"],
            last=last["close"],
            volume=last["volume"],
            previous_close=prev_close,
            as_of=last["timestamp"],
            source=SOURCE_YAHOO,
            data_type=DATA_DELAYED,
        )

    async def _yahoo_ohlcv(
        self, ticker: str, days: int, interval: str
    ) -> List[Dict[str, Any]]:
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=days - 1)
        try:
            frame = await self._yahoo_frame(
                ticker, start, today + timedelta(days=1), interval
            )
        except _NoDataError:
            return []
        return self._frame_to_bars(frame, interval, SOURCE_YAHOO, DATA_DELAYED)

    @staticmethod
    def _frame_to_bars(
        frame: Any, interval: str, source: str, data_type: str
    ) -> List[Dict[str, Any]]:
        """Validate a yfinance DataFrame and convert it to bar dicts.

        Drops rows with missing or non-positive prices, removes duplicate
        timestamps (keeping the latest), and sorts oldest first.
        """
        import pandas as pd

        if frame is None or len(frame) == 0:
            return []
        if isinstance(frame.columns, pd.MultiIndex):
            frame = frame.copy()
            frame.columns = frame.columns.get_level_values(0)
        required = ["Open", "High", "Low", "Close"]
        if any(col not in frame.columns for col in required):
            raise _ProviderError(
                f"Unexpected columns from provider: {list(frame.columns)}"
            )
        frame = frame.copy()
        for col in required + ["Volume"]:
            if col in frame.columns:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")
        frame = frame.dropna(subset=required)
        frame = frame[(frame[required] > 0).all(axis=1)]
        frame = frame[~frame.index.duplicated(keep="last")].sort_index()

        bars: List[Dict[str, Any]] = []
        for ts, row in frame.iterrows():
            stamp = pd.Timestamp(ts)
            if interval == "1d":
                timestamp = stamp.strftime("%Y-%m-%d")
            else:
                if stamp.tzinfo is None:
                    stamp = stamp.tz_localize("UTC")
                timestamp = stamp.tz_convert("UTC").isoformat()
            volume = row.get("Volume")
            bars.append(
                {
                    "timestamp": timestamp,
                    "open": round(float(row["Open"]), 4),
                    "high": round(float(row["High"]), 4),
                    "low": round(float(row["Low"]), 4),
                    "close": round(float(row["Close"]), 4),
                    "volume": int(volume) if volume == volume and volume else 0,
                    "source": source,
                    "dataType": data_type,
                }
            )
        return bars

    # ------------------------------------------------------------------
    # Polygon (optional, POLYGON_API_KEY)
    # ------------------------------------------------------------------

    async def _polygon_quote(self, ticker: str) -> Optional[Dict[str, Any]]:
        """Previous-session bar from Polygon's free aggregates endpoint."""
        try:
            import httpx

            url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/prev"
            async with httpx.AsyncClient(timeout=self.REQUEST_TIMEOUT) as client:
                r = await client.get(
                    url, params={"adjusted": "true", "apiKey": self._polygon_key}
                )
            if r.status_code != 200:
                logger.info("Polygon returned HTTP %s for %s", r.status_code, ticker)
                return None
            results = r.json().get("results") or []
            if not results:
                return None
            bar = results[0]
            as_of = datetime.fromtimestamp(bar["t"] / 1000, tz=timezone.utc).strftime(
                "%Y-%m-%d"
            )
            return self._build_quote(
                ticker,
                open_=float(bar["o"]),
                high=float(bar["h"]),
                low=float(bar["l"]),
                last=float(bar["c"]),
                volume=int(bar.get("v") or 0),
                previous_close=None,
                as_of=as_of,
                source=SOURCE_POLYGON,
                data_type=DATA_END_OF_DAY,
            )
        except Exception as exc:  # never let the optional provider break quotes
            logger.info("Polygon quote failed for %s: %s", ticker, exc)
            return None

    # ------------------------------------------------------------------
    # Synthetic fallback (deterministic demo data)
    # ------------------------------------------------------------------

    def _synthetic_quote(self, ticker: str) -> Dict[str, Any]:
        bars = self._synthetic_ohlcv(ticker, 10)
        last = bars[-1]
        prev_close = bars[-2]["close"] if len(bars) >= 2 else None
        return self._build_quote(
            ticker,
            open_=last["open"],
            high=last["high"],
            low=last["low"],
            last=last["close"],
            volume=last["volume"],
            previous_close=prev_close,
            as_of=last["timestamp"],
            source=SOURCE_SYNTHETIC,
            data_type=DATA_SYNTHETIC,
        )

    @staticmethod
    def _synthetic_close(base: float, vol: float, day_number: int) -> float:
        """Deterministic price for a given day, independent of the window."""
        n = day_number
        return base * (
            1
            + 6 * vol * math.sin(n * 0.045)
            + 2 * vol * math.sin(n * 0.31 + 1.3)
            + vol * math.cos(n * 0.71)
        )

    @classmethod
    def _synthetic_ohlcv(cls, ticker: str, days: int) -> List[Dict[str, Any]]:
        """Deterministic weekday bars covering the last *days* calendar days.

        Each day's prices depend only on the ticker and the date, so a quote
        and any history window agree with each other.
        """
        base = _REFERENCE_PRICES.get(ticker, 100.0)
        vol = _VOL_MAP.get(ticker, _DEFAULT_VOL)
        today = datetime.now(timezone.utc).date()
        bars: List[Dict[str, Any]] = []
        for offset in range(days - 1, -1, -1):
            day = today - timedelta(days=offset)
            if day.weekday() >= 5:  # markets are closed at weekends
                continue
            n = day.toordinal()
            close = cls._synthetic_close(base, vol, n)
            open_ = cls._synthetic_close(base, vol, n - 1)
            high = max(open_, close) * (1 + abs(math.sin(n * 1.1)) * vol * 0.5)
            low = min(open_, close) * (1 - abs(math.cos(n * 0.9)) * vol * 0.5)
            bars.append(
                {
                    "timestamp": day.strftime("%Y-%m-%d"),
                    "open": round(open_, 4),
                    "high": round(high, 4),
                    "low": round(low, 4),
                    "close": round(close, 4),
                    "volume": cls._synthetic_volume(ticker, n),
                    "source": SOURCE_SYNTHETIC,
                    "dataType": DATA_SYNTHETIC,
                }
            )
        return bars

    @staticmethod
    def _synthetic_volume(ticker: str, seed: int = 0) -> int:
        base_vol = {
            "AAPL": 65_000_000,
            "MSFT": 25_000_000,
            "TSLA": 90_000_000,
            "NVDA": 45_000_000,
        }.get(ticker, 10_000_000)
        mult = 0.7 + 0.6 * abs(math.sin(seed * 0.8 + len(ticker)))
        return int(base_vol * mult)

    # ------------------------------------------------------------------
    # Shared
    # ------------------------------------------------------------------

    @staticmethod
    def _build_quote(
        ticker: str,
        *,
        open_: float,
        high: float,
        low: float,
        last: float,
        volume: int,
        previous_close: Optional[float],
        as_of: str,
        source: str,
        data_type: str,
    ) -> Dict[str, Any]:
        change = change_pct = None
        if previous_close:
            change = round(last - previous_close, 4)
            change_pct = round((last - previous_close) / previous_close * 100, 4)
        return {
            "ticker": ticker,
            "timestamp": _utc_now_iso(),  # when this quote was produced
            "asOf": as_of,  # trading session the prices belong to
            "last": round(last, 4),
            "close": round(last, 4),
            "open": round(open_, 4),
            "high": round(high, 4),
            "low": round(low, 4),
            "volume": int(volume),
            "previousClose": (
                round(previous_close, 4) if previous_close is not None else None
            ),
            "change": change,
            "changePercent": change_pct,
            # Free providers do not supply a live order book; never invent one.
            "bid": None,
            "ask": None,
            "source": source,
            "dataType": data_type,
        }
