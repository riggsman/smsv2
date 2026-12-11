# EduSphere Master SRS v3 Implementation Plan

**Source:** `srs.md`, consolidated master SRS v3.0 plus appended academic, feature-management, and RBAC specifications  
**Revision:** 2 - incorporates the appended SRS sections discovered at `srs.md:4740-6574`  
**Primary references:** architecture `srs.md:2309`, module/feature configuration `srs.md:2474`, RBAC `srs.md:2654`, academic management `srs.md:2871`, admissions `srs.md:2987`, courses `srs.md:3191`, teacher assignment `srs.md:3296`, student enrolment `srs.md:3372`, UI requirements `srs.md:3798`, database requirements `srs.md:3903`, API requirements `srs.md:4143`, testing `srs.md:4359`, implementation phases `srs.md:4434`, acceptance criteria `srs.md:4595`.  
**Appended references:** university academic workflow `srs.md:4740`, unified academic engine `srs.md:5412`, academic feature configuration `srs.md:5452`, centralized feature management and hierarchical RBAC `srs.md:5672`, formal FMS requirements `srs.md:6493`, formal RBAC requirements `srs.md:6501`, acceptance scenarios `srs.md:6518`, mandatory architecture and ownership `srs.md:6540`.

**Status:** Plan only. This document does not change runtime code.

**Implementation rule:** Extend the existing system additively. Preserve all current routes, models, migrations, authentication, tenant guards, and working frontend flows. New SRS capabilities are added as compatibility layers, new tables, new endpoints, and new screens. Existing code is updated only where required to consume the new capabilities without changing existing behaviour.

---

## 1. Delivery Strategy

The SRS requires dependency-first implementation. The current application already contains parts of Phases 1 through 10 under an older school-management model. The implementation therefore proceeds in two tracks:

1. **Retrofit and compatibility:** add SRS concepts alongside existing concepts without renaming or deleting existing structures.
2. **New capability delivery:** add missing SRS modules, configuration, workflows, and screens.

Each phase must be independently deployable and must leave all existing routes working.

### 1.1 Non-negotiable compatibility rules

- Do not rename `schools` or remove existing `school_id` columns during this programme.
- Treat `schools` as the physical institution table and expose it as "institutions" in new SRS APIs and UI.
- Keep `users.school_id` as the default/legacy membership while adding `institution_memberships`.
- Keep `users.role` as a fallback while adding permission-based RBAC.
- Keep the existing flat `platform_settings` table and endpoints; add the normalized module/feature/settings tables alongside them.
- Keep `classes`, `streams`, `subjects`, `enrollments`, `teacher_assignments`, `timetable`, `student_attendance`, `assessments`, `grades`, `fees`, and `notifications` operational.
- Add new SRS structures as separate tables, linked by nullable foreign keys where required.
- No destructive migration, column rename, table drop, or data deletion.
- Disabling a module or feature must never delete existing records.
- Every new endpoint must enforce tenant isolation and permission checks on the backend.
- Existing frontend routes and response contracts must remain valid.
- New migrations must have working downgrade paths for newly created objects only.

### 1.2 Documented stack decision

The SRS specifies React JavaScript with Vite and explicitly excludes TypeScript/TSX (`srs.md:2379-2400`). The current frontend is Next.js 15.1, React 19, and TypeScript.

**Decision:** retain the current Next.js/TypeScript frontend for this programme to avoid a destabilising rewrite. The implementation follows SRS behaviour, API contracts, data rules, and UI requirements, but does not migrate the frontend runtime or language. This is a recorded deviation requiring product approval if strict SRS compliance is mandatory.

### 1.3 Tenant compatibility model

| SRS concept | Existing implementation | Compatibility approach |
|---|---|---|
| Institution | `schools` | Keep table; expose `/platform/institutions`; add `institution_type_id` and profile fields |
| Institution ID | `school_id` | Keep columns; new tables use `school_id` as the tenant key |
| Institution membership | `users.school_id` | Add `institution_memberships`; legacy value remains fallback |
| Institution type | `schools.section` / class `level` | Add `institution_types`; migrate/backfill by explicit mapping |
| Role | `users.role` string | Add `roles`, `permissions`, assignments; fallback to legacy role |
| Module setting | flat `platform_settings.module_*` | Keep; seed normalized registry from these values on first run |
| Academic group | `classes` + `streams` | Keep; add generic `academic_groups`; link optional |
| Class enrolment | `enrollments` | Keep; add `student_academic_placements` as separate placement history |
| Teacher assignment | `teacher_assignments` | Keep; add offering-based `teacher_course_assignments` |
| Student course enrolment | `university_course_enrollments` | Keep; add generic `student_course_enrolments` |
| Feature mode | flat `platform_settings.module_*` booleans | Keep; add `DISABLED`, `AVAILABLE`, `FORCED_ON` policy modes |
| Permission assignment | `role_permissions` only | Add platform ceilings, tenant delegation, user overrides, resource scopes |
| Assignment/exam/results workflow | assessment, grades, report cards | Add additive assignment, submission, exam, marks, grading, result-approval and transcript structures |

### 1.4 Appended SRS delta

The appended SRS adds three requirement clusters that must be planned in addition to Phases 1-10:

1. **University academic lifecycle** (`srs.md:4740-5411`)
   - Course registration and validation, lecturer assignment, assignment creation/publication/submission/versioning, assessment and examination management.
   - Marks entry, bulk import, draft/submission/correction/audit, configurable grading engine, GPA/CGPA, carry-over, supplementary, repeated courses, exemptions.
   - Course, semester, and cumulative results; approval workflow `DRAFT -> GENERATED -> REVIEWED -> APPROVED -> PUBLISHED -> ARCHIVED`.
   - Controlled result slips, transcripts, semester reports, graduation records, and academic approval chain.
   - Required roles: Student, Lecturer, Course Coordinator, Head of Department, Faculty Dean, Examination Officer, Registrar, Academic Board/Senate, Tenant Administrator, Platform Administrator.

2. **Unified academic management engine** (`srs.md:5412-5671`)
   - One configurable academic engine for secondary and university structures, not separate code paths.
   - Institution-configurable academic features and presets, including grading, promotion, GPA/CGPA, transcripts, examinations, and assignments.
   - Feature availability must be independent of permissions and role creation.
   - Historical academic records remain intact when features are disabled.
   - No `institution_type` branching in CRUD/business logic; institution type selects configurable presets only.
   - Formal academic configuration requirements (`ACF-001` through `ACF-010`).

3. **Centralized feature management and hierarchical RBAC** (`srs.md:5672-6574`)
   - Five authorization levels: platform global, tenant, role creation/permission assignment, role/user authorization, resource-level scope.
   - Feature modes `DISABLED`, `AVAILABLE`, `FORCED_ON`; parent restriction cascades.
   - Feature availability formula `F = G ∧ T ∧ D ∧ E`; permission formula `P = F ∧ C ∧ R ∧ U ∧ S`; default deny.
   - Platform permission ceilings, tenant delegation limits, explicit user allow/deny overrides, multiple roles, resource scopes, and permission cache/version invalidation.
   - Module manifests self-register features, permissions, dependencies, metadata, and navigation.
   - Centralized authorization engine in EduSphere Core; frontend receives an authorization/navigation payload.
   - Formal feature-management (`FMS-001` to `FMS-008`) and RBAC requirements.

**Planning impact:** Phase 2 must be expanded into the authoritative authorization/feature engine. Phase 3 must become the unified academic configuration layer. Phase 7 must add registration eligibility. Phase 8 must add assignment, examination, marks, grading, results, and approval workflows. Phase 10 must add transcripts, academic reports, and report lifecycle. Test and acceptance sections must include the appended scenarios.

---

## 2. Current State Baseline

### 2.1 Implemented and working

- JWT authentication, Argon2 password hashing, account status checks, refresh/logout, password reset.
- Platform and tenant user separation.
- Tenant context guard rejects platform users from tenant data.
- Institution/school management, activation, deactivation, deletion.
- User accounts and legacy role checks.
- Academic structure: classes, streams, classrooms, subjects, stream assignments.
- Teachers, teacher assignments, form masters.
- Students, parents/guardians via `parents` and `parent_links`, admission wizard, class/stream enrolment.
- Attendance, timetable, assessments, grades, remark rules, report cards.
- Fees, invoices, cash and MoMo payments, receipts, promotion.
- Notifications: settings, templates, send, logs; Socket.IO.
- Parent portal, university course enrolments, reports, audit logs.
- Platform settings UI and API with 42 flat settings.
- Platform/tenant navigation separation.

### 2.2 Major SRS gaps

- No institution types table.
- No multi-institution membership model.
- No permission catalogue, custom roles, role permissions, membership role assignments, or permission scopes.
- No normalized module registry, feature registry, feature hierarchy, dependencies, platform feature policies, institution feature activation, or institution settings.
- No `DISABLED` / `AVAILABLE` / `FORCED_ON` feature modes, parent-restriction cascade, platform permission ceiling, tenant delegation policy, explicit user override, multiple-role combination, resource scope, or authorization cache/version invalidation.
- No backend enforcement of module/feature availability or centralized authorization configuration endpoint.
- No dynamic navigation generated from modules, features, permissions, and scope.
- No module manifest system for self-registering features, permissions, dependencies, metadata, and navigation.
- No generic academic years, periods, faculties, departments, programmes, levels, specialisations, trade areas, groups, or placements.
- No independent staff records.
- No admission application entity or approval workflow.
- No course catalogue, course offerings, offering groups, offering lifecycle, or prerequisites.
- No offering-based teacher assignment, configurable approval, primary-teacher rule, or assignment history.
- No offering-group student enrolment workflow, approval, transfer history, duplicate prevention, prerequisite validation, or credit-limit rules.
- No configurable academic feature presets, unified secondary/university academic engine, or academic policy configuration.
- No assignment management, assignment publication, student submission, submission versioning, grading, or feedback workflow.
- No examination scheduling, examination attendance, marks entry/import, draft/submission/correction/audit workflow, or grade moderation.
- No independent grading engine for scales, GPA/CGPA, carry-over, supplementary/repeated courses, exemptions, or programme rules.
- No result generation, review, approval chain, publication, archival, result slips, transcripts, semester reports, or graduation records.
- No offering-linked timetable sessions, attendance sessions, assessments, or results.
- No document metadata/private storage integration.
- No transactional outbox or Celery worker.
- No platform-level reports or production-readiness controls.
- UI only covers a subset of the 12 platform and 17 institution areas required by `srs.md:3798-3898`.

### 2.3 Phase status summary

| SRS phase | Current status | Plan outcome |
|---|---|---|
| Phase 1 - Platform foundation | Partial | Add institution types, memberships, institution profile compatibility |
| Phase 2 - RBAC and configuration | Missing | Add feature hierarchy/modes, platform ceilings, tenant delegation, user overrides, scopes, effective access, manifest registry, configuration UIs |
| Phase 3 - Academic foundation | Partial | Add generic academic structure, placements, unified academic engine, feature presets |
| Phase 4 - Students, staff, admissions | Partial | Add applications, staff, guardians, conversion and placement workflows |
| Phase 5 - Courses and delivery | Partial | Add catalogue, offerings, groups, prerequisites, lifecycle |
| Phase 6 - Teacher assignments | Partial | Add offering assignments, approval, primary rule, history |
| Phase 7 - Student course enrolment | Partial | Add offering-group enrolment, validation, approval, transfers, history |
| Phase 8 - Operational modules | Partial | Add timetable, attendance, assignments/submissions, exams, marks, grading, results, approval |
| Phase 9 - Finance and shared services | Partial | Add normalized finance, documents, outbox, delivery tracking |
| Phase 10 - Reporting and readiness | Partial | Add transcripts, academic reports, platform reports, exports, readiness |

---

## 3. Shared Architecture Changes

These changes are introduced in Phase 1 and Phase 2 and reused by all later phases.

### 3.1 Backend layering

For each new domain:

```text
backend/app/db/models/<domain>.py       SQLAlchemy models
backend/app/schemas/<domain>/           Request/response schemas
backend/app/modules/<domain>/router.py  FastAPI routes
backend/app/modules/<domain>/service.py Business rules and tenant validation
backend/app/core/<concern>.py           Shared authorization/configuration helpers
```

Rules:

- Routers stay thin: validation, dependency injection, response mapping.
- Services own business rules, dependency checks, tenant checks, and audit writes.
- Every tenant-owned query filters by resolved `school_id`.
- Every write validates cross-tenant references.
- New endpoints return consistent `{ items, total, page, limit }` list envelopes where relevant.
- New errors use meaningful HTTP status codes and stable messages.

### 3.2 Authorization pipeline

Implement a reusable dependency chain matching `srs.md:4229-4243`:

1. `get_current_user` - authentication and account status.
2. `resolve_membership` - active institution membership; legacy `users.school_id` fallback.
3. `get_tenant_context` - resolved tenant.
4. `require_feature(feature_code)` - `F = G ∧ T ∧ D ∧ E`, including parent cascade and dependencies.
5. `require_permission(permission_code)` - `P = F ∧ C ∧ R ∧ U ∧ S`: platform ceiling, role grants, user overrides, and scope.
6. `apply_record_scope` - tenant, faculty, department, programme, class, course, assigned records, linked records, own records.
7. Service-level business and state validation.
8. Audit sensitive reads/writes where required.

Default-deny applies to all new SRS endpoints. Existing endpoints keep their current guards until they are migrated in a later phase. The same access service must be called from API routes, background jobs, imports, exports, and any future mobile/API clients. Frontend visibility is never treated as authorization.

### 3.3 Audit and configuration versioning

Add a configuration audit service in Phase 2. Every module, feature, role, permission, membership, and setting change records:

- Actor user ID.
- Institution ID where applicable.
- Entity type and entity ID.
- Action.
- Previous value JSON.
- New value JSON.
- Reason where required.
- Timestamp and request metadata.

The existing `AuditLog` remains for legacy audit. New configuration audit records are additive.

Authorization-affecting writes also bump `authorization_cache_versions` so clients and server caches refresh. Result, mark, transcript, and publication changes use append-only version/audit records and never mutate official history in place.

### 3.4 Seed and backfill

Create an idempotent seed service:

```text
backend/app/modules/platform_config/seed.py
```

It ensures:

- Four institution types: `PRIMARY`, `SECONDARY`, `TECHNICAL_VOCATIONAL`, `HIGHER_EDUCATION`.
- Module manifests matching implemented capabilities.
- Feature hierarchy for every module, including parent links.
- Feature dependencies and default platform modes.
- Permission catalogue entries from manifests.
- Platform permission ceilings and tenant delegation defaults.
- Platform system roles and default institution roles per existing/new school.
- `tenant_feature_configs` derived from legacy `platform_settings.module_*` values.
- Academic feature presets and default academic policies.
- Default institution settings.

Seeding runs on application startup in a best-effort block and is safe to run repeatedly. It must not fail application startup if the database is temporarily unavailable.

### 3.5 Frontend integration

- Add typed API helpers under `frontend/lib/api/`.
- Keep existing static navigation as fallback.
- Add a server-driven authorization hook that calls `/api/v1/auth/authorization`; the payload supplies modules, features, permissions, scopes, navigation, and version.
- Keep `/api/v1/institution/navigation` and `/api/v1/platform/navigation` for compatibility, but do not duplicate policy.
- Refresh the payload on login, tenant switch, authorization version change, and socket notification.
- Gate route rendering and action buttons from the payload, while relying on backend enforcement.
- New configuration screens follow the existing platform configuration page language and component patterns.
- Include loading, empty, error, disabled, locked, forced-on, parent-disabled, dependency-warning, and denial-reason states.
- Maintain FR/EN labels where the current page already does so.
- Preserve all existing pages and routes.

---

## 4. Phase 1 - Platform Foundation

**SRS exit condition:** Users authenticate and access only institutions for which they have valid membership (`srs.md:4438-4453`).

### 4.1 Backend steps

1. Add `InstitutionType` model.
   - Fields: `id`, `code` unique, `name`, `description`, `status`, `created_at`, `updated_at`.
   - Seed four institution types.
2. Extend `School` additively.
   - Add nullable `institution_type_id` FK to `institution_types`.
   - Add optional profile fields required by SRS: `code`, `email`, `address`, `motto`, `language`, `timezone`.
   - Backfill `institution_type_id` from existing `section`/class-level heuristics; leave null where ambiguous.
   - Keep existing `section`, `status`, and all current columns.
3. Add `InstitutionMembership`.
   - Fields: `id`, `school_id`, `user_id`, `status`, `is_primary`, `created_at`, `updated_at`.
   - Unique constraint on `(school_id, user_id)`.
   - Relationship to user and school.
   - Backfill one `ACTIVE`, `is_primary=true` membership for every existing tenant user with `school_id`.
4. Update authentication response and `/auth/me`.
   - Include memberships and active/default institution.
   - Keep existing `schoolId` field for frontend compatibility.
5. Add institution profile endpoints.
   - `GET /api/v1/platform/institutions` alias to school listing.
   - `GET /api/v1/platform/institutions/{id}`.
   - `PATCH /api/v1/platform/institutions/{id}`.
   - `GET /api/v1/institution/profile`.
   - `PATCH /api/v1/institution/profile`.
6. Add membership endpoints.
   - `GET /api/v1/institution/memberships`.
   - `POST /api/v1/institution/memberships`.
   - `PATCH /api/v1/institution/memberships/{id}`.
   - `DELETE /api/v1/institution/memberships/{id}` using soft deactivation.
7. Resolve tenant context from active membership when present; fall back to `users.school_id`.
8. Ensure platform users still cannot access tenant endpoints.
9. Seed default institution roles lazily or during school creation (full role data delivered in Phase 2).
10. Add migration tests:
    - Existing school rows unchanged.
    - Existing users receive one primary membership.
    - New membership cannot cross tenant boundaries.
    - Suspended institution blocks ordinary access.

### 4.2 Frontend steps

1. Add platform "Institution Types" page at `/platform/institution-types`.
   - List, create, edit, activate/deactivate.
2. Extend platform school/institution page.
   - Institution type selector.
   - Profile fields.
   - Membership count and status.
3. Add institution profile page at `/institution/profile`.
4. Add membership management page at `/institution/memberships`.
   - List users, membership status, primary flag.
   - Add existing user to institution.
   - Deactivate membership.
5. Add "Institution Types" and "Memberships" to the relevant navigation groups.
6. Keep current `/platform/schools` route working; label it "Institutions" where appropriate.
7. Add tests for institution type selection and membership assignment.

### 4.3 Acceptance criteria

- Existing tenants can still log in.
- A user can belong to more than one institution.
- Tenant context resolves from an active membership.
- A user cannot access an institution without membership unless legacy fallback is the only available path.
- Platform administrators can create and manage institution types.
- Suspended institutions prevent ordinary access without deleting data.

---

## 5. Phase 2 - RBAC and Configuration Engine

**SRS exit condition:** Platform and institution administrators can configure capabilities, and the backend enforces centralized feature availability, platform ceilings, tenant delegation, role grants, user overrides, resource scopes, and default-deny authorization (`srs.md:4455-4474`, `srs.md:5672-6574`).

This phase is the foundation for all later authorization and navigation work.

### 5.1 Backend data model

Add the following tables:

Use the SRS canonical registry names. Keep existing `platform_settings` as a compatibility layer; do not rename or remove it.

| Table | Key fields | Constraints |
|---|---|---|
| `modules` | `id`, `code`, `name`, `description`, `category`, `manifest_version`, `navigation_metadata`, `status` | Unique `code` |
| `features` | `id`, `module_id`, `parent_feature_id` nullable, `code`, `name`, `description`, `capability_type` (`MODULE`/`SUBMODULE`/`FEATURE`), `manifest_version`, `configuration_metadata`, `status` | Unique `code`; FK module; self-parent rejected |
| `feature_dependencies` | `id`, `feature_id`, `depends_on_feature_id`, `dependency_type` | Unique pair; self-dependency rejected |
| `platform_feature_policies` | `id`, `feature_id`, `global_mode` (`DISABLED`/`AVAILABLE`/`FORCED_ON`), `default_tenant_enabled`, `allow_tenant_toggle`, `restriction_reason`, `version`, `updated_by`, `updated_at` | One policy per feature |
| `tenant_feature_configs` | `id`, `school_id`, `feature_id`, `enabled`, `configured_by`, `updated_at` | Unique `(school_id, feature_id)` |
| `permissions` | `id`, `code`, `module_code`, `feature_code`, `resource`, `action`, `description`, `scope_supported`, `is_custom`, `status` | Unique `code` in `module.submodule.action` format |
| `platform_permission_policies` | `id`, `permission_id`, `tenant_delegable`, `platform_default_allowed`, `restriction_reason`, `updated_by`, `updated_at` | Unique `(permission_id)`; platform ceiling |
| `tenant_permission_policies` | `id`, `school_id`, `permission_id`, `delegable`, `restriction_reason`, `updated_by`, `updated_at` | Unique `(school_id, permission_id)`; cannot exceed platform ceiling |
| `roles` | `id`, `school_id` nullable, `code`, `name`, `description`, `role_type`, `is_system`, `status` | Unique `code`; platform roles have null school |
| `role_permissions` | `id`, `role_id`, `permission_id` | Unique `(role_id, permission_id)` |
| `user_roles` | `id`, `membership_id`, `role_id` | Unique `(membership_id, role_id)`; multiple roles allowed |
| `user_permission_overrides` | `id`, `membership_id`, `permission_id`, `effect` (`ALLOW`/`DENY`), `reason`, `expires_at` nullable, `created_by` | Unique `(membership_id, permission_id)`; `DENY` wins |
| `role_resource_scopes` | `id`, `role_id`, `permission_id` nullable, `scope_type`, `scope_id` | Validate tenant and referenced resource |
| `user_resource_scopes` | `id`, `membership_id`, `permission_id` nullable, `scope_type`, `scope_id` | Validate tenant and referenced resource |
| `authorization_audit_logs` | `id`, `school_id` nullable, `actor_id`, `action`, `entity_type`, `entity_id`, `previous_value`, `new_value`, `reason`, `created_at` | Append-only through app |
| `authorization_cache_versions` | `id`, `school_id` nullable, `membership_id` nullable, `version`, `invalidated_at`, `reason` | Used by authorization payload sync |
| `institution_settings` | `id`, `school_id`, `key`, `value`, `updated_by`, `updated_at` | Unique `(school_id, key)`; non-authorization settings |

Design rules:

- The SRS contains both `modules`/`features` and `module_definitions`/`feature_definitions` wording. Use the canonical names above and do not create duplicate registries.
- A module manifest declares module code, features, parent feature, permissions, dependencies, metadata, and navigation. Registration is idempotent and versioned.
- A feature belongs to exactly one module; hierarchy is represented by `parent_feature_id`.
- `FORCED_ON` at platform level overrides tenant disable. `DISABLED` at platform level hides and blocks the feature. `AVAILABLE` allows tenant decision subject to dependencies.
- Tenants can toggle only `AVAILABLE` features with `allow_tenant_toggle=true`.
- A child feature cannot be enabled when its parent is disabled.
- Platform permission policy is the ceiling. Tenant policy and roles can restrict further but cannot expand beyond it.
- Explicit user `DENY` overrides role grants. User `ALLOW` can add a permission only when both platform and tenant allow it.
- Multiple roles combine by union of grants, then user overrides, then scope checks.
- Resource scopes include `TENANT`, `FACULTY`, `DEPARTMENT`, `CLASS`, `COURSE`, `SELF`, `LINKED`, `ASSIGNED`.
- Feature availability and permissions are independent. A feature can be available while its actions are denied; a permission cannot grant access to a globally disabled feature.

### 5.2 Module registry seed

Seed module codes that map to existing and planned capabilities:

```text
dashboard
admissions
academic_management
students
staff
courses
course_registration
teacher_management
student_enrolment
timetable
attendance
assignments
assessment
examinations
marks_management
grading
results
result_approval
transcripts
finance
library
inventory
documents
notifications
reporting
communication
administration
platform_administration
```

For each module set:

- `global_mode="AVAILABLE"` for currently implemented modules.
- `default_tenant_enabled=true` for currently used modules.
- `allow_tenant_toggle=true` except core administration, platform controls, and `FORCED_ON` foundation modules.
- Register each module through a manifest that declares its features, permissions, dependencies, metadata, and navigation.
- `library`, `inventory`, and `transcripts` may be `AVAILABLE` but disabled by default until configured.
- Core authorization, tenant administration, and audit modules should be `FORCED_ON` so tenants cannot lock themselves out.
- The registry must be idempotent: re-running seeds/upserts updates metadata and versions without overwriting tenant configuration.

### 5.3 Feature registry seed

Seed features by module. At minimum:

- Students: registration, profile, promotion, transfer, guardian management, document verification, portal, status management.
- Academic Management: year, period, class, stream, programme, placement, progression, academic feature presets, grading policy, promotion policy, transcript policy.
- Courses: catalogue, offering creation, offering groups, prerequisites, teacher assignment, teacher assignment approval, student course registration, registration validation, credit limits, enrolment approval.
- Timetable: settings, generation, publish, offering sessions.
- Attendance: student attendance, teacher attendance, offering sessions, examination attendance, analysis.
- Assignments: create, publish, approve, student submission, version history, grading, feedback, deadlines, late policy.
- Assessment: assessment components, types, weights, rubrics, marks, moderation.
- Examinations: exam setup, scheduling, rooms, invigilation, attendance, eligibility, results entry.
- Marks Management: manual entry, bulk import, draft, submit, correction, audit, lock, moderation.
- Grading: configurable scales, grade points, GPA, CGPA, pass/fail, minimum exam rule, carry-over, supplementary, repeated courses, exemptions.
- Results: course results, semester results, cumulative results, generation, review, approval, publication, archival, result slips.
- Result Approval: department, faculty, examination office, senate workflow, comments, rejection, resubmission.
- Transcripts: transcript generation, verification, controlled download, graduation records, semester reports.
- Finance: fee structures, invoices, payments, receipts, reversals, student statements.
- Library: catalogue, lending, returns, fines.
- Inventory: stock, requisitions, issuance, returns.
- Documents: upload, verification, access control.
- Notifications: templates, settings, send, delivery logs.
- Reporting: institution reports, academic reports, platform reports, exports.
- Administration: users, roles, permissions, configuration, audit, authorization overrides, scope assignment.
- Platform Administration: institutions, institution types, module registry, feature policies, permission ceilings, platform reports, audit.

### 5.4 Permission catalogue seed

Use `module.submodule.action`. Generate permissions from module manifests and registered resources/actions. Finance is controlled at module level with independent CRUD permissions; it must not be inferred from the Bursar role.

Examples:

```text
students.profile.view
students.profile.create
students.profile.update
students.profile.delete
students.placement.view
students.placement.create
students.placement.approve
academics.year.manage
academics.group.manage
courses.course.view
courses.offering.create
courses.registration.validate
courses.registration.approve
courses.teacher_assignment.approve
courses.enrolment.approve
assignments.assignment.create
assignments.assignment.publish
assignments.submission.grade
assessment.marks.import
examinations.exam.schedule
results.result.generate
results.result.review
results.result.approve
results.result.publish
transcripts.transcript.generate
finance.access
finance.payment.view
finance.payment.create
administration.role.manage
administration.authorization.override
configuration.module.manage
```

Actions per resource: `view`, `create`, `update`, `delete`, `approve`, `reject`, `publish`, `archive`, `import`, `export`, `manage`, and domain-specific actions where required. Custom actions must be registered by the owning module and approved by platform policy.

Seed system roles for both secondary and higher-education workflows:

```text
STUDENT
PARENT_GUARDIAN
LECTURER
COURSE_COORDINATOR
HEAD_OF_DEPARTMENT
FACULTY_DEAN
EXAMINATION_OFFICER
REGISTRAR
ACADEMIC_BOARD_SENATE
BURSAR
INSTITUTION_ADMIN
PLATFORM_ADMIN
```

Role seed rules:

- Student permissions include `SELF` scope and only published results/own assignments.
- Lecturer permissions include `ASSIGNED` offerings and their students; no unassigned class access.
- Course Coordinator adds moderation and course-scoped report access.
- Head of Department and Faculty Dean add department/faculty review permissions.
- Examination Officer adds marks lock, result review, and exam management permissions.
- Registrar adds transcript, academic record, and graduation permissions.
- Academic Board/Senate adds final result approval/publication permissions.
- Bursar adds finance permissions only when Finance is available and the platform allows them; update/delete remain separate.
- Institution Admin manages tenant configuration but is still bounded by platform ceilings.
- Platform Admin manages global policy and aggregates; no implicit tenant record access.

### 5.5 Effective access engine

Create a shared service:

```text
backend/app/modules/access/service.py
```

Implement the SRS formulas explicitly:

```text
Feature availability: F = G AND T AND D AND E
  G = platform global mode is not DISABLED (FORCED_ON forces enabled)
  T = tenant feature enabled
  D = dependencies and parent features available
  E = entitlement/edition applies, when present

Permission: P = F AND C AND R AND U AND S
  F = feature available
  C = platform permission ceiling
  R = tenant/role permission grant
  U = user override (DENY wins over any grant)
  S = resource-scope check
```

Authorization decision order:

1. Resolve tenant and active membership; reject platform users from tenant operations.
2. Resolve module/feature hierarchy and platform global mode.
3. Evaluate parent feature and dependency availability.
4. Evaluate tenant feature activation.
5. Resolve platform permission ceiling and tenant delegation policy.
6. Union permissions from all assigned roles.
7. Apply explicit user overrides; a `DENY` always wins; an `ALLOW` cannot exceed platform or tenant ceilings.
8. Validate resource scope (`TENANT`, `FACULTY`, `DEPARTMENT`, `CLASS`, `COURSE`, `SELF`, `LINKED`, `ASSIGNED`).
9. Deny by default.

Return a structured result:

```json
{
  "user_id": 1,
  "school_id": 1,
  "membership_id": 1,
  "authorization_version": 27,
  "roles": ["INSTITUTION_ADMIN", "EXAMINATION_OFFICER"],
  "modules": ["dashboard", "students", "results"],
  "features": ["students.profile", "results.publication"],
  "permissions": {
    "students.profile.view": {"allowed": true, "scopes": ["TENANT"]},
    "results.result.publish": {"allowed": false, "reason": "PLATFORM_CEILING"}
  },
  "navigation": []
}
```

Add dependencies `require_permission(code, scope=None)` and `require_feature(code)` for new endpoints. Legacy endpoints continue to use `require_roles` until migrated. Keep the legacy role fallback for users without memberships during the compatibility period.

Expose the payload through a versioned endpoint so the frontend can render navigation and actions without duplicating policy:

```text
GET /api/v1/auth/authorization
POST /api/v1/platform/authorization/cache/invalidate
POST /api/v1/institution/authorization/cache/invalidate
```

Invalidate the authorization version on role, permission, feature, membership, override, scope, and tenant-configuration changes. Include the version in the payload; clients refresh when it changes. Audit every authorization-affecting write.

### 5.6 Dependency and restriction validation

Module and feature activation must:

- Detect all dependants before disable.
- Return an impact preview.
- Reject an invalid disable.
- Preserve data when disabled.
- Refuse institution activation when platform forbids it.
- Refuse activation when dependencies are unavailable.
- Refuse child activation when the parent feature is disabled.
- Reject tenant policy that exceeds platform permission ceiling.
- Reject role grants for permissions not allowed by tenant policy.
- Reject user `ALLOW` overrides above the platform/tenant ceiling.
- Allow user `DENY` overrides to reduce access.
- Report whether a permission is blocked by feature mode, platform ceiling, tenant policy, role grant, user deny, or scope.

### 5.7 Backend endpoints

Platform:

```text
GET    /api/v1/platform/institution-types
POST   /api/v1/platform/institution-types
PATCH  /api/v1/platform/institution-types/{id}

GET    /api/v1/platform/modules
GET    /api/v1/platform/modules/{id}
PATCH  /api/v1/platform/modules/{id}
GET    /api/v1/platform/modules/{id}/impact

GET    /api/v1/platform/features
GET    /api/v1/platform/features/{id}
PATCH  /api/v1/platform/features/{id}
GET    /api/v1/platform/features/{id}/policy
PUT    /api/v1/platform/features/{id}/policy

POST   /api/v1/platform/modules/register
GET    /api/v1/platform/module-dependencies
POST   /api/v1/platform/module-dependencies
DELETE /api/v1/platform/module-dependencies/{id}

GET    /api/v1/platform/feature-dependencies
POST   /api/v1/platform/feature-dependencies
DELETE /api/v1/platform/feature-dependencies/{id}

GET    /api/v1/platform/permissions
POST   /api/v1/platform/permissions
PATCH  /api/v1/platform/permissions/{id}
GET    /api/v1/platform/permissions/{id}/policy
PUT    /api/v1/platform/permissions/{id}/policy

GET    /api/v1/platform/roles
POST   /api/v1/platform/roles
PATCH  /api/v1/platform/roles/{id}
GET    /api/v1/platform/roles/{id}/permissions
PUT    /api/v1/platform/roles/{id}/permissions

GET    /api/v1/platform/memberships/{id}/authorization
PUT    /api/v1/platform/memberships/{id}/overrides
GET    /api/v1/platform/memberships/{id}/scopes
PUT    /api/v1/platform/memberships/{id}/scopes

GET    /api/v1/platform/configuration/summary
GET    /api/v1/platform/navigation
POST   /api/v1/platform/authorization/cache/invalidate
```

Institution:

```text
GET    /api/v1/institution/modules
PUT    /api/v1/institution/modules/{module_id}
GET    /api/v1/institution/features
PUT    /api/v1/institution/features/{feature_id}
PUT    /api/v1/institution/features/{feature_id}/config

GET    /api/v1/institution/settings
PUT    /api/v1/institution/settings

GET    /api/v1/institution/roles
POST   /api/v1/institution/roles
PATCH  /api/v1/institution/roles/{id}
POST   /api/v1/institution/roles/{id}/duplicate
DELETE /api/v1/institution/roles/{id}
GET    /api/v1/institution/roles/{id}/permissions
PUT    /api/v1/institution/roles/{id}/permissions
GET    /api/v1/institution/roles/{id}/scopes
PUT    /api/v1/institution/roles/{id}/scopes

GET    /api/v1/institution/permissions
GET    /api/v1/institution/permissions/effective
GET    /api/v1/institution/permissions/{id}/policy
PUT    /api/v1/institution/permissions/{id}/policy

GET    /api/v1/institution/memberships
GET    /api/v1/institution/memberships/{id}/authorization
PUT    /api/v1/institution/memberships/{id}/roles
PUT    /api/v1/institution/memberships/{id}/overrides
GET    /api/v1/institution/memberships/{id}/scopes
PUT    /api/v1/institution/memberships/{id}/scopes

GET    /api/v1/institution/effective-access
GET    /api/v1/institution/authorization
POST   /api/v1/institution/authorization/cache/invalidate
GET    /api/v1/institution/navigation
GET    /api/v1/auth/authorization
```

All routes require authentication. Platform routes require platform administrator authority. Institution routes require tenant membership and the relevant management permission.

### 5.8 Backend audit and validation

- Audit every configuration, role, override, scope, and policy change.
- Reject unknown permission codes and unregistered custom actions.
- Reject permission assignment for unavailable modules/features.
- Reject cross-tenant role, membership, scope, or dependency references.
- Reject institution overrides of platform restrictions and permission ceilings.
- Reject role grants above tenant policy.
- Reject user `ALLOW` overrides above the effective ceiling.
- Allow user `DENY` overrides and record them.
- Reject dependency cycles and parent/child cycles.
- Prevent role deletion from orphaning memberships; require reassignment or archive.
- Preserve existing `platform_settings` endpoints and data.
- Invalidate authorization cache/version after every authorization-affecting write.
- Provide reason codes for denials so UI can explain blocked actions.
- Never delete academic history when a feature is disabled.

### 5.9 Frontend steps

Platform configuration center:

1. Extend `/platform/configuration` with tabs or sections for:
   - Overview and summary.
   - Module registry and manifests.
   - Feature hierarchy.
   - Feature policies and modes.
   - Dependencies.
   - System-wide activation.
   - Permission catalogue.
   - Platform permission ceilings.
   - Platform roles.
   - Global settings (existing).
2. Add `/platform/modules`.
   - Module cards/table: name, code, description, manifest version, global mode, tenant defaults, toggle policy, dependencies, dependants, institutions using, last update.
   - Manifest registration/version view and impact preview before disabling.
3. Add `/platform/features`.
   - Tree/table with parent-child hierarchy.
   - Filter by module, mode, default tenant state, toggle policy.
   - Mode control: disabled, available, forced on.
   - Reason/restriction field and cascade preview.
4. Add `/platform/dependencies`.
   - Module dependency graph/table.
   - Feature parent/child and dependency graph.
5. Add `/platform/permissions`.
   - Catalogue grouped by module/submodule/action.
   - Platform ceiling editor: tenant-delegable, default allowed, restriction reason.
   - Custom action approval.
6. Add `/platform/roles`.
   - Role list, create/edit, permission matrix, scope preview.
7. Add `/platform/authorization` inspector.
   - Select institution/membership and show effective modules, features, grants, denies, ceilings, scopes, and denial reasons.
8. Add `/platform/audit/configuration` or extend existing audit page with authorization events.
9. Keep existing flat global settings functional.

Institution configuration center:

1. Add `/institution/configuration`.
2. Add `/institution/modules`.
   - Available, enabled, disabled, locked by platform, forced on, dependency warnings.
   - Disable impact preview.
3. Add `/institution/features`.
   - Feature tree with available, enabled, disabled, inherited restrictions, forced-on, and parent-disabled states.
   - Explain exactly why a feature cannot be enabled.
4. Add `/institution/roles`.
   - Role list, custom role creation, duplication, archive, permission matrix, resource-scope assignment.
5. Add `/institution/permissions`.
   - Effective permission view for roles and memberships.
   - Tenant delegation policy editor constrained by platform ceilings.
6. Add `/institution/members`.
   - Assign multiple roles, view effective authorization, add allow/deny overrides with reason and optional expiry, assign resource scopes.
7. Add `/institution/settings`.
8. Add `/institution/access` for effective access inspection and denial explanation.
9. Replace static tenant navigation with server-driven navigation from `/auth/authorization`, retaining the static list as fallback while loading or on error.
10. Do not show controls for platform-prohibited capabilities; show read-only locked state with reason.
11. Refresh the authorization payload when its version changes, including after role/config changes and socket events.
12. Add responsive layouts for tables, trees, and matrices.

Shared UI requirements:

- Status badges: available, enabled, disabled, restricted, locked, forced on, parent disabled, deprecated.
- Dependency warning panel and denial reason panel.
- Sticky save/discard bar for unsaved changes.
- Confirmation dialog for disable operations.
- Search and module/category filters.
- Empty, loading, error, and unauthorized states.
- Bilingual labels consistent with existing configuration page.

### 5.10 Acceptance criteria

- Platform administrators can set module/feature modes to disabled, available, or forced on.
- Institution administrators can enable/disable only permitted capabilities.
- Platform restrictions override institution settings; forced-on features cannot be disabled by tenants.
- Disabling a dependency or parent feature is rejected with an impact explanation.
- Child features remain unavailable while the parent is disabled.
- Existing data remains when a capability is disabled and is visible again when re-enabled.
- Permission matrix is generated from manifests/catalogue, not a fixed frontend list.
- Platform permission ceilings prevent tenants from granting over-broad permissions.
- Multiple roles combine without escalating beyond the ceiling.
- Explicit user `DENY` overrides role grants; explicit `ALLOW` cannot exceed the ceiling.
- Resource scopes restrict records correctly (faculty, department, class, course, self, linked, assigned).
- Backend default-denies protected operations and returns an explainable denial reason.
- Navigation and actions come from the versioned authorization payload and refresh when it changes.
- Disabling finance removes access for all roles while preserving financial history and data.
- Bursar role cannot update or delete payments after finance is disabled; platform cannot grant that bypass.
- Students cannot read private records through action permissions; row/resource scope is enforced.
- All configuration and authorization changes are audited.
- Acceptance scenarios at `srs.md:6518-6540` pass.

---

## 6. Phase 3 - Academic Foundation

**SRS exit condition:** All four institution types configure academic structures and academic features without hardcoded institution-specific logic (`srs.md:4476-4491`, `srs.md:5412-5671`).

### 6.1 Backend steps

Add generic academic tables:

| Table | Key fields |
|---|---|
| `academic_years` | `id`, `school_id`, `name`, `start_date`, `end_date`, `status`, `is_current` |
| `academic_periods` | `id`, `school_id`, `academic_year_id`, `name`, `period_type`, `start_date`, `end_date`, `sequence` |
| `academic_faculties` | `id`, `school_id`, `name`, `code`, `status` |
| `academic_departments` | `id`, `school_id`, `faculty_id` nullable, `name`, `code`, `status` |
| `academic_programmes` | `id`, `school_id`, `department_id` nullable, `name`, `code`, `level_id` nullable, `status` |
| `academic_levels` | `id`, `school_id`, `name`, `code`, `sequence`, `status` |
| `academic_specialisations` | `id`, `school_id`, `programme_id` nullable, `name`, `code`, `status` |
| `academic_trade_areas` | `id`, `school_id`, `name`, `code`, `status` |
| `academic_groups` | `id`, `school_id`, `academic_year_id`, `parent_group_id` nullable, `level_id` nullable, `programme_id` nullable, `specialisation_id` nullable, `trade_area_id` nullable, `name`, `code`, `group_type`, `capacity`, `status` |
| `student_academic_placements` | `id`, `school_id`, `student_id`, `academic_group_id`, `academic_year_id`, `start_date`, `end_date` nullable, `status`, `reason` |

Requirements:

- All tables are tenant-owned.
- Year and period names unique within institution.
- Group codes unique within institution and academic year.
- Parent group must belong to same institution.
- Placement must reference a student and group in the same institution.
- Placement history is preserved; no blanket one-placement-per-student rule.
- Academic progression rules configurable per institution where implemented.
- Add optional compatibility links:
  - `academic_groups.legacy_class_id` nullable.
  - `academic_groups.legacy_stream_id` nullable.
  - This permits future mapping without altering existing class/stream flows.

### 6.2 Backend endpoints

```text
GET/POST/PATCH/DELETE /api/v1/academics/years
GET/POST/PATCH/DELETE /api/v1/academics/periods
GET/POST/PATCH/DELETE /api/v1/academics/faculties
GET/POST/PATCH/DELETE /api/v1/academics/departments
GET/POST/PATCH/DELETE /api/v1/academics/programmes
GET/POST/PATCH/DELETE /api/v1/academics/levels
GET/POST/PATCH/DELETE /api/v1/academics/specialisations
GET/POST/PATCH/DELETE /api/v1/academics/trade-areas
GET/POST/PATCH/DELETE /api/v1/academics/groups
GET/POST/PATCH/DELETE /api/v1/academics/placements
```

Use `/api/v1/academics` alongside existing assessment routes; paths do not collide.

Authorization:

- View: institution members with academic view permission.
- Manage: institution administrator/registrar with academic management permission.
- Placement approval: separate permission.

### 6.3 Frontend steps

1. Add `/institution/academic` configuration center.
2. Add tabs/sections:
   - Academic years and periods.
   - Levels.
   - Faculties and departments.
   - Programmes and specialisations.
   - Trade areas.
   - Academic groups with parent/child hierarchy.
   - Student placements.
3. Add institution-type-aware field visibility:
   - Primary: levels/classes/streams-style groups.
   - Secondary: forms/streams-style groups.
   - Technical: trade areas and technical groups.
   - Higher: faculties, departments, programmes, levels, cohorts.
4. Add placement history table with current and past placements.
5. Add friendly validation for duplicate codes and cross-structure mismatches.
6. Keep existing `/academic` class/stream page operational and link to the new configuration center.
7. Add loading/empty/error states and a setup progress indicator.

### 6.4 Unified academic engine and feature configuration

Add:

| Table | Key fields |
|---|---|
| `academic_policy_configs` | `id`, `school_id`, `policy_key`, `configuration` JSON, `version`, `updated_by`, `updated_at` |
| `academic_feature_presets` | `id`, `preset_code`, `name`, `description`, `feature_payload` JSON, `policy_payload` JSON, `version` |

Rules:

- Academic feature toggles use Phase 2 `tenant_feature_configs`; do not create a second academic feature registry.
- `/academics/features` is a domain-scoped facade over the central feature registry and authorization policy.
- One academic engine serves secondary and university structures. Do not branch CRUD or business logic on `institution_type`.
- Institution type selects a preset only. Presets populate configurable features and policies; they do not change code paths.
- Academic features include at minimum: structure mode, course registration, credit limits, prerequisites, lecturer assignment, assignments, examinations, marks management, grading, GPA/CGPA, carry-over, supplementary/repeated courses, exemptions, result approval, transcripts, report cards.
- `academic_policy_configs` stores grading scales, pass rules, minimum exam marks, weightings, promotion rules, credit rules, GPA/CGPA rules, classification, and transcript policy.
- Dependencies are declarative: e.g. GPA requires grading; transcripts require approved results; course registration requires offerings and registration feature.
- Configuration must validate against platform feature modes and permission ceilings.
- Disabling an academic feature must not delete historical structures, marks, results, or transcripts.
- Secondary and university presets are seeds, not hardcoded runtime modes.
- Implement formal requirements `ACF-001` through `ACF-010` from `srs.md:5452-5671`.

Endpoints:

```text
GET/PUT /api/v1/academics/features
GET/PUT /api/v1/academics/policies
GET     /api/v1/academics/presets
POST    /api/v1/academics/presets/{code}/apply
GET     /api/v1/academics/setup-status
```

### 6.5 Acceptance criteria

- Each institution type can configure its own structure.
- No institution-specific hardcoding is required in the backend.
- Institution type changes presets only, not business-logic branches.
- Academic features can be enabled independently of role creation and permissions.
- Disabling an academic feature preserves all historical academic data.
- Placement history is preserved.
- Existing class/stream/enrolment pages remain functional.
- Cross-tenant faculty/group/placement references are rejected.
- `ACF-001` through `ACF-010` pass their acceptance checks.

---

## 7. Phase 4 - Student, Staff and Admissions

**SRS exit condition:** Admission, student registration, staff registration, and academic placement operate independently but remain interconnected (`srs.md:4493-4507`).

### 7.1 Backend steps

Add independent records while preserving existing `students`, `teachers`, and `parents`:

| Table | Key fields |
|---|---|
| `staff` | `id`, `school_id`, `user_id` nullable, `staff_number`, `first_name`, `last_name`, `email`, `phone`, `status`, `employment_type`, `hire_date` |
| `staff_documents` | `id`, `school_id`, `staff_id`, `document_id` |
| `guardians` | `id`, `school_id`, `user_id` nullable, `name`, `phone`, `email`, `address`, `status` |
| `student_guardians` | `id`, `school_id`, `student_id`, `guardian_id`, `relationship_type`, `is_primary`, `verified` |
| `admission_applications` | `id`, `school_id`, `application_number`, `applicant_name`, `email`, `phone`, `academic_year_id`, `status`, `submitted_at`, `decided_at`, `decided_by`, `student_id` nullable |
| `admission_application_documents` | `id`, `school_id`, `application_id`, `document_id`, `document_type`, `status` |
| `student_documents` | `id`, `school_id`, `student_id`, `document_id`, `document_type`, `status` |

Compatibility requirements:

- Existing `students.user_id` remains required for now to avoid breaking current admission flows.
- New SRS student records may be introduced with an optional user link, but the existing path must remain intact.
- If a full independent student profile is needed, add a nullable `student_profile_id` compatibility link rather than replacing `students`.
- Existing `parents` and `parent_links` remain; `guardians` and `student_guardians` are the new SRS structures.
- Existing `teachers` remain; `staff` is a separate staff record with optional user link.
- Admission applications must exist before admission-based student creation.
- Conversion must be idempotent and prevent duplicate students.
- Manual student registration remains available.

Workflows:

1. Application submission without student record.
2. Document upload and verification.
3. Review, approve, reject.
4. Approval creates or links a student exactly once.
5. Manual student registration.
6. Student promotion/transfer with history.
7. Guardian linking and verification.
8. Academic placement workflow.

### 7.2 Backend endpoints

```text
GET/POST/PATCH /api/v1/admissions/applications
POST           /api/v1/admissions/applications/{id}/submit
POST           /api/v1/admissions/applications/{id}/approve
POST           /api/v1/admissions/applications/{id}/reject
POST           /api/v1/admissions/applications/{id}/convert
GET            /api/v1/admissions/applications/{id}/documents
POST           /api/v1/admissions/applications/{id}/documents

GET/POST/PATCH /api/v1/students/profiles
GET/POST/PATCH/DELETE /api/v1/students/guardians
GET/POST/PATCH /api/v1/students/placements

GET/POST/PATCH /api/v1/staff
GET/POST/PATCH /api/v1/staff/{id}/assignments
GET/POST/PATCH /api/v1/staff/documents
```

Existing `/api/v1/admission/*` routes remain unchanged and operational.

### 7.3 Frontend steps

1. Add `/admissions` application management page.
   - Application list, filters, detail, documents, approve/reject, convert.
2. Add `/students/profiles` page.
   - Independent student profile list, filters, detail, guardians, documents.
3. Add `/staff` page.
   - Staff list, create/edit, link to user account, documents.
4. Add `/students/guardians`.
5. Add `/students/placements`.
6. Extend existing admission page with links to the new application workflow; do not replace it.
7. Add status badges for application, document, placement, and conversion states.
8. Add confirmation and duplicate-prevention feedback for conversion.
9. Add permission-aware actions.

### 7.4 Acceptance criteria

- Applications can be submitted without creating students.
- Approval/rejection works.
- Approved applications create at most one student.
- Manual registration still works.
- Staff can exist without a user account and can be linked later.
- Guardians can be linked to multiple students with verified relationships.
- Placement history is preserved.
- Existing class/stream admission pages remain functional.

---

## 8. Phase 5 - Course Catalogue and Delivery

**SRS exit condition:** One course has multiple offerings, and one offering covers multiple academic groups (`srs.md:4509-4519`).

### 8.1 Backend steps

Add:

| Table | Key fields |
|---|---|
| `courses` | `id`, `school_id`, `code`, `title`, `description`, `credit_value`, `credit_hours`, `course_type`, `grading_mode`, `is_examinable`, `is_active_for_registration`, `curriculum_version_id` nullable, `status`, `department_id` nullable, `level_id` nullable |
| `curriculum_versions` | `id`, `school_id`, `programme_id`, `name`, `version`, `effective_from`, `status` |
| `course_prerequisites` | `id`, `school_id`, `course_id`, `prerequisite_course_id`, `type`, `minimum_grade`, `concurrent_allowed` |
| `course_offerings` | `id`, `school_id`, `course_id`, `academic_year_id`, `academic_period_id`, `code`, `capacity`, `status`, `lifecycle_stage`, `primary_teacher_required` |
| `course_offering_groups` | `id`, `school_id`, `offering_id`, `academic_group_id`, `capacity`, `status` |
| `offering_sessions` | `id`, `school_id`, `offering_id`, `day`, `start_time`, `end_time`, `room`, `status` |

Rules:

- Course code unique within institution scope.
- Offering group unique within offering.
- Offering group must reference an academic group in the same institution.
- Offering lifecycle: `DRAFT`, `SCHEDULED`, `ACTIVE`, `COMPLETED`, `CANCELLED`.
- Offering cannot become operational without required configuration and an active primary teacher.
- Prerequisites cannot create cycles.
- Prerequisite minimum grade and concurrent rules are configurable.
- Credit values and registration eligibility are exposed to the registration validator.
- Course versions are preserved when curriculum changes.
- Existing `subjects` and `classes` remain untouched.
- Add optional `legacy_subject_id` to `courses` for mapping.
- Add optional `legacy_class_id` / `legacy_stream_id` to offering groups for mapping.

### 8.2 Backend endpoints

```text
GET/POST/PATCH/DELETE /api/v1/courses
GET/POST/DELETE         /api/v1/courses/{id}/prerequisites
GET/POST/PATCH          /api/v1/courses/offerings
POST                    /api/v1/courses/offerings/{id}/activate
POST                    /api/v1/courses/offerings/{id}/complete
POST                    /api/v1/courses/offerings/{id}/cancel
GET/POST/PATCH/DELETE   /api/v1/courses/offerings/{id}/groups
GET/POST/PATCH/DELETE   /api/v1/courses/offerings/{id}/sessions
```

Permissions:

- `courses.course.view/create/update/delete`
- `courses.offering.view/create/update/activate`
- `courses.offering_group.manage`

### 8.3 Frontend steps

1. Add `/courses` catalogue page.
   - Course list, create/edit, prerequisites, status.
2. Add `/courses/offerings` page.
   - Offering list by year/period/course/status.
   - Create/edit offering.
   - Group assignment.
   - Lifecycle actions with confirmation.
   - Capacity and group summary.
3. Add `/courses/offerings/{id}` detail page.
   - Offering details, groups, sessions, teacher assignments, enrolments.
4. Add `/courses/sessions` or offering-detail session panel.
5. Keep existing subjects/classes pages operational.
6. Add permission-aware buttons and dependency warnings.
7. Add empty states that guide administrators to create academic years/groups first.

### 8.4 Acceptance criteria

- Courses are separate from offerings.
- One offering can cover multiple academic groups.
- Offering groups cannot reference another institution's academic group.
- Lifecycle transitions validate prerequisites and teacher requirements.
- Existing class/subject workflows remain unchanged.

---

## 9. Phase 6 - Teacher Assignments

**SRS exit condition:** Every active operational offering has exactly one active primary teacher (`srs.md:4521-4533`).

### 9.1 Backend steps

Add:

| Table | Key fields |
|---|---|
| `teacher_course_assignments` | `id`, `school_id`, `offering_id`, `staff_id`, `assignment_type`, `is_primary`, `status`, `approved_by`, `approved_at`, `start_date`, `end_date` |
| `teacher_assignment_history` | `id`, `school_id`, `assignment_id`, `action`, `previous_status`, `new_status`, `actor_id`, `reason`, `created_at` |

Rules:

- Teacher eligibility is checked against staff/client data.
- `assignment_type` supports `LECTURER`, `COURSE_COORDINATOR`, `CO_TEACHER`, and `LAB_INSTRUCTOR`; only one active primary assignment is allowed per offering.
- Course coordinators can moderate marks for their offering and are scoped to that course.
- Assignment approval is configurable per institution setting.
- At most one active primary teacher per offering enforced by partial unique index.
- Application service enforces at least one active primary teacher before offering activation.
- Teacher replacement preserves history.
- Assignment cannot reference another institution's staff or offering.
- Existing `teacher_assignments` remain for class/stream subject teaching.

Compatibility:

- `staff_id` references new `staff`.
- Add optional `legacy_teacher_id` for migration.
- If no independent staff record exists, a compatibility service may create or link a staff record from `teachers`.

### 9.2 Backend endpoints

```text
GET/POST/PATCH          /api/v1/courses/teacher-assignments
POST                    /api/v1/courses/teacher-assignments/{id}/approve
POST                    /api/v1/courses/teacher-assignments/{id}/reject
POST                    /api/v1/courses/teacher-assignments/{id}/replace
GET                     /api/v1/courses/teacher-assignments/{id}/history
GET                     /api/v1/courses/offerings/{id}/teacher-assignments
```

Permissions:

- `courses.teacher_assignment.view/create/update`
- `courses.teacher_assignment.approve`

### 9.3 Frontend steps

1. Add `/courses/teacher-assignments` page.
   - Assignments by offering, staff, status, primary flag.
   - Create assignment.
   - Approve/reject.
   - Replace teacher with reason.
   - History drawer.
2. Add assignment panel to offering detail.
3. Show primary teacher status and activation blockers.
4. Handle configurable approval state.
5. Add concurrency feedback for duplicate primary assignments.

### 9.4 Acceptance criteria

- One active primary teacher is enforced per operational offering.
- The backend rejects a second active primary assignment.
- Replacement preserves history.
- Approval is configurable.
- Existing teacher assignment pages remain operational.

---

## 10. Phase 7 - Course Registration and Student Enrolment

**SRS exit condition:** Students register for eligible offerings, pass validation, and independently enrol in offering groups without depending on teacher assignment creation (`srs.md:4535-4546`, `srs.md:4740-5010`).

### 10.1 Backend steps

Add:

| Table | Key fields |
|---|---|
| `student_course_enrolments` | `id`, `school_id`, `student_id`, `offering_id`, `offering_group_id`, `academic_year_id`, `status`, `registration_status`, `credit_value`, `eligibility_snapshot` JSON, `validation_errors` JSON, `enrolled_at`, `approved_by`, `approved_at`, `ended_at`, `reason` |
| `student_enrolment_history` | `id`, `school_id`, `enrolment_id`, `action`, `previous_group_id`, `new_group_id`, `previous_status`, `new_status`, `actor_id`, `reason`, `created_at` |
| `course_registration_windows` | `id`, `school_id`, `academic_period_id`, `opens_at`, `closes_at`, `late_registration_allowed`, `max_credits`, `min_credits`, `status` |

Rules:

- Student enrols into an offering group, not only an offering.
- Store both `offering_id` and `offering_group_id` so a composite foreign key can guarantee the group belongs to the offering.
- Validate registration window, course availability, duplicate registration, prerequisites, credit limits, academic eligibility, outstanding holds, and group capacity.
- Capture the eligibility snapshot and validation results at submission for audit.
- Prevent two active enrolments in different groups of the same offering.
- Partial unique index for active enrolments.
- Group transfers preserve history.
- Configurable approval per institution.
- Enrolment cannot reference another institution's student, offering, or group.
- A rejected registration must explain each failed rule.
- Existing `enrollments` and `university_course_enrollments` remain operational.

### 10.2 Backend endpoints

```text
GET/POST/PATCH          /api/v1/courses/enrolments
POST                    /api/v1/courses/enrolments/validate
POST                    /api/v1/courses/enrolments/bulk-validate
POST                    /api/v1/courses/enrolments/{id}/submit
POST                    /api/v1/courses/enrolments/{id}/approve
POST                    /api/v1/courses/enrolments/{id}/reject
POST                    /api/v1/courses/enrolments/{id}/transfer
GET                     /api/v1/courses/enrolments/{id}/history
GET                     /api/v1/courses/enrolments/{id}/validation
GET                     /api/v1/courses/offerings/{id}/enrolments

GET/POST/PATCH          /api/v1/courses/registration-windows
GET                     /api/v1/courses/students/{id}/registration-summary
```

Permissions:

- `courses.registration.view/validate/approve`
- `courses.enrolment.view/create/update`
- `courses.enrolment.approve`

### 10.3 Frontend steps

1. Add `/courses/enrolments` page.
   - Enrolments by offering, group, student, status.
   - Create enrolment.
   - Validate, approve/reject, transfer group with reason.
   - History drawer.
2. Add `/courses/registration` student-facing registration wizard.
   - Select period and offerings.
   - Show credits, prerequisites, eligibility, holds, and capacity.
   - Validate before submit; show per-rule errors and warnings.
   - Submit, withdraw, and view registration status.
3. Add `/courses/registration-windows` for administrators.
4. Add enrolment panel to offering detail.
5. Show capacity, approval requirements, and duplicate-prevention messages.
6. Keep existing class/stream admission and university enrolment pages.

### 10.4 Acceptance criteria

- Enrolment is a separate workflow from teacher assignment.
- Students enrol into offering groups.
- Registration validates prerequisites, credit limits, windows, duplicate courses, eligibility, holds, and capacity.
- Rejected registrations show each failed rule and preserve the eligibility snapshot.
- Duplicate active enrolment across groups is prevented.
- Transfers preserve history.
- Approval is configurable.
- Existing admission/university enrolment flows remain operational.

---

## 11. Phase 8 - Operational Academic Delivery, Assessment and Results

**SRS exit condition:** Institutions manage the full operational academic lifecycle: schedule, attendance, assignments, submissions, examinations, marks, grading, result approval, publication, and academic records (`srs.md:4548-4559`, `srs.md:4740-5411`).

This phase is split into sub-deliverables that can ship independently but share the offering and authorization foundations.

### 11.1 Backend steps - timetable and attendance

Add offering-aware operational models while preserving existing attendance, timetable, assessment, and results tables:

| Area | New structures or links |
|---|---|
| Timetable | `course_offering_sessions`; optional `offering_id` on timetable entries |
| Attendance | `attendance_sessions`; `attendance_records`; optional offering/session links |
| Attendance analysis | attendance summaries per student/offering/period |

Rules:

- Conflict validation for teacher, room, group, and period.
- Attendance context derives from offering/session.
- Attendance access respects assignment, permission, and resource scope.
- Existing attendance and timetable endpoints continue to work.
- New offering-linked endpoints are additive.

### 11.2 Backend steps - assignment management

Add:

| Table | Key fields |
|---|---|
| `course_assignments` | `id`, `school_id`, `offering_id`, `title`, `description`, `instructions`, `total_marks`, `weight`, `publish_at`, `due_at`, `late_policy`, `max_attempts`, `status`, `created_by` |
| `assignment_attachments` | `id`, `school_id`, `assignment_id`, `document_id`, `label` |
| `assignment_submissions` | `id`, `school_id`, `assignment_id`, `student_id`, `attempt_no`, `status`, `submitted_at`, `late`, `document_id` nullable, `text_content` nullable |
| `submission_versions` | `id`, `school_id`, `submission_id`, `version`, `document_id` nullable, `text_content` nullable, `checksum`, `created_by`, `created_at` |
| `submission_grades` | `id`, `school_id`, `submission_id`, `marks`, `feedback`, `graded_by`, `graded_at`, `status`, `moderated_by`, `moderated_at` |

Rules:

- Only assigned lecturers/coordinators create and publish assignments for their offerings.
- Assignment lifecycle: `DRAFT -> PUBLISHED -> CLOSED -> GRADING -> GRADED -> RETURNED`.
- Students can submit only for offerings they are actively enrolled in and only while open or within configured late policy.
- Every submission creates an immutable version; resubmission creates a new attempt/version.
- Late submissions are flagged and handled by configured policy.
- Grades and feedback are visible only after return/publication.
- Assignment marks can feed the assessment component weights without replacing the source record.
- Attachments use private document storage with signed access.
- Existing assessment/grade tables remain operational.

### 11.3 Backend steps - examinations and marks management

Add:

| Table | Key fields |
|---|---|
| `assessment_components` | `id`, `school_id`, `offering_id`, `name`, `component_type`, `weight`, `max_marks`, `is_exam`, `sequence`, `status` |
| `examinations` | `id`, `school_id`, `offering_id`, `name`, `exam_type`, `max_marks`, `weight`, `scheduled_at`, `duration_minutes`, `status` |
| `exam_rooms` | `id`, `school_id`, `examination_id`, `room`, `capacity` |
| `exam_invigilators` | `id`, `school_id`, `examination_id`, `staff_id`, `role` |
| `exam_eligibility` | `id`, `school_id`, `examination_id`, `student_id`, `eligible`, `reason` |
| `exam_attendance` | `id`, `school_id`, `examination_id`, `student_id`, `status`, `recorded_by`, `recorded_at` |
| `marks_batches` | `id`, `school_id`, `offering_id`, `component_id` nullable, `examination_id` nullable, `status`, `source`, `submitted_by`, `submitted_at`, `locked_at` |
| `student_marks` | `id`, `school_id`, `student_id`, `offering_id`, `component_id` nullable, `examination_id` nullable, `raw_score`, `normalized_score`, `grade`, `status`, `version`, `entered_by`, `approved_by` |
| `mark_corrections` | `id`, `school_id`, `mark_id`, `old_score`, `new_score`, `reason`, `requested_by`, `approved_by`, `approved_at`, `status` |
| `mark_audit_logs` | `id`, `school_id`, `mark_id`, `action`, `actor_id`, `previous_value`, `new_value`, `reason`, `created_at` |
| `marks_import_jobs` | `id`, `school_id`, `offering_id`, `file_name`, `status`, `total_rows`, `valid_rows`, `errors` JSON, `created_by`, `created_at` |

Rules:

- Assessment weights per offering must sum to 100 or comply with an explicitly configured alternative.
- Examination scheduling validates room, invigilator, student, and time conflicts.
- Exam eligibility is checked before marks entry; ineligible/absent students are recorded explicitly.
- Marks workflow: `DRAFT -> SUBMITTED -> MODERATED -> APPROVED -> LOCKED`.
- Only assigned lecturers enter marks; coordinators can moderate; examination officers can lock after approval.
- Bulk import validates roster membership, student identifiers, component, score range, duplicates, and missing rows before commit.
- Invalid import rows are reported; valid rows may be staged but not committed until the batch is accepted.
- Corrections after lock require a reason and approval; original values remain in audit history.
- Mark changes never overwrite history; version the mark.
- Marks cannot be entered for students outside the offering or institution.
- Background jobs and imports carry tenant context and actor identity.

### 11.4 Backend steps - grading engine and results

Add:

| Table | Key fields |
|---|---|
| `grading_scales` | `id`, `school_id`, `name`, `code`, `scale_type`, `status` |
| `grading_scale_bands` | `id`, `school_id`, `scale_id`, `grade`, `min_score`, `max_score`, `grade_point`, `description`, `is_pass` |
| `grading_schemes` | `id`, `school_id`, `programme_id` nullable, `level_id` nullable, `scale_id`, `pass_mark`, `minimum_exam_mark`, `weighting_rules` JSON, `status` |
| `result_rules` | `id`, `school_id`, `scheme_id`, `rule_type` (`CARRY_OVER`/`SUPPLEMENTARY`/`REPEAT`/`EXEMPTION`), `configuration` JSON, `status` |
| `student_course_results` | `id`, `school_id`, `student_id`, `offering_id`, `scheme_id`, `attempt_no`, `raw_score`, `final_score`, `grade`, `grade_point`, `credits`, `status`, `is_carry_over`, `is_supplementary`, `is_exempted`, `published_at` |
| `student_period_results` | `id`, `school_id`, `student_id`, `academic_period_id`, `credits_attempted`, `credits_earned`, `gpa`, `classification`, `status`, `version` |
| `student_cumulative_results` | `id`, `school_id`, `student_id`, `credits_attempted`, `credits_earned`, `cgpa`, `classification`, `status`, `version` |
| `result_approval_requests` | `id`, `school_id`, `scope_type`, `scope_id`, `stage`, `status`, `comments`, `acted_by`, `acted_at` |
| `result_publications` | `id`, `school_id`, `scope_type`, `scope_id`, `version`, `status`, `published_by`, `published_at`, `withdrawn_at`, `reason` |
| `transcripts` | `id`, `school_id`, `student_id`, `version`, `status`, `issued_at`, `verification_code`, `snapshot` JSON |
| `transcript_requests` | `id`, `school_id`, `student_id`, `purpose`, `status`, `requested_at`, `processed_by`, `processed_at` |

Rules:

- Grading is configuration-driven. No institution-specific formula is hardcoded.
- Grading engine computes from approved marks, component weights, scheme, scale, and result rules.
- Support GPA, CGPA, pass/fail, minimum exam mark, carry-over, supplementary, repeated courses, exemptions, and classification.
- Results are versioned and deterministic; recomputation creates a new version with a reason.
- Result workflow: `DRAFT -> GENERATED -> REVIEWED -> APPROVED -> PUBLISHED -> ARCHIVED`.
- Approval chain: Department -> Faculty -> Examination Office -> Senate, configurable but ordered. Rejection returns to the prior stage with comments.
- Students can view only their own `PUBLISHED` results; staff access is scoped by department/faculty/assignment.
- Result slips and transcripts are generated only from `APPROVED` or `PUBLISHED` records.
- Transcripts are immutable snapshots with verification codes and controlled downloads.
- Publication and withdrawal are audited; withdrawal requires a reason.
- Disabling results/grading features blocks new work but never deletes historical results or transcripts.
- Existing `assessments`, `grades`, and report-card endpoints continue to work.

### 11.5 Backend endpoints

Timetable and attendance:

```text
GET/POST/PATCH/DELETE /api/v1/timetable/offerings/{offering_id}/sessions
POST                  /api/v1/timetable/offerings/{offering_id}/validate
POST                  /api/v1/timetable/offerings/{offering_id}/publish

GET/POST/PATCH        /api/v1/attendance/sessions
GET/POST/PATCH        /api/v1/attendance/records
GET                   /api/v1/attendance/offerings/{offering_id}
GET                   /api/v1/attendance/offerings/{offering_id}/summary
```

Assignments:

```text
GET/POST/PATCH        /api/v1/assignments
GET                   /api/v1/assignments/{id}
POST                  /api/v1/assignments/{id}/publish
POST                  /api/v1/assignments/{id}/close
GET                   /api/v1/assignments/{id}/submissions
GET                   /api/v1/assignments/{id}/submissions/export
POST                  /api/v1/assignments/{id}/submissions
GET                   /api/v1/submissions/{id}
GET                   /api/v1/submissions/{id}/versions
POST                  /api/v1/submissions/{id}/grade
POST                  /api/v1/submissions/{id}/return
GET                   /api/v1/students/me/assignments
```

Examinations and marks:

```text
GET/POST/PATCH        /api/v1/examinations
POST                  /api/v1/examinations/{id}/schedule
POST                  /api/v1/examinations/{id}/publish
GET/POST/PATCH        /api/v1/examinations/{id}/rooms
GET/POST/PATCH        /api/v1/examinations/{id}/invigilators
GET/POST             /api/v1/examinations/{id}/eligibility
GET/POST/PATCH        /api/v1/examinations/{id}/attendance

GET/POST/PATCH        /api/v1/marks/components
GET/POST/PATCH        /api/v1/marks/batches
POST                  /api/v1/marks/batches/{id}/validate
POST                  /api/v1/marks/batches/{id}/submit
POST                  /api/v1/marks/batches/{id}/lock
POST                  /api/v1/marks/import
GET                   /api/v1/marks/import/{job_id}
GET/POST/PATCH        /api/v1/marks
POST                  /api/v1/marks/{id}/correction
GET                   /api/v1/marks/{id}/audit
GET                   /api/v1/marks/offerings/{offering_id}/sheet
```

Grading and results:

```text
GET/POST/PATCH        /api/v1/grading/scales
GET/POST/PATCH        /api/v1/grading/scales/{id}/bands
GET/POST/PATCH        /api/v1/grading/schemes
GET/POST/PATCH        /api/v1/grading/result-rules
POST                  /api/v1/grading/preview
POST                  /api/v1/results/generate
GET                   /api/v1/results/course
GET                   /api/v1/results/period
GET                   /api/v1/results/cumulative
POST                  /api/v1/results/{id}/review
POST                  /api/v1/results/{id}/approve
POST                  /api/v1/results/{id}/reject
POST                  /api/v1/results/{id}/publish
POST                  /api/v1/results/{id}/archive
GET                   /api/v1/results/students/me
GET                   /api/v1/results/{id}/slip
GET                   /api/v1/results/publications
```

Transcripts:

```text
GET/POST              /api/v1/transcripts/requests
GET                   /api/v1/transcripts/requests/{id}
POST                  /api/v1/transcripts/requests/{id}/approve
POST                  /api/v1/transcripts/requests/{id}/reject
GET/POST              /api/v1/transcripts
GET                   /api/v1/transcripts/{id}
GET                   /api/v1/transcripts/{id}/download
GET                   /api/v1/transcripts/verify/{verification_code}
```

Permission groups:

```text
assignments.assignment.view/create/update/publish/close
assignments.submission.view/grade/return
examinations.exam.view/create/update/schedule/publish
examinations.eligibility.manage
examinations.attendance.manage
marks.batch.view/create/import/submit/lock
marks.mark.view/create/update/correct
marks.audit.view
grading.scale.manage
grading.scheme.manage
grading.result_rule.manage
results.result.view/generate/review/approve/reject/publish/archive
results.slip.view/print
transcripts.transcript.view/generate/download
transcripts.request.view/approve/reject
```

All academic endpoints additionally enforce offering assignment, department/faculty scope, feature availability, and result state.

### 11.6 Frontend steps

1. Extend offering detail with timetable, attendance, assignments, exams, marks, results, and audit panels.
2. Add `/operations/timetable` for offering/session scheduling.
3. Add `/operations/attendance` for session-based attendance and summaries.
4. Add `/operations/assignments` for staff.
   - Assignment list by offering/status/due date.
   - Create/edit, attachments, publish, close.
   - Submission table, version drawer, grading and feedback.
5. Add `/assignments` for students.
   - Upcoming, open, submitted, graded.
   - Upload/resubmit with version history.
6. Add `/operations/exams`.
   - Exam setup, schedule, rooms, invigilators, eligibility, attendance.
7. Add `/operations/marks`.
   - Marks sheet by offering/component.
   - Draft/save/submit, moderation, lock, corrections with reason.
   - Bulk import wizard with file mapping, validation preview, row errors, commit.
8. Add `/operations/grading`.
   - Scales and bands, schemes, pass rules, GPA/CGPA rules, carry-over/supplementary/exemption policy.
   - Preview computation before generation.
9. Add `/operations/results`.
   - Workflow board by scope/stage.
   - Generate, review, approve, reject, publish, archive.
   - Result table with status and version.
10. Add `/operations/results/approvals`.
    - Department/faculty/exam office/senate queues with comments and history.
11. Add `/operations/transcripts`.
    - Requests, generation, verification, controlled download, graduation records.
12. Add student result pages.
    - `/student/results` for published results.
    - Result slip and transcript requests.
13. Keep existing `/timetable/personal`, `/attendance`, `/academics`, and `/report-cards` pages.
14. Add conflict warnings, publication confirmation, permission-aware actions, and denial explanations.
15. Add low-bandwidth-friendly tables, pagination, and print/PDF layouts.
16. Add audit drawers for marks, results, and publications.

### 11.7 Acceptance criteria

- Operational offerings can be scheduled without conflicts.
- Attendance can be recorded against sessions and summarised.
- Assignments can be created, published, submitted, versioned, graded, and returned.
- Students cannot submit to offerings they are not enrolled in.
- Examinations can be scheduled with rooms, invigilators, eligibility, and attendance.
- Marks can be entered manually or imported with validation and row-level errors.
- Marks follow draft, submit, moderate, approve, and lock states.
- Locked-mark corrections require approval and preserve audit history.
- Grading computes course, semester, and cumulative results from configured rules.
- GPA/CGPA, pass/fail, minimum exam marks, carry-over, supplementary, repeat, and exemption rules work per institution.
- Results follow the required approval chain and publication workflow.
- Students see only their own published results; staff access is scoped.
- Result slips and transcripts are generated only from approved/published records.
- Transcripts are immutable, verifiable, and downloadable only by authorised users.
- Disabling assessment/result features preserves all historical records.
- Existing operational and report-card pages remain functional.
- Appended university academic workflow acceptance scenarios pass.

---

## 12. Phase 9 - Finance and Shared Services

**SRS exit condition:** Finance and shared services operate with tenant isolation and configurable permissions (`srs.md:4561-4576`).

### 12.1 Backend steps

Add normalized finance tables while preserving `fee_structures`, `invoices`, `payments`, and `receipts`:

- `fee_categories`
- `fee_structures_v2` or additive fields on existing structures
- `student_fee_accounts`
- `invoice_items`
- `payment_allocations`
- `discounts`
- `scholarships`
- `financial_adjustments`

Compatibility approach:

- Prefer additive nullable fields and new link tables over renaming existing finance tables.
- Existing invoices and payments remain the operational path.
- New itemization/allocations can be introduced without breaking current receipt/payment endpoints.
- All new finance endpoints require `finance.access`, the relevant finance permission, and an available Finance feature.
- Finance access is independent of the Bursar role; deleting or updating payments requires explicit permissions that the platform may block.
- Disabling Finance blocks all tenant finance operations but preserves every financial record.

Add shared services:

- `documents`: metadata, private storage key, owner type, owner ID, verification status, access rules.
- `notification_deliveries`: delivery tracking beyond existing notification logs.
- `outbox_events`: transactional outbox with event type, aggregate, payload, status, retries, available_at.
- Celery worker scaffolding and Redis configuration.
- Background job tenant context propagation.

Rules:

- Financial mutations are transactional.
- Payment idempotency preserved.
- Failed notifications do not roll back committed business transactions.
- Outbox events are written in the same transaction as the business change.
- Document access is permission- and tenant-controlled.
- Existing notification, fee, and audit pages remain operational.

### 12.2 Backend endpoints

```text
GET/POST/PATCH /api/v1/finance/categories
GET/POST/PATCH /api/v1/finance/accounts
GET/POST/PATCH /api/v1/finance/invoice-items
GET/POST       /api/v1/finance/allocations
GET/POST/PATCH /api/v1/finance/discounts
GET/POST/PATCH /api/v1/finance/scholarships
GET/POST/PATCH /api/v1/finance/adjustments

GET/POST/PATCH /api/v1/documents
GET            /api/v1/documents/{id}/access
POST           /api/v1/documents/{id}/verify

GET            /api/v1/notifications/deliveries
GET            /api/v1/outbox/events
POST           /api/v1/outbox/events/{id}/retry
```

### 12.3 Frontend steps

1. Add `/finance/categories`.
2. Add `/finance/accounts`.
3. Add `/finance/discounts` and `/finance/scholarships`.
4. Add `/finance/adjustments`.
5. Add `/documents` with upload, metadata, verification, and access status.
6. Add `/settings/notifications/deliveries` or extend existing notification logs.
7. Add `/settings/outbox` for authorized administrators.
8. Keep existing `/fees/invoices`, payment, receipt, notification settings/templates/logs pages.
9. Add permission-aware finance and document actions.

### 12.4 Acceptance criteria

- Finance and document endpoints enforce tenant isolation and permissions.
- Existing fee/payment/receipt flows work.
- Notifications are processed asynchronously where configured.
- Outbox events survive transient failures and retries.
- Document access is private and permission-controlled.
- Configuration and financial changes are audited.

---

## 13. Phase 10 - Reporting, Optimization and Production Readiness

**SRS exit condition:** The platform satisfies production acceptance criteria and academic reporting/transcript requirements (`srs.md:4578-4593`, `srs.md:5310-5411`).

### 13.1 Backend steps

1. Add platform reporting endpoints:
   - Institution count and status.
   - Active/suspended institutions.
   - Module adoption.
   - Feature usage.
   - User statistics.
   - Operational usage metrics.
2. Ensure platform reports expose aggregates only and never unauthorized tenant data.
3. Add institution report endpoints that respect tenant, permission, academic, and financial scope.
4. Add academic reports for students, lecturers, departments, faculties, examination offices, and institution administrators:
   - Student academic history, current results, GPA/CGPA, transcript status.
   - Lecturer course/assignment/marks completion.
   - Department/faculty pass rates, grade distribution, result status.
   - Examination office eligibility, marks completion, result approval queues.
   - Institution enrolment, progression, graduation, and academic performance.
5. Add report lifecycle: `GENERATED -> REVIEWED -> APPROVED -> PUBLISHED`; large exports are versioned and audited.
6. Add export jobs for PDF and spreadsheet where enabled, including mark sheets, result sheets, pass lists, transcripts, and graduation lists.
7. Add pagination and filtering to all large report endpoints.
8. Add performance indexes for new tenant, configuration, marks, result, and authorization queries.
9. Add caching and versioning for stable module/feature/permission lookups without serving stale authorization.
10. Add security test coverage:
    - Cross-tenant access.
    - IDOR across students, marks, results, and transcripts.
    - Role escalation and permission-ceiling bypass.
    - Tenant bypass of `FORCED_ON` / `DISABLED` modes.
    - User override escalation.
    - Disabled module/feature access.
    - Unpublished-result and transcript access.
    - Document access.
    - Background job tenant isolation.
11. Add backup/restore validation runbook.
12. Add deployment automation, health/readiness checks, and monitoring guidance.
13. Add load-test scenarios for institution, student, mark, result, and transcript growth.
14. Add OpenAPI documentation checks.

### 13.2 Backend endpoints

```text
GET /api/v1/platform/reports/overview
GET /api/v1/platform/reports/institutions
GET /api/v1/platform/reports/module-adoption
GET /api/v1/platform/reports/feature-usage
GET /api/v1/platform/reports/users
GET /api/v1/platform/reports/usage

GET /api/v1/reports/institution/students
GET /api/v1/reports/institution/admissions
GET /api/v1/reports/institution/staff
GET /api/v1/reports/institution/courses
GET /api/v1/reports/institution/attendance
GET /api/v1/reports/institution/assignments
GET /api/v1/reports/institution/examinations
GET /api/v1/reports/institution/marks
GET /api/v1/reports/institution/results
GET /api/v1/reports/institution/grade-distribution
GET /api/v1/reports/institution/gpa
GET /api/v1/reports/institution/transcripts
GET /api/v1/reports/institution/graduation
GET /api/v1/reports/institution/finance
GET /api/v1/reports/institution/progression
GET /api/v1/reports/academic/student/{id}
GET /api/v1/reports/academic/lecturer/{id}
GET /api/v1/reports/academic/department/{id}
GET /api/v1/reports/academic/faculty/{id}
POST /api/v1/reports/generate
POST /api/v1/reports/export
GET /api/v1/reports/{id}
POST /api/v1/reports/{id}/review
POST /api/v1/reports/{id}/approve
POST /api/v1/reports/{id}/publish
```

### 13.3 Frontend steps

1. Add `/platform/reports`.
   - Overview cards.
   - Institution status chart.
   - Module adoption and feature usage tables.
   - User and usage metrics.
2. Add `/institution/reports` or extend existing `/reports`.
   - Report categories with filters.
   - Academic, examination, marks, results, progression, and finance reports.
   - Report status, version, approval, publication, and controlled export.
   - Permission-aware financial and transcript reports.
3. Add `/academic/reports` for student, lecturer, department, and faculty academic reports.
4. Add production readiness page or admin checklist for deployment and backup status.
4. Add pagination, filters, loading, empty, and error states.
5. Add responsive chart/table layouts.
6. Add clear messaging that platform reports contain aggregates only.

### 13.4 Acceptance criteria

- Platform reports do not expose tenant data.
- Institution and academic reports respect permissions, feature availability, and resource scope.
- Reports follow the generated, reviewed, approved, published lifecycle where required.
- Exports are generated asynchronously for large data sets and are versioned/audited.
- Transcript and result reports include only approved/published records.
- Security tests cover cross-tenant access, authorization ceilings, forced/disabled modes, overrides, unpublished results, and transcript IDOR.
- Performance targets are measured and documented.
- Backup and restore procedures are tested.
- Deployment and monitoring are documented and repeatable.

---

## 14. Cross-Phase Test Plan

### 14.1 Unit tests

- Permission evaluation with `F = G ∧ T ∧ D ∧ E` and `P = F ∧ C ∧ R ∧ U ∧ S`.
- Platform feature modes, parent cascade, dependency validation, and default deny.
- Platform permission ceiling, tenant delegation, multiple roles, explicit allow/deny overrides, and resource scope.
- Authorization cache/version invalidation.
- Tenant context resolution.
- Membership resolution.
- Academic feature presets and unified academic policy rules.
- Academic progression rules.
- Admission state transitions.
- Teacher assignment rules.
- Course registration validation: prerequisites, credits, windows, duplicates, eligibility, holds, capacity.
- Assignment lifecycle, submission versioning, late policy, and grading.
- Marks state transitions, bulk import validation, correction audit, and locking.
- Grading engine: scale bands, GPA/CGPA, minimum exam mark, carry-over, supplementary, repeat, exemption.
- Result generation, approval chain, publication, archival, withdrawal, and versioning.
- Transcript snapshot immutability and verification.
- Configuration hierarchy and platform precedence.

### 14.2 Integration tests

- Tenant-safe foreign keys.
- Membership and multiple-role assignment.
- Module/feature/parent activation and forced/disabled modes.
- Platform ceiling and tenant delegation behavior.
- User allow/deny overrides and resource scopes.
- Permission matrix behavior and authorization payload versioning.
- Admission-to-student conversion.
- Teacher assignment approval and primary-teacher rule.
- Course registration validation and eligibility snapshots.
- Student enrolment and transfer history.
- Assignment submission, versioning, grading, and return.
- Examination scheduling, eligibility, and attendance.
- Marks entry, import, submit, moderate, lock, correction, and audit.
- Grading computation and result generation.
- Department/faculty/exam-office/senate approval chain.
- Result publication, student visibility, slips, and transcripts.
- Transactional outbox processing.
- Document access control.

### 14.3 API tests

- Valid and invalid payloads.
- Missing authentication.
- Insufficient permissions and explainable denial reasons.
- Disabled, available, and forced-on modules/features.
- Permission ceiling and tenant-delegation enforcement.
- User override precedence and multiple-role combination.
- Resource-scope enforcement for faculty, department, class, course, self, linked, and assigned.
- Cross-tenant access attempts.
- Duplicate submissions and resubmission attempts.
- Concurrent teacher assignment.
- Concurrent enrolment.
- Concurrent marks update and locked-mark correction.
- Invalid marks import rows and partial import handling.
- Grading rule changes and result recomputation.
- Approval rejection and resubmission.
- Access to unpublished results and transcripts.
- Database failures.
- Background job failures.

### 14.4 Frontend tests

- Role-specific and authorization-driven navigation.
- Dynamic navigation fallback and version refresh.
- Platform configuration screens.
- Institution configuration screens.
- Feature hierarchy, modes, parent-disabled states, and denial reasons.
- Permission matrix, ceilings, overrides, and resource scopes.
- Academic setup forms and feature presets.
- Admission workflow.
- Teacher assignment workflow.
- Course registration wizard and validation errors.
- Assignment creation, submission, grading, and feedback.
- Examination and marks screens.
- Marks import mapping and row-error preview.
- Grading configuration and computation preview.
- Result workflow board and approval queues.
- Student result/slip/transcript views.
- Validation and error handling.

### 14.5 Security tests

- Tenant isolation.
- IDOR prevention across marks, results, transcripts, and documents.
- Role escalation and permission-ceiling bypass prevention.
- Tenant bypass of forced-on/disabled feature modes.
- User override escalation prevention.
- Disabled capability bypass prevention.
- Resource-scope bypass prevention.
- Unpublished result and transcript access prevention.
- Token validation.
- Sensitive data exposure.
- Document access.
- Background job tenant isolation.

### 14.6 Regression gates

Every phase must pass:

```text
backend import check
alembic upgrade head
alembic downgrade -1 then upgrade head
existing API smoke tests
existing frontend typecheck
frontend route check
production build or documented build blocker
```

---

## 15. Migration and Rollout Plan

### 15.1 Per-phase migration rules

- One additive Alembic migration per phase, or smaller ordered migrations within the phase.
- Create new tables before adding nullable FKs to existing tables.
- Backfill in bounded batches.
- Seed defaults idempotently.
- Never drop or rename existing columns.
- Downgrade only drops objects created by that migration.
- Run upgrade against a database copy before applying to development.
- Keep existing endpoints and pages live throughout rollout.

### 15.2 Backfill order

1. Institution types.
2. School institution type/profile fields.
3. Primary memberships from existing users.
4. Module manifests and feature hierarchy.
5. Feature dependencies and parent links.
6. Platform feature policies and default modes.
7. Tenant feature configs from legacy module settings.
8. Permission catalogue from manifests.
9. Platform permission ceilings and tenant delegation policies.
10. Platform and institution roles.
11. Role assignments from legacy `users.role`; support multiple roles.
12. Resource scopes and explicit overrides, where defined.
13. Authorization cache versions.
14. Academic presets and policy defaults.
15. Legacy data compatibility links for academic/course structures where safe.
16. Backfill existing assessment/grades into new result structures only through an explicit, reversible mapping; do not rewrite legacy records.

### 15.3 Rollout order

1. Deploy Phase 1 backend and migration with new endpoints disabled from navigation.
2. Verify existing login, tenant, and school flows.
3. Deploy Phase 2 feature registry, manifests, permission catalogue, and read-only configuration APIs.
4. Backfill legacy roles into multiple-role assignments; verify no user loses access.
5. Enable platform configuration screens and feature modes.
6. Enable institution configuration screens, ceilings, overrides, and scopes.
7. Enable versioned authorization payload and dynamic navigation, keeping static fallback.
8. Deliver later phases individually with feature modes/presets.
9. Keep new modules `AVAILABLE` but tenant-disabled until their UI and acceptance tests pass.
10. Force-on only core administration, authorization, and audit; never force-on an unfinished module.
11. Publish result workflows only after grading, approval, transcript, and audit tests pass.

### 15.4 Rollback

- Disable the affected module/feature via registry.
- Revert frontend navigation to static fallback.
- Roll back the latest additive migration only if no new data must be preserved.
- Do not roll back shared registry/RBAC tables after later phases depend on them; disable capabilities instead.

---

## 16. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Existing code relies on `users.school_id` | Membership change breaks auth | Legacy fallback and dual-read compatibility |
| Existing code relies on `users.role` | RBAC change breaks authorization | Permission engine falls back to legacy role until assignment exists |
| Frontend is Next.js/TypeScript, SRS says Vite/JavaScript | Compliance gap | Document deviation; retain current stack for stability |
| Duplicate academic models | Data inconsistency | Optional compatibility links; no destructive migration; define source of truth per workflow |
| Module disabling hides existing data | Operational disruption | Preserve data; admin-only access path; impact preview |
| Large monolithic migration | Deployment risk | One migration per phase; test upgrade/downgrade |
| Dynamic navigation failure | Users lose navigation | Keep static navigation fallback |
| Permission catalogue drifts from modules | Inconsistent access | Module manifests are the source of truth; coverage tests verify every feature/action |
| Platform ceiling or tenant delegation is bypassed | Privilege escalation | Central decision engine; deny-by-default tests; no ad-hoc permission checks |
| Multiple roles or user overrides escalate access | Security breach | Union grants then apply explicit deny; clamp to platform/tenant ceilings |
| Authorization cache serves stale grants | Unauthorized access after revocation | Versioned payload; invalidate on every authorization write; client refresh |
| Assignment/marks/results workflows bypass scope | Data leakage or tampering | Scope checks in services, not only routes; audit every mark/result mutation |
| Grading rules are hardcoded or changed silently | Incorrect official results | Versioned policy config; computation preview; recompute creates a new result version |
| Result approval chain is skipped | Invalid publication | State machine enforces stage order; publication requires approval |
| Transcripts are regenerated from mutable data | Official record mismatch | Immutable snapshots, verification codes, controlled download |
| Bulk import commits partial/corrupt marks | Wrong results | Validate entire batch, stage rows, reject invalid rows before commit |
| Background jobs bypass tenant/authorization rules | Security breach | Mandatory tenant/actor context, feature and scope checks in job services |
| Frontend configuration complexity | Poor usability | Shared configuration layout, feature tree, filters, denial reasons, guided setup |

---

## 17. Open Decisions

1. Whether strict SRS compliance requires migrating the frontend to React JavaScript with Vite. Current plan retains Next.js/TypeScript.
2. Whether `schools` will eventually be renamed to `institutions` or remain the permanent physical table with an API alias.
3. Whether existing `students.user_id` will become nullable or whether independent SRS student profiles remain a separate compatibility layer.
4. Whether existing `classes`/`streams` will be mapped permanently to `academic_groups` or remain parallel legacy structures.
5. Whether normalized finance replaces existing invoice/payment tables or remains an additive itemization layer.
6. Which module/feature defaults should be enabled for new institutions.
7. Whether platform support administrators may access tenant data under explicit audited impersonation, and under what controls.
8. Which foundation features must be `FORCED_ON` (recommended: tenant administration, authorization, audit, core academic structure).
9. Whether `E` in `F = G ∧ T ∧ D ∧ E` is required for edition/entitlement enforcement in this release or always true.
10. Whether assignment marks are standalone or always roll into an assessment component.
11. Whether result approval stages are fixed in order or configurable per faculty/programme while preserving the required chain.
12. Whether legacy `grades` are backfilled into new course results or only linked for reference.
13. Whether one transcript snapshot per student per request or a new immutable version per issue.
14. Which resource scopes are mandatory per role, especially for lecturers, coordinators, deans, and exam officers.

---

## 18. Appended Requirement Traceability

### 18.1 Academic configuration requirements

| Requirement | Statement summary | Plan coverage |
|---|---|---|
| ACF-001 | Unified academic management engine for secondary and higher education | Phase 3, section 6.4 |
| ACF-002 | Institutions independently enable/disable academic capabilities | Phases 2 and 3 |
| ACF-003 | Institution-type-based default configurations | Phase 3 presets |
| ACF-004 | Custom academic configuration regardless of institution type | Phase 3 |
| ACF-005 | Feature dependencies enforced | Phases 2 and 3 |
| ACF-006 | Disabling a feature does not delete history | Phases 2 and 3; all academic phases |
| ACF-007 | Re-enabling restores access to existing records | Phases 2 and 3 |
| ACF-008 | Feature configuration is tenant-isolated | Phases 1, 2, and 3 |
| ACF-009 | Feature changes audited with actor, timestamp, previous/new values | Phase 2 audit; Phase 3 |
| ACF-010 | Feature availability and permissions evaluated independently | Phase 2 decision engine |

### 18.2 Feature management requirements

| Requirement | Statement summary | Plan coverage |
|---|---|---|
| FMS-001 | Centralized feature management for all registered modules/features | Phase 2 registry and manifests |
| FMS-002 | Platform administrators enable/disable features globally | Phase 2 modes and platform UI |
| FMS-003 | Platform controls availability per tenant | Phase 2 tenant policies |
| FMS-004 | Tenants configure within platform boundaries | Phase 2 ceilings and tenant config |
| FMS-005 | `DISABLED`, `AVAILABLE`, `FORCED_ON` modes | Phase 2 schema and decision engine |
| FMS-006 | Parent restrictions cascade | Phase 2 hierarchy and dependency validation |
| FMS-007 | Disabling does not delete historical data | Phase 2 and all domain phases |
| FMS-008 | Standardized registry exposed by all modules | Phase 2 module manifests |

### 18.3 Appended RBAC requirements

| Requirement | Statement summary | Plan coverage |
|---|---|---|
| RBAC-001 | Centralized authorization engine | Phase 2 access service |
| RBAC-002 | Module access independent of CRUD permissions | Phase 2 formulas and feature checks |
| RBAC-003 | Custom actions beyond CRUD | Phase 2 permission catalogue |
| RBAC-004 | Platform defines maximum tenant permissions | Phase 2 platform ceilings |
| RBAC-005 | Tenants assign only allowed permissions | Phase 2 tenant policy validation |
| RBAC-006 | Custom roles | Phase 2 roles |
| RBAC-007 | Multiple role assignments | Phase 2 `user_roles` and union evaluation |
| RBAC-008 | Individual user overrides | Phase 2 overrides |
| RBAC-009 | User deny overrides role grants | Phase 2 decision order |
| RBAC-010 | Default deny | Phase 2 engine |
| RBAC-011 | Resource-level restrictions | Phase 2 scopes; Phase 8 enforcement |
| RBAC-012 | Backend authorization independent of frontend | Phase 2 and every endpoint phase |
| RBAC-013 | Authorization changes auditable | Phase 2 audit |
| RBAC-014 | Same engine for web, mobile, APIs, background services | Phase 2 shared service; Phase 9 jobs |
| RBAC-015 | Tenant boundaries on all tenant-owned resources | Phase 1 guards; all phases |
| RBAC-016 | Permission changes invalidate caches | Phase 2 versioned payload and invalidation |

Core RBAC requirements at `srs.md:2802-2818` are also assigned to Phase 2: default deny, backend authority, no frontend-only authorization, platform precedence, direct-API blocking, per-operation checks, audit, multiple roles, and multi-institution membership.

### 18.4 Acceptance scenarios

| Scenario | Expected outcome | Phase |
|---|---|---|
| Platform disables Finance | Finance unavailable to all tenants | 2, 9 |
| Platform enables Finance | Tenants activate per policy | 2, 9 |
| Tenant disables Finance | Finance unavailable to that tenant | 2, 9 |
| Tenant enables Finance | Only authorized users access it | 2, 9 |
| Bursar has read/create | View/create allowed | 2, 9 |
| Bursar updates/deletes | Denied | 2, 9 |
| Platform blocks Finance delete | Tenant cannot grant it to any role | 2 |
| Tenant tries to grant blocked permission | Backend rejects | 2 |
| Student views another student's private records | Denied | 2, 4 |
| Teacher views unassigned class | Denied | 2, 6, 8 |
| Platform disables assignment management | Unavailable to all tenants | 2, 8 |
| Tenant disables assignment management | Unavailable within tenant | 2, 8 |
| Feature re-enabled | Historical records accessible per permissions | 2, 3, 8 |
| User has two roles | Grants combine subject to deny/ceilings | 2 |

### 18.5 University academic workflow coverage

| Workflow area | Plan coverage |
|---|---|
| Course registration and validation | Phases 5 and 7 |
| Lecturer/course coordinator assignment | Phase 6 |
| Assignment creation, publication, submission, versioning, grading | Phase 8, section 11.2 |
| Assessment components and examinations | Phase 8, section 11.3 |
| Marks entry, import, draft, submit, correction, audit, lock | Phase 8, section 11.3 |
| Grading scales, GPA/CGPA, carry-over, supplementary, repeat, exemption | Phase 8, section 11.4 |
| Course/semester/cumulative results | Phase 8, section 11.4 |
| Department/faculty/exam-office/senate approval | Phase 8, section 11.4 |
| Result publication, slips, transcripts, graduation records | Phases 8 and 10 |
| Student/lecturer/department/faculty/admin academic reports | Phase 10 |
| Historical integrity and feature-disable retention | Phases 2, 3, 8, and 10 |

---

## 19. Definition of Done

A phase is complete only when:

- Backend models, schemas, services, routes, and migrations are implemented.
- Tenant isolation, feature availability, permission ceilings, overrides, and resource scope are enforced on every new endpoint.
- Configuration changes and sensitive actions are audited; authorization cache versions are invalidated.
- Frontend screens consume live APIs and handle loading, empty, error, disabled, locked, parent-disabled, and unauthorized states with denial reasons.
- Existing routes and pages pass regression checks.
- Backend import check and migrations pass, including upgrade/downgrade validation.
- Frontend typecheck and route check pass.
- Phase-specific unit, integration, API, frontend, and security tests pass.
- Acceptance criteria for the phase are demonstrated.
- Appended requirement coverage is recorded for `ACF-001` to `ACF-010`, `FMS-001` to `FMS-008`, RBAC requirements, and the university academic workflow scenarios.
- Official academic records (marks, results, transcripts) are versioned, immutable after publication, and never deleted by feature changes.
- Documentation and OpenAPI output are updated.
