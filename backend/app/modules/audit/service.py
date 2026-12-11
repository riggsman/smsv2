"""Academic audit trail: records academic actions with their academic year.

Callers add the entry to their own session and commit with the change, so the
audit row and the change succeed or fail together.
"""

from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.promotion import AuditLog


def record_academic_audit(
    db: AsyncSession,
    *,
    school_id: int,
    user_id: Optional[int],
    action: str,
    entity: str,
    entity_id: Optional[str],
    academic_year: Optional[str],
    old_value: Optional[Any] = None,
    new_value: Optional[Any] = None,
) -> None:
    db.add(
        AuditLog(
            school_id=school_id,
            user_id=user_id,
            action=action,
            entity=entity,
            entity_id=entity_id,
            academic_year=academic_year,
            old_value=old_value,
            new_value=new_value,
        )
    )
