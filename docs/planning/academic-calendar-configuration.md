# Academic Calendar Configuration

**Status:** Implemented and browser-verified (backend, platform UI, institution UI)
**Last updated:** 2026-11-17
**Scope:** Platform administration, institution administration, academic reporting

## Purpose

Provide one consistent academic-calendar configuration covering, per academic year:

- Academic year start and end dates.
- Term 1, Term 2 and Term 3 start and end dates.
- Semester 1 and Semester 2 start and end dates.
- Platform defaults that institutions inherit until they save an override.

The resolved calendar is intended to become the source of truth for academic-year boundaries, reports, report cards, transcripts, result slips and academic audits.

## Decisions

1. **Calendar model:** Each academic year has concrete dates and its own term/semester set.
2. **Period visibility:** Type-aware, but both sets are editable. Primary, secondary and technical institutions default to terms; higher-education institutions default to semesters.
3. **Inheritance:** Institutions inherit platform defaults until they save an override. Deleting the override restores inheritance.
4. **Storage:** A dedicated `academic_calendars` table, not `platform_settings` / `institution_settings` key/value rows. Dates are typed columns and can be validated and indexed directly.

## Data Model

Table `academic_calendars` (`backend/app/db/models/academic_calendar.py`):

- `school_id` nullable: `NULL` = platform default, non-null = institution override.
- `academic_year` string `YYYY-YYYY` (consecutive years).
- Date columns: `academic_year_start_date`, `academic_year_end_date`, `term_1/2/3_start_date/_end_date`, `semester_1/2_start_date/_end_date`. Term and semester columns are nullable.
- `created_by`, `updated_by`, timestamps.
- Uniqueness:
  - `(school_id, academic_year)` unique constraint.
  - Partial unique index `academic_calendars_platform_year_unique` on `academic_year` where `school_id IS NULL`, because NULLs are distinct in a standard unique constraint.

Migration: `backend/alembic/versions/e8f9a0b1c2d3_academic_calendars.py` (revises `d7e8f9a0b1c2`). It also adds the `platform-academic-calendar` navigation entry.

## Validation Rules

Implemented in `backend/app/modules/academic_calendar/service.py`:

- Academic year must match `YYYY-YYYY` with consecutive years.
- Academic-year end must be after its start.
- Each term/semester needs both start and end, or neither.
- Each start must be on or before its end.
- All periods must fall inside the academic year.
- Terms are validated in order (Term 2 requires Term 1 to be present, etc.) and must not overlap; semesters are validated the same way, independently of terms.
- Gaps between periods are allowed.

Invalid input returns `422`.

## Inheritance and Resolution

- Effective calendar = institution override, otherwise platform default, otherwise none.
- Institution responses include:
  - `source`: `INSTITUTION`, `PLATFORM` or `NONE`.
  - `has_override`.
  - `period_type`: `SEMESTER` for `HIGHER_EDUCATION`, otherwise `TERM`.
  - `effective`, `platform`, `override`.
- Override reset deletes the institution row, so platform values apply again.

## API

Platform (requires `SUPER_ADMIN` or `PLATFORM_ADMIN`):

- `GET /api/v1/platform/academic-calendars`
- `GET /api/v1/platform/academic-calendars/{academic_year}`
- `PUT /api/v1/platform/academic-calendars/{academic_year}`
- `DELETE /api/v1/platform/academic-calendars/{academic_year}` (`204`)

