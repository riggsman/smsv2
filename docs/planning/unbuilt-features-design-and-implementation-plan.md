# Unbuilt features: design and implementation plan

| | |
|---|---|
| Date | 17 December 2026 |
| Scope | The eight features listed as "not testable yet" in `docs/acceptance-criteria.md` §36 |
| Sources | `srs.md` (v1.4.1 branches, v3, UNI addendum), `docs/student_parent.md`, `docs/role_and_access.md`, `docs/planning/edusphere-master-srs-v3-implementation-plan.md` |
| Status | Proposal. Nothing below is built yet. |

---

## 1. Findings: what exists today

I checked each feature against the code on `main` (commit 7610acf).

| # | Feature | State | Evidence in the code |
|---|---|---|---|
| 1 | Fee discounts and scholarships | **Not built** | Invoices store only `total_amount`, `paid_amount`, `balance` and `status`. There is no adjustment table; the owner finance page only mentions discounts in text. |
| 2 | Admission applications workflow | **Partly built** | `student_profiles.application_status` (default `SUBMITTED`) exists, but every admission creates a student straight away. There is no application record, review step or conversion. |
| 3 | School health indicator | **Partly built** | `frontend/components/proprietor/analytics.js` computes academic, fee and enrolment health in the browser. Thresholds are fixed in code (`HEALTH = {passGood: 70, …}`), and the inventory and staff dimensions are missing. |
| 4 | Branch administrators | **Partly built** | `school_branches` (name, code, city) and `student_profiles.branch_id` exist, used only for admission numbers. There is no branch-limited access and no branch on classes or other records. |
| 5 | Student assignments | **Not built** | The `assignments` feature exists in the registry (module 12), but there are no tables, endpoints or pages. The only "assignments" in the code are teacher-to-subject assignments. |
| 6 | Library | **Not built** | Only the `library` feature (module 21) exists in the registry. |
| 7 | Course offerings lifecycle | **Partly built** | `courses` and `course_offerings` exist (status and `lifecycle_stage` default to DRAFT; `primary_teacher_required`). The curriculum workbook import fills them, and timetable visibility reads them. There are no API, lifecycle rules or offering-teacher roles. |
| 8 | University results approval chain | **Not built** | Marks have one approval step (principal: DRAFT → SUBMITTED → APPROVED, which publishes the assessment). There are no stages, result batches, CGPA or graduation. |

## 2. Rules that apply to every feature

Each feature below follows the conventions already in the codebase, so these are not repeated per feature:

- **Migrations** are additive (new tables or nullable columns, an Alembic revision chained after `d4e5f6a7b8c1`). Nothing is dropped.
- **Tenancy.** Every new table has `school_id`. Every query is filtered by the caller's membership school (TEN-001…007), and cross-school references are rejected.
- **Feature registry.** Each feature has a module/feature row and `module.resource.action` permissions in `backend/seed/reference_data.sql`, with a platform policy. Disabling the feature hides it and makes its API refuse requests without deleting data (FMS-007).
- **Roles.** Default grants go on the shared roles. Schools can then change them with the new per-school role permissions.
- **Audit.** Every state change writes an audit entry with the actor, before and after values, and `academic_year` where relevant.
- **Notifications** go through the existing engine (templates in EN/FR, fallback or broadcast). A failed notification never rolls back the action.
- **Documents** are built in memory with the school header and the washed-out logo watermark (`branding/watermark.py`).
- **Files** (assignment attachments, application documents) use the same private storage as class notes and admission documents. Downloads are authorised per request.
- **Seed data.** Each feature extends the Test School demo seed (`backend/scripts/`) idempotently, with linked records, so it can be demonstrated and tested.
- **Acceptance.** Each feature adds criteria to `docs/acceptance-criteria.md` and an integration test in `backend/tests/integration/`.

## 3. Recommended order

