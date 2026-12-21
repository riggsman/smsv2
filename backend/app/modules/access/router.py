"""Module, feature and authorization configuration endpoints."""

from typing import Any, Optional

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.core.tenant import get_tenant_context
from app.db.models.access import (
    AuthorizationAuditLog,
    Feature,
    FeatureDependency,
    InstitutionSetting,
    Module,
    Permission,
    PlatformFeaturePolicy,
    PlatformPermissionPolicy,
    Role,
    RolePermission,
    TenantRolePermission,
    RoleResourceScope,
    TenantFeatureConfig,
    TenantPermissionPolicy,
    UserPermissionOverride,
    UserResourceScope,
    UserRole,
)
from app.db.models.identity import InstitutionMembership, School, User
from pydantic import BaseModel, Field

from app.modules.access.academic_year import (
    normalize_settings,
    read_school_academic_year,
    read_school_academic_years,
    valid_academic_year,
    write_school_academic_year,
)
from app.modules.access.service import (
    describe_tenant_feature,
    evaluate_effective_access,
    feature_impact,
    get_authorization_version,
    get_feature_availability,
    invalidate_authorization_cache,
    record_authorization_audit,
    role_permission_ids_for_school,
)
from app.schemas.access import (
    CacheInvalidateRequest,
    FeatureDependencyCreateRequest,
    FeaturePolicyUpdateRequest,
    InstitutionSettingsUpdateRequest,
    MembershipOverridesUpdateRequest,
    MembershipRolesUpdateRequest,
    MembershipScopesUpdateRequest,
    ModuleUpdateRequest,
    PlatformPermissionPolicyUpdateRequest,
    PlatformRoleCreateRequest,
    RoleCreateRequest,
    RoleDuplicateRequest,
    RolePermissionsUpdateRequest,
    RoleScopesUpdateRequest,
    RoleUpdateRequest,
    TenantFeatureUpdateRequest,
    TenantPermissionPolicyUpdateRequest,
)

router = APIRouter()
platform_router = APIRouter()


def _require_platform_admin(current_user: dict[str, Any]) -> dict[str, Any]:
    if current_user.get("user_type") != "PLATFORM" or current_user.get("role") not in (
        "SUPER_ADMIN",
        "PLATFORM_ADMIN",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrator access required",
        )
    return current_user


def _require_institution_admin(context: dict[str, Any]) -> dict[str, Any]:
    if context.get("role") not in ("SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institution administrator access required",
        )
    return context


def _module_payload(
    module: Module,
    feature: Optional[Feature],
    policy: Optional[PlatformFeaturePolicy],
) -> dict[str, Any]:
    return {
        "id": module.id,
        "code": module.code,
        "name": module.name,
        "description": module.description,
        "category": module.category,
        "manifest_version": module.manifest_version,
        "navigation_metadata": module.navigation_metadata,
        "status": module.status,
        "feature_id": feature.id if feature else None,
        "feature_code": feature.code if feature else None,
        "global_mode": policy.global_mode if policy else None,
        "default_tenant_enabled": policy.default_tenant_enabled if policy else None,
        "allow_tenant_toggle": policy.allow_tenant_toggle if policy else None,
        "restriction_reason": policy.restriction_reason if policy else None,
        "policy_version": policy.version if policy else None,
    }


def _feature_payload(
    feature: Feature,
    module: Optional[Module],
    policy: Optional[PlatformFeaturePolicy],
) -> dict[str, Any]:
    return {
        "id": feature.id,
        "code": feature.code,
        "name": feature.name,
        "description": feature.description,
        "capability_type": feature.capability_type,
        "module_id": feature.module_id,
        "module_code": module.code if module else None,
        "parent_feature_id": feature.parent_feature_id,
        "manifest_version": feature.manifest_version,
        "configuration_metadata": feature.configuration_metadata,
        "status": feature.status,
        "global_mode": policy.global_mode if policy else None,
        "default_tenant_enabled": policy.default_tenant_enabled if policy else None,
        "allow_tenant_toggle": policy.allow_tenant_toggle if policy else None,
        "restriction_reason": policy.restriction_reason if policy else None,
        "policy_version": policy.version if policy else None,
    }


# --- Platform: module registry -------------------------------------------------


@platform_router.get("/modules", tags=["Platform Configuration"])
async def list_modules(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    modules = list((await db.scalars(select(Module).order_by(Module.name))).all())
    features = list(
        (
            await db.scalars(
                select(Feature).where(Feature.capability_type == "MODULE")
            )
        ).all()
    )
    policies = {
        policy.feature_id: policy
        for policy in (await db.scalars(select(PlatformFeaturePolicy))).all()
    }
    feature_by_module = {feature.module_id: feature for feature in features}
    data = []
    for module in modules:
        feature = feature_by_module.get(module.id)
        policy = policies.get(feature.id) if feature else None
        item = _module_payload(module, feature, policy)
        item["feature_count"] = await db.scalar(
            select(func.count(Feature.id)).where(Feature.module_id == module.id)
        )
        data.append(item)
    return {"modules": data}


@platform_router.get("/modules/{module_id}", tags=["Platform Configuration"])
async def get_module(
    module_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    module = await db.get(Module, module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Module not found")
    features = list(
        (
            await db.scalars(
                select(Feature)
                .where(Feature.module_id == module.id)
                .order_by(Feature.capability_type, Feature.name)
            )
        ).all()
    )
    policies = {
        policy.feature_id: policy
        for policy in (await db.scalars(select(PlatformFeaturePolicy))).all()
    }
    return {
        "module": _module_payload(
            module,
            next(
                (
                    feature
                    for feature in features
                    if feature.capability_type == "MODULE"
                ),
                None,
            ),
            None,
        ),
        "features": [
            _feature_payload(feature, module, policies.get(feature.id))
            for feature in features
        ],
    }


@platform_router.patch("/modules/{module_id}", tags=["Platform Configuration"])
async def update_module(
    module_id: int,
    payload: ModuleUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    module = await db.get(Module, module_id)
    if module is None:
        raise HTTPException(status_code=404, detail="Module not found")
    previous = {
        "name": module.name,
        "description": module.description,
        "category": module.category,
        "navigation_metadata": module.navigation_metadata,
        "status": module.status,
    }
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(module, key, value)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="MODULE_UPDATE",
        entity_type="module",
        entity_id=str(module.id),
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db, reason=f"module {module.code} updated by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(module)
    feature = await db.scalar(
        select(Feature).where(
            Feature.module_id == module.id,
            Feature.capability_type == "MODULE",
        )
    )
    policy = (
        await db.scalar(
            select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
        )
        if feature
        else None
    )
    return {"module": _module_payload(module, feature, policy)}


@platform_router.get("/modules/{module_id}/impact", tags=["Platform Configuration"])
async def module_impact(
    module_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    feature = await db.scalar(
        select(Feature).where(
            Feature.module_id == module_id,
            Feature.capability_type == "MODULE",
        )
    )
    if feature is None:
        raise HTTPException(status_code=404, detail="Module feature not found")
    return await feature_impact(db, feature.id)


# --- Platform: feature registry ------------------------------------------------


@platform_router.get("/features", tags=["Platform Configuration"])
async def list_features(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    features = list((await db.scalars(select(Feature).order_by(Feature.code))).all())
    modules = {module.id: module for module in (await db.scalars(select(Module))).all()}
    policies = {
        policy.feature_id: policy
        for policy in (await db.scalars(select(PlatformFeaturePolicy))).all()
    }
    return {
        "features": [
            _feature_payload(feature, modules.get(feature.module_id), policies.get(feature.id))
            for feature in features
        ]
    }


@platform_router.get("/features/{feature_id}", tags=["Platform Configuration"])
async def get_feature(
    feature_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    module = await db.get(Module, feature.module_id)
    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    return {"feature": _feature_payload(feature, module, policy)}


@platform_router.patch("/features/{feature_id}", tags=["Platform Configuration"])
async def update_feature(
    feature_id: int,
    payload: dict[str, Any],
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    allowed = {"name", "description", "configuration_metadata", "status"}
    updates = {key: value for key, value in payload.items() if key in allowed}
    if not updates:
        raise HTTPException(status_code=400, detail="No supported feature fields supplied")
    previous = {key: getattr(feature, key) for key in updates}
    for key, value in updates.items():
        setattr(feature, key, value)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="FEATURE_UPDATE",
        entity_type="feature",
        entity_id=str(feature.id),
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db, reason=f"feature {feature.code} updated by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(feature)
    module = await db.get(Module, feature.module_id)
    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    return {"feature": _feature_payload(feature, module, policy)}


@platform_router.get("/features/{feature_id}/policy", tags=["Platform Configuration"])
async def get_feature_policy(
    feature_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    if policy is None:
        raise HTTPException(status_code=404, detail="Feature policy not found")
    module = await db.get(Module, feature.module_id)
    return {"feature": _feature_payload(feature, module, policy)}


@platform_router.put("/features/{feature_id}/policy", tags=["Platform Configuration"])
async def update_feature_policy(
    feature_id: int,
    payload: FeaturePolicyUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")

    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    previous = None
    is_new_policy = policy is None
    if policy is None:
        policy = PlatformFeaturePolicy(feature_id=feature.id, version=1)
        db.add(policy)
        await db.flush()
    else:
        if payload.version is not None and payload.version != policy.version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Feature policy version conflict",
                    "current_version": policy.version,
                },
            )
        previous = {
            "global_mode": policy.global_mode,
            "default_tenant_enabled": policy.default_tenant_enabled,
            "allow_tenant_toggle": policy.allow_tenant_toggle,
            "restriction_reason": policy.restriction_reason,
            "version": policy.version,
        }

    updates = payload.model_dump(exclude_unset=True, exclude={"version"})
    if updates.get("global_mode") == "DISABLED" and policy.global_mode != "DISABLED":
        impact = await feature_impact(db, feature.id)
        if impact["blocks_disable"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Feature has active dependants and cannot be disabled",
                    "impact": impact,
                },
            )
    for key, value in updates.items():
        setattr(policy, key, value)
    if not is_new_policy:
        policy.version = (policy.version or 1) + 1
    policy.updated_by = current_user["id"]

    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="FEATURE_POLICY_UPDATE",
        entity_type="platform_feature_policy",
        entity_id=str(policy.id),
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db, reason=f"feature {feature.code} policy updated by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(policy)
    module = await db.get(Module, feature.module_id)
    return {"feature": _feature_payload(feature, module, policy)}


@platform_router.get("/features/{feature_id}/impact", tags=["Platform Configuration"])
async def get_feature_impact(
    feature_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    return await feature_impact(db, feature_id)


# --- Platform: permission and role registries ----------------------------------


@platform_router.get("/permissions", tags=["Platform Configuration"])
async def list_platform_permissions(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    permissions = list(
        (await db.scalars(select(Permission).order_by(Permission.code))).all()
    )
    policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    return {
        "permissions": [
            {
                "id": permission.id,
                "code": permission.code,
                "module_code": permission.module_code,
                "feature_code": permission.feature_code,
                "resource": permission.resource,
                "action": permission.action,
                "description": permission.description,
                "scope_supported": permission.scope_supported,
                "status": permission.status,
                "tenant_delegable": policies[permission.id].tenant_delegable
                if permission.id in policies
                else None,
                "platform_default_allowed": policies[permission.id].platform_default_allowed
                if permission.id in policies
                else None,
                "restriction_reason": policies[permission.id].restriction_reason
                if permission.id in policies
                else None,
            }
            for permission in permissions
        ]
    }


@platform_router.get("/roles", tags=["Platform Configuration"])
async def list_platform_roles(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    roles = list((await db.scalars(select(Role).order_by(Role.code))).all())
    counts = {
        role_id: count
        for role_id, count in (
            await db.execute(
                select(RolePermission.role_id, func.count(RolePermission.id)).group_by(
                    RolePermission.role_id
                )
            )
        ).all()
    }
    return {
        "roles": [
            {
                "id": role.id,
                "code": role.code,
                "name": role.name,
                "description": role.description,
                "school_id": role.school_id,
                "role_type": role.role_type,
                "is_system": role.is_system,
                "status": role.status,
                "permission_count": counts.get(role.id, 0),
            }
            for role in roles
        ]
    }


def _by_platform(row: AuthorizationAuditLog) -> bool:
    """True for changes a platform administrator made to the institution."""
    value = row.new_value if isinstance(row.new_value, dict) else {}
    return bool(value.get("by_platform")) or row.action.startswith("PLATFORM_")


# --- Platform: per-institution feature grant ----------------------------------


@platform_router.get(
    "/institutions/{school_id}/features/{feature_code}",
    tags=["Platform Configuration"],
)
async def get_institution_feature_grant(
    school_id: int,
    feature_code: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    if await db.get(School, school_id) is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    grant = await describe_tenant_feature(db, school_id, feature_code)
    if grant is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    return grant


@platform_router.put(
    "/institutions/{school_id}/features/{feature_code}",
    tags=["Platform Configuration"],
)
async def set_institution_feature_grant(
    school_id: int,
    feature_code: str,
    payload: TenantFeatureUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Turn a capability on or off for one institution.

    This is how a platform administrator enables class notes for a secondary
    school. The institution cannot make that change itself.
    """
    actor = _require_platform_admin(current_user)
    if await db.get(School, school_id) is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    feature = await db.scalar(select(Feature).where(Feature.code == feature_code))
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    from app.modules.platform_scope.router import platform_set_tenant_feature

    await platform_set_tenant_feature(
        db,
        school_id=school_id,
        feature=feature,
        enabled=payload.enabled,
        reason=payload.reason,
        actor_id=actor["id"],
    )
    await db.commit()
    grant = await describe_tenant_feature(db, school_id, feature.code)
    return grant or {"id": feature.id, "code": feature.code, "enabled": payload.enabled}


# --- Institution: feature configuration ---------------------------------------


async def _set_tenant_feature(
    db: AsyncSession,
    *,
    school_id: int,
    actor_id: int,
    feature_id: int,
    enabled: bool,
    reason: Optional[str],
) -> dict[str, Any]:
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    if policy is None:
        raise HTTPException(status_code=409, detail="Feature has no platform policy")
    if policy.global_mode == "DISABLED":
        raise HTTPException(status_code=409, detail="Feature is disabled by the platform")
    if policy.global_mode == "FORCED_ON" and not enabled:
        raise HTTPException(status_code=409, detail="Feature is forced on by the platform")
    if not policy.allow_tenant_toggle:
        raise HTTPException(status_code=409, detail="Institution cannot change this feature")

    if enabled:
        availability = {
            item["id"]: item for item in await get_feature_availability(db, school_id)
        }
        if feature.parent_feature_id is not None:
            parent = availability.get(feature.parent_feature_id)
            if parent is not None and not parent["enabled"]:
                raise HTTPException(
                    status_code=409,
                    detail="Parent feature is not available",
                )
        dependency_ids = list(
            (
                await db.scalars(
                    select(FeatureDependency.depends_on_feature_id).where(
                        FeatureDependency.feature_id == feature.id
                    )
                )
            ).all()
        )
        for dependency_id in dependency_ids:
            dependency = availability.get(dependency_id)
            if dependency is not None and not dependency["enabled"]:
                raise HTTPException(
                    status_code=409,
                    detail=f"Dependency feature is not available: {dependency['code']}",
                )

    config = await db.scalar(
        select(TenantFeatureConfig).where(
            TenantFeatureConfig.school_id == school_id,
            TenantFeatureConfig.feature_id == feature.id,
        )
    )
    previous = (
        {"enabled": config.enabled, "reason": reason if config else None}
        if config is not None
        else None
    )
    if config is None:
        config = TenantFeatureConfig(
            school_id=school_id,
            feature_id=feature.id,
            enabled=enabled,
            configured_by=actor_id,
        )
        db.add(config)
    else:
        config.enabled = enabled
        config.configured_by = actor_id
    await db.flush()

    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="TENANT_FEATURE_UPDATE",
        entity_type="tenant_feature_config",
        entity_id=str(config.id),
        school_id=school_id,
        previous_value=previous,
        new_value={"enabled": enabled, "reason": reason},
    )
    await invalidate_authorization_cache(
        db,
        school_id=school_id,
        reason=f"feature {feature.code} configuration changed by user {actor_id}",
    )
    await db.commit()
    await db.refresh(config)
    availability = {
        item["id"]: item for item in await get_feature_availability(db, school_id)
    }
    return availability.get(feature.id, {"id": feature.id, "enabled": enabled})


@router.get("/features", tags=["Institution Configuration"])
async def list_institution_features(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    return {
        "features": await get_feature_availability(db, context["school_id"]),
        "authorization_version": await get_authorization_version(
            db, school_id=context["school_id"]
        ),
    }


@router.get("/modules", tags=["Institution Configuration"])
async def list_institution_modules(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    features = await get_feature_availability(db, context["school_id"])
    modules = [
        item
        for item in features
        if item["capability_type"] == "MODULE"
    ]
    return {
        "modules": modules,
        "authorization_version": await get_authorization_version(
            db, school_id=context["school_id"]
        ),
    }


@router.put("/features/{feature_id}", tags=["Institution Configuration"])
async def update_institution_feature(
    feature_id: int,
    payload: TenantFeatureUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    return await _set_tenant_feature(
        db,
        school_id=context["school_id"],
        actor_id=current_user["id"],
        feature_id=feature_id,
        enabled=payload.enabled,
        reason=payload.reason,
    )


@router.put("/features/{feature_id}/config", tags=["Institution Configuration"])
async def update_institution_feature_config(
    feature_id: int,
    payload: TenantFeatureUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    return await _set_tenant_feature(
        db,
        school_id=context["school_id"],
        actor_id=current_user["id"],
        feature_id=feature_id,
        enabled=payload.enabled,
        reason=payload.reason,
    )


@router.put("/modules/{module_id}", tags=["Institution Configuration"])
async def update_institution_module(
    module_id: int,
    payload: TenantFeatureUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    feature = await db.scalar(
        select(Feature).where(
            Feature.module_id == module_id,
            Feature.capability_type == "MODULE",
        )
    )
    if feature is None:
        raise HTTPException(status_code=404, detail="Module feature not found")
    return await _set_tenant_feature(
        db,
        school_id=context["school_id"],
        actor_id=current_user["id"],
        feature_id=feature.id,
        enabled=payload.enabled,
        reason=payload.reason,
    )


# --- Institution: roles and membership assignment -----------------------------


async def _role_for_school(db: AsyncSession, role_id: int, school_id: int) -> Role:
    role = await db.get(Role, role_id)
    if role is None or role.school_id not in (None, school_id) or role.role_type == "PLATFORM":
        raise HTTPException(status_code=404, detail="Role not found")
    return role


def _is_shared_role(role: Role) -> bool:
    """A system role shared by every institution; an institution changes it only for itself."""
    return role.school_id is None


def _ensure_custom_role(role: Role, school_id: int) -> None:
    if role.school_id != school_id or role.is_system:
        raise HTTPException(
            status_code=409,
            detail="System roles are shared and cannot be modified by an institution",
        )


def _role_payload(role: Role, permission_count: Optional[int] = None) -> dict[str, Any]:
    item = {
        "id": role.id,
        "code": role.code,
        "name": role.name,
        "description": role.description,
        "school_id": role.school_id,
        "role_type": role.role_type,
        "is_system": role.is_system,
        "status": role.status,
        "editable": not role.is_system and role.school_id is not None,
        # Every tenant role's permissions can be set by the institution; for a shared
        # system role the change applies to this institution only.
        "permissions_editable": role.role_type != "PLATFORM",
        "shared": role.school_id is None,
    }
    if permission_count is not None:
        item["permission_count"] = permission_count
    return item


@router.get("/roles", tags=["Institution Roles"])
async def list_institution_roles(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    school_id = context["school_id"]
    roles = list(
        (
            await db.scalars(
                select(Role)
                .where(
                    ((Role.school_id.is_(None)) | (Role.school_id == school_id)),
                    Role.role_type != "PLATFORM",
                )
                .order_by(Role.is_system.desc(), Role.name)
            )
        ).all()
    )
    held = await role_permission_ids_for_school(db, school_id, [role.id for role in roles])
    customised = {
        role_id
        for role_id in (
            await db.scalars(
                select(TenantRolePermission.role_id).where(TenantRolePermission.school_id == school_id)
            )
        ).all()
    }
    return {
        "roles": [
            {**_role_payload(role, len(held.get(role.id, ()))), "customised": role.id in customised}
            for role in roles
        ]
    }


@router.post("/roles", status_code=201, tags=["Institution Roles"])
async def create_institution_role(
    payload: RoleCreateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    code = payload.code.upper()
    existing = await db.scalar(select(Role).where(Role.code == code))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Role code already exists")
    role = Role(
        school_id=context["school_id"],
        code=code,
        name=payload.name,
        description=payload.description,
        role_type="TENANT",
        is_system=False,
        status="ACTIVE",
    )
    db.add(role)
    await db.flush()
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_CREATE",
        entity_type="role",
        entity_id=str(role.id),
        school_id=context["school_id"],
        new_value={"code": code, "name": payload.name},
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"role {code} created by user {current_user['id']}",
    )
    await db.commit()
    await db.refresh(role)
    return {"role": _role_payload(role, 0)}


@router.patch("/roles/{role_id}", tags=["Institution Roles"])
async def update_institution_role(
    role_id: int,
    payload: RoleUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    _ensure_custom_role(role, context["school_id"])
    previous = {"name": role.name, "description": role.description, "status": role.status}
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(role, key, value)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_UPDATE",
        entity_type="role",
        entity_id=str(role.id),
        school_id=context["school_id"],
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"role {role.code} updated by user {current_user['id']}",
    )
    await db.commit()
    await db.refresh(role)
    count = await db.scalar(
        select(func.count(RolePermission.id)).where(RolePermission.role_id == role.id)
    )
    return {"role": _role_payload(role, count or 0)}


@router.delete("/roles/{role_id}", status_code=204, tags=["Institution Roles"])
async def delete_institution_role(
    role_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    _ensure_custom_role(role, context["school_id"])
    assignments = await db.scalar(
        select(func.count(UserRole.id)).where(UserRole.role_id == role.id)
    )
    if assignments:
        raise HTTPException(
            status_code=409,
            detail="Role is assigned to memberships and cannot be deleted",
        )
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_DELETE",
        entity_type="role",
        entity_id=str(role.id),
        school_id=context["school_id"],
        previous_value={"code": role.code, "name": role.name},
    )
    await db.delete(role)
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"role {role.code} deleted by user {current_user['id']}",
    )
    await db.commit()
    return None


async def _permission_grant_blockers(
    db: AsyncSession,
    *,
    school_id: int,
    permissions: list[Permission],
) -> dict[int, str]:
    availability = {
        item["code"]: item for item in await get_feature_availability(db, school_id)
    }
    platform_policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    tenant_policies = {
        policy.permission_id: policy
        for policy in (
            await db.scalars(
                select(TenantPermissionPolicy).where(
                    TenantPermissionPolicy.school_id == school_id
                )
            )
        ).all()
    }
    blockers: dict[int, str] = {}
    for permission in permissions:
        if permission.status != "ACTIVE":
            blockers[permission.id] = "PERMISSION_INACTIVE"
            continue
        feature = availability.get(permission.feature_code or permission.module_code)
        if feature is None or not feature["enabled"]:
            blockers[permission.id] = "FEATURE_UNAVAILABLE"
            continue
        platform_policy = platform_policies.get(permission.id)
        if platform_policy is None or not platform_policy.platform_default_allowed:
            blockers[permission.id] = "PLATFORM_CEILING"
            continue
        tenant_policy = tenant_policies.get(permission.id)
        if tenant_policy is not None and not tenant_policy.delegable:
            blockers[permission.id] = "TENANT_POLICY_RESTRICTED"
    return blockers


@router.get("/roles/{role_id}/permissions", tags=["Institution Roles"])
async def list_role_permissions(
    role_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    permissions = list(
        (await db.scalars(select(Permission).order_by(Permission.code))).all()
    )
    school_id = context["school_id"]
    defaults = set(
        (
            await db.scalars(
                select(RolePermission.permission_id).where(
                    RolePermission.role_id == role.id
                )
            )
        ).all()
    )
    assigned = (await role_permission_ids_for_school(db, school_id, [role.id]))[role.id]
    blockers = await _permission_grant_blockers(
        db, school_id=school_id, permissions=permissions
    )
    return {
        "role": _role_payload(role, len(assigned)),
        "permissions": [
            {
                "id": permission.id,
                "code": permission.code,
                "module_code": permission.module_code,
                "feature_code": permission.feature_code,
                "resource": permission.resource,
                "action": permission.action,
                "description": permission.description,
                "scope_supported": permission.scope_supported,
                "assigned": permission.id in assigned,
                # For a shared role: part of the system default, and whether this
                # institution changed it (granted or revoked).
                "default": permission.id in defaults,
                "customised": _is_shared_role(role) and ((permission.id in assigned) != (permission.id in defaults)),
                "available": permission.id not in blockers,
                "reason": blockers.get(permission.id),
            }
            for permission in permissions
            if permission.status == "ACTIVE"
        ],
    }


@router.put("/roles/{role_id}/permissions", tags=["Institution Roles"])
async def update_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    if _is_shared_role(role):
        return await _update_shared_role_permissions(db, role, payload, context, current_user)
    _ensure_custom_role(role, context["school_id"])
    requested_ids = sorted(set(payload.permission_ids))
    permissions = (
        list(
            (
                await db.scalars(
                    select(Permission).where(Permission.id.in_(requested_ids))
                )
            ).all()
        )
        if requested_ids
        else []
    )
    if len(permissions) != len(requested_ids):
        raise HTTPException(status_code=400, detail="One or more permissions were not found")
    blockers = await _permission_grant_blockers(
        db, school_id=context["school_id"], permissions=permissions
    )
    if blockers:
        codes = {
            permission.code: blockers[permission.id]
            for permission in permissions
            if permission.id in blockers
        }
        raise HTTPException(
            status_code=409,
            detail={"message": "Some permissions cannot be delegated", "permissions": codes},
        )

    existing = {
        row.permission_id
        for row in (
            await db.scalars(
                select(RolePermission).where(RolePermission.role_id == role.id)
            )
        ).all()
    }
    requested = set(requested_ids)
    for permission_id in requested - existing:
        db.add(RolePermission(role_id=role.id, permission_id=permission_id))
    delete_query = select(RolePermission).where(RolePermission.role_id == role.id)
    if requested:
        delete_query = delete_query.where(RolePermission.permission_id.notin_(requested))
    for row in (await db.scalars(delete_query)).all():
        await db.delete(row)

    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_PERMISSIONS_UPDATE",
        entity_type="role",
        entity_id=str(role.id),
        school_id=context["school_id"],
        previous_value={"permission_ids": sorted(existing)},
        new_value={"permission_ids": requested_ids},
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"role {role.code} permissions updated by user {current_user['id']}",
    )
    await db.commit()
    return {"role": _role_payload(role, len(requested_ids))}


async def _requested_permissions(db: AsyncSession, permission_ids: list[int]) -> list[Permission]:
    requested_ids = sorted(set(permission_ids))
    permissions = (
        list((await db.scalars(select(Permission).where(Permission.id.in_(requested_ids)))).all())
        if requested_ids
        else []
    )
    if len(permissions) != len(requested_ids):
        raise HTTPException(status_code=400, detail="One or more permissions were not found")
    return permissions


async def _update_shared_role_permissions(
    db: AsyncSession,
    role: Role,
    payload: RolePermissionsUpdateRequest,
    context: dict[str, Any],
    current_user: dict[str, Any],
) -> dict[str, Any]:
    """Store an institution's version of a shared role as differences from the system
    default, so later changes to the default still reach the permissions it kept."""
    school_id = context["school_id"]
    permissions = await _requested_permissions(db, payload.permission_ids)
    requested = {permission.id for permission in permissions}
    defaults = set(
        (await db.scalars(select(RolePermission.permission_id).where(RolePermission.role_id == role.id))).all()
    )
    current = (await role_permission_ids_for_school(db, school_id, [role.id]))[role.id]
    # Only permissions being added must pass the delegation checks; keeping one is always allowed.
    added = [permission for permission in permissions if permission.id not in current]
    blockers = await _permission_grant_blockers(db, school_id=school_id, permissions=added)
    if blockers:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Some permissions cannot be delegated",
                "permissions": {p.code: blockers[p.id] for p in added if p.id in blockers},
            },
        )

    wanted = {pid: "GRANT" for pid in requested - defaults}
    wanted.update({pid: "REVOKE" for pid in defaults - requested})
    rows = {
        row.permission_id: row
        for row in (
            await db.scalars(
                select(TenantRolePermission).where(
                    TenantRolePermission.school_id == school_id,
                    TenantRolePermission.role_id == role.id,
                )
            )
        ).all()
    }
    for permission_id, row in rows.items():
        if permission_id not in wanted:
            await db.delete(row)
        elif row.effect != wanted[permission_id]:
            row.effect = wanted[permission_id]
            row.updated_by = current_user["id"]
    for permission_id, effect in wanted.items():
        if permission_id not in rows:
            db.add(
                TenantRolePermission(
                    school_id=school_id,
                    role_id=role.id,
                    permission_id=permission_id,
                    effect=effect,
                    updated_by=current_user["id"],
                )
            )

    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_PERMISSIONS_UPDATE",
        entity_type="role",
        entity_id=str(role.id),
        school_id=school_id,
        previous_value={"permission_ids": sorted(current)},
        new_value={
            "permission_ids": sorted(requested),
            "granted": sorted(pid for pid, effect in wanted.items() if effect == "GRANT"),
            "revoked": sorted(pid for pid, effect in wanted.items() if effect == "REVOKE"),
            "scope": "institution",
        },
    )
    await invalidate_authorization_cache(
        db,
        school_id=school_id,
        reason=f"role {role.code} permissions set for institution {school_id} by user {current_user['id']}",
    )
    await db.commit()
    return {"role": {**_role_payload(role, len(requested)), "customised": bool(wanted)}}


@router.post("/roles/{role_id}/permissions/reset", tags=["Institution Roles"])
async def reset_role_permissions(
    role_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Drop this institution's changes to a shared role and use the system default again."""
    _require_institution_admin(context)
    school_id = context["school_id"]
    role = await _role_for_school(db, role_id, school_id)
    if not _is_shared_role(role):
        raise HTTPException(status_code=409, detail="Only shared system roles have a system default")
    rows = (
        await db.scalars(
            select(TenantRolePermission).where(
                TenantRolePermission.school_id == school_id,
                TenantRolePermission.role_id == role.id,
            )
        )
    ).all()
    for row in rows:
        await db.delete(row)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="ROLE_PERMISSIONS_RESET",
        entity_type="role",
        entity_id=str(role.id),
        school_id=school_id,
        previous_value={"changes": [{"permission_id": r.permission_id, "effect": r.effect} for r in rows]},
        new_value={"scope": "institution", "changes": []},
    )
    await invalidate_authorization_cache(
        db, school_id=school_id, reason=f"role {role.code} reset for institution {school_id}"
    )
    await db.commit()
    count = await db.scalar(select(func.count(RolePermission.id)).where(RolePermission.role_id == role.id))
    return {"role": {**_role_payload(role, count or 0), "customised": False}}


@router.get("/memberships/{membership_id}/roles", tags=["Institution Roles"])
async def list_membership_roles(
    membership_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != context["school_id"]:
        raise HTTPException(status_code=404, detail="Membership not found")
    roles = list(
        (
            await db.scalars(
                select(Role)
                .where(
                    (Role.school_id.is_(None))
                    | (Role.school_id == context["school_id"])
                )
                .order_by(Role.is_system.desc(), Role.name)
            )
        ).all()
    )
    assigned = set(
        (
            await db.scalars(
                select(UserRole.role_id).where(UserRole.membership_id == membership.id)
            )
        ).all()
    )
    return {
        "membership_id": membership.id,
        "user_id": membership.user_id,
        "roles": [
            {**_role_payload(role), "assigned": role.id in assigned}
            for role in roles
            if role.status == "ACTIVE"
        ],
    }


@router.put("/memberships/{membership_id}/roles", tags=["Institution Roles"])
async def update_membership_roles(
    membership_id: int,
    payload: MembershipRolesUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != context["school_id"]:
        raise HTTPException(status_code=404, detail="Membership not found")
    requested_ids = sorted(set(payload.role_ids))
    if not requested_ids:
        raise HTTPException(
            status_code=400,
            detail="At least one role must remain assigned to the membership",
        )
    roles = list(
        (
            await db.scalars(
                select(Role).where(
                    Role.id.in_(requested_ids),
                    (Role.school_id.is_(None))
                    | (Role.school_id == context["school_id"]),
                    Role.status == "ACTIVE",
                )
            )
        ).all()
    )
    if len(roles) != len(requested_ids):
        raise HTTPException(status_code=400, detail="One or more roles were not found")

    existing = set(
        (
            await db.scalars(
                select(UserRole.role_id).where(
                    UserRole.membership_id == membership.id
                )
            )
        ).all()
    )
    requested = set(requested_ids)
    for role_id in requested - existing:
        db.add(UserRole(membership_id=membership.id, role_id=role_id))
    for role_id in existing - requested:
        assignment = await db.scalar(
            select(UserRole).where(
                UserRole.membership_id == membership.id,
                UserRole.role_id == role_id,
            )
        )
        if assignment is not None:
            await db.delete(assignment)

    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="MEMBERSHIP_ROLES_UPDATE",
        entity_type="institution_membership",
        entity_id=str(membership.id),
        school_id=context["school_id"],
        previous_value={"role_ids": sorted(existing)},
        new_value={"role_ids": requested_ids},
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        membership_id=membership.id,
        reason=f"membership {membership.id} roles updated by user {current_user['id']}",
    )
    await db.commit()
    return {
        "membership_id": membership.id,
        "role_ids": requested_ids,
        "roles": [role.code for role in roles],
    }


@router.get("/effective-access", tags=["Institution Authorization"])
async def institution_effective_access(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await evaluate_effective_access(db, current_user, school_id=context["school_id"])


@router.get("/authorization", tags=["Institution Authorization"])
async def institution_authorization(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await evaluate_effective_access(db, current_user, school_id=context["school_id"])


# --- Cache invalidation --------------------------------------------------------


@platform_router.post("/authorization/cache/invalidate", tags=["Authorization"])
async def invalidate_platform_authorization(
    payload: Optional[CacheInvalidateRequest] = None,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    version = await invalidate_authorization_cache(
        db,
        reason=payload.reason
        if payload and payload.reason
        else f"platform cache invalidated by user {current_user['id']}",
    )
    await db.commit()
    return {"authorization_version": version}


@router.post("/authorization/cache/invalidate", tags=["Authorization"])
async def invalidate_institution_authorization(
    payload: Optional[CacheInvalidateRequest] = None,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    version = await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=payload.reason
        if payload and payload.reason
        else f"institution cache invalidated by user {current_user['id']}",
    )
    await db.commit()
    return {"authorization_version": version}

async def _membership_for_school(
    db: AsyncSession, membership_id: int, school_id: int
) -> InstitutionMembership:
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None or membership.school_id != school_id:
        raise HTTPException(status_code=404, detail="Membership not found")
    return membership


async def _platform_membership(
    db: AsyncSession, membership_id: int
) -> InstitutionMembership:
    membership = await db.get(InstitutionMembership, membership_id)
    if membership is None:
        raise HTTPException(status_code=404, detail="Membership not found")
    return membership


async def _membership_current_user(
    db: AsyncSession, membership: InstitutionMembership
) -> dict[str, Any]:
    user = await db.get(User, membership.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Membership user not found")
    return {
        "id": user.id,
        "school_id": membership.school_id,
        "role": user.role,
        "user_type": user.user_type,
    }


async def _permissions_by_id(
    db: AsyncSession, permission_ids: list[Optional[int]]
) -> dict[int, Permission]:
    ids = sorted({int(permission_id) for permission_id in permission_ids if permission_id is not None})
    if not ids:
        return {}
    rows = list(
        (await db.scalars(select(Permission).where(Permission.id.in_(ids)))).all()
    )
    found = {permission.id: permission for permission in rows}
    missing = [permission_id for permission_id in ids if permission_id not in found]
    if missing:
        raise HTTPException(
            status_code=400, detail=f"Unknown permission ids: {missing}"
        )
    return found


async def _assert_permissions_allowed(
    db: AsyncSession, *, school_id: int, permissions: dict[int, Permission]
) -> None:
    if not permissions:
        return
    blockers = await _permission_grant_blockers(
        db, school_id=school_id, permissions=list(permissions.values())
    )
    if blockers:
        reasons = {
            permissions[permission_id].code: reason
            for permission_id, reason in blockers.items()
        }
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Permission is not allowed by the platform or tenant policy",
                "blockers": reasons,
            },
        )


def _validate_scope_items(items: list[Any]) -> None:
    seen: set[tuple[Optional[int], str, Optional[str]]] = set()
    for item in items:
        if item.scope_type in {"FACULTY", "DEPARTMENT", "CLASS", "COURSE"} and not item.scope_id:
            raise HTTPException(
                status_code=400,
                detail=f"scope_id is required for {item.scope_type} scopes",
            )
        key = (item.permission_id, item.scope_type, item.scope_id)
        if key in seen:
            raise HTTPException(status_code=400, detail="Duplicate scope entry")
        seen.add(key)


def _role_scope_payload(
    scope: RoleResourceScope, permission: Optional[Permission]
) -> dict[str, Any]:
    return {
        "id": scope.id,
        "permission_id": scope.permission_id,
        "permission_code": permission.code if permission else None,
        "scope_type": scope.scope_type,
        "scope_id": scope.scope_id,
    }


def _user_scope_payload(
    scope: UserResourceScope, permission: Optional[Permission]
) -> dict[str, Any]:
    return {
        "id": scope.id,
        "permission_id": scope.permission_id,
        "permission_code": permission.code if permission else None,
        "scope_type": scope.scope_type,
        "scope_id": scope.scope_id,
    }


async def _replace_membership_overrides(
    db: AsyncSession,
    *,
    membership: InstitutionMembership,
    actor_id: int,
    payload: MembershipOverridesUpdateRequest,
    by_platform: bool = False,
) -> dict[str, Any]:
    permissions = await _permissions_by_id(
        db, [item.permission_id for item in payload.overrides]
    )
    allow_permissions = {
        item.permission_id: permissions[item.permission_id]
        for item in payload.overrides
        if item.effect == "ALLOW"
    }
    await _assert_permissions_allowed(
        db, school_id=membership.school_id, permissions=allow_permissions
    )
    now = datetime.now(timezone.utc)
    for item in payload.overrides:
        if item.expires_at is not None and item.expires_at <= now:
            raise HTTPException(
                status_code=400, detail="Override expiry must be in the future"
            )

    existing = list(
        (
            await db.scalars(
                select(UserPermissionOverride).where(
                    UserPermissionOverride.membership_id == membership.id
                )
            )
        ).all()
    )
    previous = [
        {
            "permission_id": entry.permission_id,
            "effect": entry.effect,
            "reason": entry.reason,
        }
        for entry in existing
    ]
    await db.execute(
        delete(UserPermissionOverride).where(
            UserPermissionOverride.membership_id == membership.id
        )
    )
    for item in payload.overrides:
        db.add(
            UserPermissionOverride(
                membership_id=membership.id,
                permission_id=item.permission_id,
                effect=item.effect,
                reason=item.reason,
                expires_at=item.expires_at,
                created_by=actor_id,
            )
        )
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="membership.overrides.update",
        entity_type="membership",
        entity_id=str(membership.id),
        school_id=membership.school_id,
        previous_value={"overrides": previous},
        new_value={
            **({"by_platform": True} if by_platform else {}),
            "overrides": [
                {
                    "permission_id": item.permission_id,
                    "effect": item.effect,
                    "reason": item.reason,
                }
                for item in payload.overrides
            ]
        },
    )
    await invalidate_authorization_cache(
        db,
        school_id=membership.school_id,
        membership_id=membership.id,
        reason=f"membership overrides updated by user {actor_id}",
    )
    await db.commit()
    return {
        "membership_id": membership.id,
        "overrides": [
            _membership_override_payload(item, permissions.get(item.permission_id))
            for item in payload.overrides
        ],
    }


def _membership_override_payload(
    item: Any, permission: Optional[Permission]
) -> dict[str, Any]:
    return {
        "permission_id": item.permission_id,
        "permission_code": permission.code if permission else None,
        "effect": item.effect,
        "reason": item.reason,
        "expires_at": item.expires_at.isoformat() if item.expires_at else None,
    }


async def _replace_membership_scopes(
    db: AsyncSession,
    *,
    membership: InstitutionMembership,
    actor_id: int,
    payload: MembershipScopesUpdateRequest,
    by_platform: bool = False,
) -> dict[str, Any]:
    _validate_scope_items(payload.scopes)
    permissions = await _permissions_by_id(
        db, [item.permission_id for item in payload.scopes]
    )
    await _assert_permissions_allowed(
        db,
        school_id=membership.school_id,
        permissions={
            permission_id: permission
            for permission_id, permission in permissions.items()
        },
    )
    existing = list(
        (
            await db.scalars(
                select(UserResourceScope).where(
                    UserResourceScope.membership_id == membership.id
                )
            )
        ).all()
    )
    previous = [
        {
            "permission_id": entry.permission_id,
            "scope_type": entry.scope_type,
            "scope_id": entry.scope_id,
        }
        for entry in existing
    ]
    await db.execute(
        delete(UserResourceScope).where(
            UserResourceScope.membership_id == membership.id
        )
    )
    for item in payload.scopes:
        db.add(
            UserResourceScope(
                membership_id=membership.id,
                permission_id=item.permission_id,
                scope_type=item.scope_type,
                scope_id=item.scope_id,
            )
        )
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="membership.scopes.update",
        entity_type="membership",
        entity_id=str(membership.id),
        school_id=membership.school_id,
        previous_value={"scopes": previous},
        new_value={
            **({"by_platform": True} if by_platform else {}),
            "scopes": [
                {
                    "permission_id": item.permission_id,
                    "scope_type": item.scope_type,
                    "scope_id": item.scope_id,
                }
                for item in payload.scopes
            ]
        },
    )
    await invalidate_authorization_cache(
        db,
        school_id=membership.school_id,
        membership_id=membership.id,
        reason=f"membership scopes updated by user {actor_id}",
    )
    await db.commit()
    return {
        "membership_id": membership.id,
        "scopes": [
            {
                "permission_id": item.permission_id,
                "permission_code": permissions.get(item.permission_id).code
                if item.permission_id in permissions
                else None,
                "scope_type": item.scope_type,
                "scope_id": item.scope_id,
            }
            for item in payload.scopes
        ],
    }


async def _replace_role_scopes(
    db: AsyncSession,
    *,
    role: Role,
    school_id: int,
    actor_id: int,
    payload: RoleScopesUpdateRequest,
) -> dict[str, Any]:
    _validate_scope_items(payload.scopes)
    permissions = await _permissions_by_id(
        db, [item.permission_id for item in payload.scopes]
    )
    await _assert_permissions_allowed(
        db,
        school_id=school_id,
        permissions={
            permission_id: permission
            for permission_id, permission in permissions.items()
        },
    )
    existing = list(
        (
            await db.scalars(
                select(RoleResourceScope).where(
                    RoleResourceScope.role_id == role.id
                )
            )
        ).all()
    )
    previous = [
        {
            "permission_id": entry.permission_id,
            "scope_type": entry.scope_type,
            "scope_id": entry.scope_id,
        }
        for entry in existing
    ]
    await db.execute(
        delete(RoleResourceScope).where(RoleResourceScope.role_id == role.id)
    )
    for item in payload.scopes:
        db.add(
            RoleResourceScope(
                role_id=role.id,
                permission_id=item.permission_id,
                scope_type=item.scope_type,
                scope_id=item.scope_id,
            )
        )
    await record_authorization_audit(
        db,
        actor_id=actor_id,
        action="role.scopes.update",
        entity_type="role",
        entity_id=str(role.id),
        school_id=school_id,
        previous_value={"scopes": previous},
        new_value={
            "scopes": [
                {
                    "permission_id": item.permission_id,
                    "scope_type": item.scope_type,
                    "scope_id": item.scope_id,
                }
                for item in payload.scopes
            ]
        },
    )
    await invalidate_authorization_cache(
        db,
        school_id=school_id,
        reason=f"role scopes updated by user {actor_id}",
    )
    await db.commit()
    return {
        "role_id": role.id,
        "scopes": [
            {
                "permission_id": item.permission_id,
                "permission_code": permissions.get(item.permission_id).code
                if item.permission_id in permissions
                else None,
                "scope_type": item.scope_type,
                "scope_id": item.scope_id,
            }
            for item in payload.scopes
        ],
    }


# --- Platform: permission ceiling policies ------------------------------------


@platform_router.get(
    "/permissions/{permission_id}/policy", tags=["Platform Configuration"]
)
async def get_platform_permission_policy(
    permission_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    permission = await db.get(Permission, permission_id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    policy = await db.scalar(
        select(PlatformPermissionPolicy).where(
            PlatformPermissionPolicy.permission_id == permission.id
        )
    )
    return {
        "permission_id": permission.id,
        "permission_code": permission.code,
        "platform_default_allowed": policy.platform_default_allowed if policy else None,
        "tenant_delegable": policy.tenant_delegable if policy else None,
        "restriction_reason": policy.restriction_reason if policy else None,
    }


@platform_router.put(
    "/permissions/{permission_id}/policy", tags=["Platform Configuration"]
)
async def update_platform_permission_policy(
    permission_id: int,
    payload: PlatformPermissionPolicyUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    permission = await db.get(Permission, permission_id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    policy = await db.scalar(
        select(PlatformPermissionPolicy).where(
            PlatformPermissionPolicy.permission_id == permission.id
        )
    )
    previous = None
    if policy is None:
        policy = PlatformPermissionPolicy(permission_id=permission.id)
        db.add(policy)
    else:
        previous = {
            "platform_default_allowed": policy.platform_default_allowed,
            "tenant_delegable": policy.tenant_delegable,
            "restriction_reason": policy.restriction_reason,
        }
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(policy, field, value)
    policy.updated_by = current_user["id"]
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.permission_policy.update",
        entity_type="permission",
        entity_id=str(permission.id),
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db, reason=f"platform permission policy updated by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(policy)
    return {
        "permission_id": permission.id,
        "permission_code": permission.code,
        "platform_default_allowed": policy.platform_default_allowed,
        "tenant_delegable": policy.tenant_delegable,
        "restriction_reason": policy.restriction_reason,
    }


# --- Platform: global roles ---------------------------------------------------


@platform_router.post("/roles", status_code=201, tags=["Platform Roles"])
async def create_platform_role(
    payload: PlatformRoleCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    existing = await db.scalar(select(Role).where(Role.code == payload.code))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Role code already exists")
    role = Role(
        school_id=None,
        code=payload.code,
        name=payload.name,
        description=payload.description,
        role_type="SYSTEM",
        is_system=True,
        status="ACTIVE",
    )
    db.add(role)
    await db.flush()
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.role.create",
        entity_type="role",
        entity_id=str(role.id),
        new_value={"code": role.code, "name": role.name},
    )
    await invalidate_authorization_cache(
        db, reason=f"platform role created by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(role)
    return _role_payload(role, permission_count=0)


async def _platform_role(db: AsyncSession, role_id: int) -> Role:
    role = await db.get(Role, role_id)
    if role is None or role.school_id is not None:
        raise HTTPException(status_code=404, detail="Role not found")
    return role


@platform_router.patch("/roles/{role_id}", tags=["Platform Roles"])
async def update_platform_role(
    role_id: int,
    payload: RoleUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    role = await _platform_role(db, role_id)
    previous = {"name": role.name, "description": role.description, "status": role.status}
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(role, field, value)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.role.update",
        entity_type="role",
        entity_id=str(role.id),
        previous_value=previous,
        new_value=updates,
    )
    await invalidate_authorization_cache(
        db, reason=f"platform role updated by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(role)
    count = await db.scalar(
        select(func.count(RolePermission.id)).where(RolePermission.role_id == role.id)
    )
    return _role_payload(role, permission_count=int(count or 0))


@platform_router.get("/roles/{role_id}/permissions", tags=["Platform Roles"])
async def list_platform_role_permissions(
    role_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    role = await _platform_role(db, role_id)
    permissions = list(
        (await db.scalars(select(Permission).order_by(Permission.code))).all()
    )
    assigned = set(
        (
            await db.scalars(
                select(RolePermission.permission_id).where(
                    RolePermission.role_id == role.id
                )
            )
        ).all()
    )
    platform_policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    return {
        "role": _role_payload(role, permission_count=len(assigned)),
        "permissions": [
            {
                "id": permission.id,
                "code": permission.code,
                "module_code": permission.module_code,
                "feature_code": permission.feature_code,
                "description": permission.description,
                "scope_supported": permission.scope_supported,
                "assigned": permission.id in assigned,
                "blocked_reason": (
                    "PERMISSION_INACTIVE"
                    if permission.status != "ACTIVE"
                    else "PLATFORM_CEILING"
                    if (
                        permission.id not in platform_policies
                        or not platform_policies[permission.id].platform_default_allowed
                    )
                    else None
                ),
            }
            for permission in permissions
        ],
    }


@platform_router.put("/roles/{role_id}/permissions", tags=["Platform Roles"])
async def update_platform_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    role = await _platform_role(db, role_id)
    permissions = await _permissions_by_id(db, payload.permission_ids)
    platform_policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    blocked = {
        permission.code: (
            "PERMISSION_INACTIVE"
            if permission.status != "ACTIVE"
            else "PLATFORM_CEILING"
            if (
                permission.id not in platform_policies
                or not platform_policies[permission.id].platform_default_allowed
            )
            else None
        )
        for permission in permissions.values()
    }
    blocked = {code: reason for code, reason in blocked.items() if reason}
    if blocked:
        raise HTTPException(
            status_code=409,
            detail={"message": "Permission is above the platform ceiling", "blockers": blocked},
        )
    previous = sorted(
        (
            await db.scalars(
                select(RolePermission.permission_id).where(
                    RolePermission.role_id == role.id
                )
            )
        ).all()
    )
    await db.execute(
        delete(RolePermission).where(RolePermission.role_id == role.id)
    )
    for permission_id in sorted(permissions):
        db.add(RolePermission(role_id=role.id, permission_id=permission_id))
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.role.permissions.update",
        entity_type="role",
        entity_id=str(role.id),
        previous_value={"permission_ids": previous},
        new_value={"permission_ids": sorted(permissions)},
    )
    await invalidate_authorization_cache(
        db, reason=f"platform role permissions updated by user {current_user['id']}"
    )
    await db.commit()
    return {"role_id": role.id, "permission_ids": sorted(permissions)}


# --- Platform: membership authorization ---------------------------------------


@platform_router.get(
    "/memberships/{membership_id}/authorization",
    tags=["Platform Authorization"],
)
async def platform_membership_authorization(
    membership_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    membership = await _platform_membership(db, membership_id)
    target = await _membership_current_user(db, membership)
    return await evaluate_effective_access(db, target)


@platform_router.get(
    "/memberships/{membership_id}/overrides", tags=["Platform Authorization"]
)
async def list_platform_membership_overrides(
    membership_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    membership = await _platform_membership(db, membership_id)
    rows = (
        await db.execute(
            select(UserPermissionOverride, Permission)
            .join(Permission, UserPermissionOverride.permission_id == Permission.id)
            .where(UserPermissionOverride.membership_id == membership.id)
            .order_by(Permission.code)
        )
    ).all()
    return {
        "membership_id": membership.id,
        "overrides": [
            {
                "permission_id": override.permission_id,
                "permission_code": permission.code,
                "effect": override.effect,
                "reason": override.reason,
                "expires_at": override.expires_at.isoformat()
                if override.expires_at
                else None,
            }
            for override, permission in rows
        ],
    }


@platform_router.put(
    "/memberships/{membership_id}/overrides", tags=["Platform Authorization"]
)
async def update_platform_membership_overrides(
    membership_id: int,
    payload: MembershipOverridesUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    membership = await _platform_membership(db, membership_id)
    return await _replace_membership_overrides(
        db, membership=membership, actor_id=current_user["id"], payload=payload, by_platform=True
    )


@platform_router.get(
    "/memberships/{membership_id}/scopes", tags=["Platform Authorization"]
)
async def list_platform_membership_scopes(
    membership_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    membership = await _platform_membership(db, membership_id)
    rows = (
        await db.execute(
            select(UserResourceScope, Permission)
            .outerjoin(Permission, UserResourceScope.permission_id == Permission.id)
            .where(UserResourceScope.membership_id == membership.id)
            .order_by(UserResourceScope.scope_type, UserResourceScope.scope_id)
        )
    ).all()
    return {
        "membership_id": membership.id,
        "scopes": [_user_scope_payload(scope, permission) for scope, permission in rows],
    }


@platform_router.put(
    "/memberships/{membership_id}/scopes", tags=["Platform Authorization"]
)
async def update_platform_membership_scopes(
    membership_id: int,
    payload: MembershipScopesUpdateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    membership = await _platform_membership(db, membership_id)
    return await _replace_membership_scopes(
        db, membership=membership, actor_id=current_user["id"], payload=payload, by_platform=True
    )


# --- Platform: feature dependencies, summary and navigation -------------------


@platform_router.get("/feature-dependencies", tags=["Platform Configuration"])
async def list_feature_dependencies(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    features = {feature.id: feature for feature in (await db.scalars(select(Feature))).all()}
    dependencies = list(
        (await db.scalars(select(FeatureDependency).order_by(FeatureDependency.id))).all()
    )
    return [
        {
            "id": dependency.id,
            "feature_id": dependency.feature_id,
            "feature_code": features[dependency.feature_id].code
            if dependency.feature_id in features
            else None,
            "depends_on_feature_id": dependency.depends_on_feature_id,
            "depends_on_feature_code": features[dependency.depends_on_feature_id].code
            if dependency.depends_on_feature_id in features
            else None,
            "dependency_type": dependency.dependency_type,
        }
        for dependency in dependencies
    ]


@platform_router.post(
    "/feature-dependencies", status_code=201, tags=["Platform Configuration"]
)
async def create_feature_dependency(
    payload: FeatureDependencyCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    if payload.feature_id == payload.depends_on_feature_id:
        raise HTTPException(status_code=400, detail="Feature cannot depend on itself")
    feature = await db.get(Feature, payload.feature_id)
    depends_on = await db.get(Feature, payload.depends_on_feature_id)
    if feature is None or depends_on is None:
        raise HTTPException(status_code=404, detail="Feature not found")
    existing = await db.scalar(
        select(FeatureDependency).where(
            FeatureDependency.feature_id == payload.feature_id,
            FeatureDependency.depends_on_feature_id == payload.depends_on_feature_id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Dependency already exists")
    edges = {
        row.feature_id: row.depends_on_feature_id
        for row in (await db.scalars(select(FeatureDependency))).all()
    }
    cursor: Optional[int] = payload.depends_on_feature_id
    while cursor is not None:
        if cursor == payload.feature_id:
            raise HTTPException(status_code=409, detail="Dependency cycle detected")
        cursor = edges.get(cursor)
    dependency = FeatureDependency(
        feature_id=payload.feature_id,
        depends_on_feature_id=payload.depends_on_feature_id,
        dependency_type=payload.dependency_type,
    )
    db.add(dependency)
    await db.flush()
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.feature_dependency.create",
        entity_type="feature_dependency",
        entity_id=str(dependency.id),
        new_value={
            "feature_id": dependency.feature_id,
            "depends_on_feature_id": dependency.depends_on_feature_id,
            "dependency_type": dependency.dependency_type,
        },
    )
    await invalidate_authorization_cache(
        db, reason=f"feature dependency created by user {current_user['id']}"
    )
    await db.commit()
    await db.refresh(dependency)
    return {
        "id": dependency.id,
        "feature_id": dependency.feature_id,
        "feature_code": feature.code,
        "depends_on_feature_id": dependency.depends_on_feature_id,
        "depends_on_feature_code": depends_on.code,
        "dependency_type": dependency.dependency_type,
    }


@platform_router.delete(
    "/feature-dependencies/{dependency_id}",
    status_code=204,
    tags=["Platform Configuration"],
)
async def delete_feature_dependency(
    dependency_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    dependency = await db.get(FeatureDependency, dependency_id)
    if dependency is None:
        raise HTTPException(status_code=404, detail="Dependency not found")
    previous = {
        "feature_id": dependency.feature_id,
        "depends_on_feature_id": dependency.depends_on_feature_id,
        "dependency_type": dependency.dependency_type,
    }
    await db.delete(dependency)
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="platform.feature_dependency.delete",
        entity_type="feature_dependency",
        entity_id=str(dependency_id),
        previous_value=previous,
    )
    await invalidate_authorization_cache(
        db, reason=f"feature dependency deleted by user {current_user['id']}"
    )
    await db.commit()
    return None


@platform_router.get("/configuration/summary", tags=["Platform Configuration"])
async def platform_configuration_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    counts = {
        "modules": await db.scalar(select(func.count(Module.id))),
        "features": await db.scalar(select(func.count(Feature.id))),
        "permissions": await db.scalar(select(func.count(Permission.id))),
        "roles": await db.scalar(select(func.count(Role.id))),
        "system_roles": await db.scalar(
            select(func.count(Role.id)).where(Role.school_id.is_(None))
        ),
        "tenant_roles": await db.scalar(
            select(func.count(Role.id)).where(Role.school_id.is_not(None))
        ),
        "memberships": await db.scalar(select(func.count(InstitutionMembership.id))),
        "overrides": await db.scalar(select(func.count(UserPermissionOverride.id))),
        "audit_entries": await db.scalar(select(func.count(AuthorizationAuditLog.id))),
    }
    return {
        **{key: int(value or 0) for key, value in counts.items()},
        "authorization_version": await get_authorization_version(db),
    }


@platform_router.get("/navigation", tags=["Platform Authorization"])
async def platform_navigation(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    payload = await evaluate_effective_access(db, current_user)
    return {
        "authorization_version": payload["authorization_version"],
        "features": payload["features"],
        "navigation": payload["navigation"],
    }


@platform_router.get("/authorization/audit", tags=["Platform Authorization"])
async def list_platform_authorization_audit(
    school_id: Optional[int] = None,
    limit: int = 100,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_platform_admin(current_user)
    limit = min(max(limit, 1), 500)
    query = select(AuthorizationAuditLog).order_by(AuthorizationAuditLog.id.desc())
    if school_id is not None:
        query = query.where(AuthorizationAuditLog.school_id == school_id)
    rows = list((await db.scalars(query.limit(limit))).all())
    return [
        {
            "id": row.id,
            "school_id": row.school_id,
            "actor_id": row.actor_id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "previous_value": row.previous_value,
            "new_value": row.new_value,
            "reason": row.reason,
            "by_platform": _by_platform(row),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


# --- Institution: permission policies and effective permissions ---------------


@router.get("/permissions", tags=["Institution Authorization"])
async def list_institution_permissions(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    permissions = list(
        (await db.scalars(select(Permission).order_by(Permission.code))).all()
    )
    blockers = await _permission_grant_blockers(
        db, school_id=context["school_id"], permissions=permissions
    )
    platform_policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    tenant_policies = {
        policy.permission_id: policy
        for policy in (
            await db.scalars(
                select(TenantPermissionPolicy).where(
                    TenantPermissionPolicy.school_id == context["school_id"]
                )
            )
        ).all()
    }
    return [
        {
            "id": permission.id,
            "code": permission.code,
            "module_code": permission.module_code,
            "feature_code": permission.feature_code,
            "description": permission.description,
            "scope_supported": permission.scope_supported,
            "blocked_reason": blockers.get(permission.id),
            "platform_default_allowed": platform_policies[
                permission.id
            ].platform_default_allowed
            if permission.id in platform_policies
            else None,
            "tenant_delegable": tenant_policies[permission.id].delegable
            if permission.id in tenant_policies
            else None,
            "tenant_restriction_reason": tenant_policies[
                permission.id
            ].restriction_reason
            if permission.id in tenant_policies
            else None,
        }
        for permission in permissions
    ]


@router.get("/permissions/effective", tags=["Institution Authorization"])
async def list_institution_effective_permissions(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    payload = await evaluate_effective_access(db, current_user)
    return {
        "authorization_version": payload["authorization_version"],
        "permissions": payload["permissions"],
    }


@router.get(
    "/permissions/{permission_id}/policy", tags=["Institution Authorization"]
)
async def get_institution_permission_policy(
    permission_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    permission = await db.get(Permission, permission_id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    platform_policy = await db.scalar(
        select(PlatformPermissionPolicy).where(
            PlatformPermissionPolicy.permission_id == permission.id
        )
    )
    tenant_policy = await db.scalar(
        select(TenantPermissionPolicy).where(
            TenantPermissionPolicy.school_id == context["school_id"],
            TenantPermissionPolicy.permission_id == permission.id,
        )
    )
    return {
        "permission_id": permission.id,
        "permission_code": permission.code,
        "platform_default_allowed": platform_policy.platform_default_allowed
        if platform_policy
        else None,
        "platform_tenant_delegable": platform_policy.tenant_delegable
        if platform_policy
        else None,
        "tenant_delegable": tenant_policy.delegable if tenant_policy else None,
        "tenant_restriction_reason": tenant_policy.restriction_reason
        if tenant_policy
        else None,
    }


@router.put(
    "/permissions/{permission_id}/policy", tags=["Institution Authorization"]
)
async def update_institution_permission_policy(
    permission_id: int,
    payload: TenantPermissionPolicyUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    permission = await db.get(Permission, permission_id)
    if permission is None:
        raise HTTPException(status_code=404, detail="Permission not found")
    platform_policy = await db.scalar(
        select(PlatformPermissionPolicy).where(
            PlatformPermissionPolicy.permission_id == permission.id
        )
    )
    if platform_policy is not None and not platform_policy.tenant_delegable:
        raise HTTPException(
            status_code=409,
            detail="Platform policy does not allow this institution to change the permission",
        )
    tenant_policy = await db.scalar(
        select(TenantPermissionPolicy).where(
            TenantPermissionPolicy.school_id == context["school_id"],
            TenantPermissionPolicy.permission_id == permission.id,
        )
    )
    previous = None
    if tenant_policy is None:
        tenant_policy = TenantPermissionPolicy(
            school_id=context["school_id"], permission_id=permission.id
        )
        db.add(tenant_policy)
    else:
        previous = {
            "delegable": tenant_policy.delegable,
            "restriction_reason": tenant_policy.restriction_reason,
        }
    tenant_policy.delegable = payload.delegable
    tenant_policy.restriction_reason = payload.restriction_reason
    tenant_policy.updated_by = current_user["id"]
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="institution.permission_policy.update",
        entity_type="permission",
        entity_id=str(permission.id),
        school_id=context["school_id"],
        previous_value=previous,
        new_value={
            "delegable": payload.delegable,
            "restriction_reason": payload.restriction_reason,
        },
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"tenant permission policy updated by user {current_user['id']}",
    )
    await db.commit()
    await db.refresh(tenant_policy)
    return {
        "permission_id": permission.id,
        "permission_code": permission.code,
        "tenant_delegable": tenant_policy.delegable,
        "tenant_restriction_reason": tenant_policy.restriction_reason,
    }


# --- Institution: role scopes and duplication ---------------------------------


@router.post("/roles/{role_id}/duplicate", status_code=201, tags=["Institution Roles"])
async def duplicate_institution_role(
    role_id: int,
    payload: RoleDuplicateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    source = await _role_for_school(db, role_id, context["school_id"])
    existing = await db.scalar(select(Role).where(Role.code == payload.code))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Role code already exists")
    role = Role(
        school_id=context["school_id"],
        code=payload.code,
        name=payload.name,
        description=source.description,
        role_type="TENANT",
        is_system=False,
        status="ACTIVE",
    )
    db.add(role)
    await db.flush()
    # Copy the source role as this institution has it (including its own changes).
    permissions = sorted(
        (await role_permission_ids_for_school(db, context["school_id"], [source.id]))[source.id]
    )
    for permission_id in permissions:
        db.add(RolePermission(role_id=role.id, permission_id=permission_id))
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="institution.role.duplicate",
        entity_type="role",
        entity_id=str(role.id),
        school_id=context["school_id"],
        new_value={"source_role_id": source.id, "code": role.code, "name": role.name},
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"role duplicated by user {current_user['id']}",
    )
    await db.commit()
    await db.refresh(role)
    return _role_payload(role, permission_count=len(permissions))


@router.get("/roles/{role_id}/scopes", tags=["Institution Roles"])
async def list_institution_role_scopes(
    role_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    rows = (
        await db.execute(
            select(RoleResourceScope, Permission)
            .outerjoin(Permission, RoleResourceScope.permission_id == Permission.id)
            .where(RoleResourceScope.role_id == role.id)
            .order_by(RoleResourceScope.scope_type, RoleResourceScope.scope_id)
        )
    ).all()
    return {
        "role_id": role.id,
        "scopes": [_role_scope_payload(scope, permission) for scope, permission in rows],
    }


@router.put("/roles/{role_id}/scopes", tags=["Institution Roles"])
async def update_institution_role_scopes(
    role_id: int,
    payload: RoleScopesUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    role = await _role_for_school(db, role_id, context["school_id"])
    _ensure_custom_role(role, context["school_id"])
    return await _replace_role_scopes(
        db,
        role=role,
        school_id=context["school_id"],
        actor_id=current_user["id"],
        payload=payload,
    )


# --- Institution: membership authorization, overrides and scopes --------------


@router.get(
    "/memberships/{membership_id}/authorization",
    tags=["Institution Authorization"],
)
async def institution_membership_authorization(
    membership_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await _membership_for_school(
        db, membership_id, context["school_id"]
    )
    target = await _membership_current_user(db, membership)
    return await evaluate_effective_access(db, target)


@router.get(
    "/memberships/{membership_id}/overrides", tags=["Institution Authorization"]
)
async def list_institution_membership_overrides(
    membership_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await _membership_for_school(
        db, membership_id, context["school_id"]
    )
    rows = (
        await db.execute(
            select(UserPermissionOverride, Permission)
            .join(Permission, UserPermissionOverride.permission_id == Permission.id)
            .where(UserPermissionOverride.membership_id == membership.id)
            .order_by(Permission.code)
        )
    ).all()
    return {
        "membership_id": membership.id,
        "overrides": [
            {
                "permission_id": override.permission_id,
                "permission_code": permission.code,
                "effect": override.effect,
                "reason": override.reason,
                "expires_at": override.expires_at.isoformat()
                if override.expires_at
                else None,
            }
            for override, permission in rows
        ],
    }


@router.put(
    "/memberships/{membership_id}/overrides", tags=["Institution Authorization"]
)
async def update_institution_membership_overrides(
    membership_id: int,
    payload: MembershipOverridesUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await _membership_for_school(
        db, membership_id, context["school_id"]
    )
    return await _replace_membership_overrides(
        db, membership=membership, actor_id=current_user["id"], payload=payload
    )


@router.get(
    "/memberships/{membership_id}/scopes", tags=["Institution Authorization"]
)
async def list_institution_membership_scopes(
    membership_id: int,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await _membership_for_school(
        db, membership_id, context["school_id"]
    )
    rows = (
        await db.execute(
            select(UserResourceScope, Permission)
            .outerjoin(Permission, UserResourceScope.permission_id == Permission.id)
            .where(UserResourceScope.membership_id == membership.id)
            .order_by(UserResourceScope.scope_type, UserResourceScope.scope_id)
        )
    ).all()
    return {
        "membership_id": membership.id,
        "scopes": [_user_scope_payload(scope, permission) for scope, permission in rows],
    }


@router.put(
    "/memberships/{membership_id}/scopes", tags=["Institution Authorization"]
)
async def update_institution_membership_scopes(
    membership_id: int,
    payload: MembershipScopesUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    membership = await _membership_for_school(
        db, membership_id, context["school_id"]
    )
    return await _replace_membership_scopes(
        db, membership=membership, actor_id=current_user["id"], payload=payload
    )


# --- Institution: settings, navigation and audit ------------------------------


@router.get("/academic-year", tags=["Institution Configuration"])
async def get_institution_academic_year(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Current academic year saved for this institution. Any tenant user may read it."""
    del current_user
    year = await read_school_academic_year(db, int(context["school_id"]))
    return {"academic_year": year}


@router.get("/academic-years", tags=["Institution Configuration"])
async def list_institution_academic_years(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Academic years stored for this institution. Any tenant user may read them."""
    del current_user
    school_id = int(context["school_id"])
    years = await read_school_academic_years(db, school_id)
    current = await read_school_academic_year(db, school_id)
    return {"academic_years": years, "academic_year": current}


class AcademicYearMarkRequest(BaseModel):
    academic_year: str = Field(..., min_length=9, max_length=9)


@router.put("/academic-year", tags=["Institution Configuration"])
async def mark_institution_academic_year(
    payload: AcademicYearMarkRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark one stored academic year as the only year shown for this institution."""
    _require_institution_admin(context)
    year = valid_academic_year(payload.academic_year)
    school_id = int(context["school_id"])
    known = await read_school_academic_years(db, school_id)
    if year not in known:
        raise HTTPException(
            status_code=422,
            detail="Choose an academic year that is already stored for this institution",
        )
    previous = await read_school_academic_year(db, school_id)
    await write_school_academic_year(db, school_id, year, current_user["id"])
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="institution.academic_year.current",
        entity_type="institution_settings",
        entity_id=str(school_id),
        school_id=school_id,
        previous_value={"academic_year": previous},
        new_value={"academic_year": year},
    )
    await db.commit()
    return {"academic_year": year}


@router.get("/settings", tags=["Institution Configuration"])
async def list_institution_settings(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    rows = list(
        (
            await db.scalars(
                select(InstitutionSetting)
                .where(InstitutionSetting.school_id == context["school_id"])
                .order_by(InstitutionSetting.key)
            )
        ).all()
    )
    return {
        "settings": {row.key: row.value for row in rows},
        "updated_at": max(
            (row.updated_at for row in rows if row.updated_at), default=None
        ),
    }


@router.put("/settings", tags=["Institution Configuration"])
async def update_institution_settings(
    payload: InstitutionSettingsUpdateRequest,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    settings = normalize_settings(dict(payload.settings))
    for key in settings:
        if not key.strip() or len(key) > 100:
            raise HTTPException(
                status_code=400, detail="Setting keys must be 1-100 characters"
            )
    existing = {
        row.key: row
        for row in (
            await db.scalars(
                select(InstitutionSetting).where(
                    InstitutionSetting.school_id == context["school_id"]
                )
            )
        ).all()
    }
    previous = {key: row.value for key, row in existing.items()}
    for key in set(existing) - set(settings):
        await db.delete(existing[key])
    for key, value in settings.items():
        row = existing.get(key)
        if row is None:
            db.add(
                InstitutionSetting(
                    school_id=context["school_id"],
                    key=key,
                    value=value,
                    updated_by=current_user["id"],
                )
            )
        else:
            row.value = value
            row.updated_by = current_user["id"]
    await record_authorization_audit(
        db,
        actor_id=current_user["id"],
        action="institution.settings.update",
        entity_type="institution_settings",
        entity_id=str(context["school_id"]),
        school_id=context["school_id"],
        previous_value={"settings": previous},
        new_value={"settings": settings},
    )
    await invalidate_authorization_cache(
        db,
        school_id=context["school_id"],
        reason=f"institution settings updated by user {current_user['id']}",
    )
    await db.commit()
    return {"settings": settings}


@router.get("/navigation", tags=["Institution Authorization"])
async def institution_navigation(
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payload = await evaluate_effective_access(db, current_user)
    return {
        "authorization_version": payload["authorization_version"],
        "features": payload["features"],
        "navigation": payload["navigation"],
    }


@router.get("/authorization/audit", tags=["Institution Authorization"])
async def list_institution_authorization_audit(
    limit: int = 100,
    context: dict[str, Any] = Depends(get_tenant_context),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_institution_admin(context)
    limit = min(max(limit, 1), 500)
    rows = list(
        (
            await db.scalars(
                select(AuthorizationAuditLog)
                .where(AuthorizationAuditLog.school_id == context["school_id"])
                .order_by(AuthorizationAuditLog.id.desc())
                .limit(limit)
            )
        ).all()
    )
    return [
        {
            "id": row.id,
            "school_id": row.school_id,
            "actor_id": row.actor_id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "previous_value": row.previous_value,
            "new_value": row.new_value,
            "reason": row.reason,
            "by_platform": _by_platform(row),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]

