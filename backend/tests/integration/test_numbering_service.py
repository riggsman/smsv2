"""Admission numbers issued against the real database.

Creates throwaway institutions and removes them afterwards. Skipped when the
database cannot be reached.
"""

import asyncio
import time

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.modules.numbering.service import generate_registration_number, preview_number, resolve_scope

YEAR = "2098-2099"


def _sync_engine():
    return create_engine(settings.DATABASE_URL.replace("+asyncpg", "+psycopg"))


def _database_available() -> bool:
    try:
        engine = _sync_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM registration_sequences LIMIT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _database_available(), reason="database not reachable or not migrated")


@pytest.fixture
def schools():
    """A secondary school with two branches and a university with two faculties."""
    engine = _sync_engine()
    stamp = int(time.time() * 1000)
    names = [f"Numbering Secondary {stamp}", f"Numbering University {stamp}"]
    with engine.begin() as conn:
        secondary = conn.execute(
            text(
                "INSERT INTO schools (name, section, status, language, timezone, code, institution_type_id) "
                "VALUES (:n, 'EN', 'ACTIVE', 'EN', 'Africa/Douala', :c, "
                "(SELECT id FROM institution_types WHERE code = 'SECONDARY')) RETURNING id"
            ),
            {"n": names[0], "c": f"NS-{stamp}"},
        ).scalar_one()
        university = conn.execute(
            text(
                "INSERT INTO schools (name, section, status, language, timezone, code, institution_type_id) "
                "VALUES (:n, 'EN', 'ACTIVE', 'EN', 'Africa/Douala', :c, "
                "(SELECT id FROM institution_types WHERE code = 'HIGHER_EDUCATION')) RETURNING id"
            ),
            {"n": names[1], "c": f"NU-{stamp}"},
        ).scalar_one()
        branch = lambda school, name, code: conn.execute(  # noqa: E731
            text("INSERT INTO school_branches (school_id, name, code) VALUES (:s, :n, :c) RETURNING id"),
            {"s": school, "n": name, "c": code},
        ).scalar_one()
        unit = lambda school, name, code: conn.execute(  # noqa: E731
            text("INSERT INTO academic_units (school_id, name, code) VALUES (:s, :n, :c) RETURNING id"),
            {"s": school, "n": name, "c": code},
        ).scalar_one()
        created = {
            "secondary": secondary,
            "university": university,
            "kumba": branch(secondary, "Kumba", "K"),
            "buea": branch(secondary, "Buea", "B"),
            "uni_kumba": branch(university, "Kumba", "K"),
            "uni_buea": branch(university, "Buea", "B"),
            "eng": unit(university, "Engineering", "ENG"),
            "mkt": unit(university, "Marketing", "MKT"),
        }
    yield created
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM schools WHERE name = ANY(:n)"), {"n": names})
    engine.dispose()


def _run(coroutine_factory):
    async def runner():
        engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        try:
            return await coroutine_factory(sessions)
        finally:
            await engine.dispose()

    return asyncio.run(runner())


async def _issue(sessions, school_id, **scope):
    async with sessions() as db:
        number, _ = await generate_registration_number(db, school_id, academic_year=YEAR, **scope)
        await db.commit()
        return number


async def _prefix(sessions, school_id):
    async with sessions() as db:
        return await db.scalar(text("SELECT code FROM institution_codes WHERE school_id = :s"), {"s": school_id})


def test_secondary_numbers_per_branch(schools):
    async def scenario(sessions):
        school = schools["secondary"]
        main = [await _issue(sessions, school) for _ in range(2)]
        kumba = await _issue(sessions, school, branch_id=schools["kumba"])
        buea = await _issue(sessions, school, branch_id=schools["buea"])
        return await _prefix(sessions, school), main, kumba, buea

    prefix, main, kumba, buea = _run(scenario)
    assert prefix
    assert main == [f"{prefix}980001", f"{prefix}980002"]
    assert kumba == f"{prefix}K980001"
    assert buea == f"{prefix}B980001"


def test_university_numbers_per_branch_and_faculty(schools):
    async def scenario(sessions):
        school = schools["university"]
        results = {
            "eng": await _issue(sessions, school, academic_unit_id=schools["eng"]),
            "eng2": await _issue(sessions, school, academic_unit_id=schools["eng"]),
            "mkt": await _issue(sessions, school, academic_unit_id=schools["mkt"]),
            "k_eng": await _issue(sessions, school, branch_id=schools["uni_kumba"], academic_unit_id=schools["eng"]),
            "b_eng": await _issue(sessions, school, branch_id=schools["uni_buea"], academic_unit_id=schools["eng"]),
        }
        return await _prefix(sessions, school), results

    prefix, numbers = _run(scenario)
    assert numbers == {
        "eng": f"{prefix}98ENG0001",
        "eng2": f"{prefix}98ENG0002",
        "mkt": f"{prefix}98MKT0001",
        "k_eng": f"{prefix}K98ENG0001",
        "b_eng": f"{prefix}B98ENG0001",
    }


def test_university_requires_a_faculty_and_rejects_foreign_ids(schools):
    async def scenario(sessions):
        errors = []
        async with sessions() as db:
            for kwargs in (
                {},
                {"academic_unit_id": schools["eng"], "branch_id": schools["kumba"]},
            ):
                try:
                    await resolve_scope(db, schools["university"], academic_year=YEAR, **kwargs)
                except HTTPException as exc:
                    errors.append(exc.status_code)
            await db.rollback()
        return errors

    assert _run(scenario) == [422, 422]


def test_concurrent_admissions_get_distinct_numbers(schools):
    async def scenario(sessions):
        return await asyncio.gather(*[_issue(sessions, schools["secondary"]) for _ in range(12)])

    numbers = _run(scenario)
    assert len(set(numbers)) == 12
    assert sorted(int(number[-4:]) for number in numbers) == list(range(1, 13))


def test_preview_does_not_use_a_number(schools):
    async def scenario(sessions):
        school = schools["secondary"]
        async with sessions() as db:
            scope = await resolve_scope(db, school, academic_year=YEAR, branch_id=schools["kumba"])
            first = await preview_number(db, scope)
            second = await preview_number(db, scope)
            await db.commit()
        issued = await _issue(sessions, school, branch_id=schools["kumba"])
        return first, second, issued

    first, second, issued = _run(scenario)
    assert first == second == issued
