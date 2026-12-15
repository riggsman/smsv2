"""Pytest configuration and fixtures for CBS backend tests.

The client is session-scoped: the async database engine keeps pooled
connections bound to the event loop that created them, so every test must
share one app instance and one loop.

Every institution a test run creates is deleted when the run ends (see
cleanup_test_institutions), so the database keeps only the schools that
existed before the tests started.
"""

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.main import app


@pytest.fixture(scope="session")
def client():
    """Create a test client for the FastAPI app."""
    with TestClient(app) as ac:
        yield ac


def _run(coroutine_factory):
    """Run against the database on a private engine and loop (the app's pool belongs to the client's loop)."""

    async def runner():
        engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                return await coroutine_factory(conn)
        finally:
            await engine.dispose()

    return asyncio.run(runner())


async def _high_water_marks(conn):
    school = (await conn.execute(text("SELECT coalesce(max(id), 0) FROM schools"))).scalar_one()
    plan = (await conn.execute(text("SELECT coalesce(max(id), 0) FROM subscription_plans"))).scalar_one()
    return int(school), int(plan)


@pytest.fixture(scope="session", autouse=True)
def no_real_emails():
    """Tests never send email: SMTP connections are replaced by one that records recipients.

    Tests that check the adapter itself patch smtplib.SMTP again and still work.
    """
    import smtplib

    sent = []

    class RecordingSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def ehlo(self, *args, **kwargs):
            return (250, b"ok")

        def starttls(self, *args, **kwargs):
            return (220, b"ok")

        def login(self, *args, **kwargs):
            return (235, b"ok")

        def send_message(self, message, from_addr=None, to_addrs=None, *args, **kwargs):
            sent.append(to_addrs if isinstance(to_addrs, str) else (to_addrs[0] if to_addrs else message["To"]))
            return {}

        def sendmail(self, from_addr, to_addrs, *args, **kwargs):
            sent.append(to_addrs if isinstance(to_addrs, str) else to_addrs[0])
            return {}

        def quit(self):
            return (221, b"bye")

        def close(self):
            pass

    original = (smtplib.SMTP, smtplib.SMTP_SSL)
    smtplib.SMTP = smtplib.SMTP_SSL = RecordingSMTP
    yield sent
    smtplib.SMTP, smtplib.SMTP_SSL = original


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_institutions():
    """Delete the schools (and unused plans) created during the test run, with all their data."""
    try:
        max_school, max_plan = _run(_high_water_marks)
    except Exception as exc:  # no database: tests that need one are skipped anyway
        print(f"\n[cleanup] database unavailable, nothing to clean: {exc}")
        yield
        return
    yield

    async def purge(conn):
        from app.db.purge import purge_schools

        async with conn.begin():
            counts = await purge_schools(conn, f"id > {max_school}")
            plans = await conn.execute(
                text(
                    "DELETE FROM subscription_plans WHERE id > :max_plan "
                    "AND id NOT IN (SELECT plan_id FROM tenant_subscriptions)"
                ),
                {"max_plan": max_plan},
            )
        return counts.get("schools", 0), plans.rowcount

    schools, plans = _run(purge)
    print(f"\n[cleanup] removed {schools} test institution(s) and {plans} test plan(s)")
