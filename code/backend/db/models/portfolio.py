"""Portfolio ORM model - one paper-trading account per user."""

from __future__ import annotations

from datetime import datetime

from db.base import Base
from sqlalchemy import DateTime, Float, String, func
from sqlalchemy.orm import Mapped, mapped_column


class Portfolio(Base):
    """A user's paper portfolio: its cash balance and starting capital.
    Positions and orders point at it through ``portfolio_id``.

    ``user_id`` is empty for the shared, seeded demo portfolio."""

    __tablename__ = "portfolios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(
        String(32), nullable=True, unique=True, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    cash: Mapped[float] = mapped_column(Float, nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
