"""Effective feature and permission resolution."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from fastapi import Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.models.access import (
    AuthorizationAuditLog,
    AuthorizationCacheVersion,
    Feature,
    FeatureDependency,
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
from app.db.models.identity import InstitutionMembership, InstitutionType, School, User
from app.modules.subscriptions.access import ensure_subscription_allowed


TEACHER_NOTES_FEATURE = "teacher_notes"
UNIVERSITY_INSTITUTION_TYPES = {"HIGHER_EDUCATION", "UNIVERSITY"}
PLATFORM_AVAILABLE_MODES = {"AVAILABLE", "FORCED_ON"}


def _is_university_type(code: Optional[str]) -> bool:
    normalized = (code or "").strip().upper().replace("-", "_").replace(" ", "_")
    return normalized in UNIVERSITY_INSTITUTION_TYPES


async def _institution_type_code(db: AsyncSession, school_id: int) -> Optional[str]:
    school = await db.get(School, school_id)
    if school is None or school.institution_type_id is None:
        return None
    institution_type = await db.get(InstitutionType, school.institution_type_id)
    return institution_type.code if institution_type is not None else None


@dataclass
class FeatureState:
    code: str
    module_code: str
    enabled: bool
    reason: Optional[str] = None


def _latest_version_value(values: Iterable[Optional[int]]) -> int:
    return max((value or 0 for value in values), default=0) or 1


async def get_authorization_version(
    db: AsyncSession,
    school_id: Optional[int] = None,
    membership_id: Optional[int] = None,
) -> int:
    global_condition = (AuthorizationCacheVersion.school_id.is_(None)) & (
        AuthorizationCacheVersion.membership_id.is_(None)
    )
    conditions = [global_condition]
    if membership_id is not None:
        membership_condition = (
            AuthorizationCacheVersion.membership_id == membership_id
        ) & (
            AuthorizationCacheVersion.school_id.is_(None)
            | (AuthorizationCacheVersion.school_id == school_id)
        )
        conditions.append(membership_condition)
    if school_id is not None:
        conditions.append(
            (AuthorizationCacheVersion.school_id == school_id)
            & (AuthorizationCacheVersion.membership_id.is_(None))
        )
    version = await db.scalar(
        select(func.max(AuthorizationCacheVersion.version)).where(or_(*conditions))
    )
    return version or 1


async def invalidate_authorization_cache(
    db: AsyncSession,
    *,
    school_id: Optional[int] = None,
    membership_id: Optional[int] = None,
    reason: Optional[str] = None,
) -> int:
    version = await get_authorization_version(db, school_id, membership_id)
    entry = AuthorizationCacheVersion(
        school_id=school_id,
        membership_id=membership_id,
        version=version + 1,
        reason=reason,
    )
    db.add(entry)
    await db.flush()
    return entry.version


async def record_authorization_audit(
    db: AsyncSession,
    *,
    actor_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    school_id: Optional[int] = None,
    previous_value: Optional[dict[str, Any]] = None,
    new_value: Optional[dict[str, Any]] = None,
    reason: Optional[str] = None,
) -> None:
    db.add(
        AuthorizationAuditLog(
            school_id=school_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            previous_value=previous_value,
            new_value=new_value,
            reason=reason,
        )
    )
    await db.flush()


async def feature_impact(db: AsyncSession, feature_id: int) -> dict[str, Any]:
    feature = await db.get(Feature, feature_id)
    if feature is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feature not found")
    children = list(
        (
            await db.scalars(
                select(Feature).where(Feature.parent_feature_id == feature_id)
            )
        ).all()
    )
    dependants = list(
        (
            await db.scalars(
                select(Feature)
                .join(FeatureDependency, FeatureDependency.feature_id == Feature.id)
                .where(FeatureDependency.depends_on_feature_id == feature_id)
            )
        ).all()
    )
    tenant_enabled = await db.scalar(
        select(func.count(TenantFeatureConfig.id)).where(
            TenantFeatureConfig.feature_id == feature_id,
            TenantFeatureConfig.enabled.is_(True),
        )
    )
    return {
        "feature": {"id": feature.id, "code": feature.code, "name": feature.name},
        "children": [{"id": item.id, "code": item.code, "name": item.name} for item in children],
        "dependants": [{"id": item.id, "code": item.code, "name": item.name} for item in dependants],
        "tenant_enabled_count": tenant_enabled or 0,
        "blocks_disable": bool(children or dependants),
    }


async def get_feature_availability(
    db: AsyncSession,
    school_id: int,
) -> list[dict[str, Any]]:
    states, _, features, modules = await _feature_states(
        db, school_id=school_id, platform_user=False
    )
    module_by_id = {module.id: module for module in modules}
    policies = {
        policy.feature_id: policy
        for policy in (await db.scalars(select(PlatformFeaturePolicy))).all()
    }
    configs = {
        config.feature_id: config
        for config in (
            await db.scalars(
                select(TenantFeatureConfig).where(TenantFeatureConfig.school_id == school_id)
            )
        ).all()
    }
    result: list[dict[str, Any]] = []
    for feature in features:
        module = module_by_id.get(feature.module_id)
        if module is not None and module.category == "platform":
            continue
        policy = policies.get(feature.id)
        # Tenants see a capability only when the platform has made it available
        # and it is enabled for this institution. Everything else is omitted.
        if policy is None or policy.global_mode not in PLATFORM_AVAILABLE_MODES:
            continue
        state = states.get(feature.code)
        if state is None or not state.enabled:
            continue
        config = configs.get(feature.id)
        result.append(
            {
                "id": feature.id,
                "code": feature.code,
                "name": feature.name,
                "description": feature.description,
                "capability_type": feature.capability_type,
                "module_id": feature.module_id,
                "module_code": module.code if module else None,
                "parent_feature_id": feature.parent_feature_id,
                "status": feature.status,
                "enabled": bool(state and state.enabled),
                "reason": state.reason if state else "UNKNOWN",
                "configured": config is not None,
                "tenant_enabled": config.enabled if config is not None else None,
                "global_mode": policy.global_mode if policy else None,
                "default_tenant_enabled": policy.default_tenant_enabled if policy else None,
                "allow_tenant_toggle": policy.allow_tenant_toggle if policy else None,
                "restriction_reason": policy.restriction_reason if policy else None,
            }
        )
    return result


async def describe_tenant_feature(
    db: AsyncSession,
    school_id: int,
    feature_code: str,
) -> Optional[dict[str, Any]]:
    """Effective state of one capability, including when it is hidden from the tenant."""
    states, _, features, _modules = await _feature_states(
        db, school_id=school_id, platform_user=False
    )
    feature = next((item for item in features if item.code == feature_code), None)
    if feature is None:
        return None
    policy = await db.scalar(
        select(PlatformFeaturePolicy).where(PlatformFeaturePolicy.feature_id == feature.id)
    )
    config = await db.scalar(
        select(TenantFeatureConfig).where(
            TenantFeatureConfig.school_id == school_id,
            TenantFeatureConfig.feature_id == feature.id,
        )
    )
    state = states.get(feature.code)
    institution_type_code = await _institution_type_code(db, school_id)
    return {
        "id": feature.id,
        "code": feature.code,
        "name": feature.name,
        "description": feature.description,
        "enabled": bool(state and state.enabled),
        "reason": state.reason if state else None,
        "explicit": config is not None,
        "global_mode": policy.global_mode if policy else None,
        "allow_tenant_toggle": policy.allow_tenant_toggle if policy else None,
        "institution_type_code": institution_type_code,
        "university_default": _is_university_type(institution_type_code),
    }


async def _resolve_membership(
    db: AsyncSession,
    user: User,
    school_id: Optional[int],
) -> Optional[InstitutionMembership]:
    if school_id is None:
        return None
    membership = await db.scalar(
        select(InstitutionMembership).where(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.school_id == school_id,
        )
    )
    if membership is not None:
        return membership
    active_memberships = await db.scalar(
        select(func.count(InstitutionMembership.id)).where(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.status == "ACTIVE",
        )
    )
    if active_memberships:
        return None
    if user.school_id == school_id:
        return None
    return None


async def _feature_states(
    db: AsyncSession,
    *,
    school_id: Optional[int],
    platform_user: bool,
) -> tuple[dict[str, FeatureState], dict[str, Module], list[Feature], list[Module]]:
    modules = list((await db.scalars(select(Module))).all())
    features = list((await db.scalars(select(Feature))).all())
    policies = {
        policy.feature_id: policy
        for policy in (await db.scalars(select(PlatformFeaturePolicy))).all()
    }
    dependencies: dict[int, list[int]] = {}
    for dependency in (await db.scalars(select(FeatureDependency))).all():
        dependencies.setdefault(dependency.feature_id, []).append(
            dependency.depends_on_feature_id
        )
    tenant_configs: dict[int, bool] = {}
    institution_type_code: Optional[str] = None
    if school_id is not None:
        tenant_configs = {
            config.feature_id: config.enabled
            for config in (
                await db.scalars(
                    select(TenantFeatureConfig).where(
                        TenantFeatureConfig.school_id == school_id
                    )
                )
            ).all()
        }
        institution_type_code = await _institution_type_code(db, school_id)

    module_by_id = {module.id: module for module in modules}
    feature_by_id = {feature.id: feature for feature in features}
    module_code_by_feature_id = {
        feature.id: module_by_id[feature.module_id].code
        for feature in features
        if feature.module_id in module_by_id
    }

    states: dict[str, FeatureState] = {}
    unresolved = list(features)
    for _ in range(len(features) + 1):
        next_unresolved: list[Feature] = []
        for feature in unresolved:
            module = module_by_id.get(feature.module_id)
            module_code = module.code if module else ""
            reason: Optional[str] = None
            enabled = True

            if feature.status != "ACTIVE":
                enabled, reason = False, "FEATURE_INACTIVE"
            elif module is None or module.status != "ACTIVE":
                enabled, reason = False, "MODULE_INACTIVE"
            elif not platform_user and module.category == "platform":
                enabled, reason = False, "PLATFORM_ONLY"
            else:
                policy = policies.get(feature.id)
                if policy is None:
                    enabled, reason = False, "PLATFORM_POLICY_MISSING"
                elif policy.global_mode == "DISABLED":
                    enabled, reason = False, "PLATFORM_DISABLED"
                elif platform_user:
                    enabled = True
                elif policy.global_mode == "FORCED_ON":
                    enabled = True
                else:
                    configured = tenant_configs.get(feature.id)
                    if feature.code == TEACHER_NOTES_FEATURE:
                        # An explicit platform grant wins. Otherwise universities
                        # are on and every other institution type stays off.
                        if configured is not None:
                            enabled = configured
                        else:
                            enabled = _is_university_type(institution_type_code)
                    elif policy.allow_tenant_toggle:
                        enabled = configured if configured is not None else policy.default_tenant_enabled
                    else:
                        enabled = policy.default_tenant_enabled
                    if not enabled:
                        reason = "TENANT_DISABLED"

            if enabled and feature.parent_feature_id is not None:
                parent = feature_by_id.get(feature.parent_feature_id)
                if parent is None or parent.code not in states:
                    next_unresolved.append(feature)
                    continue
                parent_state = states[parent.code]
                if not parent_state.enabled:
                    enabled, reason = False, "PARENT_DISABLED"

            if enabled:
                for dependency_id in dependencies.get(feature.id, []):
                    dependency = feature_by_id.get(dependency_id)
                    if dependency is None or dependency.code not in states:
                        next_unresolved.append(feature)
                        break
                    if not states[dependency.code].enabled:
                        enabled, reason = False, "DEPENDENCY_UNAVAILABLE"
                        break
                else:
                    pass
                if feature in next_unresolved:
                    continue

            states[feature.code] = FeatureState(
                code=feature.code,
                module_code=module_code_by_feature_id.get(feature.id, module_code),
                enabled=enabled,
                reason=reason,
            )
        unresolved = next_unresolved
        if not unresolved:
            break

    for feature in unresolved:
        states[feature.code] = FeatureState(
            code=feature.code,
            module_code=module_code_by_feature_id.get(feature.id, ""),
            enabled=False,
            reason="UNRESOLVED_DEPENDENCY",
        )

    module_states = {
        module.code: module
        for module in modules
        if module.status == "ACTIVE"
        and states.get(module.code)
        and states[module.code].enabled
    }
    return states, module_states, features, modules


async def role_permission_ids_for_school(
    db: AsyncSession, school_id: Optional[int], role_ids: list[int]
) -> dict[int, set[int]]:
    """Permission ids each role holds in one institution: the role's own permissions,
    plus what the institution granted to a shared role, minus what it revoked."""
    result: dict[int, set[int]] = {role_id: set() for role_id in role_ids}
    if not role_ids:
        return result
    for role_id, permission_id in (
        await db.execute(
            select(RolePermission.role_id, RolePermission.permission_id).where(
                RolePermission.role_id.in_(role_ids)
            )
        )
    ).all():
        result[role_id].add(permission_id)
    if school_id is not None:
        for row in (
            await db.scalars(
                select(TenantRolePermission).where(
                    TenantRolePermission.school_id == school_id,
                    TenantRolePermission.role_id.in_(role_ids),
                )
            )
        ).all():
            if row.effect == "GRANT":
                result[row.role_id].add(row.permission_id)
            else:
                result[row.role_id].discard(row.permission_id)
    return result


async def _role_codes_and_grants(
    db: AsyncSession,
    *,
    user: User,
    membership: Optional[InstitutionMembership],
) -> tuple[list[str], set[str]]:
    role_codes: list[str] = []
    role_ids: list[int] = []
    if membership is not None:
        rows = (
            await db.execute(
                select(Role.id, Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.membership_id == membership.id)
            )
        ).all()
        role_codes = [row.code for row in rows]
        role_ids = [row.id for row in rows]

    if not role_codes:
        legacy_role = await db.scalar(select(Role).where(Role.code == user.role))
        if legacy_role is not None:
            role_codes = [legacy_role.code]
            role_ids = [legacy_role.id]

    grants: set[str] = set()
    if role_ids:
        # Each role as this institution configured it (shared roles may carry changes).
        school_id = membership.school_id if membership is not None else user.school_id
        by_role = await role_permission_ids_for_school(db, school_id, role_ids)
        permission_ids = set().union(*by_role.values()) if by_role else set()
        if permission_ids:
            grants = set(
                (
                    await db.scalars(
                        select(Permission.code).where(
                            Permission.id.in_(permission_ids),
                            Permission.status == "ACTIVE",
                        )
                    )
                ).all()
            )
    return role_codes, grants


async def _overrides(
    db: AsyncSession,
    membership: Optional[InstitutionMembership],
) -> dict[str, str]:
    if membership is None:
        return {}
    now = datetime.now(timezone.utc)
    rows = (
        await db.execute(
            select(Permission.code, UserPermissionOverride.effect, UserPermissionOverride.expires_at)
            .join(UserPermissionOverride, UserPermissionOverride.permission_id == Permission.id)
            .where(UserPermissionOverride.membership_id == membership.id)
        )
    ).all()
    result: dict[str, str] = {}
    for code, effect, expires_at in rows:
        if expires_at is not None and expires_at <= now:
            continue
        result[code] = effect
    return result


async def _scopes(
    db: AsyncSession,
    *,
    membership: Optional[InstitutionMembership],
    role_ids: list[int],
) -> tuple[dict[str, set[str]], set[str], dict[str, set[str]], set[str]]:
    permission_by_id = {
        permission.id: permission.code
        for permission in (await db.scalars(select(Permission))).all()
    }
    role_scopes: dict[str, set[str]] = {}
    role_default_scopes: set[str] = set()
    user_scopes: dict[str, set[str]] = {}
    user_default_scopes: set[str] = set()

    if role_ids:
        for scope in (
            await db.scalars(select(RoleResourceScope).where(RoleResourceScope.role_id.in_(role_ids)))
        ).all():
            if scope.permission_id is None:
                role_default_scopes.add(scope.scope_type)
            else:
                code = permission_by_id.get(scope.permission_id)
                if code:
                    role_scopes.setdefault(code, set()).add(scope.scope_type)

    if membership is not None:
        for scope in (
            await db.scalars(
                select(UserResourceScope).where(
                    UserResourceScope.membership_id == membership.id
                )
            )
        ).all():
            if scope.permission_id is None:
                user_default_scopes.add(scope.scope_type)
            else:
                code = permission_by_id.get(scope.permission_id)
                if code:
                    user_scopes.setdefault(code, set()).add(scope.scope_type)

    return role_scopes, role_default_scopes, user_scopes, user_default_scopes


async def evaluate_effective_access(
    db: AsyncSession,
    current_user: dict[str, Any],
    *,
    school_id: Optional[int] = None,
) -> dict[str, Any]:
    user_id = int(current_user.get("id") or current_user.get("user_id"))
    user = await db.get(User, user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

    user_type = user.user_type or "TENANT"
    platform_user = user_type == "PLATFORM"
    resolved_school_id = None
    subscription_payload: Optional[dict[str, Any]] = None
    membership: Optional[InstitutionMembership] = None
    if not platform_user:
        raw_school_id = school_id or current_user.get("school_id") or user.school_id
        if raw_school_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant user is not linked to a school",
            )
        resolved_school_id = int(raw_school_id)
        membership = await _resolve_membership(db, user, resolved_school_id)
        if membership is not None and membership.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institution membership is not active",
            )
        school = await db.get(School, resolved_school_id)
        if school is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found")
        if school.status != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Institution is not active",
            )
        subscription_payload = (
            await ensure_subscription_allowed(
                db,
                resolved_school_id,
                institution_name=school.name,
                language=current_user.get("language") or "EN",
            )
        ).to_dict()

    feature_states, module_states, features, _ = await _feature_states(
        db,
        school_id=resolved_school_id,
        platform_user=platform_user,
    )
    role_codes, role_grants = await _role_codes_and_grants(
        db,
        user=user,
        membership=membership,
    )
    overrides = await _overrides(db, membership)
    role_ids = [
        role.id
        for role in (
            await db.scalars(select(Role).where(Role.code.in_(role_codes) if role_codes else None))
        ).all()
    ] if role_codes else []
    role_scopes, role_default_scopes, user_scopes, user_default_scopes = await _scopes(
        db,
        membership=membership,
        role_ids=role_ids,
    )

    permissions = list((await db.scalars(select(Permission))).all())
    platform_policies = {
        policy.permission_id: policy
        for policy in (await db.scalars(select(PlatformPermissionPolicy))).all()
    }
    tenant_policies: dict[int, TenantPermissionPolicy] = {}
    if resolved_school_id is not None:
        tenant_policies = {
            policy.permission_id: policy
            for policy in (
                await db.scalars(
                    select(TenantPermissionPolicy).where(
                        TenantPermissionPolicy.school_id == resolved_school_id
                    )
                )
            ).all()
        }

    permission_payload: dict[str, dict[str, Any]] = {}
    for permission in permissions:
        if permission.status != "ACTIVE":
            permission_payload[permission.code] = {
                "allowed": False,
                "reason": "PERMISSION_INACTIVE",
                "scopes": [],
            }
            continue

        feature_code = permission.feature_code or permission.module_code
        feature_state = feature_states.get(feature_code)
        allowed = True
        reason: Optional[str] = None
        if feature_state is None:
            allowed, reason = False, "FEATURE_NOT_REGISTERED"
        elif not feature_state.enabled:
            allowed, reason = False, feature_state.reason or "FEATURE_UNAVAILABLE"

        platform_policy = platform_policies.get(permission.id)
        if allowed and platform_policy is None:
            allowed, reason = False, "PLATFORM_POLICY_MISSING"
        elif allowed and not platform_policy.platform_default_allowed:
            allowed, reason = False, "PLATFORM_CEILING"

        if allowed and resolved_school_id is not None:
            tenant_policy = tenant_policies.get(permission.id)
            if tenant_policy is not None and not tenant_policy.delegable:
                allowed, reason = False, "TENANT_POLICY_RESTRICTED"

        override = overrides.get(permission.code)
        grant = permission.code in role_grants or override == "ALLOW"
        if allowed and override == "DENY":
            allowed, reason = False, "USER_DENY"
        elif allowed and not grant:
            allowed, reason = False, "ROLE_GRANT_MISSING"

        scopes: set[str] = set()
        if permission.scope_supported and allowed:
            scopes.update(role_default_scopes)
            scopes.update(role_scopes.get(permission.code, set()))
            scopes.update(user_default_scopes)
            scopes.update(user_scopes.get(permission.code, set()))
            if not scopes:
                scopes.add("TENANT")
        if allowed and permission.scope_supported and not scopes:
            allowed, reason = False, "SCOPE_REQUIRED"

        entry: dict[str, Any] = {"allowed": allowed, "scopes": sorted(scopes)}
        if reason:
            entry["reason"] = reason
        permission_payload[permission.code] = entry

    available_features = sorted(
        code for code, state in feature_states.items() if state.enabled
    )
    navigation: list[dict[str, Any]] = []
    for module in module_states.values():
        metadata = module.navigation_metadata
        if isinstance(metadata, list):
            entries = metadata
        elif isinstance(metadata, dict):
            entries = [metadata]
        else:
            entries = []
        for entry in entries:
            if isinstance(entry, dict):
                navigation.append(entry)
    navigation.sort(
        key=lambda item: (
            int(item.get("order", 0) or 0),
            str(item.get("key") or item.get("href") or ""),
        )
    )

    return {
        "user_id": user.id,
        "school_id": resolved_school_id,
        "membership_id": membership.id if membership else None,
        "authorization_version": await get_authorization_version(
            db, resolved_school_id, membership.id if membership else None
        ),
        "roles": sorted(role_codes),
        "modules": sorted(module_states.keys()),
        "features": available_features,
        "permissions": permission_payload,
        "navigation": navigation,
        "subscription": subscription_payload,
    }


def require_feature(feature_code: str):
    async def feature_checker(
        current_user: dict[str, Any] = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> dict[str, Any]:
        result = await evaluate_effective_access(db, current_user)
        if feature_code not in result["features"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Feature unavailable: {feature_code}",
            )
        return result

    return feature_checker


def require_permission(permission_code: str, scope: Optional[str] = None):
    async def permission_checker(
        current_user: dict[str, Any] = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> dict[str, Any]:
        result = await evaluate_effective_access(db, current_user)
        permission = result["permissions"].get(permission_code)
        if not permission or not permission.get("allowed"):
            reason = permission.get("reason") if permission else "PERMISSION_NOT_REGISTERED"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {permission_code} ({reason})",
            )
        if scope is not None:
            scopes = permission.get("scopes", [])
            if scope not in scopes and "TENANT" not in scopes:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Resource scope denied: {scope}",
                )
        return result

    return permission_checker