| Phase | Features | Why first | Estimate |
|---|---|---|---|
| **A: secondary schools, high client value** | 1 Fee discounts and scholarships · 2 Admission applications · 3 Health indicator | Every client asks about these; they build on finance and admissions, which already work | ~12 days |
| **B: teaching and resources** | 5 Student assignments · 6 Library · 4 Branch administrators | Assignments is the largest gap in the student/parent portal. Branches matter to multi-campus clients. | ~19 days |
| **C: universities** | 7 Course offerings · 8 Results approval chain | Only for HIGHER_EDUCATION tenants; 8 depends on 7 | ~16 days |

Estimates are working days for one developer, including tests, seed data, EN/FR text and acceptance criteria. Phases can overlap if two people work in parallel; 4 is independent of everything else.

---

## 4. Feature designs

### 4.1 Fee discounts and scholarships

> **Built (17/12/2026).** Also fixed on the way: invoice and receipt PDFs showed amounts divided by 100 (73,000 printed as 730 XAF), and payments never set the OVERPAID status.

**Requirements.**
- v3 §19: finance covers discounts, scholarships, waivers, adjustments and refunds.
- `role_and_access.md`: expected fees = fee structure − discounts, scholarships and approved exemptions, never "students × a fixed fee". Outstanding fees are never counted as cash.

**Design.**
- **New table `fee_adjustments`.** Columns:
  - `id`, `school_id`, `student_id`, `academic_year`
  - `kind`: DISCOUNT | SCHOLARSHIP | WAIVER | EXEMPTION
  - `fee_type`: a fee type, or NULL for the whole invoice
  - `mode`: PERCENT | AMOUNT, with `value`
  - `reason`, `reference`: for example a scholarship letter
  - `status`: PENDING | APPROVED | REJECTED | REVOKED
  - `requested_by`, `approved_by`, `approved_at`, timestamps
- **New columns on `invoices`.** `gross_amount` (the sum of fee structures) and `adjustment_amount` (approved adjustments). `total_amount` becomes `gross_amount − adjustment_amount`, and `balance` and `status` are recomputed by one service function used everywhere. Existing invoices are backfilled with `gross_amount = total_amount` and `adjustment_amount = 0`.
- **Rules.**
  - The bursar or admin requests an adjustment; the principal or admin approves it. A school setting can allow approval in one step.
  - Only APPROVED adjustments reduce an invoice.
  - Revoking an adjustment restores the amount.
  - A percent applies to the matching fee-type amount, or to the gross total.
  - Total adjustments can never exceed the gross amount.
  - If a payment already exceeds the new total, the invoice becomes OVERPAID and nothing is refunded automatically. A refund is a separate, later item.
- **API.**
  - `POST /fees/adjustments` to request.
  - `GET /fees/adjustments` with filters for student, status and kind.
  - `POST /fees/adjustments/{id}/approve | reject | revoke`.
  - Invoice responses gain `gross_amount`, `adjustment_amount` and an `adjustments[]` list.
- **Permissions.** `finance.adjustment.request` (bursar, admin), `finance.adjustment.approve` (principal, admin), `finance.adjustment.read`.
- **Effects elsewhere.**
  - The invoice PDF lists the adjustments under the fee lines.
  - The owner's expected fees use `total_amount` after adjustments, and a "Discounts & scholarships" figure appears on the finance page.
  - The promotion "fees must be paid" rule and the family-portal report-card block use the adjusted balance automatically.
- **UI.**
  - On the invoice page, an Adjustments tab with request and approve actions.
  - A pending-approvals list for the principal.
  - Parents see the adjustment on the invoice.
- **Seed.** A 20 % academic scholarship on tuition for student 1016 (approved), and a pending 5,000 sibling discount for student 626.
- **Acceptance (sample).**
  - An approved 20 % tuition scholarship lowers 1016's invoice from 110,000 to 94,000.
  - A pending adjustment changes nothing.
  - Adjustments larger than the gross amount are refused with 422.
  - Owner expected fees equal the sum of adjusted invoices.
- **Estimate.** 4 days.

### 4.2 Admission applications workflow

> **Built (17/12/2026)**, public form on by default.

**Requirements.**
- v3 §9.1–9.4: submitting an application does not create a student.
- Workflow: Draft → Submitted → Under review → Awaiting documents / Awaiting payment → Approved or Rejected.
- Only approved applications convert. Conversion is transactional and idempotent: never two students. Manual registration stays available (v3 §9.5).

**Design.**
- **New table `admission_applications`.** Columns:
  - `id`, `school_id`, `academic_year`, `reference` (e.g. APP-2026-00001)
  - applicant identity: names, date and place of birth, gender
  - desired class/section/track/series
  - guardian contact: name, phone, email, relationship
  - `previous_school`
  - `status`: DRAFT | SUBMITTED | UNDER_REVIEW | AWAITING_DOCUMENTS | AWAITING_PAYMENT | APPROVED | REJECTED | CONVERTED | WITHDRAWN
  - `decision_reason`, `reviewed_by`, `converted_student_id` (unique), timestamps
- **Child tables.** `admission_application_documents` (uploaded files, each with a verification status) and `admission_application_events` (a status history with actor and comment).
- **Conversion** reuses the existing admission wizard service (`POST /admission/enroll` logic): student, profile with admission number, enrolment, invoice from the fee structure and parent link. It runs in one transaction, and `converted_student_id` makes a second call return the same student.
- **Intake.**
  - Staff can create applications.
  - An optional public form at `/apply/{tenant_code}`, enabled per school, creates SUBMITTED applications with rate limiting and a captcha-free honeypot.
  - The applicant gets the reference by email or SMS.
- **API.**
  - `POST /admission/applications` and `GET` (filters for status, class and year).
  - `GET /admission/applications/{id}`.
  - `POST …/{id}/transition` with the target status and comment.
  - `POST …/{id}/documents`.
  - `POST …/{id}/convert`.
  - Public: `POST /public/{tenant_code}/applications`.
- **Rules.**
  - Transitions follow the state machine above; an invalid transition returns 409.
  - Reject requires a reason.
  - Converting a non-approved application returns 409.
  - Stream capacity is checked at conversion (the existing 409 or admin override).
- **Notifications.** `APPLICATION_RECEIVED`, `APPLICATION_STATUS_CHANGED` and `REGISTRATION_APPROVED` go to the guardian.
- **UI.** An Applications tab on `/admission` with a status board and a detail panel holding documents, history and actions. The owner's Admissions page uses the real pending / approved / rejected counts.
- **Seed.** Three applications for Test School: one SUBMITTED for Form 1, one AWAITING_DOCUMENTS, and one REJECTED with a reason.
- **Acceptance (sample).**
  - Submitting creates no student.
  - Converting twice returns the same student id.
  - Conversion creates a 73,000 invoice for Form 1.
  - Converting a rejected application returns 409.
- **Estimate.** 5 days.

### 4.3 School health indicator

> **Built (17/12/2026), with one change from this design:** the thresholds are stored per school on the server (`GET/PUT /institution/health/thresholds`), but the five dimensions and the alerts are still computed in the owner workspace from the same records every other owner page uses, rather than by a new server endpoint. This keeps one calculation for every owner figure. Added: students per teacher, and an alert when a month's purchases rise above the average by more than the threshold.

**Requirements.** `role_and_access.md`:
- Five dimensions: academic, fee collection, enrolment, inventory, staff.
- Alerts: declining classes, outstanding fees, classes near capacity, low stock, unusually high spend.
- Thresholds configurable per school.

**Design.**
- **Settings.** Thresholds move to institution settings (key `health_thresholds`, JSON) with the current values as defaults: pass rate good 70 / watch 50, collection good 80 / watch 60, capacity alert 90 %, subject alert 60 %, subject sample 5. New keys: low-stock count, spend increase %, staff/student ratio.
- **Backend.** A `GET /institution/health?academic_year&term` endpoint computes the five dimensions and the alert list on the server from the same records the owner pages use:
  - inventory: low and out-of-stock items, pending purchases;
  - staff: active teachers per class and the student/teacher ratio.
