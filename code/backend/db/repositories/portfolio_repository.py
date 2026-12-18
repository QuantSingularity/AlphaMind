"""Portfolio repository - find or create a user's portfolio."""

from __future__ import annotations

import uuid

from db.models.portfolio import Portfolio
from db.repositories.base import BaseRepository
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

DEMO_PORTFOLIO_ID = "port-001"
DEMO_PORTFOLIO_NAME = "Demo portfolio (seeded demo data)"
# Cash of the seeded demo portfolio; its positions are seeded in app/main.py.
DEMO_CASH = 25_430.50
# Cost of the seeded demo positions (see app/main.py). The demo's starting
# capital is that cost plus its cash, so value vs start and total P&L agree.
DEMO_POSITIONS_COST = 100 * 150.0 + 50 * 300.0 + 500 * 140.0 + 90 * 233.0 + 80 * 130.0
DEMO_INITIAL_CAPITAL = DEMO_POSITIONS_COST + DEMO_CASH
# Paper cash a new account starts with. Not real money.
NEW_ACCOUNT_CASH = 100_000.0


class PortfolioRepository(BaseRepository[Portfolio]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Portfolio, session)

    async def get_by_user(self, user_id: str) -> Portfolio | None:
        result = await self.session.execute(
            select(Portfolio).where(Portfolio.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create_demo(self) -> Portfolio:
        portfolio = await self.get(DEMO_PORTFOLIO_ID)
        if portfolio is None:
            portfolio = await self.create(
                id=DEMO_PORTFOLIO_ID,
                user_id=None,
                name=DEMO_PORTFOLIO_NAME,
                cash=DEMO_CASH,
                initial_capital=DEMO_INITIAL_CAPITAL,
            )
        return portfolio

    async def get_or_create_for_user(self, user_id: str) -> Portfolio:
        portfolio = await self.get_by_user(user_id)
        if portfolio is None:
            portfolio = await self.create(
                id=uuid.uuid4().hex,
                user_id=user_id,
                name="Paper portfolio",
                cash=NEW_ACCOUNT_CASH,
                initial_capital=NEW_ACCOUNT_CASH,
            )
        return portfolio
