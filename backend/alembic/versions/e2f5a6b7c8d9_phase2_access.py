"""Add feature registry, RBAC and authorization tables

Revision ID: e2f5a6b7c8d9
Revises: d1e4f5a6b7c8
Create Date: 2026-11-15
"""

import sqlalchemy as sa
from alembic import op

revision = "e2f5a6b7c8d9"
down_revision = "d1e4f5a6b7c8"
branch_labels = None
depends_on = None


MODULES = [
    ("dashboard", "Dashboard", "core", True, True),
    ("admissions", "Admissions", "academics", True, True),
    ("academic_management", "Academic Management", "academics", True, True),
    ("students", "Students", "academics", True, True),
    ("staff", "Staff", "administration", True, True),
    ("courses", "Courses", "academics", True, True),
    ("course_registration", "Course Registration", "academics", True, True),
    ("teacher_management", "Teacher Management", "academics", True, True),
    ("student_enrolment", "Student Enrolment", "academics", True, True),
    ("timetable", "Timetable", "academics", True, True),
    ("attendance", "Attendance", "academics", True, True),
    ("assignments", "Assignments", "academics", True, True),
    ("assessment", "Assessment", "academics", True, True),
    ("examinations", "Examinations", "academics", True, True),
    ("marks_management", "Marks Management", "academics", True, True),
    ("grading", "Grading", "academics", True, True),
    ("results", "Results", "academics", True, True),
    ("result_approval", "Result Approval", "academics", True, True),
    ("transcripts", "Transcripts", "academics", False, True),
    ("finance", "Finance", "finance", True, True),
    ("library", "Library", "resources", False, True),
    ("inventory", "Inventory", "resources", False, True),
    ("documents", "Documents", "core", True, True),
    ("notifications", "Notifications", "core", True, True),
    ("reporting", "Reporting", "analytics", True, True),
    ("communication", "Communication", "core", True, True),
    ("administration", "Administration", "administration", True, False),
    ("platform_administration", "Platform Administration", "platform", True, False),
]

PERMISSIONS = [
    ("students.profile.view", "students", "view", "View student profiles", True),
    ("students.profile.create", "students", "create", "Create student profiles", True),
    ("students.profile.update", "students", "update", "Update student profiles", True),
    ("students.profile.delete", "students", "delete", "Delete student profiles", True),
    ("students.placement.view", "students", "view", "View student placements", True),
    ("students.placement.create", "students", "create", "Create student placements", True),
    ("students.placement.approve", "students", "approve", "Approve student placements", True),
    ("academics.year.manage", "academic_management", "manage", "Manage academic years", True),
    ("academics.group.manage", "academic_management", "manage", "Manage classes, streams and groups", True),
    ("courses.course.view", "courses", "view", "View courses", True),
    ("courses.offering.create", "courses", "create", "Create course offerings", True),
    ("courses.registration.validate", "course_registration", "validate", "Validate course registrations", True),
    ("courses.registration.approve", "course_registration", "approve", "Approve course registrations", True),
    ("courses.teacher_assignment.approve", "teacher_management", "approve", "Approve teacher assignments", True),
    ("courses.enrolment.approve", "student_enrolment", "approve", "Approve student enrolment", True),
    ("assignments.assignment.create", "assignments", "create", "Create assignments", True),
    ("assignments.assignment.publish", "assignments", "publish", "Publish assignments", True),
    ("assignments.submission.grade", "assignments", "grade", "Grade assignment submissions", True),
    ("assessment.marks.import", "assessment", "import", "Import assessment marks", True),
    ("examinations.exam.schedule", "examinations", "schedule", "Schedule examinations", True),
    ("marks.record.import", "marks_management", "import", "Import marks", True),
    ("marks.record.lock", "marks_management", "lock", "Lock marks", True),
    ("results.result.generate", "results", "generate", "Generate results", True),
    ("results.result.review", "results", "review", "Review results", True),
    ("results.result.approve", "result_approval", "approve", "Approve results", True),
    ("results.result.publish", "results", "publish", "Publish results", True),
    ("transcripts.transcript.generate", "transcripts", "generate", "Generate transcripts", True),
    ("finance.access", "finance", "view", "Access finance", True),
    ("finance.payment.view", "finance", "view", "View payments", True),
    ("finance.payment.create", "finance", "create", "Record payments", True),
    ("finance.payment.update", "finance", "update", "Update payments", False),
    ("finance.payment.delete", "finance", "delete", "Delete payments", False),
    ("administration.role.manage", "administration", "manage", "Manage roles and role assignments", True),
    ("administration.permission.manage", "administration", "manage", "Manage permission policies", True),
    ("administration.authorization.override", "administration", "manage", "Manage user permission overrides", True),
    ("administration.scope.manage", "administration", "manage", "Manage resource scopes", True),
    ("administration.audit.view", "administration", "view", "View authorization audit logs", True),
    ("configuration.module.manage", "platform_administration", "manage", "Manage module and feature configuration", False),
    ("platform.institution.manage", "platform_administration", "manage", "Manage institutions", False),
    ("platform.policy.manage", "platform_administration", "manage", "Manage platform authorization policy", False),
]

