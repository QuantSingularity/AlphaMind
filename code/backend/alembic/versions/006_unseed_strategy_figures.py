"""Strategy performance figures become nullable, and the hard-coded figures
seeded for the demo strategies are cleared.

They were never produced by a backtest (for example a Sharpe of 2.31 for
"Momentum Alpha"). From now on a strategy's figures are empty until one of
its backtests completes.

Revision ID: 006
Revises: 005
Create Date: 2026-12-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "006"
down_revision: str | None = "005"
branch_labels: str | None = None
depends_on: str | None = None

_COLUMNS = (
    "sharpe_ratio",
    "max_drawdown",
    "profit_factor",
    "win_rate",
    "total_return",
    "volatility",
    "alpha",
    "beta",
)
_SEEDED = ("strat-001", "strat-002", "strat-003")


def upgrade() -> None:
    with op.batch_alter_table("strategies") as batch:
        for name in _COLUMNS:
            batch.alter_column(name, existing_type=sa.Float(), nullable=True)
    ids = ", ".join(f"'{i}'" for i in _SEEDED)
    sets = ", ".join(f"{c} = NULL" for c in _COLUMNS)
    op.execute(f"UPDATE strategies SET {sets} WHERE id IN ({ids})")


def downgrade() -> None:
    sets = ", ".join(f"{c} = COALESCE({c}, 0)" for c in _COLUMNS)
    op.execute(f"UPDATE strategies SET {sets}")
    with op.batch_alter_table("strategies") as batch:
        for name in _COLUMNS:
            batch.alter_column(name, existing_type=sa.Float(), nullable=False)
