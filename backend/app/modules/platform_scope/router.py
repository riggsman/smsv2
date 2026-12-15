"""Platform administrator working inside one tenant's scope.

    POST /api/v1/platform/scope/enter            {school_id}   logged against the tenant
    POST /api/v1/platform/scope/exit             {school_id}   logged against the tenant
    GET  /api/v1/platform/scope/features         the selected tenant's features   (X-Tenant-Scope)
    PUT  /api/v1/platform/scope/features/{id}    {enabled, reason}                (X-Tenant-Scope)
    GET  /api/v1/platform/scope/history          recent changes logged against the tenant
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.access import (
    AuthorizationAuditLog,
    Feature,
    FeatureDependency,
    Module,
    PlatformFeaturePolicy,
    TenantFeatureConfig,
)
from app.db.models.identity import InstitutionType, School, User
from app.modules.access.service import _feature_states, invalidate_authorization_cache
from app.modules.platform_scope.scope import read_scope, record_tenant_change

router = APIRouter()


class ScopeChange(BaseModel):
    school_id: int


class ScopedFeatureUpdate(BaseModel):
    enabled: bool
    reason: Optional[str] = Field(default=None, max_length=500)


def _require_platform_admin(user: dict) -> dict:
    if user.get("user_type") != "PLATFORM" or user.get("role") != "SUPER_ADMIN":
        raise HTTPException(status_code=403, detail="Platform administrator access required")
    return user


async def _summary(db: AsyncSession, school: School) -> dict[str, Any]:
    type_code = None
    if school.institution_type_id:
        type_code = await db.scalar(
            select(InstitutionType.code).where(InstitutionType.id == school.institution_type_id)
        )
    return {
        "school_id": school.id,
        "name": school.name,
        "code": school.code,
        "status": school.status,
        "institution_type_code": type_code,
    }


async def _required_scope(request: Request, db: AsyncSession) -> School:
    scope = await read_scope(request, db)
    if scope is None:
        raise HTTPException(
            status_code=409,
            detail={"code": "TENANT_SCOPE_REQUIRED", "message": "Select the institution first.", "details": None},
        )
    return scope


@router.post("/scope/enter")
async def enter_scope(
    payload: ScopeChange,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    actor = _require_platform_admin(current_user)
    school = await db.get(School, payload.school_id)
    if school is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    await record_tenant_change(
        db,
        actor_id=actor["id"],
        school_id=school.id,
        action="PLATFORM_SCOPE_ENTER",
        entity_type="platform_scope",
        entity_id=str(school.id),
    )
    await db.commit()
    return await _summary(db, school)


@router.post("/scope/exit", status_code=204)
async def exit_scope(
    payload: ScopeChange,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    actor = _require_platform_admin(current_user)
    if await db.get(School, payload.school_id) is None:
        return None
    await record_tenant_change(
        db,
        actor_id=actor["id"],
        school_id=payload.school_id,
        action="PLATFORM_SCOPE_EXIT",
        entity_type="platform_scope",
        entity_id=str(payload.school_id),
    )
    await db.commit()
    return None


async def tenant_features(db: AsyncSession, school_id: int) -> list[dict[str, Any]]:
    """Every tenant-level feature with its effective state for one institution."""
    states, _, features, modules = await _feature_states(db, school_id=school_id, platform_user=False)
    module_by_id = {module.id: module for module in modules}
    policies = {row.feature_id: row for row in (await db.scalars(select(PlatformFeaturePolicy))).all()}
    configs = {
        row.feature_id: row
        for row in (
            await db.scalars(select(TenantFeatureConfig).where(TenantFeatureConfig.school_id == school_id))
        ).all()
    }
    dependencies: dict[int, list[int]] = {}
    for row in (await db.scalars(select(FeatureDependency))).all():
        dependencies.setdefault(row.feature_id, []).append(row.depends_on_feature_id)
    code_by_id = {feature.id: feature.code for feature in features}
    result = []
    for feature in features:
        module = module_by_id.get(feature.module_id)
        if module is not None and module.category == "platform":
            continue
        policy = policies.get(feature.id)
        state = states.get(feature.code)
        config = configs.get(feature.id)
        mode = policy.global_mode if policy else None
        result.append(
            {
                "id": feature.id,
                "code": feature.code,
                "name": feature.name,
                "description": feature.description,
                "capability_type": feature.capability_type,
                "module_code": module.code if module else None,
                "module_name": module.name if module else None,
                "parent_feature_id": feature.parent_feature_id,
                "enabled": bool(state and state.enabled),
                "reason": state.reason if state else None,
                "tenant_setting": config.enabled if config is not None else None,
                "global_mode": mode,
                "allow_tenant_toggle": policy.allow_tenant_toggle if policy else None,
                "can_enable": mode in ("AVAILABLE", "FORCED_ON"),
                "can_disable": mode == "AVAILABLE",
                "depends_on": [code_by_id.get(item) for item in dependencies.get(feature.id, []) if item in code_by_id],
            }
        )
    return result


async def platform_set_tenant_feature(
    db: AsyncSession,
    *,
    school_id: int,
    feature: Feature,
    enabled: bool,
    reason: Optional[str],
    actor_id: int,
) -> None:
    """Switch one feature for one institution and log it against that institution."""
    policy = await db.scalar(select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id))
    if policy is None or policy.global_mode == "DISABLED":
        raise HTTPException(status_code=409, detail="Feature is not available on the platform")
    if policy.global_mode == "FORCED_ON" and not enabled:
        raise HTTPException(status_code=409, detail="Feature is forced on by the platform")

    if enabled:
        states, _, features, _modules = await _feature_states(db, school_id=school_id, platform_user=False)
        by_id = {item.id: item for item in features}
        needed = list(
            (
                await db.scalars(
                    select(FeatureDependency.depends_on_feature_id).where(FeatureDependency.feature_id == feature.id)
                )
            ).all()
        )
        if feature.parent_feature_id is not None:
            needed.insert(0, feature.parent_feature_id)
        for feature_id in needed:
            other = by_id.get(feature_id)
            if other is not None and not (states.get(other.code) and states[other.code].enabled):
                raise HTTPException(status_code=409, detail=f"Turn on {other.name} for this institution first")

    config = await db.scalar(
        select(TenantFeatureConfig).where(
            TenantFeatureConfig.school_id == school_id,
            TenantFeatureConfig.feature_id == feature.id,
        )
    )
    previous = {"feature": feature.code, "enabled": config.enabled if config is not None else None}
    if config is None:
        config = TenantFeatureConfig(school_id=school_id, feature_id=feature.id, enabled=enabled, configured_by=actor_id)
        db.add(config)
    else:
        config.enabled = enabled
        config.configured_by = actor_id
    await db.flush()
    await record_tenant_change(
        db,
        actor_id=actor_id,
        school_id=school_id,
        action="PLATFORM_TENANT_FEATURE_UPDATE",
        entity_type="tenant_feature_config",
        entity_id=str(config.id),
        previous=previous,
        new={"feature": feature.code, "enabled": enabled},
        reason=reason,
    )
    await invalidate_authorization_cache(
        db,
        school_id=school_id,
        reason=f"platform set {feature.code} for school {school_id} (user {actor_id})",
    )


@router.get("/scope/features")
async def scoped_features(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    school = await _required_scope(request, db)
    return {"institution": await _summary(db, school), "features": await tenant_features(db, school.id)}


@router.put("/scope/features/{feature_id}")
async def set_scoped_feature(
    feature_id: int,
    payload: ScopedFeatureUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    actor = _require_platform_admin(current_user)
    school = await _required_scope(request, db)
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    module = await db.get(Module, feature.module_id)
    if module is not None and module.category == "platform":
        raise HTTPException(status_code=409, detail="Platform features cannot be set per institution")
    await platform_set_tenant_feature(
        db,
        school_id=school.id,
        feature=feature,
        enabled=payload.enabled,
        reason=(payload.reason or "").strip() or None,
        actor_id=actor["id"],
    )
    await db.commit()
    rows = await tenant_features(db, school.id)
    return next(row for row in rows if row["id"] == feature.id)


@router.get("/scope/history")
async def scoped_history(
    request: Request,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_platform_admin(current_user)
    school = await _required_scope(request, db)
    rows = (
        await db.execute(
            select(AuthorizationAuditLog, User.name)
            .outerjoin(User, User.id == AuthorizationAuditLog.actor_id)
            .where(AuthorizationAuditLog.school_id == school.id)
            .order_by(AuthorizationAuditLog.id.desc())
            .limit(min(max(limit, 1), 200))
        )
    ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "entity_type": row.entity_type,
            "previous_value": row.previous_value,
            "new_value": row.new_value,
            "reason": row.reason,
            "actor_name": actor_name,
            "by_platform": bool((row.new_value or {}).get("by_platform")) or row.action.startswith("PLATFORM_"),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row, actor_name in rows
    ]
