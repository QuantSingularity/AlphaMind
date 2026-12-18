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


async def test_old_demo_seed_is_split_adjusted(db_session):
    """Rows seeded before the fix (pre-split prices, 100k start) are repaired."""
    from app.main import _repair_demo_seed
    from db.models.portfolio import Portfolio
    from db.models.position import Position
    from db.repositories.portfolio_repository import DEMO_INITIAL_CAPITAL

    db_session.add(
        Portfolio(id="port-001", name="Demo", cash=25_430.5, initial_capital=100_000.0)
    )
    db_session.add(
        Position(
            id="pos-003",
            portfolio_id="port-001",
            ticker="GOOGL",
            quantity=25.0,
            entry_price=2800.0,
            current_price=2950.0,
        )
    )
    await db_session.commit()
    await _repair_demo_seed(db_session)
    pos = await db_session.get(Position, "pos-003")
    assert (pos.quantity, pos.entry_price) == (500.0, 140.0)
    port = await db_session.get(Portfolio, "port-001")
    assert port.initial_capital == DEMO_INITIAL_CAPITAL
