"""
Main FastAPI application for AlphaMind backend.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import AsyncIterator

from app.api.v1.routers import (
    alternative_data,
    backtest,
    health,
    market_data,
    portfolio,
    research,
    risk,
    strategies,
    trading,
)
from app.services import auto_backtest
from app.services.order_matcher import match_interval, run_matcher
from db.session import AsyncSessionLocal, create_all_tables
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.dependencies import get_current_user
from infrastructure.auth.authentication import router as auth_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Demo-data seed (idempotent - skipped if positions already exist)
# ---------------------------------------------------------------------------


async def _repair_demo_seed(session) -> None:
    """Older databases seeded GOOGL and TSLA at pre-split prices and gave the
    demo a starting capital unrelated to its cost. Bring those rows in line
    with the current seed. Touches only the untouched seeded rows."""
    from db.models.portfolio import Portfolio
    from db.models.position import Position
    from db.repositories.portfolio_repository import (
        DEMO_INITIAL_CAPITAL,
        DEMO_PORTFOLIO_ID,
    )

    fixes = {"pos-003": (2800.0, 500.0, 140.0), "pos-004": (700.0, 90.0, 233.0)}
    changed = False
    for pos_id, (old_entry, qty, entry) in fixes.items():
        pos = await session.get(Position, pos_id)
        if pos is not None and pos.entry_price == old_entry:
            pos.quantity, pos.entry_price = qty, entry
            changed = True
    portfolio = await session.get(Portfolio, DEMO_PORTFOLIO_ID)
    if portfolio is not None and portfolio.initial_capital == 100_000.0:
        portfolio.initial_capital = DEMO_INITIAL_CAPITAL
        changed = True
    if changed:
        await session.commit()
        logger.info("Repaired the seeded demo portfolio (split-adjusted).")


async def _seed_demo_data() -> None:
    """Populate the DB with demo positions and strategies on first run."""
    from db.models.position import Position
    from db.models.strategy import Strategy
    from sqlalchemy import func, select

    async with AsyncSessionLocal() as session:
        count = (
            await session.execute(select(func.count()).select_from(Position))
        ).scalar_one()
        if count > 0:
            # Upgrade only untouched defaults, preserving any user edits.
            for index, (old, new, previous, current) in enumerate(
                [
                    (
                        "Cross-sectional momentum with ML signal filtering",
                        "Single-symbol momentum using the trailing return and a buy or sell threshold.",
                        '{"lookback": 12, "rebalance": "monthly", "top_decile": 0.1}',
                        '{"lookback": 12, "threshold": 0.02}',
                    ),
                    (
                        "Statistical arbitrage using cointegrated pairs",
                        "Single-symbol mean reversion using a rolling price z-score.",
                        '{"z_entry": 2.0, "z_exit": 0.5, "half_life": 10}',
                        '{"lookback": 20, "z_threshold": 1.0}',
                    ),
                    (
                        "DDPG-based adaptive execution agent",
                        "DDPG allocates across stocks and evaluates the final 20% of dates without exploration.",
                        '{"actor_lr": 0.0001, "critic_lr": 0.001, "gamma": 0.99}',
                        '{"actor_lr": 0.0001, "critic_lr": 0.001, "gamma": 0.99, "seed": 42, "episodes": 25, "max_steps": 60}',
                    ),
                ],
                1,
            ):
                strategy = await session.get(Strategy, f"strat-{index:03}")
                if strategy and strategy.description == old:
                    strategy.description = new
                if strategy and strategy.parameters_json == previous:
                    strategy.parameters_json = current
            await session.commit()
            await _repair_demo_seed(session)
            logger.info("Database already seeded - skipping demo data.")
            return

        logger.info("Seeding demo positions and strategies …")
        now = datetime.now(timezone.utc)

        positions = [
            Position(
                id="pos-001",
                portfolio_id="port-001",
                ticker="AAPL",
                sector="Technology",
                quantity=100.0,
                entry_price=150.0,
                current_price=175.5,
                unrealized_pnl=2550.0,
                realized_pnl=0.0,
                weight=0.28,
                beta=1.21,
                sharpe_contrib=0.42,
                var_95=1240.0,
                status="open",
                opened_at=now - timedelta(days=30),
                updated_at=now,
            ),
            Position(
                id="pos-002",
                portfolio_id="port-001",
                ticker="MSFT",
                sector="Technology",
                quantity=50.0,
                entry_price=300.0,
                current_price=338.0,
                unrealized_pnl=1900.0,
                realized_pnl=0.0,
                weight=0.27,
                beta=0.92,
                sharpe_contrib=0.38,
                var_95=980.0,
                status="open",
                opened_at=now - timedelta(days=25),
                updated_at=now,
            ),
            Position(
                id="pos-003",
                portfolio_id="port-001",
                ticker="GOOGL",
                sector="Communication",
                # Split-adjusted (GOOGL split 20:1 in 2022).
                quantity=500.0,
                entry_price=140.0,
                current_price=147.5,
                unrealized_pnl=3750.0,
                realized_pnl=0.0,
                weight=0.19,
                beta=1.05,
                sharpe_contrib=0.29,
                var_95=1560.0,
                status="open",
                opened_at=now - timedelta(days=20),
                updated_at=now,
            ),
            Position(
                id="pos-004",
                portfolio_id="port-001",
                ticker="TSLA",
                sector="Consumer Disc.",
                # Split-adjusted (TSLA split 3:1 in 2022).
                quantity=90.0,
                entry_price=233.0,
                current_price=247.0,
                unrealized_pnl=1260.0,
                realized_pnl=0.0,
                weight=0.11,
                beta=1.89,
                sharpe_contrib=0.14,
                var_95=2100.0,
                status="open",
                opened_at=now - timedelta(days=15),
                updated_at=now,
            ),
            Position(
                id="pos-005",
                portfolio_id="port-001",
                ticker="JPM",
                sector="Financials",
                quantity=80.0,
                entry_price=130.0,
                current_price=148.25,
                unrealized_pnl=1460.0,
                realized_pnl=0.0,
                weight=0.15,
                beta=0.78,
                sharpe_contrib=0.22,
                var_95=680.0,
                status="open",
                opened_at=now - timedelta(days=10),
                updated_at=now,
            ),
        ]

        demo_strategies = [
            Strategy(
                id="strat-001",
                name="Momentum Alpha",
                description="Single-symbol momentum using the trailing return and a buy or sell threshold.",
                strategy_type="momentum",
                status="active",
                parameters_json='{"lookback": 12, "threshold": 0.02}',
                # No performance figures: measured only by running a backtest.
                created_at=now,
                updated_at=now,
            ),
            Strategy(
                id="strat-002",
                name="Mean Reversion",
                description="Single-symbol mean reversion using a rolling price z-score.",
                strategy_type="mean_reversion",
                status="paused",
                parameters_json='{"lookback": 20, "z_threshold": 1.0}',
                # No performance figures: measured only by running a backtest.
                created_at=now,
                updated_at=now,
            ),
            Strategy(
                id="strat-003",
                name="RL Trading Agent",
                description="DDPG allocates across stocks and evaluates the final 20% of dates without exploration.",
                strategy_type="rl_agent",
                status="paused",
                parameters_json='{"actor_lr": 0.0001, "critic_lr": 0.001, "gamma": 0.99, "seed": 42, "episodes": 25, "max_steps": 60}',
                # No performance figures: measured only by running a backtest.
                created_at=now,
                updated_at=now,
            ),
        ]

        session.add_all(positions)
        session.add_all(demo_strategies)
        await session.commit()
        logger.info("Demo data seeded successfully.")


# ---------------------------------------------------------------------------
# Application lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting AlphaMind API …")
    await create_all_tables()
    await _seed_demo_data()
    matcher = None
    interval = match_interval()
    if interval > 0:
        from app.services import get_market_data_service

        matcher = asyncio.create_task(
            run_matcher(AsyncSessionLocal, await get_market_data_service(), interval)
        )
        logger.info("Paper order matcher running every %gs", interval)
    # Strategies never backtested get one run in the background, so their
    # cards show measured figures instead of N/A.
    backfill = None
    if auto_backtest.enabled():
        from app.services import get_market_data_service

        backfill = asyncio.create_task(
            auto_backtest.backtest_unmeasured(
                AsyncSessionLocal, await get_market_data_service()
            )
        )
    logger.info("API docs available at /docs")
    yield
    if backfill is not None and not backfill.done():
        backfill.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await backfill
    if matcher is not None:
        matcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await matcher
    logger.info("Shutting down AlphaMind API …")


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

app = FastAPI(
    lifespan=lifespan,
    title="AlphaMind API",
    description="Quantitative research and paper-trading API (simulation only, no broker)",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Security headers on every API response. The API returns JSON only, so it
# may load nothing and never be framed. /docs and /redoc load Swagger and
# ReDoc from a CDN, so they get the frame and sniffing rules but no CSP.
_DOC_PATHS = ("/docs", "/redoc", "/openapi.json")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    if not request.url.path.startswith(_DOC_PATHS):
        h.setdefault(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
    return response


# CORS
_cors_origins = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:3001,http://localhost:5173,http://localhost:8081",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    # Also accept any localhost / 127.0.0.1 / private-LAN origin on any port.
    # Expo web, Vite, and other dev servers pick varying ports, and the app may
    # be opened via localhost or the machine's LAN IP (for example when
    # localhost forwarding or a browser VPN blocks localhost). This keeps local
    # development working without enumerating every host or port.
    allow_origin_regex=(
        r"https?://("
        r"localhost|127\.0\.0\.1|"
        r"192\.168\.\d{1,3}\.\d{1,3}|"
        r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
        r")(:\d+)?"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Let browser clients read which provider served market data history.
    expose_headers=["X-Data-Source", "X-Data-Type"],
)

# ---------------------------------------------------------------------------
# Routers - versioned (canonical)
# ---------------------------------------------------------------------------
# Every data router requires a signed-in user; only /health and /api/auth are
# open. See app/api/dependencies/get_current_user.
_REQUIRE_USER = [Depends(get_current_user)]


def include_protected(router, **kwargs) -> None:
    app.include_router(router, dependencies=_REQUIRE_USER, **kwargs)


app.include_router(health.router, tags=["health"])
app.include_router(auth_router)
include_protected(trading.router, prefix="/api/v1/trading", tags=["trading"])
include_protected(portfolio.router, prefix="/api/v1/portfolio", tags=["portfolio"])
include_protected(
    market_data.router, prefix="/api/v1/market-data", tags=["market-data"]
)
include_protected(strategies.router, prefix="/api/v1/strategies", tags=["strategies"])
include_protected(risk.router, prefix="/api/v1/risk", tags=["risk"])
include_protected(backtest.router, prefix="/api/v1/backtest", tags=["backtest"])
include_protected(
    alternative_data.router,
    prefix="/api/v1/alternative-data",
    tags=["alternative-data"],
)
# Public: the research library is published references, not user data.
app.include_router(research.router, prefix="/api/v1/research", tags=["research"])
app.include_router(research.router, prefix="/api/research", include_in_schema=False)

# Legacy unversioned aliases (hidden from OpenAPI docs)
include_protected(portfolio.router, prefix="/api/portfolio", include_in_schema=False)
include_protected(strategies.router, prefix="/api/strategies", include_in_schema=False)
include_protected(
    market_data.router, prefix="/api/market-data", include_in_schema=False
)
include_protected(risk.router, prefix="/api/risk", include_in_schema=False)
include_protected(backtest.router, prefix="/api/backtest", include_in_schema=False)
include_protected(
    alternative_data.router, prefix="/api/alternative-data", include_in_schema=False
)


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code},
        # Keep headers such as Retry-After (429) and WWW-Authenticate (401).
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception: %s", exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "status_code": 500},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", "8000")),
        reload=os.getenv("API_RELOAD", "false").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )
