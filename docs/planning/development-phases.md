# Phase-by-Phase Development Plan — CBS School Management System

**Approach:** Dependency-first. For each phase, backend (API + migrations + jobs) is completed before the corresponding frontend screens are built. Frontend screens consume the just-built backend endpoints (live or mocked contract). No phase begins until its dependency phases are green.

**Stack:** Next.js + NestJS + PostgreSQL + Prisma + Redis + BullMQ  
**Total Duration:** ~18 weeks  
**QA Gate:** Each phase ends with lint + typecheck + tests + a demo of that phase's acceptance criteria.

---

## Dependency Map (Backend → Frontend)

```
Phase 0: Foundation & Identity        (root — nothing depends on it)
Phase 1: Academic Structure           → depends on Phase 0
Phase 2: Teacher Management           → depends on Phase 0, Phase 1
Phase 3: Admission & Enrollment       → depends on Phase 0, Phase 1, Phase 7 (invoice)
Phase 4: Academics (Grading)          → depends on Phase 0, Phase 1, Phase 2
Phase 5: Attendance & Timetable       → depends on Phase 0, Phase 1, Phase 2
Phase 6: Fees & Payments              → depends on Phase 0, Phase 1, Phase 3
Phase 7: Promotion Engine             → depends on Phase 0, Phase 1, Phase 3, Phase 4, Phase 6
Phase 8: Report Cards & PDFs          → depends on Phase 0, Phase 1, Phase 4, Phase 6
Phase 9: Parent Portal & Notifications→ depends on Phase 0, Phase 3, Phase 4, Phase 6, Phase 7
Phase 10: Reports, Dashboards, Polish → depends on ALL phases
```

---

## Phase 0 — Foundation & Identity (Weeks 1-2)

**Goal:** Auth, multi-tenancy, RBAC, tenant-scoped DB, audit logging foundation.

### Backend (Week 1)
- [ ] Repo init, NestJS scaffold, Prisma schema (migrations 001-002: schools, users, teachers, students, parents, parent_links)
- [ ] Auth module: register (school onboarding), login, refresh, logout, password reset request/confirm
- [ ] JWT (access 24h / refresh 7d), bcrypt, httpOnly refresh cookie
- [ ] Guards: AuthGuard, RolesGuard, TenantGuard (school_id injection)
- [ ] Prisma middleware: tenant scoping (fail-closed)
- [ ] Audit log service + middleware (auto-capture user/action/entity)
- [ ] Swagger/OpenAPI setup at /api/docs
- [ ] Health endpoints (/health, /ready)
- [ ] Tests: auth flows, tenant isolation (fail-closed tests)

### Frontend (Week 2) — depends on Backend Week 1
- [ ] Auth screens: login, register (school onboarding), password reset
- [ ] Auth Zustand store (session, refresh, logout)
- [ ] Next.js middleware: route protection, locale, redirect unauthenticated
- [ ] Layout shell: sidebar, topbar, locale toggle (FR/EN)
- [ ] `/auth/me` profile endpoint consumption
- [ ] Tests: auth UI, protected route redirect

**Phase 0 Acceptance:** Super Admin can register a school, log in as school admin, JWT carries school_id+role, cross-tenant queries rejected.

---

## Phase 1 — Academic Structure (Weeks 3-4)

**Goal:** Classes, streams, classrooms, subjects, stream assignments (pure data, no teacher/classroom in streams).

### Backend (Week 3) — depends on Phase 0
- [ ] Migrations 003-004: classes, streams, classrooms, subjects, stream_assignments
- [ ] CRUD controllers + services for all 5 entities
- [ ] Validation: unique Class+Stream+Year (409 on duplicate); stream RESTRICT delete if enrollments exist
- [ ] Capacity queries (live stream capacity for admission)
- [ ] Tests: CRUD, uniqueness constraints, capacity

### Frontend (Week 4) — depends on Backend Week 3
- [ ] Screens: Classes list/create/edit, Streams list/create/edit, Classrooms, Subjects, Stream Assignments (grid per year)
- [ ] Capacity indicator badge: `Form 1A 45/45 FULL` / `Form 1B 32/45 Available`
- [ ] `buildClassDisplay()` utility (class.name + stream.name on the fly)
- [ ] Zod forms mirroring backend DTOs
- [ ] Tests: forms, capacity display

**Phase 1 Acceptance:** Admin creates Form 1 + Stream A (cap 45), creates stream assignment for 2026-2027, duplicate assignment rejected, capacity shows 0/45.

---

## Phase 2 — Teacher Management (Week 5)

