# SRS v1.1 + v1.2 Implementation Plan — Notification Service, Attendance Analysis, Personalized Timetable, University Enrollment

**Source:** SRS v1.1 (Notification Service Architecture + Attendance Analysis) + SRS v1.2 (Personalized Timetable + University Course Enrollment)  
**Status:** Plan Only — Not Yet Implemented  
**Constraint:** Zero breaking changes to existing phases 0-10 (83 routes, 30 tables)

---

## New Database Tables

| Table | Purpose | Depends On |
|-------|---------|------------|
| `notification_settings` | Per-school mode, channel_order, activated_channels, quiet hours | — |
| `notification_templates` | Per-school/event/channel/language templates with {{variables}} | — |
| `notification_logs` | Immutable audit of every notification attempt | — |
| `university_course_enrollments` | student_id, course_id, academic_year, term, enrolled_at, status | students table |

---

## Phase A: Notification Service Backend (SRS v1.1)

**Goal:** Multi-channel notification engine with Ordered Fallback + Broadcast modes.  
**Does not modify:** Any existing routes, models, or schemas.

### A1: Database Models (`backend/app/db/models/notifications.py`)

| Model | Fields |
|-------|--------|
| `NotificationSettings` | id, school_id, mode (ordered_fallback\|broadcast), channel_order (JSON), activated_channels (JSON), whatsapp_enabled, sms_enabled, email_enabled, inapp_enabled, quiet_hours_start, quiet_hours_end, created_at, updated_at |
| `NotificationTemplate` | id, school_id, event_type, channel (whatsapp\|sms\|email\|inapp), language (FR\|EN), template_text, is_active, created_at, updated_at |
| `NotificationLog` | id, school_id, event_type, recipient_type, recipient_id, channel, status (sent\|failed\|skipped), provider_id, error_message, created_at |

### A2: Schemas (`backend/app/schemas/notifications/`)

**request.py:**
- `NotificationSettingsRequest` — school_id, mode, channel_order, activated_channels, whatsapp_enabled, sms_enabled, email_enabled, inapp_enabled, quiet_hours_start, quiet_hours_end
- `NotificationTemplateRequest` — school_id, event_type, channel, language, template_text, is_active
- `NotificationSendRequest` — event_type, recipients (list of {type, id, phone, email}), variables (dict), mode (optional override), priority

**response.py:**
- `NotificationSettingsResponse` — id, school_id, mode, channel_order, activated_channels, whatsapp_enabled, sms_enabled, email_enabled, inapp_enabled, quiet_hours_start, quiet_hours_end, created_at, updated_at
- `NotificationTemplateResponse` — id, school_id, event_type, channel, language, template_text, is_active, created_at, updated_at
- `NotificationSendResponse` — event_type, total_recipients, results (list), mode_used
- `NotificationLogResponse` — id, school_id, event_type, recipient_type, recipient_id, channel, status, provider_id, error_message, created_at
- `NotificationLogListResponse` — items, total, page, limit

### A3: API Routes (`backend/app/modules/notifications/router.py`)

**Existing stub replaced with full implementation:**

| Endpoint | Method | Role | Description |
|----------|--------|------|-------------|
| `/notifications/settings` | POST | SCHOOL_ADMIN/PRINCIPAL/SUPER_ADMIN | Save notification settings |
| `/notifications/settings` | GET | All authenticated | Get settings for current school |
| `/notifications/templates` | POST | SCHOOL_ADMIN/PRINCIPAL/SUPER_ADMIN | Create notification template |
| `/notifications/templates` | GET | All authenticated | List templates with filters |
| `/notifications/send` | POST | All roles (scoped by school_id) | Send via multi-channel engine |
| `/notifications/logs` | GET | SCHOOL_ADMIN/PRINCIPAL/SUPER_ADMIN | View immutable delivery logs |

**Notification Engine Logic:**
- Mode A (Ordered Fallback): Try channels in configured order, stop on first success
- Mode B (Broadcast): Send to all activated channels
- Template rendering replaces `{{studentName}}`, `{{classDisplay}}`, `{{amount}}`, `{{date}}`, etc.
- Every attempt logged immutably to `notification_logs`

**No changes to existing routers or models.**

### A4: Migration
- `alembic revision --autogenerate -m "notification tables v1.1"`
- Creates `notification_settings`, `notification_templates`, `notification_logs`

---

## Phase B: Attendance Analysis & Reports (SRS v1.1 FR-6.10, FR-6.11)

**Goal:** Rich attendance analytics and reports.  
**Does not modify:** Existing attendance routes or models.

### B1: Database
- No new tables required (uses existing `student_attendance`, `teacher_attendance`, `enrollments`, `students`)
- Optional: `attendance_reports` cache table for materialized views (deferred to Phase C if needed)

### B2: API Routes

| Endpoint | Method | Role | Description |
|----------|--------|------|-------------|
| `/reports/attendance/analysis` | GET | SCHOOL_ADMIN/PRINCIPAL/TEACHER | Present/Absent/Late/Excused counts & % per student/subject/day/period |
| `/reports/attendance/class-council` | GET | PRINCIPAL | Class Council report with summary + remarks |
| `/reports/attendance/individual` | GET | PARENT/STUDENT | Individual student report + trend chart |
| `/reports/attendance/comparative` | GET | ADMIN/PRINCIPAL | Comparative: Stream A vs B, Term 1 vs 2 |
| `/reports/attendance/teacher` | GET | PRINCIPAL | Teacher attendance: present days, absences, substitutes |

