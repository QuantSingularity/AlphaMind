"""Failed login attempts, shared by every server process for rate limiting."""

from datetime import datetime

from db.base import Base
from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column


class LoginFailure(Base):
    __tablename__ = "login_failures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Lower-cased email or username the attempt was made for.
    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    failed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
