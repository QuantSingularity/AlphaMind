"""
FastAPI dependency injection utilities for AlphaMind.
"""

from typing import Any, Dict

from db.session import get_db
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from db.models.portfolio import Portfolio
from db.repositories.portfolio_repository import PortfolioRepository
from infrastructure.auth.authentication import DEMO_USERNAME, get_auth_system
from sqlalchemy.ext.asyncio import AsyncSession

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    FastAPI dependency: validate the Bearer token and return the signed-in
    user (without sensitive fields).

    Raises:
        HTTPException 401: if the token is missing, invalid or expired, or its
        user no longer exists.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
            headers={"WWW-Authenticate": "Bearer"},
        )
    auth = get_auth_system()
    user = await auth.get_current_user(session, credentials)
    return auth.public_user(user)


async def optional_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    FastAPI dependency: the signed-in user, or {} if no valid token was sent.
    """
    if credentials is None:
        return {}
    try:
        return await get_current_user(credentials, session)
    except HTTPException:
        return {}


async def current_portfolio(
    user: Dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> Portfolio:
    """FastAPI dependency: the signed-in user's paper portfolio, created on
    first use. The demo user gets the shared, seeded demo portfolio."""
    repo = PortfolioRepository(session)
    if user.get("username") == DEMO_USERNAME:
        portfolio = await repo.get_or_create_demo()
    else:
        portfolio = await repo.get_or_create_for_user(user["id"])
    await session.commit()
    return portfolio