- **Frontend.** The owner's Alerts page calls the endpoint instead of computing in the browser. A settings card under `/proprietor/settings` lets the owner change thresholds, if allowed; the admin can always change them.
- **Permissions.** `reporting.health.read` (proprietor, admin, principal) and `administration.health.configure` (admin, proprietor).
- **Seed.** Default thresholds. With the seed data:
  - fee collection 76.5 % shows "Monitor";
  - White chalk, Emulsion paint and Computer mouse raise the low- and out-of-stock alerts.
- **Acceptance (sample).**
  - Changing the collection "good" threshold to 75 turns fee health to "Good" for the seed.
  - Each dimension returns a value, a tone and a reason.
- **Estimate.** 3 days.

### 4.4 Branch administrators

> **Built (17/12/2026)**, with one change from this design: a branch administrator is any staff member (normally a school admin) with branch limits (`user_branch_scopes`) instead of a separate BRANCH_ADMIN role, so every existing role check keeps working. Isolation is enforced once, by a query hook on the request's database session, instead of in each endpoint. Fee structures stay school-wide (decision 4).

**Requirements.** FR-BR-1…8 (v1.4.1):
- Branch admins see only their branch(es); the school admin sees all branches.
- Operational data is isolated by `branch_id`.
- Unauthorised branch access returns 403.
- A branch switcher shows "All branches" or one branch.

**Design.**
- **Branch on records.** A nullable `branch_id` is added to `classes`, `stream_assignments`, `classrooms`, `teachers` and `fee_structures`.
- **Records that follow.** Records that hang off those inherit the branch through their class or student: enrolments, attendance, assessments, invoices and timetable entries.
  - Existing data has `branch_id = NULL`, meaning the main campus, visible to everyone with whole-school access.
- **Scope.** A new scope type `BRANCH` in `role_resource_scopes` / `user_resource_scopes` (the check constraint is extended), and a new shared role `BRANCH_ADMIN`. A membership's BRANCH scopes list the branches it may see.
- **One query helper.** `branch_filter(context, model)` is applied in the list and detail queries of academic structure, admission, attendance, academics, fees and timetable. A user with branch scope sees only matching rows; a request for another branch's record returns 403.
- **Branch switcher.** The school admin sends `X-Branch-Id` (or none for "All branches"); the header is ignored for branch-scoped users.
- **API.**
  - The existing `/institution/numbering/branches` endpoints become general branch management (activate/deactivate).
  - `PUT /institution/memberships/{id}/scopes` assigns branches.
  - New list filters take `branch_id`.
- **UI.** A branch switcher in the top bar for school admins (shown only when the school has more than one branch), and branch fields on class, classroom and teacher forms.
- **Seed.** A second Test School branch, "Bonaberi" (code BON), with one class "Form 1 (Bonaberi)" and a branch admin `eyamberigobert2017+branch_admin@gmail.com`.
- **Acceptance (sample).**
  - The branch admin lists only Bonaberi classes and students.
  - Opening a main-campus student returns 403.
  - The school admin sees both; the switcher filters both.
- **Risk.** This touches many list queries. It needs a complete inventory of tenant list endpoints and a test per module. That is the main cost.
- **Estimate.** 7 days.

### 4.5 Student assignments

> **Built (17/12/2026).** Statuses are kept to DRAFT → PUBLISHED → CLOSED → RETURNED (grading happens while CLOSED). Decision 5: returned marks become a CA mark that goes through the principal's mark approval and appears as a CA column on the report card.

**Requirements.**
- `student_parent.md`: statuses Pending / Submitted / Overdue / Reviewed / Graded; download attachment; submit (if enabled); feedback and grade.
- v3: lifecycle DRAFT → PUBLISHED → CLOSED → GRADING → GRADED → RETURNED. Each submission is an immutable version; late submissions are flagged; grades are visible only after return.
- UNI §3: only enrolled courses; resubmission only if allowed.

**Design.**
- **`assignments` table.** Columns:
  - `id`, `school_id`, `academic_year`, `term`
  - `subject_id`, `class_id`, `stream_id` (secondary), or `course_offering_id` (university)
  - `teacher_id`, `title`, `instructions`
  - `attachment` (private storage key), `published_at`, `due_at`
  - `allow_late`, `late_until`, `allow_resubmission`, `max_mark`
  - `status`: DRAFT | PUBLISHED | CLOSED | GRADING | GRADED | RETURNED
