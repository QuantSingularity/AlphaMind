"""Private strategies and durable run details."""

import sqlalchemy as sa
from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    op.add_column("strategies", sa.Column("owner_id", sa.String(128), nullable=True))
    op.add_column("backtest_runs", sa.Column("result_json", sa.Text(), nullable=True))


def downgrade():
    with op.batch_alter_table("backtest_runs") as batch:
        batch.drop_column("result_json")
    with op.batch_alter_table("strategies") as batch:
        batch.drop_column("owner_id")
