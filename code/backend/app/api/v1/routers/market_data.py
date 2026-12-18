"""
Market data router - quotes, OHLCV history and provider status.

Route inventory
---------------
GET /status              - configured providers and Yahoo Finance health
GET /quotes              - all reference tickers (bulk)
GET /quotes/{ticker}     - single ticker quote   (canonical)
GET /quote/{ticker}      - alias kept for test_api.py / test_basic_api.py
GET /history/{ticker}    - OHLCV bars            (canonical)
GET /historical/{ticker} - alias kept for test_api.py / test_basic_api.py
GET /batch-quotes        - comma-separated tickers

Every quote and bar carries ``source`` (yahoo_finance | polygon | synthetic)
and ``dataType`` (delayed | end_of_day | synthetic). History responses also
set the ``X-Data-Source`` and ``X-Data-Type`` headers. Yahoo Finance data is
delayed, never real-time.
"""

from typing import Any, Dict, List, Optional

from app.services import MarketDataService, get_market_data_service
from app.services.market_data_service import (
    MarketDataUnavailableError,
    TickerNotFoundError,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel

router = APIRouter()


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class Quote(BaseModel):
    ticker: str
    timestamp: str  # when the quote was produced (UTC)
    asOf: Optional[str] = None  # trading session the prices belong to
    last: float
    close: float
    open: float
    high: float
    low: float
    volume: int
    previousClose: Optional[float] = None
    change: Optional[float] = None
    changePercent: Optional[float] = None
    # Free providers do not supply bid/ask; null rather than invented.
    bid: Optional[float] = None
    ask: Optional[float] = None
    source: str
    dataType: str


class OHLCV(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    source: str
    dataType: str


class MarketDataStatus(BaseModel):
    mode: str
    primarySource: str
    primaryDataType: str
    yahooInstalled: bool
    yahooAvailable: bool
    polygonConfigured: bool
    fallback: Optional[str] = None
    cooldownUntil: Optional[str] = None
    lastSuccess: Optional[str] = None
    lastError: Optional[str] = None


def _raise_http(exc: Exception) -> None:
    """Translate service errors into HTTP errors."""
    if isinstance(exc, TickerNotFoundError):
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if isinstance(exc, MarketDataUnavailableError):
        raise HTTPException(
            status_code=503, detail=f"Market data unavailable: {exc}"
        ) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    raise exc


# ---------------------------------------------------------------------------
# Routes - fixed paths registered BEFORE wildcard paths
# ---------------------------------------------------------------------------


@router.get("/status", response_model=MarketDataStatus)
async def get_status(
    svc: MarketDataService = Depends(get_market_data_service),
) -> Dict[str, Any]:
    """Which provider serves market data right now, and whether it is healthy."""
    return svc.status()


@router.get("/quotes", response_model=List[Quote])
async def get_all_quotes(
    svc: MarketDataService = Depends(get_market_data_service),
) -> List[Dict[str, Any]]:
    """Return quotes for all reference tickers."""
    try:
        return await svc.get_all_quotes()
    except Exception as exc:
        _raise_http(exc)


@router.get("/batch-quotes", response_model=List[Quote])
async def get_batch_quotes(
    tickers: str = Query(..., description="Comma-separated ticker list"),
    svc: MarketDataService = Depends(get_market_data_service),
) -> List[Dict[str, Any]]:
    """Return quotes for a comma-separated list of tickers (unknown ones skipped)."""
    ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()]
    try:
        return await svc.get_quotes(ticker_list)
    except Exception as exc:
        _raise_http(exc)


# ---------------------------------------------------------------------------
# Single-ticker quote - two paths: canonical (/quotes/X) + alias (/quote/X)
# ---------------------------------------------------------------------------


async def _get_quote(
    ticker: str,
    svc: MarketDataService,
) -> Dict[str, Any]:
    try:
        return await svc.get_quote(ticker)
    except Exception as exc:
        _raise_http(exc)


@router.get("/quotes/{ticker}", response_model=Quote)
async def get_quote_plural(
    ticker: str,
    svc: MarketDataService = Depends(get_market_data_service),
) -> Dict[str, Any]:
    """Return the latest quote for a single ticker (canonical path)."""
    return await _get_quote(ticker, svc)


@router.get("/quote/{ticker}", response_model=Quote)
async def get_quote_singular(
    ticker: str,
    svc: MarketDataService = Depends(get_market_data_service),
) -> Dict[str, Any]:
    """Return the latest quote for a single ticker (alias for /quotes/{ticker})."""
    return await _get_quote(ticker, svc)


# ---------------------------------------------------------------------------
# OHLCV history - two paths: canonical (/history/X) + alias (/historical/X)
# ---------------------------------------------------------------------------

_DAYS_QUERY = Query(
    90,
    ge=1,
    le=1825,
    description="Calendar-day window. Markets trade on weekdays only, so 30 days "
    "returns about 21 daily bars.",
)
_INTERVAL_QUERY = Query(
    "1d",
    pattern="^(1d|1h|5m)$",
    description="Bar interval: 1d | 1h (max 730 days) | 5m (max 60 days)",
)


async def _get_ohlcv(
    ticker: str,
    days: int,
    interval: str,
    svc: MarketDataService,
    response: Response,
) -> List[Dict[str, Any]]:
    try:
        bars = await svc.get_ohlcv(ticker, days=days, interval=interval)
    except Exception as exc:
        _raise_http(exc)
    if bars:
        response.headers["X-Data-Source"] = bars[0]["source"]
        response.headers["X-Data-Type"] = bars[0]["dataType"]
    return bars


@router.get("/history/{ticker}", response_model=List[OHLCV])
async def get_ohlcv_history(
    ticker: str,
    response: Response,
    days: int = _DAYS_QUERY,
    interval: str = _INTERVAL_QUERY,
    svc: MarketDataService = Depends(get_market_data_service),
) -> List[Dict[str, Any]]:
    """Return OHLCV history for a ticker (canonical path)."""
    return await _get_ohlcv(ticker, days, interval, svc, response)


@router.get("/historical/{ticker}", response_model=List[OHLCV])
async def get_ohlcv_historical(
    ticker: str,
    response: Response,
    days: int = _DAYS_QUERY,
    interval: str = _INTERVAL_QUERY,
    svc: MarketDataService = Depends(get_market_data_service),
) -> List[Dict[str, Any]]:
    """Return OHLCV history for a ticker (alias for /history/{ticker})."""
    return await _get_ohlcv(ticker, days, interval, svc, response)
