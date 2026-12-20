"""BacktestRun ORM model - stores the results of a historical backtest."""

from __future__ import annotations

from datetime import datetime, timezone

from db.base import Base
from sqlalchemy import DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column


class BacktestRun(Base):
    """Results of a single backtest execution."""

    __tablename__ = "backtest_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)

    start_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False)
    final_capital: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    total_return: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Empty when it cannot be measured (see app/services/metrics.py).
    sharpe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_drawdown: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Completed round trips; empty for strategies without discrete trades.
    total_trades: Mapped[int | None] = mapped_column(Integer, nullable=True)
    win_rate: Mapped[float | None] = mapped_column(Float, nullable=True)

    # pending | running | completed | failed
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    # Daily [{"date", "equity", "benchmark"}] of the run, as JSON; empty for
    # runs stored before migration 009.
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    equity_curve_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def __repr__(self) -> str:
        return (
            f"<BacktestRun strategy={self.strategy_id} "
            f"{self.start_date}→{self.end_date} [{self.status}]>"
        )