- **`assignment_submissions` table.** `id`, `assignment_id`, `student_id`, `version`, `text`, `file`, `submitted_at` and `is_late`. Rows are never updated; a new version is a new row.
- **`assignment_feedback` table.** `submission_id`, `mark`, `comment`, `graded_by`, `returned_at`.
- **Who sees what.** This reuses the existing rules:
  - Secondary first cycle: class + stream.
  - Second cycle: registered and series-compatible subjects (`graded_subject_ids`).
  - University: active course enrolments.
  - Teachers: only their teaching assignments.
  - Parents: their linked children's assignments and grades, read-only.
- **API.**
  - Teacher: `POST/PATCH /assignments`, `POST /assignments/{id}/publish | close | return`, `GET /assignments/{id}/submissions`, `POST /submissions/{id}/feedback`.
  - Student: `GET /me/assignments`, `GET /assignments/{id}`, `POST /assignments/{id}/submissions`.
  - Parent: `GET /parent/children/{id}/assignments`.
- **Rules.**
  - Submitting after `due_at` is refused unless late submission is allowed, in which case the submission is flagged as late.
  - A new version is accepted only while the assignment is open and resubmission is allowed.
  - Grades are hidden until RETURNED.
  - Assignment marks do **not** feed report cards in this version. That would be a later, configurable link to continuous assessment.
- **Feature flags.** `assignments` (management) and a child `assignment_submission`, which cannot be enabled while its parent is off (FMS §2.3).
- **Notifications.** `ASSIGNMENT_PUBLISHED` (students, parents), `ASSIGNMENT_DUE_SOON` (24 h before, students), `ASSIGNMENT_RETURNED`.
- **UI.**
  - The teacher portal gets an Assignments section.
  - The student portal gets an Assignments page with status chips and the empty-state text "No assignments available at the moment."
  - The parent portal adds the per-child list.
- **Seed.**
  - Form 1 Mathematics term 2: one returned assignment with a graded submission from 626, and one open assignment due next week.
  - Upper Sixth Physics: one assignment for 1016.
- **Acceptance (sample).**
  - 1016 sees only Physics/Chemistry/Pure Maths assignments.
  - A late submission is refused or flagged according to the setting.
  - A second submission creates version 2 and keeps version 1.
  - The grade appears only after return.
- **Estimate.** 7 days.

### 4.6 Library

> **Built (17/12/2026)** with fines on the invoice and barcode labels (decision 3). The demo librarian is found by email (no fixed user id) so it can never clash with production users.

**Requirements.** The registry has the `library` feature and v3 lists the module; no detailed SRS section exists. The design below is a minimal, standard circulation module. **Confirm the scope with clients before building**, for example whether fines and e-books are wanted.

**Design.**
- **Tables.**
  - `library_titles`: ISBN, title, authors, publisher, year, category, language, subject.
  - `library_copies`: barcode/accession number, status AVAILABLE | ON_LOAN | RESERVED | LOST | WITHDRAWN, shelf.
  - `library_loans`: copy, borrower = student or staff membership, issued and due dates, returned date, issued_by, status.
  - `library_reservations`.
  - Library settings: loan days and maximum loans per student or staff, and an optional fine per day.
- **Rules.**
  - A loan is refused if the copy is not available or the borrower is at their limit.
  - Overdue = not returned after the due date.
  - Returning sets the copy to AVAILABLE and serves the oldest reservation first.
  - Fines are optional. When enabled, a fine is added as a fee adjustment of kind `LIBRARY_FINE` on the student's invoice (reusing 4.1).
- **API.**
  - `/library/titles`, `/library/copies`, `/library/loans` (issue, return, renew), `/library/reservations`.
  - Students: `GET /me/library` for their loans and reservations, and catalogue search.
- **Permissions and roles.** `library.catalogue.manage`, `library.loan.manage` and `library.catalogue.read`. A new shared role `LIBRARIAN`.
- **UI.**
  - A Library section for librarian and admin: catalogue, circulation desk and overdue list.
  - Students and parents see current loans and due dates.
