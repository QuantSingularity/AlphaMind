"""Risk management router - VaR, stress tests, correlation, and radar."""

from typing import Any, Dict, List, Optional

from app.api.dependencies import current_portfolio
from app.services import RiskService, get_risk_service
from db.models.portfolio import Portfolio as PortfolioAccount
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

router = APIRouter()


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class RiskMetrics(BaseModel):
    """Measured from a year of daily closes; None when not measurable.
    var and cvar: historical one-day 95%, percent of portfolio value.
    maxDrawdown: positive fraction. Formulas: app/services/metrics.py."""

    var: Optional[float] = None
    cvar: Optional[float] = None
    sharpeRatio: Optional[float] = None
    sortinoRatio: Optional[float] = None
    maxDrawdown: Optional[float] = None
    beta: Optional[float] = None
    correlation: Optional[float] = None
    volatility: Optional[float] = None


class StressScenario(BaseModel):
    name: str
    pnl: float
    # Period of the historical fall (or "One trading day").
    duration: str
    # Not reported: recovery times are not modelled.
    recovery: Optional[str] = None
    # Effect on total portfolio value (cash included), in %.
    portfolioImpact: Optional[float] = None
    # Effect on the holdings alone, in %.
    holdingsImpact: Optional[float] = None
    # How the shock was sized.
    basis: str = ""


def _own(portfolio_id: Optional[str], account: PortfolioAccount) -> str:
    """The caller's portfolio id; asking for someone else's is a 404."""
    if portfolio_id and portfolio_id != account.id:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return account.id


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/metrics", response_model=RiskMetrics)
async def get_risk_metrics(
    portfolioId: Optional[str] = Query(None),
    svc: RiskService = Depends(get_risk_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> Dict[str, Any]:
    """Return dynamically computed portfolio risk metrics."""
    return await svc.get_risk_metrics(portfolio_id=_own(portfolioId, account))


@router.get("/stress-scenarios", response_model=List[StressScenario])
async def get_stress_scenarios(
    portfolioId: Optional[str] = Query(None),
    svc: RiskService = Depends(get_risk_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> List[Dict[str, Any]]:
    """Return stress test results applied to current NAV."""
    return await svc.get_stress_scenarios(portfolio_id=_own(portfolioId, account))


@router.get("/correlation-matrix")
async def get_correlation_matrix(
    portfolioId: Optional[str] = Query(None),
    svc: RiskService = Depends(get_risk_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> List[Dict[str, Any]]:
    """Return pairwise correlation matrix for all held assets."""
    return await svc.get_correlation_matrix(portfolio_id=_own(portfolioId, account))


@router.get("/radar")
async def get_risk_radar(
    portfolioId: Optional[str] = Query(None),
    svc: RiskService = Depends(get_risk_service),
    account: PortfolioAccount = Depends(current_portfolio),
) -> List[Dict[str, Any]]:
    """Return risk radar chart data computed from live positions."""
    return await svc.get_risk_radar(portfolio_id=_own(portfolioId, account))
