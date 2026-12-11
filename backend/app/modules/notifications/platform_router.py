"""Platform administrator notification inbox."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.invitations import PlatformNotification

router = APIRouter()


def _require_platform_admin(current_user: dict) -> int:
    if (
        current_user.get("user_type") != "PLATFORM"
        or current_user.get("role") != "SUPER_ADMIN"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )
    return int(current_user["id"])


def _serialize(row: PlatformNotification) -> dict:
    return {
        "id": row.id,
        "event_type": row.event_type,
        "title": row.title,
        "body": row.body,
        "data": row.data or {},
        "delivery": row.delivery or [],
        "read_at": row.read_at,
        "created_at": row.created_at,
    }


@router.get("", tags=["Platform Notifications"])
async def list_platform_notifications(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
):
    user_id = _require_platform_admin(current_user)
    conditions = [PlatformNotification.user_id == user_id]
    if unread_only:
        conditions.append(PlatformNotification.read_at.is_(None))

    rows = (
        await db.execute(
            select(PlatformNotification)
            .where(*conditions)
            .order_by(PlatformNotification.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    unread_count = await db.scalar(
        select(func.count()).select_from(PlatformNotification).where(
            PlatformNotification.user_id == user_id,
            PlatformNotification.read_at.is_(None),
        )
    )
    return {
        "items": [_serialize(row) for row in rows],
        "unread_count": unread_count or 0,
    }


@router.post("/read-all", status_code=204, tags=["Platform Notifications"])
async def mark_all_platform_notifications_read(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = _require_platform_admin(current_user)
    await db.execute(
        update(PlatformNotification)
        .where(
            PlatformNotification.user_id == user_id,
            PlatformNotification.read_at.is_(None),
        )
        .values(read_at=datetime.now(timezone.utc))
    )
    await db.commit()
    return None


@router.post("/{notification_id}/read", status_code=204, tags=["Platform Notifications"])
async def mark_platform_notification_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = _require_platform_admin(current_user)
    notification = await db.get(PlatformNotification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc)
        await db.commit()
    return None


@router.delete("/{notification_id}", status_code=204, tags=["Platform Notifications"])
async def delete_platform_notification(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = _require_platform_admin(current_user)
    notification = await db.get(PlatformNotification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise HTTPException(status_code=404, detail="Notification not found")
    await db.delete(notification)
    await db.commit()
    return None