- **Seed.** Ten titles with copies; two loans for 626 (one overdue); one reservation for 1016.
- **Acceptance (sample).**
  - Issuing an on-loan copy returns 409.
  - The overdue list shows 626's late book.
  - Returning a reserved title notifies 1016.
- **Estimate.** 5 days (7 with fines and barcode labels).

### 4.7 Course offerings lifecycle (university)

> **Built (21/12/2026).** Registration keeps its existing endpoint (`/university/course-enrollments`) and course codes; the rules are checked only when the course has an offering in that semester, so institutions without offerings are unchanged. A failed registration answers 422 with every broken rule in `details.failed_rules` (WINDOW, CAPACITY, PREREQUISITE, CREDIT_LIMIT). "Passed" means published, approved marks averaging 10/20 or more in an earlier period. Demo data: Test University (TU-DEMO, decision 6).

**Requirements.**
- v3 §12–14:
  - A course is not a class.
  - An offering lifecycle runs DRAFT → PUBLISHED/SCHEDULED → ACTIVE → COMPLETED / CANCELLED.
  - Activation needs exactly one active PRIMARY teacher.
  - Teacher types are PRIMARY / ASSISTANT / SUPPORTING.
  - Prerequisites must not form cycles.
  - Replacing a teacher keeps history.
- v3 §15 and v1.2: registration checks the window, capacity, duplicates, prerequisites and credit limits; a rejection lists the failed rules.

**Design.**
- **Reuse** `courses` and `course_offerings`. Add `offering_groups` (offering, group name, capacity) for parallel sections.
- **`offering_teachers` table.** `offering_id`, `teacher_id`, `role` (PRIMARY | ASSISTANT | SUPPORTING), `status`, `from`, `to`. A partial unique index allows at most one active PRIMARY per offering.
- **`course_prerequisites` table.** `course_id` and `requires_course_id`, with cycle detection on insert.
- **Lifecycle service.** It enforces the allowed transitions:
  - activation fails (409) without exactly one active PRIMARY;
  - cancelling an offering with enrolments requires a reason;
  - COMPLETED closes registration.
- **Registration.** The existing `POST /university/course-enrollments` validates against ACTIVE/PUBLISHED offerings: the window (from the semester dates in the academic calendar), group capacity, duplicates, prerequisites (passed in a previous published result) and the credit limit (institution setting). A rejection returns 422 with `details.failed_rules[]`.
- **API.**
  - `/academic/courses` CRUD.
  - `/academic/offerings` CRUD.
  - `POST /academic/offerings/{id}/transition`.
  - `/academic/offerings/{id}/teachers` to assign, replace or end a teacher.
  - `/academic/courses/{id}/prerequisites`.
- **UI.** A Courses & offerings page for university tenants, and a registration page for students that lists failed rules.
- **Seed.** A separate demo university tenant, "Test University" (HIGHER_EDUCATION), with 4 courses, one prerequisite, offerings in semester 1, a lecturer as PRIMARY and two students. Test School stays secondary.
- **Acceptance (sample).**
  - Activating without a PRIMARY returns 409.
  - A second active PRIMARY is refused.
  - Registering without the prerequisite returns 422 with that rule listed.
  - A full group returns 422.
- **Estimate.** 7 days.

### 4.8 Results approval chain (university, optional for secondary)

> **Built (21/12/2026).** A batch is one subject's marks for a group and semester. Universities get the four default stages; any institution can set its own (which turns the chain on). While the chain is in use, single-mark approval and direct publishing are refused (409) and the "Mark Approvals" menu is hidden. Returning from stage 1 sends the batch back to the lecturer with the marks REJECTED; only the last stage publishes or withholds.

**Requirements.**
- UNI §7: DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED → PUBLISHED → ARCHIVED, plus REJECTED / RETURNED_FOR_CORRECTION / WITHHELD / REOPENED.
- The chain runs Lecturer → HOD → Faculty/Exam Officer → Senate and is configurable.
- A correction after approval keeps the original mark, the revised mark, the reason and who changed it.
- UNI §6–8: GPA, CGPA, graduation eligibility. Result slips and transcripts only from approved or published results.

