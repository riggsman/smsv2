"""System-generated institution codes.

A code is the initials of the school name followed by the school's id, for
example ``Lycée Bilingue de Douala`` (id 12) -> ``LBD-0012``. The id makes it
unique in practice; a numeric suffix is added if a hand-entered code already
uses the same value.
"""

import re
import unicodedata

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.db.models.identity import School

# Short words that do not belong in initials (French and English).
_SKIP = {
    "a", "au", "aux", "and", "d", "de", "des", "du", "et", "l", "la", "le", "les",
    "of", "the", "en", "for", "pour", "sur",
}


def code_prefix(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    words = [word for word in re.split(r"[^A-Za-z0-9]+", ascii_name) if word]
    initials = "".join(word[0] for word in words if word.lower() not in _SKIP).upper()
    return initials[:4] or "SCH"


def _candidates(name: str, school_id: int):
    base = f"{code_prefix(name)}-{school_id:04d}"
    yield base
    suffix = 2
    while True:
        yield f"{base}-{suffix}"
        suffix += 1


def _taken(school_id: int, candidate: str):
    return select(School.id).where(School.code == candidate, School.id != school_id)


async def generate_institution_code(db: AsyncSession, name: str, school_id: int) -> str:
    for candidate in _candidates(name, school_id):
        if not await db.scalar(_taken(school_id, candidate)):
            return candidate
    raise AssertionError("unreachable")


def generate_institution_code_sync(session: Session, name: str, school_id: int) -> str:
    """Same as generate_institution_code, for the synchronous seed scripts."""
    for candidate in _candidates(name, school_id):
        if not session.scalar(_taken(school_id, candidate)):
            return candidate
    raise AssertionError("unreachable")


def backfill_institution_codes(session: Session) -> list[tuple[int, str, str]]:
    """Give every school without a code a generated one. Idempotent.

    Flushes after each school so later candidates see earlier assignments.
    Returns ``(school_id, name, code)`` for the schools it changed; the caller
    commits.
    """
    missing = session.scalars(
        select(School).where(or_(School.code.is_(None), School.code == "")).order_by(School.id)
    ).all()
    changed: list[tuple[int, str, str]] = []
    for school in missing:
        school.code = generate_institution_code_sync(session, school.name, school.id)
        session.flush()
        changed.append((school.id, school.name, school.code))
    return changed