### B3: Frontend
- `frontend/app/(app)/reports/attendance/page.tsx` — Attendance analysis dashboard with 4 report types

---

## Phase C: Personalized Timetable + University Course Enrollment (SRS v1.2)

**Goal:** Students see only Class+Stream subjects (Primary/Secondary) or enrolled courses (University). Teachers see only assigned subjects/streams.  
**Does not modify:** Existing timetable routes or models.

### C1: Database Models (`backend/app/db/models/university.py`)

| Model | Fields |
|-------|--------|
| `UniversityCourseEnrollment` | id, school_id, student_id, course_id, academic_year, term, enrolled_at, status |

**Extend `Timetable` model:** Add nullable `course_id` FK for university courses not tied to class/stream.

### C2: API Routes

| Endpoint | Method | Role | Description |
|----------|--------|------|-------------|
| `/university/course-enrollments` | POST/GET | STUDENT | Enroll in/view courses |
| `/university/course-enrollments/:id` | PATCH/DELETE | STUDENT | Update/drop enrollment |
| `/timetable/personal` | GET | STUDENT/TEACHER | Personalized timetable |
| `/timetable/personal/pdf` | GET | STUDENT/TEACHER | Download personalized timetable PDF |

**Timetable Filtering Logic:**
- Primary/Secondary: Filter by student's `enrollments.class_id` + `stream_id`
- University: Filter by student's `university_course_enrollments.course_id`
- Teachers: Filter by `teacher_assignments.teacher_id`

### C3: Frontend
- `frontend/app/(app)/timetable/personal/page.tsx` — Personalized timetable view
- `frontend/app/(app)/university/enrollments/page.tsx` — Course enrollment/drop screen

---

## Phase D: Wire Notification Engine into Existing Domain Events

**Goal:** Automatically send notifications when domain events occur.  
**Does not modify:** Existing endpoint behavior — only adds notification calls after successful operations.

| Event | Trigger Location | Channels | Recipients |
|-------|-----------------|----------|------------|
| `ABSENCE_RECORDED` | `POST /attendance/student` (when status=ABSENT) | Ordered Fallback | Parents of student |
| `REGISTRATION_APPROVED` | `POST /admission/enroll` | Ordered Fallback | Parent + Student |
| `RESULTS_PUBLISHED` | `POST /academics/report-cards/{id}/publish` | Ordered Fallback | Parent + Student |
| `PAYMENT_CONFIRMED` | MoMo callback + Cash payment confirmed | Broadcast | Parent + Student + Bursar (in-app) |
| `PROMOTION_DECISION` | `PATCH /promotion/results/:id` | Ordered Fallback | Parent + Student |
| `TIMETABLE_CHANGED` | `POST /attendance/timetable/publish` | Broadcast | Teachers + Students + Parents |

**Implementation:** After each successful domain operation, call `POST /notifications/send` with event_type, recipients, and variables. Failures are logged but do not roll back the domain operation.

---

## Phase E: Testing & Verification (No Regressions)

| Test | Target |
|------|--------|
| All 83 existing routes still mount | `len(app.routes) == 83` |
| All 30 existing tables still exist | No table dropped |
| Notification send (ordered fallback) | Stop on first success |
| Notification send (broadcast) | All channels attempted |
| Attendance analysis < 2s | For 1000 students |
| University course enrollment | Course appears on timetable only after enrollment |
| PII isolation | Parent cannot see other students' timetables |
| Frontend TypeScript | `tsc --noEmit` zero errors |
| Backend imports | `from app.main import app` succeeds |

---

## Execution Order (Dependency-First — Never Modify Existing Code)

```
Phase A1: DB models (notifications)        → creates 3 new tables only
Phase A2: Schemas (notifications)          → new files only
Phase A3: API router (notifications)       → replaces stub, no existing routes touched
Phase A4: Migration (alembic)              → adds tables, no existing migrations changed
Phase A5: Frontend (notification screens)  → new pages only

Phase B1: Attendance analysis API          → new endpoints only
Phase B2: Frontend (attendance reports)    → new pages only

Phase C1: DB models (university enrollment) → extends Timetable nullable FK only
Phase C2: Schemas (university)              → new files only
Phase C3: API router (university)           → new endpoints only
Phase C4: Frontend (personal timetable)     → new pages only

Phase D: Wire notifications into existing routers → adds POST /notifications/send calls AFTER successful domain ops; existing endpoints unchanged
Phase E: Testing → verify 83 routes, 30 tables, frontend compile
```

---

## Rollback Plan

If any phase causes issues:
1. Database: New tables can be dropped without affecting existing 30 tables
2. Schemas: New files can be deleted without affecting existing imports
3. API: New routes can be removed without affecting existing 83 routes
4. Frontend: New pages can be deleted without affecting existing pages
5. Phase D: Remove notification service calls from existing routers (revert to stub behavior)

---

**Definition of Done for each phase:**
- [ ] Backend: `from app.main import app` succeeds
- [ ] Backend: All 83 + new routes mount in OpenAPI
- [ ] Frontend: `tsc --noEmit` zero errors
- [ ] Database: New tables created, existing 30 unchanged
- [ ] No existing API behavior changed
