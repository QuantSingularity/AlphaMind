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

# Historical S&P 500 price-index falls, peak to trough (1987: the one-day
# fall on Black Monday). Each is applied to the holdings scaled by their
# measured beta vs SPY; cash is unaffected. Past falls are not forecasts.
_STRESS_SCENARIOS = [
    {"name": "2020 COVID crash", "shock": -0.339, "period": "2020-02-19 to 2020-03-23"},
    {"name": "2022 rate shock", "shock": -0.254, "period": "2022-01-03 to 2022-10-12"},
    {
        "name": "2008 financial crisis",
        "shock": -0.568,
        "period": "2007-10-09 to 2009-03-09",
    },
    {
        "name": "2000 dot-com bust",
        "shock": -0.491,
        "period": "2000-03-24 to 2002-10-09",
    },
    {"name": "1987 Black Monday", "shock": -0.205, "period": "1987-10-19 (one day)"},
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
        """Each historical S&P 500 fall applied to the holdings, scaled by
        their measured beta vs SPY (1.0 when beta cannot be measured, which
        ``betaBasis`` says), plus a one-day three-sigma move from the
        holdings' own measured volatility. Cash is unaffected."""
        h = await self._history(portfolio_id)
        holdings = sum(p.quantity * p.current_price for p in h["positions"])
        nav = h["totalValue"] or holdings
        m = await self.get_risk_metrics(portfolio_id)
        beta = m.get("beta")
        basis = (
            f"Scaled by measured beta {beta:.2f} vs SPY"
            if beta is not None
            else "Beta not measured; applied one for one"
        )
        b = beta if beta is not None else 1.0
        rows = [
            (sc["name"], sc["shock"] * b, sc["period"], basis)
            for sc in _STRESS_SCENARIOS
        ]
        vol = m.get("volatility")
        if vol:
            daily = vol / np.sqrt(252)
            rows.append(
                (
                    "Three-sigma down day",
                    -3 * daily,
                    "One trading day",
                    f"3 x measured daily volatility ({daily * 100:.2f}%)",
                )
            )
        return [
            {
                "name": name,
                "pnl": round(holdings * shock, 2),
                "portfolioImpact": (
                    round(holdings * shock / nav * 100, 1) if nav else None
                ),
                "holdingsImpact": round(shock * 100, 1),
                "duration": period,
                "recovery": None,
                "basis": why,
            }
            for name, shock, period, why in rows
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
