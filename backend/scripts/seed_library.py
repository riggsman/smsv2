"""Library for Test School: catalogue, barcoded copies, loans and a reservation.

    Librarian login  eyamberigobert2017+librarian@gmail.com / Librarian#2026 (role LIBRARIAN)
    Catalogue        10 titles, 1-3 copies each, barcodes TS-0005-LIB-000001 onwards
    Loans            student 626: "Things Fall Apart" (overdue, due 11 days ago) and
                     "Mathematics for Cameroon Form 1" (due in 10 days)
    Reservation      student 1016 waits for "Things Fall Apart" (its only copy is out)

No fine is seeded, so the fee figures stay as documented. Returning the overdue book in a
demo adds a library fine to student 626's invoice (100 francs per day by default).

Idempotent. Run inside the api container from /app:

    python -m scripts.seed_library
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.db.models.access import Feature, Role, TenantFeatureConfig
from app.db.models.identity import School, User
from app.db.models.library import LibraryCopy, LibraryLoan, LibraryReservation, LibraryTitle
from scripts import seed_test_school_base as base

SCHOOL_ID = 5
LIBRARIAN_EMAIL = os.environ.get("SEED_TEST_SCHOOL_LIBRARIAN_EMAIL") or "eyamberigobert2017+librarian@gmail.com"
LIBRARIAN_PASSWORD = os.environ.get("SEED_TEST_SCHOOL_LIBRARIAN_PASSWORD") or "Librarian#2026"
FIRST, SECOND = 626, 1016

TITLES = (
    # isbn, title, authors, publisher, year, category, language, copies, shelf
    ("9780385474542", "Things Fall Apart", "Chinua Achebe", "Anchor", 1994, "Literature", "EN", 1, "LIT-A"),
    ("9789956000011", "Mathematics for Cameroon Form 1", "M. Tchoua", "Cambridge Africa", 2021, "Textbook", "EN", 3, "MAT-1"),
    ("9789956000028", "Physics for Upper Sixth", "J. Ngwa", "Longman Cameroon", 2020, "Textbook", "EN", 2, "PHY-6"),
    ("9789956000035", "Chemistry: Advanced Level", "E. Fon", "Longman Cameroon", 2019, "Textbook", "EN", 2, "CHE-6"),
    ("9782010000042", "Le Petit Prince", "Antoine de Saint-Exupéry", "Gallimard", 1999, "Literature", "FR", 2, "LIT-F"),
    ("9780140449266", "The Odyssey", "Homer", "Penguin", 2003, "Literature", "EN", 1, "LIT-A"),
    ("9789956000059", "Geography of Cameroon", "P. Mbah", "Macmillan Cameroon", 2018, "Reference", "EN", 1, "GEO-1"),
    ("9789956000066", "History of Africa", "A. Eyong", "Macmillan Cameroon", 2017, "Reference", "EN", 1, "HIS-1"),
    ("9780199535569", "Oxford English Dictionary (concise)", "Oxford", "Oxford University Press", 2011, "Reference", "EN", 2, "REF-1"),
    ("9789956000073", "Biology: Ordinary Level", "R. Tabe", "Cambridge Africa", 2022, "Textbook", "EN", 2, "BIO-1"),
)


async def _enable_library(session) -> bool:
    """The library feature is available but off for a new school; turn it on for Test School."""
    feature = await session.scalar(select(Feature).where(Feature.code == "library"))
    if feature is None:
        return False
    row = await session.scalar(select(TenantFeatureConfig).where(
        TenantFeatureConfig.school_id == SCHOOL_ID, TenantFeatureConfig.feature_id == feature.id))
    if row is None:
        session.add(TenantFeatureConfig(school_id=SCHOOL_ID, feature_id=feature.id, enabled=True))
        return True
    if not row.enabled:
        row.enabled = True
        return True
    return False


async def _librarian(session) -> User:
    role = await session.scalar(select(Role).where(Role.code == "LIBRARIAN"))
    if role is None:
        session.add(Role(school_id=None, code="LIBRARIAN", name="Librarian", role_type="TENANT", is_system=True,
                         status="ACTIVE", description="Runs the library: catalogue, loans, returns and fines."))
        await session.flush()
    user = await session.scalar(select(User).where(User.email == LIBRARIAN_EMAIL))
    if user is not None and user.school_id != SCHOOL_ID:
        raise SystemExit(f"{LIBRARIAN_EMAIL} belongs to another school; set SEED_TEST_SCHOOL_LIBRARIAN_EMAIL.")
    if user is None:
        user = User(school_id=SCHOOL_ID, email=LIBRARIAN_EMAIL)
        session.add(user)
    user.user_type = "TENANT"
    user.role = "LIBRARIAN"
    user.name = "Librarian Test School"
    user.password_hash = hash_password(LIBRARIAN_PASSWORD)
    user.status = "ACTIVE"
    user.language = "EN"
    await session.flush()
    await base._membership(session, user)
    return user


async def main() -> None:
    notes: list[str] = []
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as session:
        school = await session.get(School, SCHOOL_ID)
        if school is None or school.name != "Test School":
            raise SystemExit("Refusing to seed: school 5 is not Test School.")
        if await _enable_library(session):
            notes.append("library feature switched on")
        librarian = await _librarian(session)
        prefix = f"{(school.code or 'S5').upper()}-LIB-"
        number = max((int(b[len(prefix):]) for b in (await session.scalars(
            select(LibraryCopy.barcode).where(LibraryCopy.school_id == SCHOOL_ID))).all()
            if b.startswith(prefix) and b[len(prefix):].isdigit()), default=0)
        titles: dict[str, LibraryTitle] = {}
        for isbn, name, authors, publisher, year, category, language, copies, shelf in TITLES:
            title = await session.scalar(select(LibraryTitle).where(
                LibraryTitle.school_id == SCHOOL_ID, LibraryTitle.isbn == isbn))
            if title is None:
                title = LibraryTitle(school_id=SCHOOL_ID, isbn=isbn, title=name, authors=authors, publisher=publisher,
                                     year=year, category=category, language=language)
                session.add(title)
                await session.flush()
                for _ in range(copies):
                    number += 1
                    session.add(LibraryCopy(school_id=SCHOOL_ID, title_id=title.id, barcode=f"{prefix}{number:06d}",
                                            shelf=shelf, status="AVAILABLE"))
                notes.append(f"{name} ({copies})")
            titles[name] = title
        await session.flush()

        async def lend(title_name: str, student_id: int, issued_days_ago: int, loan_days: int) -> None:
            title = titles[title_name]
            existing = await session.scalar(select(LibraryLoan).join(LibraryCopy, LibraryCopy.id == LibraryLoan.copy_id).where(
                LibraryCopy.title_id == title.id, LibraryLoan.student_id == student_id))
            if existing is not None:
                return
            copy = await session.scalar(select(LibraryCopy).where(
                LibraryCopy.title_id == title.id, LibraryCopy.status == "AVAILABLE").order_by(LibraryCopy.barcode))
            if copy is None:
                return
            issued = now - timedelta(days=issued_days_ago)
            session.add(LibraryLoan(school_id=SCHOOL_ID, copy_id=copy.id, student_id=student_id, issued_at=issued,
                                    due_at=issued + timedelta(days=loan_days), status="ON_LOAN", issued_by=librarian.id))
            copy.status = "ON_LOAN"
            notes.append(f"loan {title_name} to {student_id}")

        await lend("Things Fall Apart", FIRST, 25, 14)
        await lend("Mathematics for Cameroon Form 1", FIRST, 4, 14)
        await session.flush()
        waiting = await session.scalar(select(LibraryReservation).where(
            LibraryReservation.title_id == titles["Things Fall Apart"].id, LibraryReservation.student_id == SECOND))
        if waiting is None:
            session.add(LibraryReservation(school_id=SCHOOL_ID, title_id=titles["Things Fall Apart"].id,
                                           student_id=SECOND, status="WAITING"))
            notes.append("reservation for 1016")
        await session.commit()
    print("Test School library:", ", ".join(notes) if notes else "already up to date")


async def _run() -> None:
    try:
        await main()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_run())
