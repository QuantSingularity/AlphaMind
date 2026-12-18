"""Let backtest_runs store "not measurable" as empty instead of 0.

sharpe_ratio, total_trades and win_rate become nullable: a Sharpe ratio of a
flat curve, or a win rate with no completed trades, is unknown, not zero.

Revision ID: 005
Revises: 004
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: str | None = "004"
branch_labels: str | None = None
depends_on: str | None = None

_COLUMNS = (
    ("sharpe_ratio", sa.Float()),
    ("total_trades", sa.Integer()),
    ("win_rate", sa.Float()),
)


def upgrade() -> None:
    with op.batch_alter_table("backtest_runs") as batch:
        for name, type_ in _COLUMNS:
            batch.alter_column(name, existing_type=type_, nullable=True)


def downgrade() -> None:
    op.execute(
        "UPDATE backtest_runs SET sharpe_ratio = COALESCE(sharpe_ratio, 0), "
        "total_trades = COALESCE(total_trades, 0), win_rate = COALESCE(win_rate, 0)"
    )
    with op.batch_alter_table("backtest_runs") as batch:
        for name, type_ in _COLUMNS:
            batch.alter_column(name, existing_type=type_, nullable=False)
