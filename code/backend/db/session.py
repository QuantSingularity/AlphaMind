"""
Async SQLAlchemy session management for AlphaMind.

The engine is created once at import time from the ``DATABASE_URL`` environment
variable (or the SQLite fallback).  A ``get_db`` FastAPI dependency yields an
``AsyncSession`` that is automatically closed after each request.

Production: set  DATABASE_URL=postgresql+asyncpg://user:pass@host/dbname
Development: falls back to   sqlite+aiosqlite:///./alphamind.db
"""

from __future__ import annotations

import os
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite:///./alphamind.db",
)

# connect_args only needed for SQLite (disables same-thread check)
_connect_args: dict = (
    {"check_same_thread": False} if _DATABASE_URL.startswith("sqlite") else {}
)

engine = create_async_engine(
    _DATABASE_URL,
    echo=os.getenv("SQL_ECHO", "false").lower() == "true",
    connect_args=_connect_args,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency - yields a single DB session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_all_tables() -> None:
    """Create all tables (used in lifespan / tests; production uses Alembic)."""
    import db.models  # noqa: F401 - side-effect: registers all model classes
    from db.base import Base  # noqa: F401 - ensures models are registered

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(sync_legacy_schema)


# Figures the demo strategies were once seeded with (never measured); cleared
# like Alembic migration 006 does. Matched by value so measured results stay.
_SEEDED_SHARPE = {"strat-001": 2.31, "strat-002": 1.87, "strat-003": 1.54}
_STRATEGY_FIGURES = (
    "sharpe_ratio",
    "max_drawdown",
    "profit_factor",
    "win_rate",
    "total_return",
    "volatility",
    "alpha",
    "beta",
)


def sync_legacy_schema(conn) -> list[str]:
    """Bring a database built by ``create_all`` (no Alembic history) up to
    the models. ``create_all`` never changes an existing table, so a local
    database made before a model change would otherwise keep old NOT NULL
    constraints and miss new columns. Only additive, safe changes are made:
    missing nullable columns are added and NOT NULL is relaxed where the
    model allows null. Databases managed by Alembic are left to migrations.
    Returns the changes made."""
    import logging

    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from db.base import Base

    insp = sa.inspect(conn)
    if insp.has_table("alembic_version"):
        return []
    op = Operations(MigrationContext.configure(conn))
    changes: list[str] = []
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        existing = {c["name"]: c for c in insp.get_columns(table.name)}
        add = [c for c in table.columns if c.name not in existing and c.nullable]
        relax = [
            c
            for c in table.columns
            if c.name in existing and c.nullable and not existing[c.name]["nullable"]
        ]
        if not add and not relax:
            continue
        with op.batch_alter_table(table.name) as batch:
            for c in add:
                batch.add_column(sa.Column(c.name, c.type, nullable=True))
            for c in relax:
                batch.alter_column(
                    c.name, existing_type=existing[c.name]["type"], nullable=True
                )
        changes += [f"{table.name}.{c.name} added" for c in add]
        changes += [f"{table.name}.{c.name} nullable" for c in relax]
        if table.name == "strategies" and any(c.name == "sharpe_ratio" for c in relax):
            sets = ", ".join(f"{c} = NULL" for c in _STRATEGY_FIGURES)
            for sid, sharpe in _SEEDED_SHARPE.items():
                conn.execute(
                    sa.text(
                        f"UPDATE strategies SET {sets} "
                        "WHERE id = :id AND sharpe_ratio = :sharpe"
                    ),
                    {"id": sid, "sharpe": sharpe},
                )
            changes.append("seeded strategy figures cleared")
    if changes:
        logging.getLogger(__name__).info(
            "Updated local database schema: %s", "; ".join(changes)
        )
    return changes