**Design.**
- **`result_batches` table.** One batch per offering (or class + subject + term for secondary) and period. It holds `status`, the current stage, `submitted_by`, timestamps, and links to the grades it covers.
- **`approval_stages` table.** Per school and institution type: an ordered list of `{stage, role_code, can_publish}`. The default for HIGHER_EDUCATION is HEAD_OF_DEPARTMENT → FACULTY_DEAN → EXAMINATION_OFFICER → ACADEMIC_BOARD_SENATE. For secondary, the default is the current single principal step, so behaviour is unchanged unless the school configures more stages.
- **`result_batch_actions` table.** Each approve, reject or return with its stage, actor, comment and time.
- **Flow.**
  1. The lecturer submits a batch.
  2. Each stage's role approves (moving it to the next stage) or returns it with a comment (back to the previous stage).
  3. The final stage approves, then publishes.
- **Publishing** sets the existing `published_at` on the assessments in the batch, so the student pages, report cards and transcripts work unchanged.
- **Corrections after approval** need `result.correction.request` with a reason and go through the chain again. The grade-history table already keeps old and new values.
- **GPA/CGPA.** Semester GPA already exists in the performance service. Add CGPA across published semesters and an eligibility check (credits earned ≥ programme credits, CGPA ≥ minimum; both are settings) on the transcript.
- **API.**
  - `POST /academics/result-batches` (submit).
  - `GET /academics/result-batches?stage=mine` (the caller's queue).
  - `POST /academics/result-batches/{id}/approve | return | withhold | publish`.
  - `/institution/approval-stages` (configure).
- **UI.**
  - A Results approval queue page per stage role, showing a batch summary (distribution and missing marks) and approve/return buttons.
  - A configuration card in institution settings.
- **Seed.** In Test University, one batch at HOD stage, one returned for correction and one published.
- **Acceptance (sample).**
  - A student cannot see marks of a batch that is not published.
  - Returning from Faculty goes back to HOD with the comment.
  - Only the configured final stage can publish.
  - A secondary school with the default chain behaves exactly as today.
- **Depends on** 4.7, because batches are per offering for universities.
- **Estimate.** 9 days.

---

## 5. Cross-cutting work per phase

| Item | Phase |
|---|---|
| Registry rows, permissions and default role grants in `reference_data.sql` (regenerated with the reference snapshot tool) | each |
| EN/FR text in `frontend/messages/*.json` and `frontend/public/i18n/*.json` | each |
| Navigation entries and portal sections (with icons, see the sidebar fix) | each |
| Seed extensions (`seed_*` scripts, wired into `seed_demo` in dependency order) | each |
| Acceptance criteria added to `docs/acceptance-criteria.md`, and §36 updated | each |
| Full test suite and frontend build green before merge | each |

## 6. Decisions (agreed 17 December 2026)

| # | Question | Decision | Effect on the design |
|---|---|---|---|
| 1 | Who approves fee adjustments? | **The bursar can approve** (as can the principal and admin) | `finance.adjustment.approve` is granted to BURSAR, PRINCIPAL and SCHOOL_ADMIN by default |
| 2 | Public application form | **On by default** | The `/apply/{tenant_code}` form is enabled for every school unless the school switches it off |
| 3 | Library fines and barcode labels | **Yes, in the first version** | Fines per overdue day become `LIBRARY_FINE` adjustments on the student's invoice; copies get printable barcode labels (PDF) |
| 4 | Branches | **Fee structures are school-wide; teachers work across branches when assigned in each** | No `branch_id` on fee structures; a teacher's visibility follows their teaching assignments, whatever the branch |
| 5 | Assignment marks and the report card | **Yes, they count** | When a school enables it, a term's returned assignment marks form a continuous-assessment (CA) component inside the 30 continuous points; the report card shows a CA column. Off = today's layout |
| 6 | University demo | **Yes, create "Test University"** | A HIGHER_EDUCATION demo tenant seeded with the same pattern as Test School (fixed ids, plus-address logins, idempotent scripts) |
