"""Download/export guard for soft-blocked tenants."""

from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.tenant import get_tenant_context
from app.modules.subscriptions.access import (
    get_subscription_access,
    support_details,
)


async def require_downloads_allowed(
    db: AsyncSession = Depends(get_db),
    tenant: dict[str, Any] = Depends(get_tenant_context),
) -> dict[str, Any]:
    access = await get_subscription_access(db, int(tenant["school_id"]))
    if access.allow_downloads:
        return access.to_dict()

    contacts = await support_details(db)
    raise HTTPException(
        status_code=403,
        detail={
            "code": "TENANT_DOWNLOADS_DISABLED",
            "message": "Downloads and exports are disabled until the subscription is renewed.",
            "details": {
                "subscription_state": access.state,
                "expires_at": access.expires_at,
                "hard_block_at": access.hard_block_at,
                "plan": access.plan,
                **contacts,
            },
        },
    )