**Goal:** Teachers, subject+stream assignments, form masters, deactivation.

### Backend (Week 5) — depends on Phase 0, Phase 1
- [ ] Migration 005: teacher_assignments, form_masters
- [ ] Teacher CRUD + deactivate (status = INACTIVE, no hard delete)
- [ ] Secondary: teacher assigned to Subject + many Class/Stream (one row per Class+Stream)
- [ ] Primary: teacher assigned to one Class+Stream (all subjects)
- [ ] Form Master: Teacher + Class + Stream per year (separate from subject teaching)
- [ ] `GET /teachers/my-assignments` (teacher-scoped view)
- [ ] Tests: assignment uniqueness, deactivation blocks login

### Frontend (Week 5) — depends on Backend Week 5
- [ ] Screens: Teacher list/create/edit/deactivate, teacher assignments (subject + classes/streams), form masters
- [ ] Teacher view: only assigned subjects + streams
- [ ] Tests: assignment UI, deactivation

**Phase 2 Acceptance:** Admin assigns a secondary teacher to Maths in Form 1A and Form 1B; teacher sees only those streams; deactivated teacher cannot log in.

---

## Phase 3 — Admission & Enrollment (Weeks 6-7)

**Goal:** Admission wizard, enrollment, capacity check, parent links, auto-invoice.

### Backend (Week 6) — depends on Phase 0, Phase 1, Phase 7 (fee structures)
- [ ] Migration 006: enrollments
- [ ] Student CRUD
- [ ] Enrollment: one row per student per year (unique constraint); capacity check live; auto-assign cycle from class; track/series logic per level
- [ ] Auto-create invoice on admission (fee structures for class + year)
- [ ] Parent link: parent + student + relationship + verified
- [ ] Transfer: old enrollment marked Transferred, new enrollment created, audit + reason
- [ ] Tests: enrollment uniqueness, capacity full (409 unless override), invoice auto-creation

### Frontend (Week 7) — depends on Backend Week 6
- [ ] Admission wizard (multi-step): Student Info → Section → Class → Auto Cycle → Track → Series → Stream → Classroom (auto) → Confirm
- [ ] Student list with filters
- [ ] Enrollment list per class/stream
- [ ] Parent link screen
- [ ] Transfer screen (reason + audit)
- [ ] Tests: wizard flow, capacity display, enrollment creation

**Phase 3 Acceptance:** Admit student as Form 1B → enrollment created → invoice 290,000 auto-created (POC 9.4).

---

## Phase 4 — Academics: Assessments, Grading, Remarks (Weeks 8-9)

**Goal:** Assessments, grade entry, auto-average/rank/mention, remark rules, term lock, grade history.

### Backend (Week 8) — depends on Phase 0, Phase 1, Phase 2
- [ ] Migration 009: assessments, grades, grade_history, remark_rules, report_cards
- [ ] Assessment CRUD (teacher only for assigned subject+stream)
- [ ] Grade entry: `0 <= mark <= max_mark`; writes grade_history; teacher-scoped
- [ ] Auto-calc: term average = (Seq1+Seq2)/2; annual average = (T1+T2+T3)/3
- [ ] Auto rank per stream + class; mention
- [ ] Remark rules: admin configures ranges; system auto-applies (teacher cannot invent remarks)
- [ ] Optional teacher note (max 100 chars, config-gated)
- [ ] Term lock/unlock (Principal + reason + audit)
- [ ] Tests: grade range validation, auto-average, rank, remark rules, term lock

### Frontend (Week 9) — depends on Backend Week 8
- [ ] Screens: Assessment creation, grade entry grid (students × assessments), remark display, remark rules config, term lock/unlock
- [ ] Grade entry inline edit with range validation + optimistic update
- [ ] Student view: sequence marks, term average, rank, remarks (read-only)
- [ ] Tests: grade entry UI, remark auto-display

**Phase 4 Acceptance:** Teacher enters 15/20 → remark auto-appears → student sees it (POC 9.4).

---

## Phase 5 — Attendance & Timetable (Weeks 10-11)

**Goal:** Student + teacher attendance, timetable generator (conflict-free), attendance %.

### Backend (Week 10) — depends on Phase 0, Phase 1, Phase 2
- [ ] Migration 010: student_attendance, teacher_attendance, timetable
- [ ] Student attendance mark: Present/Absent/Late/Excused; teacher-scoped; same-day edit only
- [ ] Form master full-day attendance for stream
- [ ] Auto SMS to parent on absence (job)
- [ ] Attendance %: present / total periods per student per term/year
- [ ] Teacher attendance mark (admin/principal)
- [ ] Substitute teacher: attendance linked to original subject
- [ ] Timetable settings (days, periods, times)
- [ ] Timetable auto-generate: conflict detection (teacher double-book, classroom double-book, stream 2 subjects same period)
- [ ] Publish + notify
- [ ] Tests: conflict detection, attendance %, SMS trigger

