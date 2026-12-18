"""Portfolio management router."""

from typing import Any, Dict, List

from app.api.dependencies import current_portfolio
from app.services import (
    PortfolioService,
    TradingService,
    get_portfolio_service,
    get_trading_service,
)
from db.models.portfolio import Portfolio as PortfolioAccount
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

router = APIRouter()


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class AssetAllocation(BaseModel):
    ticker: str
    value: float
    percentage: float


class Position(BaseModel):
    id: str
    ticker: str
    sector: str
    quantity: float
    entryPrice: float
    currentPrice: float
    unrealizedPnL: float
    realizedPnL: float
    weight: float
    beta: float
    sharpeContrib: float
    var95: float
    timestamp: str | None = None


class Portfolio(BaseModel):
    id: str
    name: str
    totalValue: float
    cash: float
    initialCapital: float
    # None when a previous close is missing for a holding.
    dailyPnL: float | None
    totalPnL: float
    allocation: List[AssetAllocation]
    # Where position prices came from, e.g. "yahoo_finance (delayed)",
    # "synthetic (synthetic)" or "stored" when the feed was unavailable.
    priceSource: str
    pricesAsOf: str | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/", response_model=Portfolio)
async def get_portfolio(
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
    trading: TradingService = Depends(get_trading_service),
) -> Dict[str, Any]:
    """Return current portfolio summary."""
    await trading.process_pending(account.id)
    return await svc.get_portfolio(account.id)


@router.get("/holdings")
async def get_holdings(
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
    trading: TradingService = Depends(get_trading_service),
) -> List[Dict[str, Any]]:
    """Return simplified holdings list (used by mobile)."""
    await trading.process_pending(account.id)
    return await svc.get_holdings(account.id)


@router.get("/performance")
async def get_performance(
    timeframe: str = "1M",
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
    trading: TradingService = Depends(get_trading_service),
) -> Dict[str, Any]:
    """Return portfolio performance metrics and equity curve."""
    await trading.process_pending(account.id)
    return await svc.get_performance(timeframe=timeframe, portfolio_id=account.id)


@router.get("/positions", response_model=List[Position])
async def get_positions(
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
    trading: TradingService = Depends(get_trading_service),
) -> List[Dict[str, Any]]:
    """Return all open positions."""
    await trading.process_pending(account.id)
    return await svc.get_positions(account.id)


@router.get("/positions/{position_id}", response_model=Position)
async def get_position(
    position_id: str,
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> Dict[str, Any]:
    """Return a single position by ID."""
    pos = await svc.get_position(position_id, account.id)
    if pos is None:
        raise HTTPException(status_code=404, detail="Position not found")
    return pos


@router.post("/positions/{position_id}/close")
async def close_position(
    position_id: str,
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> Dict[str, Any]:
    """Close an open position and realise its PnL."""
    result = await svc.close_position(position_id, account.id)
    if result is None:
        raise HTTPException(
            status_code=404, detail="Position not found or already closed"
        )
    return result


# Defined last so it does not shadow the static routes above (/holdings, etc.).
@router.get("/{portfolio_id}")
async def get_portfolio_by_id(
    portfolio_id: str,
    svc: PortfolioService = Depends(get_portfolio_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> Dict[str, Any]:
    """Return the caller's portfolio by ID; any other ID is not found."""
    if portfolio_id != account.id:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return await svc.get_portfolio(account.id)
