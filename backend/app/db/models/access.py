"""Feature registry, RBAC, scopes and authorization audit models."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Module(Base):
    __tablename__ = "modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    manifest_version: Mapped[str] = mapped_column(String(30), default="1.0.0", nullable=False, server_default="1.0.0")
    navigation_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (Index("idx_modules_status", "status"),)


class Feature(Base):
    __tablename__ = "features"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    module_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("modules.id", ondelete="CASCADE"), nullable=False
    )
    parent_feature_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("features.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    capability_type: Mapped[str] = mapped_column(String(20), default="FEATURE", nullable=False, server_default="FEATURE")
    manifest_version: Mapped[str] = mapped_column(String(30), default="1.0.0", nullable=False, server_default="1.0.0")
    configuration_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "capability_type IN ('MODULE', 'SUBMODULE', 'FEATURE')",
            name="ck_features_capability_type",
        ),
        CheckConstraint(
            "parent_feature_id IS NULL OR parent_feature_id <> id",
            name="ck_features_parent_not_self",
        ),
        Index("idx_features_module_id", "module_id"),
        Index("idx_features_parent_feature_id", "parent_feature_id"),
        Index("idx_features_status", "status"),
    )


class FeatureDependency(Base):
    __tablename__ = "feature_dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feature_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("features.id", ondelete="CASCADE"), nullable=False
    )
    depends_on_feature_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("features.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(20), default="REQUIRED", nullable=False, server_default="REQUIRED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "feature_id",
            "depends_on_feature_id",
            name="feature_dependencies_pair_unique",
        ),
        CheckConstraint(
            "feature_id <> depends_on_feature_id",
            name="ck_feature_dependencies_not_self",
        ),
        Index("idx_feature_dependencies_feature_id", "feature_id"),
        Index("idx_feature_dependencies_depends_on_feature_id", "depends_on_feature_id"),
    )


class PlatformFeaturePolicy(Base):
    __tablename__ = "platform_feature_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feature_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("features.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    global_mode: Mapped[str] = mapped_column(String(20), default="AVAILABLE", nullable=False, server_default="AVAILABLE")
    default_tenant_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    allow_tenant_toggle: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    restriction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "global_mode IN ('DISABLED', 'AVAILABLE', 'FORCED_ON')",
            name="ck_platform_feature_policies_global_mode",
        ),
    )


class TenantFeatureConfig(Base):
    __tablename__ = "tenant_feature_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    feature_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("features.id", ondelete="CASCADE"), nullable=False
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    configured_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "school_id",
            "feature_id",
            name="tenant_feature_configs_school_feature_unique",
        ),
        Index("idx_tenant_feature_configs_school_id", "school_id"),
        Index("idx_tenant_feature_configs_feature_id", "feature_id"),
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    module_code: Mapped[str] = mapped_column(String(100), nullable=False)
    feature_code: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    resource: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    scope_supported: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    is_custom: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_permissions_module_code", "module_code"),
        Index("idx_permissions_feature_code", "feature_code"),
        Index("idx_permissions_status", "status"),
    )


class PlatformPermissionPolicy(Base):
    __tablename__ = "platform_permission_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    permission_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("permissions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    tenant_delegable: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    platform_default_allowed: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    restriction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TenantPermissionPolicy(Base):
    __tablename__ = "tenant_permission_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    permission_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
    )
    delegable: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    restriction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "school_id",
            "permission_id",
            name="tenant_permission_policies_school_permission_unique",
        ),
        Index("idx_tenant_permission_policies_school_id", "school_id"),
    )


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    role_type: Mapped[str] = mapped_column(String(30), default="TENANT", nullable=False, server_default="TENANT")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, server_default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        Index("idx_roles_school_id", "school_id"),
        Index("idx_roles_status", "status"),
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    permission_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="role_permissions_pair_unique"),
        Index("idx_role_permissions_role_id", "role_id"),
        Index("idx_role_permissions_permission_id", "permission_id"),
    )


class TenantRolePermission(Base):
    """One institution's change to a shared (system) role: a permission added (GRANT)
    or taken away (REVOKE) for that institution only. The shared role stays as it is
    for every other institution."""

    __tablename__ = "tenant_role_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    permission_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
    )
    effect: Mapped[str] = mapped_column(String(10), nullable=False)  # GRANT | REVOKE
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "school_id", "role_id", "permission_id", name="tenant_role_permissions_unique"
        ),
        CheckConstraint("effect IN ('GRANT', 'REVOKE')", name="ck_tenant_role_permissions_effect"),
        Index("idx_tenant_role_permissions_school_role", "school_id", "role_id"),
    )


class UserRole(Base):
    __tablename__ = "user_roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    membership_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("institution_memberships.id", ondelete="CASCADE"),
        nullable=False,
    )
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("membership_id", "role_id", name="user_roles_membership_role_unique"),
        Index("idx_user_roles_membership_id", "membership_id"),
        Index("idx_user_roles_role_id", "role_id"),
    )


class UserPermissionOverride(Base):
    __tablename__ = "user_permission_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    membership_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("institution_memberships.id", ondelete="CASCADE"),
        nullable=False,
    )
    permission_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=False
    )
    effect: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("effect IN ('ALLOW', 'DENY')", name="ck_user_permission_overrides_effect"),
        UniqueConstraint(
            "membership_id",
            "permission_id",
            name="user_permission_overrides_membership_permission_unique",
        ),
        Index("idx_user_permission_overrides_membership_id", "membership_id"),
    )


class RoleResourceScope(Base):
    __tablename__ = "role_resource_scopes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("roles.id", ondelete="CASCADE"), nullable=False
    )
    permission_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=True
    )
    scope_type: Mapped[str] = mapped_column(String(30), nullable=False)
    scope_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "scope_type IN ('TENANT', 'FACULTY', 'DEPARTMENT', 'CLASS', 'COURSE', 'SELF', 'LINKED', 'ASSIGNED')",
            name="ck_role_resource_scopes_scope_type",
        ),
        Index("idx_role_resource_scopes_role_id", "role_id"),
        Index("idx_role_resource_scopes_permission_id", "permission_id"),
    )


class UserResourceScope(Base):
    __tablename__ = "user_resource_scopes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    membership_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("institution_memberships.id", ondelete="CASCADE"),
        nullable=False,
    )
    permission_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("permissions.id", ondelete="CASCADE"), nullable=True
    )
    scope_type: Mapped[str] = mapped_column(String(30), nullable=False)
    scope_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "scope_type IN ('TENANT', 'FACULTY', 'DEPARTMENT', 'CLASS', 'COURSE', 'SELF', 'LINKED', 'ASSIGNED')",
            name="ck_user_resource_scopes_scope_type",
        ),
        Index("idx_user_resource_scopes_membership_id", "membership_id"),
        Index("idx_user_resource_scopes_permission_id", "permission_id"),
    )


class AuthorizationAuditLog(Base):
    __tablename__ = "authorization_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="SET NULL"), nullable=True
    )
    actor_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    previous_value: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    new_value: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("idx_authorization_audit_logs_school_id", "school_id"),
        Index("idx_authorization_audit_logs_actor_id", "actor_id"),
        Index("idx_authorization_audit_logs_created_at", "created_at"),
    )


class AuthorizationCacheVersion(Base):
    __tablename__ = "authorization_cache_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=True
    )
    membership_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("institution_memberships.id", ondelete="CASCADE"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    invalidated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_authorization_cache_versions_school_id", "school_id"),
        Index("idx_authorization_cache_versions_membership_id", "membership_id"),
    )


class InstitutionSetting(Base):
    __tablename__ = "institution_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("school_id", "key", name="institution_settings_school_key_unique"),
        Index("idx_institution_settings_school_id", "school_id"),
    )