ROLES = [
    ("STUDENT", "Student", "TENANT"),
    ("PARENT_GUARDIAN", "Parent or Guardian", "TENANT"),
    ("LECTURER", "Lecturer", "TENANT"),
    ("TEACHER", "Teacher", "TENANT"),
    ("COURSE_COORDINATOR", "Course Coordinator", "TENANT"),
    ("HEAD_OF_DEPARTMENT", "Head of Department", "TENANT"),
    ("FACULTY_DEAN", "Faculty Dean", "TENANT"),
    ("EXAMINATION_OFFICER", "Examination Officer", "TENANT"),
    ("REGISTRAR", "Registrar", "TENANT"),
    ("ACADEMIC_BOARD_SENATE", "Academic Board or Senate", "TENANT"),
    ("BURSAR", "Bursar", "TENANT"),
    ("INSTITUTION_ADMIN", "Institution Administrator", "TENANT"),
    ("SCHOOL_ADMIN", "School Administrator", "TENANT"),
    ("PRINCIPAL", "Principal", "TENANT"),
    ("PLATFORM_ADMIN", "Platform Administrator", "PLATFORM"),
    ("SUPER_ADMIN", "Platform Super Administrator", "PLATFORM"),
]


def upgrade() -> None:
    op.create_table(
        "modules",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("manifest_version", sa.String(length=30), server_default="1.0.0", nullable=False),
        sa.Column("navigation_metadata", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="modules_code_unique"),
    )
    op.create_index("idx_modules_status", "modules", ["status"])

    op.create_table(
        "features",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "module_id",
            sa.Integer(),
            sa.ForeignKey("modules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "parent_feature_id",
            sa.Integer(),
            sa.ForeignKey("features.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("code", sa.String(length=150), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("capability_type", sa.String(length=20), server_default="FEATURE", nullable=False),
        sa.Column("manifest_version", sa.String(length=30), server_default="1.0.0", nullable=False),
        sa.Column("configuration_metadata", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="features_code_unique"),
        sa.CheckConstraint(
            "capability_type IN ('MODULE', 'SUBMODULE', 'FEATURE')",
            name="ck_features_capability_type",
        ),
        sa.CheckConstraint(
            "parent_feature_id IS NULL OR parent_feature_id <> id",
            name="ck_features_parent_not_self",
        ),
    )
    op.create_index("idx_features_module_id", "features", ["module_id"])
    op.create_index("idx_features_parent_feature_id", "features", ["parent_feature_id"])
    op.create_index("idx_features_status", "features", ["status"])

    op.create_table(
        "feature_dependencies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "feature_id",
            sa.Integer(),
            sa.ForeignKey("features.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "depends_on_feature_id",
            sa.Integer(),
            sa.ForeignKey("features.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dependency_type", sa.String(length=20), server_default="REQUIRED", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "feature_id",
            "depends_on_feature_id",
            name="feature_dependencies_pair_unique",
        ),
        sa.CheckConstraint(
            "feature_id <> depends_on_feature_id",
            name="ck_feature_dependencies_not_self",
        ),
    )
    op.create_index(
        "idx_feature_dependencies_feature_id",
        "feature_dependencies",
        ["feature_id"],
    )
    op.create_index(
        "idx_feature_dependencies_depends_on_feature_id",
        "feature_dependencies",
        ["depends_on_feature_id"],
    )

    op.create_table(
        "platform_feature_policies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "feature_id",
            sa.Integer(),
            sa.ForeignKey("features.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("global_mode", sa.String(length=20), server_default="AVAILABLE", nullable=False),
        sa.Column("default_tenant_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("allow_tenant_toggle", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("restriction_reason", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "updated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("feature_id", name="platform_feature_policies_feature_unique"),
        sa.CheckConstraint(
            "global_mode IN ('DISABLED', 'AVAILABLE', 'FORCED_ON')",
            name="ck_platform_feature_policies_global_mode",
        ),
    )

    op.create_table(
        "tenant_feature_configs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "feature_id",
            sa.Integer(),
            sa.ForeignKey("features.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "configured_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "school_id",
            "feature_id",
            name="tenant_feature_configs_school_feature_unique",
        ),
    )
    op.create_index(
        "idx_tenant_feature_configs_school_id",
        "tenant_feature_configs",
        ["school_id"],
    )
    op.create_index(
        "idx_tenant_feature_configs_feature_id",
        "tenant_feature_configs",
        ["feature_id"],
    )

    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(length=200), nullable=False),
        sa.Column("module_code", sa.String(length=100), nullable=False),
        sa.Column("feature_code", sa.String(length=150), nullable=True),
        sa.Column("resource", sa.String(length=100), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scope_supported", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_custom", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="permissions_code_unique"),
    )
    op.create_index("idx_permissions_module_code", "permissions", ["module_code"])
    op.create_index("idx_permissions_feature_code", "permissions", ["feature_code"])
    op.create_index("idx_permissions_status", "permissions", ["status"])

    op.create_table(
        "platform_permission_policies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tenant_delegable", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("platform_default_allowed", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("restriction_reason", sa.Text(), nullable=True),
        sa.Column(
            "updated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "permission_id",
            name="platform_permission_policies_permission_unique",
        ),
    )

    op.create_table(
        "tenant_permission_policies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("delegable", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("restriction_reason", sa.Text(), nullable=True),
        sa.Column(
            "updated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "school_id",
            "permission_id",
            name="tenant_permission_policies_school_permission_unique",
        ),
    )
    op.create_index(
        "idx_tenant_permission_policies_school_id",
        "tenant_permission_policies",
        ["school_id"],
    )

    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("role_type", sa.String(length=30), server_default="TENANT", nullable=False),
        sa.Column("is_system", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("code", name="roles_code_unique"),
    )
    op.create_index("idx_roles_school_id", "roles", ["school_id"])
    op.create_index("idx_roles_status", "roles", ["status"])

    op.create_table(
        "role_permissions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("role_id", "permission_id", name="role_permissions_pair_unique"),
    )
    op.create_index("idx_role_permissions_role_id", "role_permissions", ["role_id"])
    op.create_index(
        "idx_role_permissions_permission_id",
        "role_permissions",
        ["permission_id"],
    )

    op.create_table(
        "user_roles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "membership_id",
            sa.Integer(),
            sa.ForeignKey("institution_memberships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("membership_id", "role_id", name="user_roles_membership_role_unique"),
    )
    op.create_index("idx_user_roles_membership_id", "user_roles", ["membership_id"])
    op.create_index("idx_user_roles_role_id", "user_roles", ["role_id"])

    op.create_table(
        "user_permission_overrides",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "membership_id",
            sa.Integer(),
            sa.ForeignKey("institution_memberships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("effect", sa.String(length=10), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint(
            "membership_id",
            "permission_id",
            name="user_permission_overrides_membership_permission_unique",
        ),
        sa.CheckConstraint("effect IN ('ALLOW', 'DENY')", name="ck_user_permission_overrides_effect"),
    )
    op.create_index(
        "idx_user_permission_overrides_membership_id",
        "user_permission_overrides",
        ["membership_id"],
    )

    op.create_table(
        "role_resource_scopes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "role_id",
            sa.Integer(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scope_type", sa.String(length=30), nullable=False),
        sa.Column("scope_id", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "scope_type IN ('TENANT', 'FACULTY', 'DEPARTMENT', 'CLASS', 'COURSE', 'SELF', 'LINKED', 'ASSIGNED')",
            name="ck_role_resource_scopes_scope_type",
        ),
    )
    op.create_index("idx_role_resource_scopes_role_id", "role_resource_scopes", ["role_id"])
    op.create_index(
        "idx_role_resource_scopes_permission_id",
        "role_resource_scopes",
        ["permission_id"],
    )

    op.create_table(
        "user_resource_scopes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "membership_id",
            sa.Integer(),
            sa.ForeignKey("institution_memberships.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Integer(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("scope_type", sa.String(length=30), nullable=False),
        sa.Column("scope_id", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "scope_type IN ('TENANT', 'FACULTY', 'DEPARTMENT', 'CLASS', 'COURSE', 'SELF', 'LINKED', 'ASSIGNED')",
            name="ck_user_resource_scopes_scope_type",
        ),
    )
    op.create_index(
        "idx_user_resource_scopes_membership_id",
        "user_resource_scopes",
        ["membership_id"],
    )
    op.create_index(
        "idx_user_resource_scopes_permission_id",
        "user_resource_scopes",
        ["permission_id"],
    )

    op.create_table(
        "authorization_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "actor_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=100), nullable=True),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "idx_authorization_audit_logs_school_id",
        "authorization_audit_logs",
        ["school_id"],
    )
    op.create_index(
        "idx_authorization_audit_logs_actor_id",
        "authorization_audit_logs",
        ["actor_id"],
    )
    op.create_index(
        "idx_authorization_audit_logs_created_at",
        "authorization_audit_logs",
        ["created_at"],
    )

    op.create_table(
        "authorization_cache_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "membership_id",
            sa.Integer(),
            sa.ForeignKey("institution_memberships.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
    )
    op.create_index(
        "idx_authorization_cache_versions_school_id",
        "authorization_cache_versions",
        ["school_id"],
    )
    op.create_index(
        "idx_authorization_cache_versions_membership_id",
        "authorization_cache_versions",
        ["membership_id"],
    )

    op.create_table(
        "institution_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "school_id",
            sa.Integer(),
            sa.ForeignKey("schools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", sa.Text(), nullable=True),
        sa.Column(
            "updated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("school_id", "key", name="institution_settings_school_key_unique"),
    )
    op.create_index("idx_institution_settings_school_id", "institution_settings", ["school_id"])

    _seed_registry()


def _seed_registry() -> None:
    bind = op.get_bind()

    for code, name, category, enabled, toggle in MODULES:
        bind.execute(
            sa.text(
                """
                INSERT INTO modules (code, name, category, manifest_version, status)
                VALUES (:code, :name, :category, '1.0.0', 'ACTIVE')
                ON CONFLICT (code) DO UPDATE
                SET name = EXCLUDED.name,
                    category = EXCLUDED.category,
                    updated_at = now()
                """
            ),
            {"code": code, "name": name, "category": category},
        )
        bind.execute(
            sa.text(
                """
                INSERT INTO features
                    (module_id, code, name, capability_type, manifest_version, status)
                SELECT id, code, name, 'MODULE', '1.0.0', 'ACTIVE'
                FROM modules WHERE code = :code
                ON CONFLICT (code) DO UPDATE
                SET name = EXCLUDED.name,
                    updated_at = now()
                """
            ),
            {"code": code, "name": name},
        )
        global_mode = "FORCED_ON" if not toggle else "AVAILABLE"
        bind.execute(
            sa.text(
                """
                INSERT INTO platform_feature_policies
                    (feature_id, global_mode, default_tenant_enabled, allow_tenant_toggle)
                SELECT id, :global_mode, :enabled, :toggle
                FROM features WHERE code = :code
                ON CONFLICT (feature_id) DO NOTHING
                """
            ),
            {
                "code": code,
                "global_mode": global_mode,
                "enabled": enabled,
                "toggle": toggle,
            },
        )

    for code, module_code, action, description, scope_supported in PERMISSIONS:
        resource = code.split(".")[-2] if code.count(".") >= 2 else code.split(".")[0]
        bind.execute(
            sa.text(
                """
                INSERT INTO permissions
                    (code, module_code, feature_code, resource, action, description, scope_supported)
                VALUES
                    (:code, :module_code, :feature_code, :resource, :action, :description, :scope_supported)
                ON CONFLICT (code) DO UPDATE
                SET module_code = EXCLUDED.module_code,
                    feature_code = EXCLUDED.feature_code,
                    resource = EXCLUDED.resource,
                    action = EXCLUDED.action,
                    description = EXCLUDED.description,
                    scope_supported = EXCLUDED.scope_supported,
                    updated_at = now()
                """
            ),
            {
                "code": code,
                "module_code": module_code,
                "feature_code": module_code,
                "resource": resource,
                "action": action,
                "description": description,
                "scope_supported": scope_supported,
            },
        )
        bind.execute(
            sa.text(
                """
                INSERT INTO platform_permission_policies
                    (permission_id, tenant_delegable, platform_default_allowed)
                SELECT id, true, true FROM permissions WHERE code = :code
                ON CONFLICT (permission_id) DO NOTHING
                """
            ),
            {"code": code},
        )

    for code, name, role_type in ROLES:
        bind.execute(
            sa.text(
                """
                INSERT INTO roles (code, name, role_type, is_system, status)
                VALUES (:code, :name, :role_type, true, 'ACTIVE')
                ON CONFLICT (code) DO UPDATE
                SET name = EXCLUDED.name,
                    role_type = EXCLUDED.role_type,
                    updated_at = now()
                """
            ),
            {"code": code, "name": name, "role_type": role_type},
        )

    _grant_codes(
        bind,
        "INSTITUTION_ADMIN",
        [code for code, *_ in PERMISSIONS if not code.startswith("platform.")],
    )
    _grant_codes(
        bind,
        "SCHOOL_ADMIN",
        [code for code, *_ in PERMISSIONS if not code.startswith("platform.")],
    )
    _grant_codes(
        bind,
        "PLATFORM_ADMIN",
        ["configuration.module.manage", "platform.institution.manage", "platform.policy.manage"],
    )
    _grant_codes(
        bind,
        "SUPER_ADMIN",
        ["configuration.module.manage", "platform.institution.manage", "platform.policy.manage"],
    )
    _grant_codes(
        bind,
        "REGISTRAR",
        [
            "students.profile.view",
            "courses.course.view",
            "results.result.review",
            "results.result.generate",
            "transcripts.transcript.generate",
        ],
    )
    _grant_codes(
        bind,
        "EXAMINATION_OFFICER",
        [
            "students.profile.view",
            "examinations.exam.schedule",
            "marks.record.import",
            "marks.record.lock",
            "results.result.review",
        ],
    )
    _grant_codes(
        bind,
        "ACADEMIC_BOARD_SENATE",
        ["results.result.review", "results.result.approve", "results.result.publish"],
    )
    _grant_codes(
        bind,
        "FACULTY_DEAN",
        ["results.result.review", "students.profile.view"],
    )
    _grant_codes(
        bind,
        "HEAD_OF_DEPARTMENT",
        ["results.result.review", "students.profile.view"],
    )
    _grant_codes(
        bind,
        "COURSE_COORDINATOR",
        ["courses.course.view", "assignments.submission.grade", "results.result.review"],
    )
    _grant_codes(
        bind,
        "LECTURER",
        [
            "courses.course.view",
            "assignments.assignment.create",
            "assignments.submission.grade",
            "assessment.marks.import",
        ],
    )
    _grant_codes(
        bind,
        "TEACHER",
        [
            "courses.course.view",
            "assignments.assignment.create",
            "assignments.submission.grade",
            "assessment.marks.import",
        ],
    )
    _grant_codes(
        bind,
        "BURSAR",
        ["finance.access", "finance.payment.view", "finance.payment.create"],
    )
    _grant_codes(bind, "STUDENT", ["students.profile.view"])
    _grant_codes(bind, "PARENT_GUARDIAN", ["students.profile.view"])


def _grant_codes(bind: sa.engine.Connection, role_code: str, permission_codes: list[str]) -> None:
    for permission_code in permission_codes:
        bind.execute(
            sa.text(
                """
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT r.id, p.id
                FROM roles r, permissions p
                WHERE r.code = :role_code AND p.code = :permission_code
                ON CONFLICT (role_id, permission_id) DO NOTHING
                """
            ),
            {"role_code": role_code, "permission_code": permission_code},
        )


def downgrade() -> None:
    op.drop_index("idx_institution_settings_school_id", table_name="institution_settings")
    op.drop_table("institution_settings")

    op.drop_index(
        "idx_authorization_cache_versions_membership_id",
        table_name="authorization_cache_versions",
    )
    op.drop_index(
        "idx_authorization_cache_versions_school_id",
        table_name="authorization_cache_versions",
    )
    op.drop_table("authorization_cache_versions")

    op.drop_index(
        "idx_authorization_audit_logs_created_at",
        table_name="authorization_audit_logs",
    )
    op.drop_index(
        "idx_authorization_audit_logs_actor_id",
        table_name="authorization_audit_logs",
    )
    op.drop_index(
        "idx_authorization_audit_logs_school_id",
        table_name="authorization_audit_logs",
    )
    op.drop_table("authorization_audit_logs")

    op.drop_index(
        "idx_user_resource_scopes_permission_id",
        table_name="user_resource_scopes",
    )
    op.drop_index(
        "idx_user_resource_scopes_membership_id",
        table_name="user_resource_scopes",
    )
    op.drop_table("user_resource_scopes")

    op.drop_index(
        "idx_role_resource_scopes_permission_id",
        table_name="role_resource_scopes",
    )
    op.drop_index("idx_role_resource_scopes_role_id", table_name="role_resource_scopes")
    op.drop_table("role_resource_scopes")

    op.drop_index(
        "idx_user_permission_overrides_membership_id",
        table_name="user_permission_overrides",
    )
    op.drop_table("user_permission_overrides")

    op.drop_index("idx_user_roles_role_id", table_name="user_roles")
    op.drop_index("idx_user_roles_membership_id", table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_index("idx_role_permissions_permission_id", table_name="role_permissions")
    op.drop_index("idx_role_permissions_role_id", table_name="role_permissions")
    op.drop_table("role_permissions")

    op.drop_index("idx_roles_status", table_name="roles")
    op.drop_index("idx_roles_school_id", table_name="roles")
    op.drop_table("roles")

    op.drop_index(
        "idx_tenant_permission_policies_school_id",
        table_name="tenant_permission_policies",
    )
    op.drop_table("tenant_permission_policies")

    op.drop_table("platform_permission_policies")

    op.drop_index("idx_permissions_status", table_name="permissions")
    op.drop_index("idx_permissions_feature_code", table_name="permissions")
    op.drop_index("idx_permissions_module_code", table_name="permissions")
    op.drop_table("permissions")

    op.drop_index(
        "idx_tenant_feature_configs_feature_id",
        table_name="tenant_feature_configs",
    )
    op.drop_index(
        "idx_tenant_feature_configs_school_id",
        table_name="tenant_feature_configs",
    )
    op.drop_table("tenant_feature_configs")

    op.drop_table("platform_feature_policies")

    op.drop_index(
        "idx_feature_dependencies_depends_on_feature_id",
        table_name="feature_dependencies",
    )
    op.drop_index(
        "idx_feature_dependencies_feature_id",
        table_name="feature_dependencies",
    )
    op.drop_table("feature_dependencies")

    op.drop_index("idx_features_status", table_name="features")
    op.drop_index("idx_features_parent_feature_id", table_name="features")
    op.drop_index("idx_features_module_id", table_name="features")
    op.drop_table("features")

    op.drop_index("idx_modules_status", table_name="modules")
    op.drop_table("modules")