### Frontend (Week 11) — depends on Backend Week 10
- [ ] Screens: Mark student attendance, form master full-day, teacher attendance, attendance % reports
- [ ] Timetable: settings, generate draft, drag-to-adjust, publish, view personal timetable (teacher + student), PDF download
- [ ] Conflict warnings UI
- [ ] Tests: attendance marking, timetable view

**Phase 5 Acceptance:** Teacher marks absent → parent SMS sent → attendance % updates; timetable generated with no double-booking → student + teacher view (POC 9.4).

---

## Phase 6 — Fees & Payments (Weeks 12-13)

**Goal:** Fee structures, invoices, cash payments, MoMo (initiate + callback webhook), receipts PDF/QR, reversals.

### Backend (Week 12) — depends on Phase 0, Phase 1, Phase 3
- [ ] Migration 007-008: fee_structures, invoices, payments, receipts
- [ ] Fee structure CRUD
- [ ] Invoice: auto on admission; total/paid/balance/status
- [ ] Cash payment (bursar): record → update invoice → receipt → audit
- [ ] MoMo: initiate (pending + provider call), callback webhook (signature + IP, 200 immediate, async job), verify via provider API, confirm/mismatch/failed, idempotency (momo_transaction_id unique), timeout pending → failed (10 min job)
- [ ] Receipt: number REC-YYYY-XXXXX, PDF + QR (S3), download log
- [ ] Reversal request (bursar): system → MoMo, log reversal, old payment status=Reversed
- [ ] Bursar view-only for MoMo (no create/edit/delete); DB trigger reject confirmed MoMo updates
- [ ] Tests: MoMo success/mismatch/duplicate, cash payment, reversal, receipt generation (<10s), idempotency

### Frontend (Week 13) — depends on Backend Week 12
- [ ] Screens: Fee structures, invoices list (student filter, status filter), cash payment entry, MoMo initiate (invoice + amount + phone + provider + idempotency key)
- [ ] MoMo flow: polling status → CONFIRMED → receipt download button
- [ ] Receipt view/download (signed URL)
- [ ] Bursar: MoMo payments view (search, export), reversal request
- [ ] Student/Parent: fees summary, receipt download
- [ ] Tests: payment UI, MoMo polling, receipt download

**Phase 6 Acceptance:** Pay via MoMo → receipt auto-generated < 2s, bursar did not touch, student downloads receipt (POC 9.4).

---

## Phase 7 — Promotion Engine (Week 14)

**Goal:** Promotion rules, automatic promotion engine, results, track/series choice, graduation.

### Backend (Week 14) — depends on Phase 0, Phase 1, Phase 3, Phase 4, Phase 6
- [ ] Migration 011: promotion_rules, promotion_results
- [ ] Promotion rules CRUD (min average, max failed subjects, min attendance, fees must be paid, exam required, repeat limit)
- [ ] Promotion engine: annual average, failed subjects count, attendance %, fees balance, exam gate; decision = PROMOTED / REPEAT / COUNCIL / BLOCKED / GRADUATED
- [ ] Auto-assign next class (mapping table); next stream by capacity
- [ ] Track/series transitions (Form 3 → Form 4 awaiting track; Form 5 → Lower Sixth awaiting track+series)
- <5s for 1000 students (async job)
- [ ] New enrollment row for next year; old kept with status
- [ ] Fees block: promoted — blocked by fees; auto-unblock on payment
- [ ] Tests: all decision paths, fees block, exam gate, repeat limit, graduation

### Frontend (Week 14) — depends on Backend Week 14
- [ ] Screens: Promotion rules config, run promotion (principal), promotion results dashboard (per class: total/promoted/repeat/council/blocked/graduated), approve/adjust one student
- [ ] Parent portal: track/series choice after promotion
- [ ] Student/Parent: view promotion decision + reason
- [ ] Promotion list PDF
- [ ] Tests: run promotion UI, track choice UI

**Phase 7 Acceptance:** Promotion run for 90 students in 1 click → Form 1 → Form 2 auto; Form 3 → Awaiting Track (POC 9.4).

---

## Phase 8 — Report Cards & PDFs (Week 15)

**Goal:** Report card generation (PDF, bilingual, QR), download, logging.

### Backend (Week 15) — depends on Phase 0, Phase 1, Phase 4, Phase 6
- [ ] Report card generation job: build PDF for all students in Stream/Class + Term (subjects, Seq1, Seq2, average, remark, overall average, rank, mention, overall remark, principal signature, QR)
- [ ] Bilingual: FR Bulletin if section=FR, EN Report Card if section=EN
- [ ] PDF upload to S3; report_cards record (pdf_url, status)
- [ ] Download endpoint: logs downloaded_at + downloaded_by
- [ ] Tests: report card generation (<10s for 45 students), bilingual output, download logging

### Frontend (Week 15) — depends on Backend Week 15
- [ ] Screens: Principal generate report cards, student/parent view + download report card PDF
- [ ] PDF preview + download
- [ ] Tests: report card download

**Phase 8 Acceptance:** Report card PDF generated with subjects, averages, remarks, QR; downloadable by student/parent.

---

## Phase 9 — Parent Portal & Notifications (Week 16)

**Goal:** Multi-child dashboard, pay, justify absence, track choice, notifications, messaging.

### Backend (Week 16) — depends on Phase 0, Phase 3, Phase 4, Phase 6, Phase 7
- [ ] Parent portal endpoints: children list, per-child dashboard (grades, report cards, attendance, timetable, fees, receipts, promotion, teachers)
- [ ] Pay via MoMo for child (reuse Phase 6 flow)
- [ ] Justify absence (upload note) → form master approves → excused
- [ ] Track/series choice (reuse Phase 7)
- [ ] Notifications: SMS + in-app (absence, grade published, receipt, promotion, timetable change)
- [ ] Parent-teacher messaging (config-gated)
- [ ] Tests: multi-child isolation (parent cannot see other students)

### Frontend (Week 16) — depends on Backend Week 16
- [ ] Screens: Parent dashboard (switch between children), per-child view, pay, justify absence (upload), notifications list, messages
- [ ] Tests: child switching, payment for child, justify upload

**Phase 9 Acceptance:** Parent sees 2 children → pays → downloads receipt + report card (POC 9.4).

---

## Phase 10 — Reports, Dashboards & Polish (Weeks 17-18)

**Goal:** Dashboard KPIs, CSV/PDF exports, audit logs, final POC acceptance, bug fixes.

### Backend (Week 17) — depends on ALL phases
- [ ] Dashboard KPIs per role (admin/platform, principal/academics, bursar/fees, teacher/my classes, student/my grades, parent/my children)
- [ ] Reports: fee report, attendance report, promotion list, grade list — CSV/PDF export
- [ ] Audit logs viewer (search by entity/user/date)
- [ ] Performance tuning: indexes, query promotion engine <5s, report cards <10s
- [ ] Tests: full POC acceptance suite (SRS 9.4 all 8 criteria)

### Frontend (Week 18) — depends on ALL phases
- [ ] Dashboard screens per role
- [ ] Reports/export screens
- [ ] Audit logs screen
- [ ] Final polish: responsive fixes, i18n completeness, loading states, error handling
- [ ] E2E: Playwright all POC acceptance paths
- [ ] Pre-release security checklist (Security & Audit doc)

**Phase 10 Acceptance:** All 8 POC acceptance criteria pass (SRS 9.4); lint + typeclean + tests green; security checklist complete.

---

## Phase Gate Summary

| Phase | Backend First? | Frontend After? | Depends On |
|-------|---------------|-----------------|------------|
| 0 Identity | ✓ | ✓ | — |
| 1 Academic Structure | ✓ | ✓ | 0 |
| 2 Teachers | ✓ | ✓ | 0, 1 |
| 3 Admission & Enrollment | ✓ | ✓ | 0, 1, 6 (fee structures) |
| 4 Academics | ✓ | ✓ | 0, 1, 2 |
| 5 Attendance & Timetable | ✓ | ✓ | 0, 1, 2 |
| 6 Fees & Payments | ✓ | ✓ | 0, 1, 3 |
| 7 Promotion | ✓ | ✓ | 0, 1, 3, 4, 6 |
| 8 Report Cards | ✓ | ✓ | 0, 1, 4, 6 |
| 9 Parent Portal | ✓ | ✓ | 0, 3, 4, 6, 7 |
| 10 Reports, Dashboards, Polish | ✓ | ✓ | ALL |

**Rule:** Frontend screens for phase N are only built after phase N backend endpoints are stable (or the OpenAPI contract is frozen and mocked). Backend for phase N never starts before all dependency phases' backend is green.

---

**End of Development Plan.**