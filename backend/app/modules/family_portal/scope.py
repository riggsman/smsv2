"""Which students a signed-in student or parent is allowed to see.

Staff roles are outside this scope: the helpers return None and callers
leave their existing queries unchanged.
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.enrollment import Enrollment
from app.db.models.identity import Parent, ParentLink, Student

FAMILY_ROLES = ("STUDENT", "PARENT")


async def family_student_ids(
    db: AsyncSession,
    school_id: int,
    current_user: dict,
) -> Optional[list[int]]:
    """None for staff. A list (possibly empty) for a student or parent.

    Parents only receive students on a verified link.
    """
    role = current_user["role"]
    if role not in FAMILY_ROLES:
        return None
    user_id = current_user["user_id"]
    if role == "STUDENT":
        rows = await db.execute(
            select(Student.id).where(
                Student.school_id == school_id,
                Student.user_id == user_id,
            )
        )
        return list(rows.scalars().all())

    parent = await db.scalar(
        select(Parent).where(
            Parent.school_id == school_id,
            Parent.user_id == user_id,
        )
    )
    if parent is None:
        return []
    rows = await db.execute(
        select(ParentLink.student_id).where(
            ParentLink.school_id == school_id,
            ParentLink.parent_id == parent.id,
            ParentLink.verified.is_(True),
        )
    )
    return list(rows.scalars().all())


async def family_placements(
    db: AsyncSession,
    school_id: int,
    student_ids: list[int],
) -> list[tuple[int, int, str]]:
    """Active class, stream and year for the given students."""
    if not student_ids:
        return []
    rows = await db.execute(
        select(Enrollment.class_id, Enrollment.stream_id, Enrollment.academic_year).where(
            Enrollment.school_id == school_id,
            Enrollment.student_id.in_(student_ids),
            Enrollment.status == "ACTIVE",
        )
    )
    return list({(class_id, stream_id, year) for class_id, stream_id, year in rows.all()})
