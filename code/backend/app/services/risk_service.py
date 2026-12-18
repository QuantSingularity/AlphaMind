"""
Risk service - risk metrics for one paper portfolio, measured from a year of
daily closes of its current holdings (via PortfolioService.holdings_history),
with the shared formulas in app.services.metrics. The portfolio page's 1Y
metrics come from the same curve, so the two pages agree.

Metrics that cannot be measured (no holdings, no price history) are None.
VaR and CVaR are historical, one-day, 95%, as a percentage of portfolio
value. Max drawdown is a positive fraction.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
from app.services import metrics
from app.services.market_data_service import MarketDataService
from app.services.portfolio_service import PortfolioService
from db.repositories.portfolio_repository import DEMO_PORTFOLIO_ID
from sqlalchemy.ext.asyncio import AsyncSession

_DEFAULT_PORTFOLIO_ID = DEMO_PORTFOLIO_ID
_HISTORY_DAYS = 365

# Historical scenario shocks (as portfolio-level return %)
_STRESS_SCENARIOS = [
    {
        "name": "2020 COVID Crash",
        "shock": -0.339,
        "duration": "33 days",
        "recovery": "5 months",
    },
    {
        "name": "2022 Rate Shock",
        "shock": -0.195,
        "duration": "180 days",
        "recovery": "14 months",
    },
    {
        "name": "2008 GFC",
        "shock": -0.565,
        "duration": "512 days",
        "recovery": "4.5 years",
    },
    {
        "name": "2000 Dot-com",
        "shock": -0.491,
        "duration": "929 days",
        "recovery": "7 years",
    },
    {
        "name": "1987 Black Monday",
        "shock": -0.226,
        "duration": "1 day",
        "recovery": "2 years",
    },
    {
        "name": "+3σ Vol Spike",
        "shock": -0.092,
        "duration": "5 days",
        "recovery": "3 weeks",
    },
]


class RiskService:
    """Derives risk metrics from the portfolio's measured daily returns."""

    def __init__(
        self, session: AsyncSession, market: Optional[MarketDataService] = None
    ) -> None:
        self._portfolio = PortfolioService(session, market=market)

    async def _history(self, portfolio_id: str) -> Dict[str, Any]:
        return await self._portfolio.holdings_history(portfolio_id, _HISTORY_DAYS)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_risk_metrics(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> Dict[str, Any]:
        h = await self._history(portfolio_id)
        if len(h["curve"]) < 2:
            return self._empty_metrics()
        m = metrics.curve_metrics(h["curve"], h["benchmark"])

        def pct(v: Optional[float]) -> Optional[float]:
            return None if v is None else round(v * 100, 4)

        return metrics.rounded(
            {
                "var": pct(m["var95"]),
                "cvar": pct(m["cvar95"]),
                "sharpeRatio": m["sharpeRatio"],
                "sortinoRatio": m["sortinoRatio"],
                "maxDrawdown": m["maxDrawdown"],
                "beta": m["beta"],
                "correlation": self._avg_pairwise_corr(h),
                "volatility": m["volatility"],
            }
        )

    async def get_stress_scenarios(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> List[Dict[str, Any]]:
        """Apply each historical market fall, one for one, to the current value
        of the holdings (cash is unaffected)."""
        h = await self._history(portfolio_id)
        nav = sum(p.quantity * p.current_price for p in h["positions"])
        return [
            {
                "name": sc["name"],
                "pnl": round(nav * sc["shock"], 2),
                "duration": sc["duration"],
                "recovery": sc["recovery"],
                "portfolioImpact": round(sc["shock"] * 100, 1),
            }
            for sc in _STRESS_SCENARIOS
        ]

    async def get_correlation_matrix(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> List[Dict[str, Any]]:
        """Pairwise correlation of the holdings' daily returns over a year.
        Empty when there is no price history."""
        h = await self._history(portfolio_id)
        returns = self._asset_returns(h)
        tickers = list(returns)
        if not tickers:
            return []
        corr = (
            np.corrcoef(np.vstack([returns[t] for t in tickers]))
            if len(tickers) > 1
            else np.ones((1, 1))
        )
        return [
            {
                "asset": a,
                **{b: round(float(corr[i, j]), 4) for j, b in enumerate(tickers)},
            }
            for i, a in enumerate(tickers)
        ]

    async def get_risk_radar(
        self, portfolio_id: str = _DEFAULT_PORTFOLIO_ID
    ) -> List[Dict[str, Any]]:
        """Risk scores from 0 to 100 from the measured metrics. A score that
        cannot be measured is None."""
        m = await self.get_risk_metrics(portfolio_id)
        h = await self._history(portfolio_id)
        values = [p.quantity * p.current_price for p in h["positions"]]
        total = sum(values)
        hhi = sum((v / total) ** 2 for v in values) if total else None

        def scaled(v: Optional[float], full: float) -> Optional[float]:
            return None if v is None else round(min(v / full * 100, 100), 1)

        return [
            {"metric": "Market Risk", "value": scaled(m["var"], 3.0)},
            {"metric": "Liquidity Risk", "value": self._liquidity_score(h)},
            {
                "metric": "Concentration",
                "value": None if hhi is None else round(hhi * 100, 1),
            },
            {"metric": "Leverage", "value": 0},
            {"metric": "Tail Risk", "value": scaled(m["cvar"], 5.0)},
            # A paper portfolio has no broker or counterparty to measure.
            {"metric": "Counterparty", "value": None},
        ]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _liquidity_score(h: Dict[str, Any]) -> Optional[float]:
        """Trading days the least liquid holding would take to sell at 10%
        of its average daily dollar volume (last 20 days); 1 day or more
        scores 100. None without volume data for every holding."""
        positions = h["positions"]
        adv = h.get("dollarVolume") or {}
        if not positions or any(adv.get(p.ticker, 0) <= 0 for p in positions):
            return None
        days = max(
            p.quantity * p.current_price / (0.10 * adv[p.ticker]) for p in positions
        )
        return round(min(days, 1.0) * 100, 1)

    @staticmethod
    def _asset_returns(h: Dict[str, Any]) -> Dict[str, np.ndarray]:
        return {
            t: metrics.daily_returns(c) for t, c in h["closes"].items() if len(c) > 2
        }

    def _avg_pairwise_corr(self, h: Dict[str, Any]) -> Optional[float]:
        """Value-weighted average correlation over all pairs of holdings."""
        returns = self._asset_returns(h)
        tickers = list(returns)
        if len(tickers) < 2:
            return None
        value = {t: 0.0 for t in tickers}
        for p in h["positions"]:
            if p.ticker in value:
                value[p.ticker] += p.quantity * p.current_price
        corr = np.corrcoef(np.vstack([returns[t] for t in tickers]))
        num = den = 0.0
        for i in range(len(tickers)):
            for j in range(i + 1, len(tickers)):
                w = value[tickers[i]] * value[tickers[j]]
                num += corr[i, j] * w
                den += w
        return float(num / den) if den else None

    @staticmethod
    def _empty_metrics() -> Dict[str, Any]:
        return {
            "var": None,
            "cvar": None,
            "sharpeRatio": None,
            "sortinoRatio": None,
            "maxDrawdown": None,
            "beta": None,
            "correlation": None,
            "volatility": None,
        }
