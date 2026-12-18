"""A local database built by create_all before later model changes is
brought up to the models at startup (db.session.sync_legacy_schema)."""

import sqlalchemy as sa
from db.session import sync_legacy_schema

OLD_SCHEMA = [
    """CREATE TABLE strategies (
        id VARCHAR(36) PRIMARY KEY, name VARCHAR(128) NOT NULL,
        description TEXT, strategy_type VARCHAR(32) NOT NULL,
        status VARCHAR(16) NOT NULL, parameters_json TEXT,
        sharpe_ratio FLOAT NOT NULL, max_drawdown FLOAT NOT NULL,
        profit_factor FLOAT NOT NULL, win_rate FLOAT NOT NULL,
        total_return FLOAT NOT NULL, volatility FLOAT NOT NULL,
        alpha FLOAT NOT NULL, beta FLOAT NOT NULL,
        created_at DATETIME, updated_at DATETIME)""",
    """CREATE TABLE orders (
        id VARCHAR(36) PRIMARY KEY, portfolio_id VARCHAR(36) NOT NULL,
        ticker VARCHAR(16) NOT NULL, side VARCHAR(8) NOT NULL,
        order_type VARCHAR(16) NOT NULL, quantity FLOAT NOT NULL,
        price FLOAT, filled_price FLOAT, status VARCHAR(16) NOT NULL,
        created_at DATETIME, filled_at DATETIME, updated_at DATETIME)""",
    """INSERT INTO strategies VALUES ('strat-001', 'Momentum Alpha', '',
        'momentum', 'active', '{}', 2.31, 0.1, 2.0, 0.6, 0.384, 0.15, 0.05,
        0.9, NULL, NULL)""",
    """INSERT INTO strategies VALUES ('strat-009', 'Mine', '', 'momentum',
        'active', '{}', 0.7, 0.1, 1.2, 0.5, 0.2, 0.15, 0.01, 1.0, NULL, NULL)""",
]


def test_old_local_database_is_brought_up_to_date(tmp_path) -> None:
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        for stmt in OLD_SCHEMA:
            conn.execute(sa.text(stmt))
        changes = sync_legacy_schema(conn)
    assert "orders.fee added" in changes
    assert "strategies.sharpe_ratio nullable" in changes
    insp = sa.inspect(engine)
    cols = {c["name"]: c for c in insp.get_columns("strategies")}
    assert cols["sharpe_ratio"]["nullable"]
    assert "fee" in {c["name"] for c in insp.get_columns("orders")}
    with engine.connect() as conn:
        rows = dict(
            conn.execute(sa.text("SELECT id, sharpe_ratio FROM strategies")).all()
        )
    assert rows["strat-001"] is None  # seeded figure cleared
    assert rows["strat-009"] == 0.7  # a measured figure is kept
    with engine.begin() as conn:
        assert sync_legacy_schema(conn) == []  # second run changes nothing


def test_alembic_managed_database_is_left_alone(tmp_path) -> None:
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'managed.db'}")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        conn.execute(sa.text(OLD_SCHEMA[1]))
        assert sync_legacy_schema(conn) == []
