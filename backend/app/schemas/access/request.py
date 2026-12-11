"""Access configuration request schemas."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class FeaturePolicyUpdateRequest(BaseModel):
    global_mode: Optional[Literal["DISABLED", "AVAILABLE", "FORCED_ON"]] = None
    default_tenant_enabled: Optional[bool] = None
    allow_tenant_toggle: Optional[bool] = None
    restriction_reason: Optional[str] = None
    version: Optional[int] = None


class TenantFeatureUpdateRequest(BaseModel):
    enabled: bool
    reason: Optional[str] = None


class ModuleUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    category: Optional[str] = Field(default=None, max_length=100)
    navigation_metadata: Optional[dict] = None
    status: Optional[Literal["ACTIVE", "INACTIVE"]] = None


class CacheInvalidateRequest(BaseModel):
    reason: Optional[str] = None


class RoleCreateRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=100, pattern=r"^[A-Z][A-Z0-9_]*$")
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None


class RoleUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    status: Optional[Literal["ACTIVE", "INACTIVE"]] = None


class RolePermissionsUpdateRequest(BaseModel):
    permission_ids: list[int] = Field(default_factory=list)


class MembershipRolesUpdateRequest(BaseModel):
    role_ids: list[int] = Field(default_factory=list)


class PermissionOverrideItem(BaseModel):
    permission_id: int
    effect: Literal["ALLOW", "DENY"]
    reason: Optional[str] = None
    expires_at: Optional[datetime] = None


class MembershipOverridesUpdateRequest(BaseModel):
    overrides: list[PermissionOverrideItem] = Field(default_factory=list)


class ResourceScopeItem(BaseModel):
    permission_id: Optional[int] = None
    scope_type: Literal[
        "TENANT",
        "FACULTY",
        "DEPARTMENT",
        "CLASS",
        "COURSE",
        "SELF",
        "LINKED",
        "ASSIGNED",
    ]
    scope_id: Optional[str] = Field(default=None, max_length=100)


class RoleScopesUpdateRequest(BaseModel):
    scopes: list[ResourceScopeItem] = Field(default_factory=list)


class MembershipScopesUpdateRequest(BaseModel):
    scopes: list[ResourceScopeItem] = Field(default_factory=list)


class RoleDuplicateRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=100, pattern=r"^[A-Z][A-Z0-9_]*$")
    name: str = Field(..., min_length=2, max_length=150)


class PlatformPermissionPolicyUpdateRequest(BaseModel):
    platform_default_allowed: Optional[bool] = None
    tenant_delegable: Optional[bool] = None
    restriction_reason: Optional[str] = None


class TenantPermissionPolicyUpdateRequest(BaseModel):
    delegable: bool
    restriction_reason: Optional[str] = None


class InstitutionSettingsUpdateRequest(BaseModel):
    settings: dict[str, Optional[str]] = Field(default_factory=dict)


class FeatureDependencyCreateRequest(BaseModel):
    feature_id: int
    depends_on_feature_id: int
    dependency_type: Literal["REQUIRED", "OPTIONAL"] = "REQUIRED"


class PlatformRoleCreateRequest(BaseModel):
    code: str = Field(..., min_length=3, max_length=100, pattern=r"^[A-Z][A-Z0-9_]*$")
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
