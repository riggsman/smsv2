"""The institution's current academic year, stored in institution settings."""

import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.access import InstitutionSetting

ACADEMIC_YEAR_KEY = "academic_year"
_YEAR = re.compile(r"^\d{4}-\d{4}$")


def valid_academic_year(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    if _YEAR.fullmatch(text) is None:
        raise HTTPException(status_code=422, detail="Academic year must use YYYY-YYYY")
    return text


def normalize_settings(settings: dict) -> dict:
    """Keep one academic_year key and reject any other shape."""
    cleaned = dict(settings)
    present = "academic_year" in cleaned or "current_academic_year" in cleaned
    if not present:
        return cleaned
    year = valid_academic_year(cleaned.get("academic_year") or cleaned.get("current_academic_year"))
    cleaned.pop("current_academic_year", None)
    if year:
        cleaned["academic_year"] = year
    else:
        cleaned.pop("academic_year", None)
    return cleaned


async def read_school_academic_year(db: AsyncSession, school_id: int) -> str | None:
    value = await db.scalar(
        select(InstitutionSetting.value).where(
            InstitutionSetting.school_id == school_id,
            InstitutionSetting.key == ACADEMIC_YEAR_KEY,
        )
    )
    text = (value or "").strip()
    return text if _YEAR.fullmatch(text) else None