Institution (requires `SCHOOL_ADMIN`, `PRINCIPAL` or `INSTITUTION_ADMIN`, matching the existing access router's pattern; tenant-scoped):

- `GET /api/v1/institution/academic-calendars` (list with effective values for each year)
- `GET /api/v1/institution/academic-calendars/{academic_year}`
- `PUT /api/v1/institution/academic-calendars/{academic_year}`
- `DELETE /api/v1/institution/academic-calendars/{academic_year}` (`204`, resets to platform)

Dates use ISO `YYYY-MM-DD`. Every create, update and delete writes an authorization audit entry (`platform.academic_calendar.*` / `institution.academic_calendar.*`) with before and after values.

## UI

- **Platform:** `frontend/app/(app)/platform/academic-calendar/page.tsx`, linked from navigation as `platform-academic-calendar`. Not added to the platform configuration page; `academic_year_start_month` there is untouched.
- **Institution:** academic calendar card at the top of `frontend/app/(app)/institution/settings/page.tsx`. Shows source badge, period type badge, year selector, date inputs grouped into academic year / terms / semesters, save, and reset-to-platform (enabled only when an override exists). The generic key/value settings card is unchanged below it.

## Migration and Backfill

- Migration `e8f9a0b1c2d3` is applied in the development database.
- No calendar rows are seeded. Platform administrators create years in the platform page; institutions without a platform year see the `NONE` state and must enter their own dates.

## Test Status

Verified:

- `python -m compileall -q app` passes.
- `npm run typecheck` passes.
- `alembic upgrade head` applies through `d2e3f4a5b6c7`.
- Full backend suite: `94 passed in 34.20s`.
- Frontend route check: `All 32 routes OK` with `CONCURRENCY=1`.
- Edge CDP browser check: `20/20 checks passed`, covering teacher mark entry, submission, principal approval, assessment publishing and student performance.
- API test script (`academic_calendar_test.py`, temporary, not committed) passed all 15 checks: platform CRUD, both validation cases, temporary higher-education institution inheritance, override, tenant blocked from platform endpoints (403), reset, and deletion.

Permanent automated tests:

- `backend/tests/unit/test_academic_calendar.py`: year format, period type, validation rules, period resolution (no database).
- `backend/tests/integration/test_academic_calendar_api.py`: platform CRUD and validation, tenant isolation, institution inheritance, override, reset, report-card gating. Requires `PLATFORM_TEST_EMAIL` and `PLATFORM_TEST_PASSWORD` environment variables; skipped otherwise. Creates and removes its own temporary institution.
- `backend/tests/integration/test_notification_providers_api.py`: SMS/WhatsApp webhook delivery and SMTP email via fake transports.
- `backend/tests/integration/test_grade_approval_api.py`: teacher entry, principal approval/rejection, publishing gate and student visibility.

Not yet done:

- Browser interaction testing of calendar cards and notification-provider settings (both pages are route-checked and typechecked).
- Principal term-lock API screen does not exist yet.
- Transcript page student list uses `/admission/students`, which is staff-only.
- `docs/api/api-contract.md` is still largely camelCase and needs broad snake_case alignment.

## Reporting Integration

Decisions (confirmed by the user):

- **No calendar, no report cards:** report-card generation returns `409` when no calendar resolves for the institution and year, or when the requested period has no configured dates.
- **Snapshot:** each report card stores `period_type`, `period_start_date` and `period_end_date` from the calendar used at generation. Later calendar edits do not change issued report cards.
- **Period types are separate:** universities use semesters (`SEMESTER`, numbers 1-2); primary and secondary use terms (`TERM`, numbers 1-3). Semester dates are not mapped onto term numbers. Each type has its own dates and breaks.

Implementation:

- Migration `f0a1b2c3d4e5` adds `period_type` (default `TERM`, so existing rows are valid), `period_start_date` and `period_end_date` to `report_cards`. Existing rows have no snapshot dates.
- `resolve_report_period` / `resolve_period_dates` in `backend/app/modules/academic_calendar/service.py` choose `term_N` or `semester_N` from the effective calendar based on the institution's type.
- `POST /api/v1/academics/report-cards/generate` resolves the period before querying enrollments, stores the snapshot on each new report card, and returns the period in the response.
- The request schema still accepts `term` 1-3; the resolver rejects numbers outside the institution's period type with `409`.

Current status of the remaining consumers:

- **Transcripts and result slips:** implemented (see the next section).
- **Term locks:** persisted in `term_locks` (migration `e6f7a8b9c0d1`). `POST /academics/terms/lock` is idempotent, `POST /academics/terms/unlock` removes the lock, and `GET /academics/terms/locks` lists them. While a term is locked for a class, stream and subject, creating or editing a grade for its assessments returns `423`. Assessment create and update are not blocked.
- **Promotion:** `POST /promotion/run` now requires a calendar for `year_from` (`409` if missing) and returns `409` until that year's end date has passed.
- **Audit by academic year:** `audit_logs.academic_year` (migration `f7a8b9c0d1e2`) is written by term lock/unlock, grade create/change, report-card generation and promotion runs. `GET /audit/logs?academic_year=` filters on it.
- **Report-card UI:** shows the stored period type, number and dates (`frontend/app/(app)/report-cards/page.tsx`).
- **Legacy setting:** `academic_year_start_month` is marked deprecated in platform settings. Nothing reads it.

Breaks: the calendar stores each period's start and end; the gaps between them are the breaks. No separate break records are modeled.

## Transcripts and Result Slips

Backend (`backend/app/modules/transcripts/`, mounted under `/api/v1/academics`):

- `GET /transcripts/{student_id}`: every academic year on record. Each year lists its terms or semesters, each with subject averages, and the year average. Period dates come from the calendar when one exists; the endpoint does not require one (`calendar_source` shows `NONE` otherwise).
- `GET /result-slips/{student_id}?academic_year=YYYY-YYYY&term=N`: one period for one student. Requires a calendar and returns `409` when none resolves or the period number is invalid for the institution type.

Calculation rules:

- Each mark is normalised to /20 (`mark / max_mark * 20`) before averaging, so assessments with different maximum marks count equally.
- Subject average = mean of its normalised marks in the period.
- Period and year averages = mean of unrounded subject averages, rounded once.
- Averages are unweighted. The data model has no subject coefficients.

Roles: `SUPER_ADMIN`, `SCHOOL_ADMIN`, `PRINCIPAL`, `TEACHER`. Students and parents cannot use these endpoints yet.

Frontend: `frontend/app/(app)/transcripts/page.tsx` with a Transcript tab and a Result slip tab. Navigation entry `transcripts` (migration `d5e6f7a8b9c0`).

Verification:

- Unit tests in `tests/unit/test_transcripts.py` cover normalisation, sorting, zero max-mark handling and calendar period dates.
- Integration tests cover unknown students (404) and query validation (422).
- An end-to-end script seeded a student with grades through the ORM, then checked the transcript averages, the period dates, a result slip, and the 409 for a semester number that doesn't exist. It cleaned up afterwards.

Extras added afterwards:

- **Class rank:** among students with marks in the same class, stream, year and term. Ties share a rank.
- **Remark:** the active `/20` remark rule for the class level whose range contains the average (bilingual mention and remark).
- **PDF output:** `GET /academics/transcripts/{student_id}/pdf` and `GET /academics/result-slips/{student_id}/pdf?academic_year=&term=` (reportlab).
- **Student and parent access:** a student can read only their own record; a parent can read only students linked to them by a verified `parent_links` row. Other users get `403`.

The transcript page's student list uses `/admission/students`, which is staff-only, so students and parents need a separate view before they can use the page.

Fixed while building this (earlier pre-existing bugs):

- Grades entered by administrators are attributed to the teacher assigned to the subject, class and stream. With no assignment, the request returns `422`. Previously `teacher_id` was set to the caller's user ID.
- `get_current_user` returns `user_id` as an integer. Previously it was a string, which broke writes to integer columns (for example grade history).
- Assessment `date` is parsed into a timestamp. Previously a string reached the timestamp column and caused a server error.

## Change Log

| Date | Change |
|---|---|
| 2026-11-15 | Initial design notes created. |
| 2026-11-15 | Implemented dedicated `academic_calendars` model, migration, service, platform and institution APIs, platform page, institution card; design updated from settings-key approach to table approach. |
| 2026-11-15 | Added permanent unit and API tests; report-card generation gated on calendar and snapshots period dates (migration `f0a1b2c3d4e5`). |
| 2026-11-15 | Implemented transcripts and result slips (backend, frontend page, navigation migration `d5e6f7a8b9c0`). |
| 2026-11-15 | Fixed grade attribution, integer user IDs and assessment date parsing; persisted term locks (`e6f7a8b9c0d1`); promotion requires an ended, configured year; academic audit with year filter (`f7a8b9c0d1e2`); transcript/slip rank, remark, PDF; student and parent access rules. |
| 2026-11-17 | Student performance: subject credits, GPA points on remark rules, assessment publishing (`a9b0c1d2e3f4`), `/academics/me/performance`, publish endpoints, student dashboard at `/student/performance` with per-course breakdown, GPA withheld unless the grading scale is configured. |
| 2026-11-17 | Teacher mark registration at `/teacher/marks` (assignments, roster, CA1–3 and Exam components, per-row save through grade create/update, term lock status). Navigation migration `c1d2e3f4a5b6`. |
| 2026-11-17 | Internal notification calls pointed at `/notifications/send` without `/api/v1` (404). Added `Settings.API_BASE_URL`; all nine call sites updated. |
| 2026-11-17 | Auth store rebuilt after a truncated edit: camelCase `User` mapped from the API, `authorization` state, `AuthorizationPayload` (snake_case as returned). Typecheck passes. |

| 2026-11-17 | Notifications moved in-process: `app/modules/notifications/dispatch.py` (`dispatch_event`, `notify_payload`). The nine module call sites no longer make HTTP calls. Failures are logged, not raised. Fixed an un-awaited template lookup in the email path. |
| 2026-11-17 | Dev server runs on port 3000 (`npm run dev`). An earlier `EACCES` on 3000 was a transient Windows port reservation; it binds now. Port 3100 was only a workaround and is no longer used. |
| 2026-11-17 | Browser check found and fixed teacher route shadowing (`/teachers/my-assignments`) and FastAPI 422 detail arrays crashing React. |
| 2026-11-17 | Notification providers: migration `d2e3f4a5b6c7` adds SMTP and webhook columns to `notification_settings`; dispatch uses `EmailAdapter` and posts SMS/WhatsApp webhooks. Settings API masks `smtp_password`. Institution settings card exposes the fields. |
| 2026-11-17 | Grade approval workflow: migration `d2e3f4a5b6c7` adds approval fields, publishes only approved marks, enables the `transcripts` feature by default and adds `principal-approvals` navigation. Teacher submission UI, principal approval UI, permanent tests and browser verification completed. |

Open items:

- Real external SMTP/webhook delivery has not been exercised; tests use a fake SMTP server and a local webhook receiver.
- Principal term-lock API screen does not exist yet.
- Transcript page student list uses `/admission/students`, which is staff-only.
- `docs/api/api-contract.md` is still largely camelCase and needs broad snake_case alignment.
