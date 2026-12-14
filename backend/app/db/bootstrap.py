"""Database bootstrap for deployments.

- Fresh database (no tables): create every table from the SQLAlchemy models,
  then stamp the Alembic head so later migrations are applied on top.
  Migrations are NOT replayed on a fresh database, because the historical
  revision chain creates tables out of dependency order.
- Existing database with an alembic_version table: run `alembic upgrade head`.
- Existing tables without alembic_version: refuse to continue. Inspect the
  schema and stamp it manually, so nothing is silently skipped.
- After the schema is ready, apply the idempotent platform reference seed
  (`backend/seed/reference_data.sql`) so a fresh install has institutions,
  modules, features, policies, roles, permissions, class forms/sections, the
  GCE course catalog, and the legacy subscription plan.
- Then apply the idempotent Test School demonstration seed from
  `backend/scripts/` so a deployed container starts with usable demo data.
  Set SEED_DEMO_ON_STARTUP=false to skip it.

Usage (inside the api container):
    python -m app.db.bootstrap
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings
from app.db.base import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.DATABASE_SYNC_URL)
    return cfg


def _apply_reference_seed() -> None:
    from app.db.seed import seed_reference

    print("Applying platform reference seed (idempotent).")
    seed_reference()


def _apply_demo_seed() -> None:
    if not settings.SEED_DEMO_ON_STARTUP:
        print("Demonstration seed disabled (SEED_DEMO_ON_STARTUP=false).")
        return

    from app.db.seed import seed_demo

    print("Applying Test School demonstration seed (idempotent).")
    try:
        asyncio.run(seed_demo())
    except (Exception, SystemExit) as exc:
        print(f"Warning: demonstration seed skipped: {exc}", file=sys.stderr)


def _backfill_institution_codes() -> None:
    from app.db.seed import seed_institution_codes

    print("Backfilling institution codes (idempotent).")
    try:
        seed_institution_codes()
    except Exception as exc:
        print(f"Warning: institution code backfill skipped: {exc}", file=sys.stderr)


def main() -> int:
    engine = create_engine(settings.DATABASE_SYNC_URL)
    try:
        table_names = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    cfg = _alembic_config()

    if "alembic_version" in table_names:
        print("Existing database detected; running alembic upgrade head.")
        command.upgrade(cfg, "head")
        _apply_reference_seed()
        _apply_demo_seed()
        _backfill_institution_codes()
        return 0

    if table_names:
        print(
            "Database has tables but no alembic_version table. Refusing to continue.\n"
            "Inspect the schema, then stamp it manually with: alembic stamp <revision>",
            file=sys.stderr,
        )
        return 1

    print("Fresh database detected; creating tables from models.")
    # Import every model module so Base.metadata is complete.
    import app.db.models  # noqa: F401

    engine = create_engine(settings.DATABASE_SYNC_URL)
    try:
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()

    print("Stamping alembic head.")
    command.stamp(cfg, "head")
    _apply_reference_seed()
    _apply_demo_seed()
    _backfill_institution_codes()
    print("Database bootstrap complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
