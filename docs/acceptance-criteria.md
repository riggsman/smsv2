# Acceptance criteria

EduSphere school management system: every module and the main end-to-end flows, written against the demonstration data that the seed scripts create for **Test School**.

| | |
|---|---|
| Version | 1.0, 17 December 2026 |
| Applies to | branch `main` at commit 7610acf and later |
| Seed data | `python seeder.py demo` (scripts in `backend/scripts/`, reference data in `backend/seed/reference_data.sql`) |
| Requirement sources | `srs.md` (v1.0 to v3, UNI, ACF, FMS addenda) and `docs/` (planning, security, API contract, student/parent and proprietor specifications) |

---

## Contents

1. [How to use this document](#1-how-to-use-this-document)
2. [Test environment and seed data](#2-test-environment-and-seed-data)
3. [Conventions checked everywhere](#3-conventions-checked-everywhere)
4. [Platform administration](#4-platform-administration)
5. [Onboarding and registration](#5-onboarding-and-registration)
6. [Authentication, session and language](#6-authentication-session-and-language)
7. [Roles, permissions and features](#7-roles-permissions-and-features)
8. [Institution profile, settings, calendar and numbering](#8-institution-profile-settings-calendar-and-numbering)
9. [Academic structure and curriculum](#9-academic-structure-and-curriculum)
10. [Teachers and staff](#10-teachers-and-staff)
11. [Admissions and enrolment](#11-admissions-and-enrolment)
12. [Timetable](#12-timetable)
13. [Attendance](#13-attendance)
14. [Assessments, marks and approval](#14-assessments-marks-and-approval)
15. [Grading scale and remarks](#15-grading-scale-and-remarks)
16. [Report cards](#16-report-cards)
17. [Transcripts, result slips and performance](#17-transcripts-result-slips-and-performance)
18. [Promotion](#18-promotion)
19. [Fees, payments and receipts](#19-fees-payments-and-receipts)
20. [Inventory and expenditure](#20-inventory-and-expenditure)
21. [Generated documents](#21-generated-documents)
22. [Family portal (students and parents)](#22-family-portal-students-and-parents)
23. [Staff portals](#23-staff-portals)
24. [Proprietor executive workspace](#24-proprietor-executive-workspace)
25. [Class notes](#25-class-notes)
26. [Notifications](#26-notifications)
27. [Reports, exports and class lists](#27-reports-exports-and-class-lists)
28. [Tenant subscription and access control](#28-tenant-subscription-and-access-control)
29. [Database backups and restore](#29-database-backups-and-restore)
30. [University features](#30-university-features)
31. [Audit trail](#31-audit-trail)
32. [User interface, language and accessibility](#32-user-interface-language-and-accessibility)
33. [Non-functional requirements](#33-non-functional-requirements)
34. [End-to-end acceptance flows](#34-end-to-end-acceptance-flows)
35. [Where the documents and the system differ](#35-where-the-documents-and-the-system-differ)
36. [Not covered by this version](#36-not-covered-by-this-version)

---

## 1. How to use this document

Each criterion has an ID (`AC-<module>-<number>`), a priority and a requirement reference, followed by **Given / When / Then**.

- **Priority.** **M**: must pass before a client demo or release. **S**: should pass. **C**: could, nice to have.
- **References** point to `srs.md` IDs (e.g. FR-5.13) or to a file in `docs/`. "(seed)" means the expectation comes from the seed scripts.
- **API paths** are relative to `/api/v1`. **Pages** are frontend routes.
- A criterion passes only when every **Then** holds, **in the API and in the UI** where both exist. Hiding a button is never enough; the backend must refuse the action (RBAC-003).
- Expected figures that depend on database identifiers (individual marks and averages) are given as **rules to verify** rather than fixed numbers, because marks are generated from subject ids and differ between databases.

## 2. Test environment and seed data

### 2.1 Preparing an environment

| Step | Command (from `backend/`, or inside the `api` container) |
|---|---|
| Schema | `python -m app.db.bootstrap` (creates or migrates, then seeds when `SEED_DEMO_ON_STARTUP=true`) |
| Full demo data | `python seeder.py demo` |
| Report-card demo data only | `python -m scripts.seed_report_cards` |
| Docker (server) | `docker compose --env-file deploy.env -f docker-compose.yml exec api python seeder.py demo` |

The seed is **idempotent**: running it again changes nothing that is already correct. It also resets the demo accounts to the passwords below.

### 2.2 Reference data (platform)

| Data | Seeded values |
|---|---|
| Institution types | PRIMARY, SECONDARY, TECHNICAL_VOCATIONAL, HIGHER_EDUCATION |
| Modules / features / permissions | 28 modules, 29 features, 40 permissions, each with a platform policy |
| Roles | 18 in the reference data (the library seed adds a 19th, shared LIBRARIAN): 16 shared tenant roles (STUDENT, PARENT_GUARDIAN, TEACHER, PRINCIPAL, VICE_PRINCIPAL, BURSAR, SCHOOL_ADMIN, INSTITUTION_ADMIN, PROPRIETOR, LECTURER, COURSE_COORDINATOR, HEAD_OF_DEPARTMENT, FACULTY_DEAN, EXAMINATION_OFFICER, REGISTRAR, ACADEMIC_BOARD_SENATE) and 2 platform roles (PLATFORM_ADMIN, SUPER_ADMIN) |
| Class forms | 1st Cycle: Form 1–5. 2nd Cycle: Lower Sixth, Upper Sixth |
| Class sections | FR, EN, BILINGUAL |
| GCE catalogue | 41 courses (O-level 05xx, A-level 07xx), 15 series, 58 series–course links |
| Subscription plan | `LEGACY_ACTIVE`: 0 XAF, annual, 3650 days |

### 2.3 Test School (school 5)

| Item | Seeded value |
|---|---|
| School | Test School, code **TS-0005**, Douala, telephone **682835503**, English section, SECONDARY |
| Academic year | **2026-2027** (current year when none is set) |
| Calendar | Term 1: 07/09/2026–18/12/2026. Term 2: 04/01/2027–19/02/2027. Term 3: 08/03/2027–18/06/2027 |
| School days | Monday–Friday without Cameroon public holidays: **75 / 34 / 72** for terms 1 / 2 / 3 |
| Classes | Form 1 (1st Cycle), FORM 2 (1st Cycle), Upper Sixth (2nd Cycle) |
| Streams | A (capacity 45). Classrooms "Form 1 A", "Upper Sixth A" (Main block) |
| Subjects | Every GCE course: 41 subjects named as the GCE Board names them (e.g. GCE-O-0510 = Biology, GCE-A-0765 = Pure Mathematics With Mechanics) |
| Teacher | Teacher 726, linked to the demo teacher login, assigned to every Form 1 and Upper Sixth subject, form master of both classes |

### 2.4 Demo accounts

| Role | Login | Password | Notes |
|---|---|---|---|
| School admin | eyamberigobert2017+school_admin@gmail.com | password1234 | user 3498 |
| Proprietor (owner) | eyamberigobert2017+proprietor@gmail.com | Owner#2026 | user 3495 |
| Principal | eyamberigobert2017+principal@gmail.com | Principal#2026 | user 3490 |
| Vice principal | eyamberigobert2017+vice_principal@gmail.com | Vice#2026 | user 3496 |
| Bursar | eyamberigobert2017+bursar@gmail.com | Bursar#2026 | user 3492 |
| Teacher | eyamberigobert2017+teacher@gmail.com | Teacher#2026 | user 3491 → teacher 726 |
| Student (Form 1) | eyamberigobert2017+student@gmail.com | Student#2026 | student **626** |
| Student (Upper Sixth) | eyamberigobert2017+student2@gmail.com | password1234 | student **1016** |
| Parent | eyamberigobert2017+parent@gmail.com | Parent#2026 | guardian of 626 and 1016 |
| Librarian | eyamberigobert2017+librarian@gmail.com | Librarian#2026 | role LIBRARIAN (created by the library seed) |
| Branch administrator | eyamberigobert2017+branch_admin@gmail.com | Branch#2026 | school admin limited to the Bonaberi branch |
| Test University admin | eyamberigobert2017+uni_admin@gmail.com | UniAdmin#2026 | SCHOOL_ADMIN of Test University (TU-DEMO) |
| Test University lecturer | eyamberigobert2017+uni_lecturer@gmail.com | Lecturer#2026 | LECTURER, primary lecturer of every TU offering |
| TU Head of Department | eyamberigobert2017+uni_hod@gmail.com | Hod#2026 | approval stage 1 |
| TU Faculty Dean | eyamberigobert2017+uni_dean@gmail.com | Dean#2026 | approval stage 2 |
| TU Examination Officer | eyamberigobert2017+uni_exams@gmail.com | Exams#2026 | approval stage 3 |
| TU Academic Board / Senate | eyamberigobert2017+uni_senate@gmail.com | Senate#2026 | approval stage 4 (publishes) |
| TU students | eyamberigobert2017+uni_student1@gmail.com, +uni_student2@gmail.com | Student#2026 | Year 1, group A; student 1 (Brenda Achu) passed CSC101, student 2 (Kevin Mbah) did not |
| TU Year 2 student | eyamberigobert2017+uni_student3@gmail.com | Student#2026 | Linda Fru, Year 2; every semester-1 result published |
| TU second lecturer | eyamberigobert2017+uni_lecturer2@gmail.com | Lecturer#2026 | Dr Mary Ebai: primary on STA201 and MAT102, assistant on MAT101, Year 2 adviser |
| TU proprietor | eyamberigobert2017+uni_owner@gmail.com | UniOwner#2026 | owner workspace of Test University |
| TU registrar | eyamberigobert2017+uni_registrar@gmail.com | Registrar#2026 | admissions office: applications and admitting students |
| TU bursar | eyamberigobert2017+uni_bursar@gmail.com | UniBursar#2026 | fees, payments, discounts |
| TU librarian | eyamberigobert2017+uni_librarian@gmail.com | UniLibrarian#2026 | library desk |
| TU parent | eyamberigobert2017+uni_parent@gmail.com | UniParent#2026 | Mrs Comfort Achu: mother of Brenda, guardian of Kevin |
| Platform administrator | set by `SEED_PLATFORM_ADMIN_EMAIL` / `_PASSWORD` | not listed here | platform scope only |

All demo addresses are plus-addresses of one test inbox, so emails can be checked in one mailbox.

### 2.5 Students

| | Student 626 | Student 1016 |
|---|---|---|
| Class | Form 1, stream A, 1st Cycle, track GENERAL | Upper Sixth, stream A, 2nd Cycle, track SCIENCES, series **S1** |
| Date / place of birth | 12/03/2014, Kumba (age 12) | 14/06/2009, Bamenda (age 17) |
| Subjects graded | all **21** O-level subjects of Form 1 | only the 3 registered S1 subjects: Chemistry (0715), Physics (0780), Pure Mathematics With Mechanics (0765) |
| Approved, published marks | 189 (21 × 3 terms × Seq, Seq, Exam) | 27 (3 × 3 × 3) |
| Admission number | TS260001 | TS260002 |

### 2.6 Coefficients (GCE style; editable per subject)

| Level | Coefficient | Subjects |
|---|---|---|
| O level | 4 | English Language (0530), French (0545), Mathematics (0570) |
| O level | 3 | Biology (0510), Chemistry (0515), Physics (0580), Literature in English (0535), Additional Mathematics (0575) |
| O level | 2 | every other O-level subject |
| A level | 5 | every main subject of a series |
| A level | 2 | Information and Communication Technology (0796, subsidiary) |

Coefficient totals: Form 1 = **53**, Upper Sixth S1 = **15**.

### 2.7 Grading scale (/20, secondary)

| Range | Grade | Mention EN / FR | Remark EN |
|---|---|---|---|
| 18–20 | A+ | Excellent / Excellent | Excellent work. Keep it up. |
| 16–17.99 | A | Very good / Très bien | Very good results. Well done. |
| 14–15.99 | B | Good / Bien | Good work. Keep improving. |
| 12–13.99 | C | Fairly good / Assez bien | Fairly good work. More effort will bring better results. |
| 10–11.99 | D | Average / Passable | Average. Work harder to consolidate your results. |
| 8–9.99 | E | Weak / Insuffisant | Below average. Serious effort is needed. |
| 0–7.99 | F | Poor / Médiocre | Poor results. Urgent improvement is required. |

French remarks are seeded alongside, e.g. 12–13.99: "Assez bon travail. Plus d'efforts donneront de meilleurs résultats."

### 2.8 Fees and payments

| Class | Registration | Tuition | PTA | Uniform | Total |
|---|---|---|---|---|---|
| Form 1 | 10,000 | 50,000 | 5,000 | 8,000 | **73,000** |
| FORM 2 | – | 50,000 | 5,000 | – | 55,000 |
| Upper Sixth | 15,000 | 80,000 | 5,000 | 10,000 | **110,000** |

| Student | Fees (gross) | Approved adjustments | Invoice total | Payment (cash) | Receipt | Balance | Status |
|---|---|---|---|---|---|---|---|
| 626 | 73,000 | −10,000 (20 % academic merit scholarship on tuition) | 63,000 | 30,000 | REC-2026-00001 | **33,000** | PARTIAL |
| 1016 | 110,000 | – | 110,000 | 110,000 | REC-2026-00002 | **0** | PAID |

A 5,000 sibling discount for student 626 is seeded as **pending**: it changes nothing until approved.

### 2.9 Other seeded records

| Area | Seeded |
|---|---|
| Attendance | One register mark per school day per student; about 94 % present, 2.5 % absent, 1.5 % excused ("Medical appointment"), 2 % late |
| Report cards | 6 cards (2 students × 3 terms), PUBLISHED, recomputed by the generate action |
| Term locks | Term 1 locked for every subject of both classes (locked by the principal) |
| Timetable | Lessons Monday–Friday, 8 periods, for Form 1 and Upper Sixth, all taught by teacher 726 |
| Inventory | 8 stock items, 9 purchases (PO-2026-00001 to -00009, the last awaiting approval), receipts and issues, 7 operating expenses totalling **143,000** FCFA |
| Audit | Enrolment update, invoice creation, both payments and the term-1 lock |
| Fee adjustments | Student 626: approved 20 % merit scholarship on tuition (−10,000) and a pending 5,000 sibling discount |
| Admission applications | APP-2026-00001 Brenda Tabi (submitted online), APP-2026-00002 Junior Nkeng (awaiting documents), APP-2026-00003 Paul Ewane (rejected) |
| Assignments | Form 1 Mathematics term 2: "Fractions and decimals" (returned, 626 scored 8/10, CA 16/20 approved) and "Geometry: angles" (open); Upper Sixth Physics: "Kinematics problem set" (open) |
| Library | Library feature switched on; 10 titles with barcoded copies (TS-0005-LIB-000001…); 626 has "Things Fall Apart" (overdue) and "Mathematics for Cameroon Form 1" out; 1016 waits for "Things Fall Apart" |
| Branches | Main campus (classes without a branch) and Bonaberi (BON) with its own "Form 1", classroom and stream A; teacher 726 teaches Mathematics there |
| Test University | School TU-DEMO (HIGHER_EDUCATION, Buea), year 2026-2027 in two semesters, level "Year 1" group A, Lecture Hall 1; courses CSC101, MAT101, ENG101 (semester 1, ACTIVE) and CSC102 (semester 2, PUBLISHED, requires CSC101); both students registered for the three semester-1 courses; result batches CSC101 PUBLISHED, MAT101 UNDER_REVIEW at stage 1 (Head of Department), ENG101 RETURNED to the lecturer |
| Test University year (`seed_test_university_year`) | Year 2 (Lecture Hall 2) with Linda Fru; CSC201 and STA201 (Year 2, semester 1) published through the whole chain; MAT102 (Year 1, semester 2, PUBLISHED); semester-2 registrations: Brenda CSC102 + MAT102, Kevin MAT102; one weekly lecture per course; register marks for every school day of semester 1; /20 and GPA (4.0) scales; semester-1 report cards (Linda's PUBLISHED, Year 1 DRAFT); fees per level (Year 1 350,000, Year 2 370,000 FCFA) with Brenda's approved 25 % tuition scholarship (−75,000, paid 175,000, balance 100,000), Kevin's pending 20,000 discount (paid 100,000), Linda paid in full (receipts REC-2026-TU0001..3); applications APP-2026-00001..3; coursework (ENG101 essay returned, formative; MAT101 worksheet open); 6 library titles, Brenda's overdue loan, Linda's reservation; 4 purchases, 1 awaiting approval, 4 operating expenses; logo, address and motto |

## 3. Conventions checked everywhere

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-GEN-01 | M | api-contract.md | **Given** any refused request **then** the body is `{"success": false, "error": {"code", "message", "details"}}` and the status follows the contract: 400/422 validation or business rule, 401 not authenticated, 403 not allowed, 404 not found, 409 conflict, 423 locked, 429 rate limited, 503 maintenance. |
| AC-GEN-02 | M | TEN-001…007, NFR-5 | **Given** a user of school A **when** they request any record of school B by id **then** the API answers 403 or 404 and returns no data from school B. |
| AC-GEN-03 | M | TEN-003 | **Given** a tenant user **when** a request sends another `school_id` in the body or query **then** the school from the user's membership is used, never the one in the request. |
| AC-GEN-04 | M | RBAC-003 | **Given** a page hides an action for a role **when** the same action is called directly through the API with that role's token **then** it is refused with 403. |
| AC-GEN-05 | M | FMS-007, ACF-006 | **Given** a feature is switched off **when** it is switched on again **then** all records created before are still there and visible. |
| AC-GEN-06 | S | NFR-8 | **Given** the API **then** every endpoint is under `/api/v1` and listed in the OpenAPI document. |
| AC-GEN-07 | M | NFR-7 | **Given** payments, grades and enrolments **then** none can be hard-deleted through the API; removal is by status change and is audited. |

## 4. Platform administration

Pages: `/platform/*`. Actor: platform administrator (SUPER_ADMIN / PLATFORM_ADMIN).

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-PLT-01 | M | v3 §4.3 | **Given** the platform admin **when** they open Institutions / Tenants **then** Test School is listed with its code TS-0005, type SECONDARY, status ACTIVE and subscription. |
| AC-PLT-02 | M | v3 §4.4 | **Given** Test School **when** the platform admin deactivates it **then** its users can no longer sign in (error `INSTITUTION_INACTIVE`) and no data is deleted; **when** it is activated again **then** sign-in works and an activation email is sent. |
| AC-PLT-03 | M | UNI §9, v3 §6.7 | **Given** a platform admin **when** they call a tenant endpoint (e.g. `GET /admission/students`) without entering a tenant scope **then** the request is refused. |
| AC-PLT-04 | M | FR-7.4 | **Given** the platform admin **when** they enter the scope of Test School (`POST /platform/scope/enter`) **then** they work inside that tenant, every action is recorded in the scope history, and `POST /platform/scope/exit` returns them to platform scope. |
| AC-PLT-05 | M | v3 §5.3 | **Given** a feature **when** the platform admin sets it to DISABLED **then** it disappears from every tenant's navigation and its APIs refuse requests; FORCED_ON features cannot be switched off by a tenant; AVAILABLE features can be toggled by tenants only when tenant toggling is allowed. |
| AC-PLT-06 | M | v3 §5.6, §24.1 | **Given** a feature that others depend on **when** the platform admin disables it **then** the impact (tenants and dependent features) is shown first and an invalid configuration is refused. |
| AC-PLT-07 | M | FMS §4 | **Given** a permission whose platform policy is not delegable **then** no tenant can grant it to any role or user (reason `PLATFORM_CEILING`). |
| AC-PLT-08 | S | – | **Given** the Features page **then** features are shown in a table with search and their mode, policy and tenant usage. |
| AC-PLT-09 | S | – | **Given** institution types, class forms and class sections **when** the platform admin creates or edits one **then** tenants see the change in their class-creation choices (`/academic/class-forms`, `/academic/sections`). |
| AC-PLT-10 | M | FR-REG-2 | **Given** registration requests **then** the platform admin can list them, invite from a request or reject it, and each action is audited. |
| AC-PLT-11 | M | FR-REG-3 | **Given** an invitation **when** it is created, resent or revoked **then** the invitation email is sent (or the link stops working after revoke). |
| AC-PLT-12 | M | – | **Given** maintenance mode is switched on in Platform Settings **then** tenant users are refused with 503 `MAINTENANCE_MODE` and see the maintenance notice; platform admins keep working; switching it off restores access. |
| AC-PLT-13 | S | – | **Given** Notification emails in Platform Settings **when** the admin adds an address **then** a duplicate address is refused (409 `RECIPIENT_EXISTS`), an invalid one is refused (422), and "Test" sends a test email to that address. |
| AC-PLT-14 | M | – | **Given** a system event (backup ready, failed, downloaded, discarded or expired) **then** an email is sent to the platform administrators and to every enabled notification address. |
| AC-PLT-15 | S | v3 §5.7 | **Given** any platform configuration change **then** it appears in the platform authorization audit with the before and after values. |
| AC-PLT-16 | M | academic-calendar-configuration.md | **Given** the platform academic calendar page **when** a year is saved **then** every school without its own override uses it; invalid dates are refused with 422 (see AC-INS-07). |
| AC-PLT-17 | S | – | **Given** the platform logo **when** it is uploaded or removed **then** schools without their own logo use it on generated documents. |
| AC-PLT-18 | S | – | **Given** platform numbering **when** an institution code or a year code is changed **then** numbers issued before keep their old prefix. |

## 5. Onboarding and registration

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-ONB-01 | M | FR-ONB-1 | **Given** a visitor **then** the public site offers only Sign in and Request registration; nobody can create a school without an invitation. |
| AC-ONB-02 | M | FR-REG-1, FR-ONB-2 | **Given** the request form (school name, contact person, email, phone, city, town, message) **when** it is submitted **then** a PENDING request is created and the platform administrators are notified. |
| AC-ONB-03 | M | FR-ONB-4, FR-REG-3 | **Given** an invitation link `/register?token=…` **when** the token is valid, unused and not expired **then** the registration form opens with the invited email pre-filled and locked; an expired, used or unknown token is refused. |
| AC-ONB-04 | M | FR-ONB-5 | **Given** a registration **when** the email differs from the invited email **then** it is refused with 401. |
| AC-ONB-05 | M | FR-ONB-7 | **Given** a valid registration **when** it is submitted **then** the school and its first school admin are created, the invitation is marked used, the request becomes CONVERTED and a welcome email is sent. |
| AC-ONB-06 | S | v1.3 §3 | **Given** the form **then** the password needs 8+ characters with an uppercase letter, a number and a special character; phone, email and logo (JPG/PNG/WebP, ≤ 2 MB) are validated. |

## 6. Authentication, session and language

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-AUTH-01 | M | FR-1.2 | **Given** each demo account (§2.4) **when** it signs in with email and password (`POST /auth/login` with `identifier`, `password`) **then** it lands on its own home: school admin and principal → dashboard, proprietor → `/proprietor`, staff portal roles → `/portal`, student and parent → their family portal. |
| AC-AUTH-02 | M | FR-1.6 | **Given** a wrong password **then** sign-in fails with a clear message and the failure is logged. |
| AC-AUTH-03 | M | – | **Given** a signed-in user whose access token has expired **when** any page calls the API **then** the session is renewed with the refresh token and the request repeated, without visible errors; **when** renewal is impossible (refresh token expired) **then** the user is signed out and taken to the login page instead of seeing empty pages. |
| AC-AUTH-04 | M | development-phases P0 | **Given** a token **then** the access token lasts 24 h and the refresh token 7 days. |
| AC-AUTH-05 | M | – | **Given** the account menu (avatar, top right) **then** it shows My profile, Language and Log out; each opens the right page (not the dashboard). |
| AC-AUTH-06 | M | v1.5 | **Given** My profile (`/profile`) **when** the user picks a preferred language **then** the interface switches immediately, the choice is saved (`PATCH /auth/me/language`) and is kept at the next sign-in, regardless of the school's default language. |
| AC-AUTH-07 | S | FR-1.4 | **Given** password reset **when** requested by email **then** a time-limited single-use token is sent; using it twice or after expiry fails. |
| AC-AUTH-08 | M | – | **Given** a deactivated user or a deactivated teacher **then** they cannot sign in. |
| AC-AUTH-09 | M | – | **Given** `GET /auth/authorization` **then** it returns the user's roles, modules, features, permissions (each with `allowed` and a denial reason) and navigation, and the menu is built from it. |

## 7. Roles, permissions and features

Pages: `/institution/roles`, `/institution/permissions`, `/institution/features`, `/institution/memberships`. Actor: school admin, principal or institution admin.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-ACC-01 | M | RBAC-001/010 | **Given** a user with no grant for a permission **then** the action is refused (default deny). |
| AC-ACC-02 | M | – | **Given** the Roles & Permissions page **then** it lists the shared tenant roles (16, plus LIBRARIAN after the library seed) and the school's own roles, and **never** the platform roles (PLATFORM_ADMIN, SUPER_ADMIN). |
| AC-ACC-03 | M | RBAC-004/005 | **Given** a shared system role (e.g. TEACHER) **when** the school admin adds or removes permissions and saves **then** the change applies to **this school only**: the shared role definition is unchanged, other schools keep the system default, and the role is badged "Customised". |
| AC-ACC-04 | M | – | **Given** a customised shared role **then** every changed permission shows "Changed here" with its system default, and **Reset to system default** (after confirmation) removes the school's changes. |
| AC-ACC-05 | M | – | **Given** the demo teacher holds TEACHER and VICE_PRINCIPAL **when** the school removes a permission that only TEACHER gives (e.g. `assessment.marks.import`) **then** the teacher no longer has it in `/auth/authorization`; **when** it adds one (e.g. `academics.group.manage`) **then** the teacher has it; **when** reset **then** the teacher's permissions equal the system default exactly. |
| AC-ACC-06 | M | FMS §4 | **Given** a permission that is not delegable or whose feature is off **when** the school tries to add it to any role **then** it is refused with 409 and the reason (`FEATURE_UNAVAILABLE`, `PLATFORM_CEILING`, `TENANT_POLICY_RESTRICTED`). Removing a permission is always allowed. |
| AC-ACC-07 | M | RBAC-006 | **Given** a custom role **when** created, renamed, given permissions or deleted **then** each works; deleting a role still assigned to members is refused with 409. |
| AC-ACC-08 | S | – | **Given** "Duplicate" on a role **then** the copy holds the role's permissions as this school has them (including its changes). |
| AC-ACC-09 | M | FMS §5.2 | **Given** a member **when** a user-level DENY override is set **then** it wins over every role grant; an ALLOW override above the platform or tenant ceiling is refused. |
| AC-ACC-10 | M | RBAC-007/013/016 | **Given** any role, permission, override or scope change **then** it is in the institution authorization audit (before/after) and takes effect at once (authorization cache invalidated). |
| AC-ACC-11 | M | – | **Given** a teacher (not an administrator) **when** calling `PUT /institution/roles/{id}/permissions` **then** 403. |
| AC-ACC-12 | M | v3 §5.4 | **Given** the tenant Features page **then** only capabilities that the platform makes AVAILABLE or FORCED_ON are listed; disabled ones are omitted, not shown as locked. |
| AC-ACC-13 | S | – | **Given** Members **when** the admin adds, edits or deactivates a membership and assigns roles **then** the member's access follows immediately. |

## 8. Institution profile, settings, calendar and numbering

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-INS-01 | M | – | **Given** Institution Profile **then** it shows the live record: Test School, TS-0005, Douala, 682835503; edits are saved and appear on newly generated documents. |
| AC-INS-02 | M | – | **Given** the institution logo **when** uploaded (`PUT /institution/branding/logo`) **then** it appears in the app header and on every generated PDF; when removed, the platform logo is used. |
| AC-INS-03 | M | – | **Given** the current academic year **then** `GET /institution/academic-year` returns 2026-2027; only a year that already has records can be marked current (otherwise 422). |
| AC-INS-04 | M | – | **Given** an academic-year selector anywhere (owner workspace, portals, term locks, fee structures) **then** it shows the current year, or every year with records when none is marked; it is never empty while records exist. |
| AC-INS-05 | M | academic-calendar-configuration.md | **Given** the institution calendar card in Settings **then** it shows the source (INSTITUTION / PLATFORM / NONE) and period type (TERM for secondary); saving creates an override and "reset to platform" removes it (enabled only when an override exists). |
| AC-INS-06 | M | academic-calendar-configuration.md | **Given** Test School **then** its 2026-2027 calendar resolves to the dates in §2.3. |
| AC-INS-07 | M | academic-calendar-configuration.md | **Given** a calendar save **when** the year is not `YYYY-YYYY` consecutive, a period has only one date, start > end, a period lies outside the year, terms overlap, or Term 2 is set without Term 1 **then** it is refused with 422; gaps between terms are allowed. |
| AC-INS-08 | M | – | **Given** numbering **then** admission numbers follow the school's code, branch, year and faculty pattern (Test School students: TS260001, TS260002); the preview shows the next number; changing a branch name keeps its code. |
| AC-INS-09 | S | – | **Given** institution settings **when** changed **then** they are audited and visible in the settings audit list. |

## 9. Academic structure and curriculum

Page: `/academic`. Actor: school admin.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-STR-01 | M | FR-2.1 | **Given** a new class **then** it needs a section, level, name and cycle chosen from the platform's class forms; Test School lists Form 1, FORM 2 and Upper Sixth. |
| AC-STR-02 | M | FR-2.2 | **Given** streams **then** each has a name and capacity; Test School has stream A with capacity 45. |
| AC-STR-03 | M | FR-2.5, FR-2.6 | **Given** a stream assignment (class + stream + classroom + year) **when** the same class + stream + year is added twice **then** the second is refused with 409. |
| AC-STR-04 | M | FR-2.7 | **Given** a class or stream with enrolments **when** deleted **then** it is refused (RESTRICT). |
| AC-STR-05 | M | FR-2.4 | **Given** subjects **then** each has a name, code, cycle and coefficient; Test School has 41 subjects with the coefficients in §2.6. |
| AC-STR-06 | M | (seed) | **Given** the subject list **then** each code carries the GCE Board name (e.g. GCE-O-0510 Biology, GCE-O-0545 French, GCE-A-0715 Chemistry). |
| AC-CUR-01 | S | – | **Given** the GCE catalogue **then** `GET /curriculum/gce/catalog` lists the 41 courses and the overview shows the series and their courses. |
| AC-CUR-02 | S | – | **Given** the course workbook template **when** downloaded, filled and uploaded **then** valid rows are imported and invalid rows are reported with their row number. |

### 9.1 Branches (campuses) and branch administrators

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-BR-01 | M | FR-BR-3, FR-BR-6 | **Given** the branch administrator (eyamberigobert2017+branch_admin@gmail.com / Branch#2026, limited to Bonaberi) **then** class, classroom, stream-assignment and teaching-assignment lists show only Bonaberi records ("Form 1" at Bonaberi), the students, invoices, marks, attendance, timetable and report-card lists show nothing from the main campus, and opening a main-campus record by id answers 404. |
| AC-BR-02 | M | FR-BR-7 | **Given** a branch administrator **when** creating a class or classroom **then** it goes to their branch; naming another branch is refused (403); asking to view another branch or the main campus (`X-Branch-Id`) is refused (403). |
| AC-BR-03 | M | FR-BR-4, FR-BR-8 | **Given** a school-wide administrator **then** they see every branch; the top-bar switcher (All branches / Main campus / Bonaberi) narrows every page to that campus; the Members page can limit any other staff member to branches or give back the whole school (not themselves), and each change is audited. |
| AC-BR-04 | M | decision 4 | **Given** fee structures **then** they stay school-wide; **given** teacher 726 **then** they teach at both campuses because they are assigned in each, and see their Bonaberi Mathematics class in their portal. |
| AC-BR-05 | M | – | **Given** classes **then** a class name and level are unique per campus: "Form 1" exists at the main campus and at Bonaberi; a second "Form 1" at the same campus is refused (409). |

## 10. Teachers and staff

Page: `/teachers`. Actor: school admin.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-STF-01 | M | FR-3.1 | **Given** a new teacher **then** a staff user and teacher profile are created together and can sign in. |
| AC-STF-02 | M | FR-3.2, FR-3.6 | **Given** teacher assignments **then** one row per teacher + subject + class + stream + year; a duplicate is refused. Teacher 726 is assigned to every Form 1 and Upper Sixth subject. |
| AC-STF-03 | M | FR-3.4 | **Given** form masters **then** one teacher per class + stream + year; teacher 726 is form master of Form 1 A and Upper Sixth A. |
| AC-STF-04 | M | FR-3.5 | **Given** the demo teacher **when** they call `GET /teachers/my-assignments` **then** they get only their own assignments (HTTP 200, non-empty); a teacher login without a teacher profile gets 404 "Teacher profile not found". |
| AC-STF-05 | M | FR-3.7 | **Given** a teacher **when** deactivated **then** status becomes INACTIVE, history stays, and sign-in is refused. |

## 11. Admissions and enrolment

Page: `/admission`. Actors: school admin, principal.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-ADM-01 | M | FR-4.1, FR-4.9 | **Given** the admission wizard **when** a student is admitted to Form 1 A for 2026-2027 **then** the student, the enrolment and an invoice of **73,000** (the Form 1 fee structure) are created in one step, and an admission number is issued. |
| AC-ADM-02 | M | FR-4.7 | **Given** a student already enrolled for 2026-2027 **when** enrolled again for that year **then** it is refused with 409. |
| AC-ADM-03 | M | FR-4.5, FR-4.6 | **Given** stream capacity **then** the wizard shows live counts (e.g. "1/45 Available" for Form 1 A); a full stream is refused unless the admin overrides with a reason. |
| AC-ADM-04 | M | FR-4.2 to FR-4.4 | **Given** the class chosen **then** the cycle is set automatically; second-cycle classes (Lower/Upper Sixth) require a track and series (student 1016: SCIENCES, S1). |
| AC-ADM-05 | M | FR-4.11 | **Given** an enrolment **when** transferred to another class or stream with a reason **then** the old enrolment is marked transferred, a new one is created and the change is audited. |
| AC-ADM-06 | M | FR-4.10 | **Given** a parent link **then** the parent sees only the linked children; the demo parent is linked to 626 and 1016 as GUARDIAN. |
| AC-ADM-07 | S | – | **Given** student documents **when** uploaded **then** they are listed for that student and downloadable only by authorised staff. |
| AC-ADM-09 | M | v3 §9.1 | **Given** an application (staff form or public form) **when** it is recorded **then** it gets a reference APP-YYYY-NNNNN, status SUBMITTED, and **no student, enrolment or invoice is created**; a teacher cannot record one (403). |
| AC-ADM-10 | M | v3 §9.2 | **Given** an application **then** it moves only along Submitted → Under review → Awaiting documents / Awaiting payment → Approved / Rejected (or Withdrawn); any other move is refused with 409, and rejecting or asking for documents or payment requires a reason the applicant will see (422 without one). Every move is in its history and the audit log. |
| AC-ADM-11 | M | v3 §9.3–9.4 | **Given** an APPROVED application **when** "Create the student" is used **then** the student, profile with admission number, enrolment and fee invoice are created, its documents are copied to the student, and the application becomes CONVERTED; using it again returns the **same** student and creates nothing new. A non-approved application cannot be converted (409). |
| AC-ADM-12 | M | decision 2 | **Given** a school (the public form is on by default) **then** `/apply/{school code}` (e.g. `/apply/TS-0005`) shows the school, year and classes, and an application sent from it returns only its reference; a submission without any contact, or with the hidden honeypot field filled, is refused (422); more than 5 submissions from one address in 10 minutes are refused (429); an unknown code or a school that switched the form off answers 404. |
| AC-ADM-13 | S | (seed) | **Given** the Applications page **then** Test School shows APP-2026-00001 Brenda Tabi (Submitted, online), APP-2026-00002 Junior Nkeng (Awaiting documents: "Birth certificate") and APP-2026-00003 Paul Ewane (Rejected: "No place left in series S1"); the owner's Admissions page counts them as pending and rejected. |
| AC-ADM-08 | S | – | **Given** the students list **then** it shows name, admission number, class, gender and status, and exports to CSV with the same filters. |

## 12. Timetable

Pages: `/timetable/schedule` (admin), `/timetable/personal`, `/platform/timetables`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-TT-01 | M | FR-7.4 | **Given** the tenant admin **when** creating a slot (day, start, end, class, stream, subject, teacher by id, phone or contract number) **then** it is saved for the academic year. |
| AC-TT-02 | M | FR-7.3 | **Given** an existing lesson **when** another lesson overlaps in time for the same stream or the same teacher on that day **then** it is refused; different streams may run at the same time with different teachers. |
| AC-TT-03 | M | FR-7.6 | **Given** the demo teacher **when** they open My timetable **then** they see only lessons taught by teacher 726 (`GET /timetable/slots` → 200), never the school-wide view. |
| AC-TT-04 | M | FR-7.6 | **Given** student 626 **then** their timetable shows only Form 1 A lessons. |
| AC-TT-05 | M | FR-7.6 | **Given** student 1016 (second cycle, S1) **then** their timetable shows only Chemistry, Physics and Pure Mathematics With Mechanics, the subjects the class offers, the student registered for and the series allows. |
| AC-TT-06 | M | FR-7.9, FR-7.10 | **Given** a teacher **when** they request a swap of one of their slots with a colleague's slot, with a reason **then** the colleague can accept or reject; on accept the teachers exchange slots and the swap is refused if either teacher would be double-booked. |
| AC-TT-07 | S | FR-7.11, FR-7.12 | **Given** an accepted swap **then** it is audited, the admin, principal and vice principal are notified in-app and see a swap tag; they can view all schedules or filter by teacher. |
| AC-TT-08 | S | FR-7.5 | **Given** a personal timetable **then** it can be downloaded as PDF (blocked in the soft subscription state, see §28). |
| AC-TT-09 | M | v1.2 | **Given** another user's timetable requested through the API **then** 403. |

## 13. Attendance

Page: `/attendance`, `/reports/attendance`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-ATT-01 | M | FR-6.1 | **Given** a teacher **when** marking attendance (year, class, stream, subject, date, student, status Present / Absent / Late / Excused, reason) **then** it is saved only for streams and subjects they are assigned to. |
| AC-ATT-02 | M | FR-6.6 | **Given** a mark **when** the teacher edits it on the same day **then** it works; after that day only the principal can change it, and the change is audited. |
| AC-ATT-03 | M | FR-6.7 | **Given** teacher attendance **then** principal or admin records Present / Absent / Late / On leave with check-in/out and periods. |
| AC-ATT-04 | M | (seed) | **Given** the report card **then** attendance is counted in **school days**, not lessons: school days (75 / 34 / 72), days present, days absent, late, excused. A day counts as present if any lesson was attended (late if late), excused if every absence that day was excused, otherwise absent. |
| AC-ATT-05 | M | (seed) | **Given** each seeded card **then** days present + days absent + days excused = the term's school days (every school day has a register mark). |
| AC-ATT-06 | S | FR-6.10 (v1.1) | **Given** Attendance analysis **then** it shows present, absent, late and excused counts and the attendance rate, by class and stream. |
| AC-ATT-07 | S | FR-6.11 (v1.1) | **Given** the class-council, individual, comparative and teacher reports **then** each shows its summary and, for individual, the monthly trend. |
| AC-ATT-08 | S | FR-6.5, student_parent.md | **Given** a parent justification of an absence **then** it is recorded but does **not** change the official mark until a staff member approves it. |

## 14. Assessments, marks and approval

Pages: `/teacher/marks`, `/principal/approvals`, `/academics`, `/academics/term-locks`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-MRK-01 | M | FR-5.1, FR-5.2 | **Given** an assessment **then** it has year, class, stream, subject, term (1–3), sequence (term 1: 1–2, term 2: 3–4, term 3: 5–6) or exam, date and maximum mark. |
| AC-MRK-02 | M | FR-5.3 | **Given** a teacher **when** entering a mark for a subject or stream not assigned to them **then** refused with 403. |
| AC-MRK-03 | M | FR-5.4 | **Given** a mark below 0 or above the maximum **then** refused (`GRADE_OUT_OF_RANGE`). |
| AC-MRK-04 | M | api-contract.md | **Given** a new mark **then** it is DRAFT; the teacher submits (`POST /academics/grades/submit`) and it becomes SUBMITTED; editing an approved mark returns it to DRAFT and unpublishes the assessment. |
| AC-MRK-05 | M | – | **Given** submitted marks **when** the principal approves every mark of an assessment **then** the assessment is published; rejecting one requires a reason and returns it to the teacher. |
| AC-MRK-06 | M | v3 §18 | **Given** a student or parent **then** only marks that are APPROVED on published assessments are visible anywhere (performance page, report card, transcript). |
| AC-MRK-07 | M | FR-5.10 | **Given** any mark change **then** grade history keeps old mark, new mark, who, reason and when. |
| AC-MRK-08 | M | FR-5.11 | **Given** Term 1 of 2026-2027 is locked (seed) **when** a teacher creates or edits a Term 1 mark **then** 423 `TERM_LOCKED`; locking is idempotent; only the principal unlocks, with audit. |
| AC-MRK-09 | M | (seed) | **Given** the seed **then** student 626 has 189 and student 1016 has 27 approved, published marks: every subject × term × (sequence, sequence, exam); student 626 also has 1 CA mark (term-2 Mathematics, from assignments). |
| AC-MRK-10 | S | – | **Given** "Publish" for a class and term **then** all unpublished assessments of that class and term are published across streams. |

### 14.1 Student assignments

Teacher portal → Assignments; student and parent portal → Assignments. API under `/assignments`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-ASG-01 | M | v3 assignments | **Given** a teacher **when** creating an assignment (year, term, class, stream, subject, title, due date, "out of", late and resubmission rules, counts on report card) **then** it is saved as DRAFT, only for a class, stream and subject they teach (others 403); students cannot create one (403). |
| AC-ASG-02 | M | v3 assignments | **Given** a DRAFT **then** students do not see it; **when** published **then** every student of the class and stream who takes the subject sees it as Pending (second cycle: only students registered for the subject); after the due date without work it shows Overdue. |
| AC-ASG-03 | M | v3, UNI §3 | **Given** a published assignment **when** a student hands in text and/or a file **then** a new version is stored each time (never overwritten) and late work is flagged; an empty hand-in is refused (422); after the deadline (unless late work is allowed), after closing, or a second version when resubmission is off, it is refused (409). |
| AC-ASG-04 | M | student_parent.md | **Given** the teacher's list of students **then** each shows its status and every version with time, lateness, text and file; marks above "out of" are refused (422). |
| AC-ASG-05 | M | v3 | **Given** a graded but not returned assignment **then** the student sees "Being reviewed" and **no mark**; **when** returned **then** the student and parent see the mark and comment. |
| AC-ASG-06 | M | decision 5 | **Given** an assignment that counts **when** returned **then** each student's average over the term's returned assignments of that subject becomes one CA mark (/20) that waits in the principal's Mark approvals (never published automatically); if the term is locked no CA mark is written and the teacher is told. A correction after return updates the CA mark and sends it for approval again. |
| AC-ASG-07 | M | decision 5 | **Given** an approved CA mark **then** the report card shows a CA column: the sequences and CA share the 30 continuous points (10 each), the exam keeps 70; subjects without CA keep 15 + 15 + 70 (cells then show their own maximum, e.g. 9.00/15); each row and the weighted TOTAL still add up and the average still equals weighted total ÷ (5 × coefficient total). A school can turn this off (`assignments_count_in_report_card = false`). |
| AC-ASG-08 | S | (seed) | **Given** Test School **then** Form 1 Mathematics term 2 has "Fractions and decimals" (returned; student 626: two versions, 8/10, "Good method; check your signs."; CA 16/20 approved) and "Geometry: angles" (open, due in a week); Upper Sixth Physics has "Kinematics problem set" (open) for student 1016. Student 626's term-2 card shows Mathematics as Seq 3 8.00/10, Seq 4 4.00/10, CA 8.00/10, Exam 42.00/70, Total 62.00. |
| AC-ASG-09 | M | NFR-5 | **Given** a parent **then** they see only their linked children's assignments (another student's → 403) and cannot hand work in. |

## 15. Grading scale and remarks

Page: `/academics` → Remark rules.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-GRD-01 | M | FR-5.8 | **Given** Test School **then** the remark rules table shows the 7 bands of §2.7 with level, system /20, min, max, grade, mention EN/FR and remark EN/FR. |
| AC-GRD-02 | M | FR-5.7 | **Given** any average **then** its grade, mention and remark come from the school's rules (never from fixed values in the browser), in the reader's language: 13.05 → C, "Fairly good" / "Assez bien". |
| AC-GRD-03 | M | – | **Given** the student performance page **then** the overall grade, mention and remark are those returned by the backend (`overall_grade`, `overall_mention_*`, `overall_remark_*`). |
| AC-GRD-04 | S | FR-5.8 | **Given** an admin **when** adding or editing a rule **then** the change applies to averages computed afterwards. |

## 16. Report cards

Actors: principal or school admin (generate, publish); student and parent (view). API: `POST /academics/report-cards/generate`, `GET /documents/report-cards/{student_id}?academic_year&term&language`.

### 16.1 Calculation

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-RC-01 | M | FR-5.13 | **Given** the principal **when** generating report cards for 2026-2027 term 1, 2 or 3 **then** a card is created for each active enrolment, or recomputed when "regenerate" is set ("…, N recomputed"). |
| AC-RC-02 | M | (seed) | **Given** a subject **then** its sequences carry 15 points each and its exam 70 points: Seq 1 /15, Seq 2 /15, Exam /70, Total /100, and the subject average /20 = Total ÷ 5. |
| AC-RC-03 | M | – | **Given** a term **then** the term average = Σ(subject average × coefficient) ÷ Σ coefficients, rounded to 2 decimals, and it is the value **stored on the report card**. |
| AC-RC-04 | M | FR-5.6 | **Given** cards of a term **then** students are ranked within their class and stream by term average; equal averages share a rank; the card shows "rank / total" (seed: 1st / 1). |
| AC-RC-05 | M | – | **Given** a second-cycle student (1016) **then** only the registered S1 subjects are counted (3 subjects, coefficient total 15). |
| AC-RC-06 | M | academic-calendar-configuration.md | **Given** no calendar or no dates for the term **then** generation is refused with 409; each card keeps a snapshot of the period dates. |
| AC-RC-07 | M | NFR-1 | **Given** a class of 45 students **then** generation finishes in under 10 s. |

### 16.2 PDF layout and content

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-RC-10 | M | – | **Given** a report card PDF **then** the school header shows the logo, **TEST SCHOOL**, "Address: Douala", "Telephone: 682835503", "Code: TS-0005" (French: Adresse, Téléphone) and a verification QR. |
| AC-RC-11 | M | – | **Given** the title **then** it reads **ACADEMIC REPORT CARD** (French: **BULLETIN SCOLAIRE**), with no term/year line under it; term and academic year appear in the student information block. |
| AC-RC-12 | M | (seed) | **Given** the student block **then** it shows name, admission number, class + stream, academic year, term, date of birth (626: 12/03/2014, 1016: 14/06/2009), place of birth (Kumba, Bamenda) and sex. |
| AC-RC-13 | M | – | **Given** the results table **then** its columns are Subject, Code, Coef., Seq *n* /15, Seq *n+1* /15, Exam /70, Total /100, Grade, Remark; sequence numbers follow the term (term 1: Seq 1–2, term 2: Seq 3–4, term 3: Seq 5–6). When a subject has an approved CA mark from assignments a CA column is added (AC-ASG-07); seed: student 626's term 2. |
| AC-RC-14 | M | – | **Given** each subject row **then** Seq + Seq + Exam = Total exactly as printed, and Grade/Remark match the scale for Total ÷ 5. A missing sequence leaves its own column empty ("—"), never shifted into another column. |
| AC-RC-15 | M | – | **Given** the TOTAL row ("TOTAL (marks × coef)") **then** it shows the coefficient total (626: **53**, 1016: **15**) and the coefficient-weighted sums of Seq, Seq, Exam and Total; the summary shows "Total marks × coef" over Σcoef × 100 (e.g. 3487.00 / 5300). |
| AC-RC-16 | M | – | **Given** the summary **then** Average /20 = weighted Total ÷ (5 × coefficient total) and equals the stored average (e.g. 3487.00 ÷ 265 = 13.16). |
| AC-RC-17 | M | – | **Given** the summary **then** it shows Class average /20 (mean of the class and stream's term averages; equal to the student's own when alone), rank, mention, school days, days present, days absent, late / excused and the period. |
| AC-RC-18 | M | FR-5.7 | **Given** the comments section **then** the principal's comment comes from the grading scale for the term average, in the card's language, unless staff wrote one. |
| AC-RC-19 | M | – | **Given** the keys-to-rating table **then** it lists the school's 7 bands. |
| AC-RC-20 | M | FR-5.15 | **Given** `language=FR` **then** every label, mention and remark is French and accents render correctly (NFR-9). |
| AC-RC-21 | M | – | **Given** the school has a logo, on any page, **then** the school logo is drawn centred behind the content, washed out by 75 %. |
| AC-RC-22 | S | FR-5.13 | **Given** a class **then** `GET /documents/report-cards/class/{class_id}` returns one PDF with one card per student, each on a new page. |
| AC-RC-23 | M | FR-5.14 | **Given** a published card **then** students and parents can open it (subject to AC-FAM-05); unpublished cards are never shown to them. |

## 17. Transcripts, result slips and performance

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-TR-01 | M | academic-calendar-configuration.md | **Given** `GET /academics/transcripts/{id}` **then** it lists every academic year on record with term subject averages /20; it works without a calendar (`calendar_source=NONE`). |
| AC-TR-02 | M | academic-calendar-configuration.md | **Given** `GET /academics/result-slips/{id}?academic_year&term` **then** it needs a calendar (otherwise 409); unknown student → 404; bad query → 422. |
| AC-TR-03 | M | – | **Given** a transcript or result-slip PDF **then** it carries the school header and the washed-out logo. |
| AC-TR-04 | M | NFR-5 | **Given** a student **then** they read only their own transcript, slip and performance; a parent only linked children; anyone else → 403. |
| AC-PRF-01 | M | – | **Given** the student performance page (`/student/performance`) **then** it shows published courses with their marks, /20 average, grade and mention from the scale, the overall average, previous period and trend, and the history chart. |
| AC-PRF-02 | M | – | **Given** student 1016 **then** the performance page lists only the 3 registered S1 subjects. |

## 18. Promotion

Page: `/promotion`. Actors: school admin and principal.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-PRM-01 | M | FR-9.1 | **Given** a promotion rule (minimum average, maximum failed subjects, minimum attendance, fees must be paid, exam required, repeat limit) **then** it is saved per class and year. |
| AC-PRM-02 | M | academic-calendar-configuration.md | **Given** "Run promotion" from 2026-2027 **when** the year has no calendar or has not ended (end 18/06/2027) **then** 409. |
| AC-PRM-03 | M | FR-9.3 | **Given** a run **then** each student gets PROMOTED, REPEAT, COUNCIL, BLOCKED or GRADUATED from the rule; with "fees must be paid", student 626 (balance 33,000) is BLOCKED by fees and 1016 is not. |
| AC-PRM-04 | M | FR-9.4, FR-9.6 | **Given** Form 3 → Form 4 or Form 5 → Lower Sixth **then** the decision waits for the track (and series) choice; Upper Sixth with the required exam → GRADUATED. |
| AC-PRM-05 | M | FR-9.12 | **Given** a result **when** the principal adjusts it **then** a reason is required and it is audited. |
| AC-PRM-06 | M | FR-9.11 | **Given** a promotion **then** a new enrolment is created for the next year and the old one is kept. |
| AC-PRM-07 | S | FR-9.7 | **Given** a parent or student **when** choosing track/series (`POST /promotion/track-choice`) **then** the enrolment is completed. |
| AC-PRM-08 | S | NFR-1 | **Given** 1,000 students **then** the run finishes in under 5 s. |

## 19. Fees, payments and receipts

Pages: `/fees/structures`, `/fees/invoices`, `/fees/cash-payments`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-FIN-01 | M | FR-8.1 | **Given** fee structures **then** Test School shows the amounts of §2.8 per class for 2026-2027. |
| AC-FIN-02 | M | FR-8.2 | **Given** invoices **then** student 626: gross 73,000, adjustments 10,000, total 63,000, paid 30,000, balance 33,000, PARTIAL; student 1016: 110,000, paid 110,000, balance 0, PAID. |
| AC-FIN-03 | M | FR-8.3 | **Given** the bursar **when** recording a cash or bank payment of 33,000 for student 626 **then** the invoice becomes PAID with balance 0, a receipt REC-2026-NNNNN is issued and the payment is audited. |
| AC-FIN-04 | M | security-audit.md | **Given** a role other than bursar **when** recording a cash payment **then** 403. |
| AC-FIN-05 | M | – | **Given** a student or parent paying by mobile money **then** a payment code (OTP) is sent first; it expires in **10 minutes**; 3 wrong codes lock the payer for **3 days**; a wrong code never creates a payment. |
| AC-FIN-06 | M | FR-8.6 to FR-8.10 | **Given** a mobile money callback **then** it always answers 200; a duplicate transaction id is ignored; an amount mismatch sets MISMATCH without changing the invoice; success sets CONFIRMED, updates the invoice and issues a receipt. |
| AC-FIN-07 | M | FR-8.12, FR-8.15 | **Given** a confirmed mobile money payment **then** it cannot be edited or deleted; only the bursar can request a reversal, and the original is kept as REVERSED. |
| AC-FIN-08 | M | FR-8.13 | **Given** a receipt **then** its number has the form REC-YYYY-NNNNN; the PDF shows the number, student, class, amount, method and a verification QR. Anyone can verify it by scanning the QR (`/verify`, AC-DOC-03); `GET /fees/receipts/{number}` requires sign-in. |
| AC-FIN-09 | M | FR-8.14 | **Given** a receipt download **then** it is logged with who and when. |
| AC-FIN-11 | M | v3 §19, decision 1 | **Given** the bursar (or principal, school admin) **when** requesting a discount, scholarship, waiver or exemption for a student (percent of a fee type or of the whole invoice, or a fixed amount) with a reason **then** it is PENDING and the invoice is unchanged; **when** approved (by the bursar, principal or admin, or at once with "approve now") **then** the invoice gross stays, the adjustment is deducted, and total, balance and status are recomputed. |
| AC-FIN-12 | M | v3 §19 | **Given** adjustments **then** a percentage above 100 or total reductions above the fees charged are refused with 422; rejecting or revoking needs a reason; revoking restores the invoice; a teacher cannot request one (403). |
| AC-FIN-13 | M | – | **Given** a library fine (kind LIBRARY_FINE) **when** approved **then** it raises the invoice total by its amount. |
| AC-FIN-14 | M | – | **Given** an invoice with approved adjustments **then** the invoice PDF lists the fees, each adjustment (kind, percentage, fee type, reason) and the total due; every amount is shown in whole francs (e.g. 73 000 XAF), never divided by 100. |
| AC-FIN-15 | M | role_and_access.md | **Given** the owner's finance page **then** expected fees are the adjusted invoice totals and a "Discounts & scholarships" figure shows the approved reductions (seed: 10,000). |
| AC-FIN-10 | M | FR-8.11 | **Given** students and parents **then** they see only their own invoices and payments; staff with finance access see all. |

## 20. Inventory and expenditure

Shown in the proprietor workspace (`/proprietor/inventory`) from `GET /inventory/summary`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-INV-01 | M | role_and_access.md | **Given** the inventory summary **then** it lists the 8 seeded items in the categories Teaching materials, Office supplies, Laboratory, ICT, Sports, Maintenance supplies and Cleaning. |
| AC-INV-02 | M | role_and_access.md | **Given** each item **then** quantity on hand = received − issued (e.g. White chalk 20 − 16 = 4; Computer mouse 10 − 10 = 0). An item with 0 on hand is out of stock; an item above 0 but at or below its minimum stock is low stock. Seed: White chalk (4 ≤ 10) and Emulsion paint (2 ≤ 5) are low stock, Computer mouse is out of stock. |
| AC-INV-03 | M | role_and_access.md | **Given** purchases **then** each shows item, quantity, supplier, date, unit cost, total and approver; PO-2026-00009 is awaiting approval and is **not** counted in stock or expenditure. |
| AC-INV-04 | M | (seed) | **Given** operating expenses **then** they total **143,000** FCFA (salaries 80,000, utilities 18,000, infrastructure 15,000, maintenance 12,000, transport 8,000, administrative 6,000, other 4,000). |
| AC-INV-05 | M | role_and_access.md | **Given** financial performance **then** outstanding fees are never counted as cash available. |

### 20.1 Library

Page `/library` (librarian, school admin, principal, vice principal); Library section in the student and parent portals. API under `/library`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-LIB-01 | M | decision 3 | **Given** the librarian login (eyamberigobert2017+librarian@gmail.com / Librarian#2026) **then** it opens on `/library` with only the Library menu; students and parents cannot change the catalogue (403). |
| AC-LIB-02 | M | (seed) | **Given** Test School **then** the catalogue lists 10 titles; copies have barcodes TS-0005-LIB-000001 onwards; student 626 has "Things Fall Apart" (overdue) and "Mathematics for Cameroon Form 1" out; student 1016 waits for "Things Fall Apart". |
| AC-LIB-03 | M | – | **Given** a copy **when** lent by barcode to a student or staff member **then** it is due after the school's loan days; lending a copy that is out, lost or held for another reader is refused (409); a reader at the loan limit or holding an overdue book cannot borrow (409). |
| AC-LIB-04 | M | decision 3 | **Given** an overdue book returned by a student **then** the fine (overdue days × fine per day, 100 XAF by default) is added to the student's fee invoice as an approved library fine: the invoice total and balance rise, the invoice PDF lists it, and the student sees it in their library page. Seed: returning 626's "Things Fall Apart" adds its late-day fine to 626's invoice. |
| AC-LIB-05 | M | – | **Given** a title with a waiting reservation **when** a copy is returned **then** the copy is held for the oldest reservation ("copy held"), only that reader can borrow it, and the reader's library page says a copy is waiting. A reservation is refused while a copy is on the shelf or if the reader already reserved the title (409). |
| AC-LIB-06 | M | – | **Given** a loan **then** it can be renewed only if it is not overdue, renewals remain and nobody is waiting for the title (otherwise 409). |
| AC-LIB-07 | M | decision 3 | **Given** "Print barcode labels" (all copies or one title) **then** an A4 PDF of 24 labels per page shows the school name, title, a scannable Code 128 barcode, the barcode text and shelf, with the washed-out school logo. |
| AC-LIB-08 | S | – | **Given** Library settings **then** the loan days, books at once (students/staff), renewals, fine per day (0 = no fines) and hold days can be changed by the librarian, admin or principal. |

## 21. Generated documents

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-DOC-01 | M | – | **Given** the school (or, failing that, the platform) has a logo, and any generated PDF (report card, class report cards, transcript, result slip, invoice, receipt, admission letter, certificate, report export, emailed payment receipt) **then** the school logo appears centred behind the page, washed out by 75 %. |
| AC-DOC-02 | M | – | **Given** the table documents (report card, transcript, invoice, receipt) **then** the header shows the logo, school name, labelled address, telephone and code, and a QR code. |
| AC-DOC-03 | M | security-audit.md | **Given** a document QR **when** scanned **then** `/verify` confirms the document was issued by the school through the platform; an altered or unknown token is reported as not valid. |
| AC-DOC-04 | M | – | **Given** documents **then** they are built in memory and are not stored on the server. |
| AC-DOC-05 | M | – | **Given** an admission letter for student 626 **then** it uses the level-specific wording, the admission number and the reference, in the requested language. |
| AC-DOC-06 | S | – | **Given** a certificate (achievement or other kind) **then** it shows the school, student, class, year, number and signer; an unknown kind is refused with 422. |
| AC-DOC-07 | M | – | **Given** CSV exports **then** they contain data only (CSV cannot carry a logo); Excel class lists show the school logo in their header. |

## 22. Family portal (students and parents)

Pages: student and parent portals. API: `/family/home`, `/family/report-cards/{id}/file`, `/parent/*`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-FAM-01 | M | student_parent.md | **Given** student 626 signed in **then** they see only their own dashboard: class, attendance, published results, report cards, timetable, fees and receipts. |
| AC-FAM-02 | M | FR-10.1, FR-10.2 | **Given** the demo parent **then** both linked children are listed; switching child refreshes every section without signing out and data of the two children is never mixed. |
| AC-FAM-03 | M | FR-10.10, NFR-5 | **Given** a student or parent **when** requesting any other student's records by id **then** 403. |
| AC-FAM-04 | M | student_parent.md | **Given** a student or parent **then** they cannot change results, attendance, fees or profiles they are not allowed to edit. |
| AC-FAM-05 | M | – | **Given** a published report card **when** the student still owes fees **then** opening the file is refused with "You cannot access this right now due to your outstanding fee." Seed: student **626 is refused** (balance 33,000) and student **1016 can open** all three cards. |
| AC-FAM-06 | M | AC-FIN-03 | **Given** student 626 pays the 33,000 balance **when** the payment is confirmed **then** the report cards open. |
| AC-FAM-07 | S | FR-10.7 | **Given** a parent **when** justifying an absence with a reason (and a note) **then** it is recorded for staff review. |
| AC-FAM-08 | S | FR-10.9 | **Given** parent–teacher messaging **then** it is available only when the school enables it. |
| AC-FAM-09 | M | student_parent.md | **Given** loading or a failed request **then** the portal shows loading or an error, never misleading zeros. |

## 23. Staff portals

Page: `/portal` and `/portal/{section}`. Roles: principal, vice principal, bursar, teacher (and other staff portal roles).

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-POR-01 | M | – | **Given** each staff role **then** the menu shows only that role's sections; no section crashes the menu (every entry has an icon). |
| AC-POR-02 | M | – | **Given** the demo teacher **then** their portal loads with no errors: assigned classes, timetable, attendance, marks and class notes. |
| AC-POR-03 | M | – | **Given** the academic-year filter **then** it shows the school's year and the term filter applies to results only. |
| AC-POR-04 | M | – | **Given** the principal **then** the Mark approvals page lists submitted marks to approve or reject. |
| AC-POR-05 | M | – | **Given** the bursar **then** finance sections (invoices, payments, cash payments) are available and academic editing is not. |

## 24. Proprietor executive workspace

Pages: `/proprietor/*`. Actor: proprietor (read-only).

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-PRO-01 | M | role_and_access.md | **Given** the proprietor **then** the menu shows Overview, Students, Staff, Admissions, Classes, Academics, Finance, Inventory, Reports, Alerts, Audit logs and Settings, and no editing actions. |
| AC-PRO-02 | M | role_and_access.md | **Given** the global filters **then** every widget follows the selected academic year and term; the year selector shows 2026-2027. |
| AC-PRO-03 | M | role_and_access.md | **Given** Overview **then** totals (students, staff, gender split) reconcile with the records: 2 enrolled students in 2026-2027. |
| AC-PRO-04 | M | role_and_access.md | **Given** Finance **then** expected = Σ adjusted invoices (173,000), collected = Σ confirmed payments (140,000), outstanding = 33,000, collection rate ≈ 80.9 %; outstanding fees are not counted as cash. |
| AC-PRO-05 | M | role_and_access.md | **Given** Classes **then** each class shows enrolled vs capacity (e.g. Form 1 A 1 / 45). |
| AC-PRO-06 | M | role_and_access.md | **Given** Reports **then** each report downloads as CSV or PDF for the selected year and term; PDFs carry the school logo. |
| AC-PRO-08 | M | role_and_access.md | **Given** Settings in the owner workspace **then** the health thresholds (pass rate good/monitor, fee collection good/monitor, class capacity alert, subject alert and sample, students per teacher good/monitor, monthly purchase rise) show the school's values with their defaults; the owner, admin or principal can change them (invalid or contradictory values are refused with 422) or restore the defaults, and the Overview, Alerts and Academics pages use the saved values at once. |
| AC-PRO-09 | M | role_and_access.md | **Given** the Alerts page **then** the five health dimensions are academic, fee collection, enrolment, inventory and staff (students per teacher), and the alerts include outstanding fees, classes near capacity, weak subjects, low and out-of-stock items and a month of purchases above the average by more than the threshold. Seed with default thresholds: fee collection 80.9 % → Good; inventory → Needs attention (Computer mouse out of stock). |
| AC-PRO-07 | S | role_and_access.md | **Given** a statistic card **when** clicked **then** it opens the matching list. |

## 25. Class notes

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-NOTE-01 | M | v3 §5.2 | **Given** class notes enabled for the school **when** a teacher uploads a file for an assigned class **then** students of that class can list and download it. |
| AC-NOTE-02 | M | v3 §5.2 | **Given** class notes disabled (default for secondary until the platform enables them) **then** upload and download are refused and a tenant admin cannot switch them on. |

## 26. Notifications

Pages: `/notifications/settings`, `/notifications/templates`, `/notifications/send`, `/notifications/logs`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-NTF-01 | M | v1.1 | **Given** settings **then** the school chooses ordered fallback (stop at the first channel that succeeds) or broadcast (all active channels); the SMTP password is shown masked. |
| AC-NTF-02 | M | v1.1 | **Given** templates **then** they exist in FR and EN with `{{variables}}`. |
| AC-NTF-03 | M | v1.1 | **Given** a send **then** every channel attempt is logged as sent, failed or skipped, and logs cannot be edited. |
| AC-NTF-04 | M | v3 §27.3 | **Given** a notification fails **then** the action that triggered it is not rolled back. |
| AC-NTF-05 | M | – | **Given** the in-app bell **then** it lists the user's notices and "mark read" / "mark all read" work. |
| AC-NTF-06 | M | – | **Given** automated tests **then** no real email is sent. |

## 27. Reports, exports and class lists

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-RPT-01 | M | FR-11.3 | **Given** the dashboard **then** KPIs match the signed-in role. |
| AC-RPT-02 | M | FR-11.4 | **Given** fee, attendance, grade and promotion reports **then** each is generated as CSV and downloadable once ready. |
| AC-RPT-03 | M | – | **Given** exports (staff, classes, admissions, finance, overview, inventory, attendance, academics, marks) **then** each returns only this school's data for the selected year; PDF versions carry the washed-out logo. |
| AC-RPT-04 | M | – | **Given** a class list (`GET /class-lists`) **then** an Excel workbook is produced with the school name and logo, class, stream, year, form master and students in order. |
| AC-RPT-05 | M | – | **Given** every download **then** it is recorded (who, what, format, outcome) and refused while downloads are blocked (§28). |

## 28. Tenant subscription and access control

Pages: `/subscription` (tenant), `/platform/subscriptions` (platform). Source: `docs/planning/tenant-subscription-access-control.md`.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-SUB-01 | M | tenant-subscription | **Given** an ACTIVE or EXPIRING_SOON subscription **then** sign-in, the whole app and downloads work. |
| AC-SUB-02 | M | tenant-subscription | **Given** EXPIRED_SOFT (expired, within the grace days) **then** users sign in and write normally, every download is refused with 403 `TENANT_DOWNLOADS_DISABLED`, and the banner "Your account has expired. Resubscribe or upgrade to restore downloads." links to `/subscription`. |
| AC-SUB-03 | M | tenant-subscription | **Given** EXPIRED_HARD or CANCELLED **then** sign-in, refresh and every tenant API are refused with 403 `TENANT_SUBSCRIPTION_HARD_BLOCKED`, and the login page shows the support contacts. |
| AC-SUB-04 | M | tenant-subscription | **Given** the subscription page **then** it shows the actual plan price, billing period and duration (Test School: Legacy Active, 0 XAF, yearly, 3650 days). |
| AC-SUB-05 | M | tenant-subscription | **Given** checkout (new, renew, upgrade) **when** the payment is confirmed **then** expiry = max(expiry, now) + plan days, blocks lift and an email with the receipt is sent; a duplicate callback never extends twice; cash and bank are confirmed only by the platform. |
| AC-SUB-06 | M | tenant-subscription | **Given** tenant admins **then** they cannot create, price or switch plans on/off; plans are managed only on the platform page. |
| AC-SUB-07 | S | – | **Given** the platform subscriptions page **then** create plan, tenant subscriptions, plan catalogue and subscription policy are separate tabs; lists paginate with 10, 15, 20, 25 or 50 rows (default 10). |

## 29. Database backups and restore

Page: `/platform/backups`. Actor: platform administrator.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-BKP-01 | M | NFR-3 | **Given** "Back up now" **then** a backup runs, the list refreshes by itself to READY, and an email is sent to the administrators and notification addresses. |
| AC-BKP-02 | M | – | **Given** a READY backup **when** downloaded and the download confirmed **then** it is marked DOWNLOADED, deleted from the server and an email is sent; it cannot be downloaded again. |
| AC-BKP-03 | M | – | **Given** a schedule (frequency and time) **then** backups run at the scheduled time; the page shows the last and next run. |
| AC-BKP-04 | M | – | **Given** an undownloaded backup past its retention **then** it expires and the administrators are emailed. |
| AC-BKP-05 | M | – | **Given** a restore (from a stored backup or an uploaded file) **then** the app is closed to other requests during the restore, progress is shown, success or failure is reported, and the restored database works after sign-in. |
| AC-BKP-06 | M | – | **Given** confirmation and alert messages on this and every page **then** they use the in-app dialog, never the browser's `alert` / `confirm`. |
| AC-BKP-07 | M | – | **Given** a tenant user **then** every backup and restore endpoint is refused. |

## 30. University features

Applies to institutions of type HIGHER_EDUCATION (not Test School).

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-UNI-01 | M | v1.2 | **Given** a university student **when** enrolling in a course from the catalogue **then** the enrolment is ACTIVE (unique per student, course, year, semester); dropping marks it DROPPED. |
| AC-UNI-02 | M | v1.2 | **Given** a university student with no active enrolments **then** their timetable is empty; a course appears or disappears immediately on enrol or drop. |
| AC-UNI-03 | M | FR-7.6 | **Given** an unregistered course **then** its grades are kept but excluded from averages, report cards, transcripts and promotion. |
| AC-UNI-04 | S | – | **Given** a university report card **then** it uses the credits / GPA table and semester periods (1–2). |

### 30.1 Courses and offerings

Page `/university/courses` (university admin, principal, registrar; heads of department, deans and lecturers read only). API under `/academic/courses` and `/academic/offerings`. Data: Test University.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-OFF-01 | M | v3 §12 | **Given** the TU admin **when** adding a course **then** its code is unique in the institution (a second CSC101 is refused, 409) and students or lecturers cannot add courses (403). |
| AC-OFF-02 | M | v3 §13 | **Given** CSC102 requires CSC101 **when** adding CSC101 → CSC102 (or any loop) **then** it is refused (422, circular chain). |
| AC-OFF-03 | M | v3 §14 | **Given** a new offering **then** it starts as DRAFT; it moves DRAFT → PUBLISHED → ACTIVE → COMPLETED, or to CANCELLED; any other move (e.g. DRAFT → ACTIVE) is refused (409). Every change is audited. |
| AC-OFF-04 | M | v3 §14 | **Given** an offering without an active primary lecturer **when** starting it (ACTIVE) **then** it is refused (409); a second active primary is refused (409); ending the only primary of an ACTIVE offering needs a replacement, which takes the same role in one step, and the ended assignment stays in the history with its reason. |
| AC-OFF-05 | M | v3 §14 | **Given** students registered on an offering **when** cancelling it **then** a reason is required (422 without one). |
| AC-OFF-06 | M | v3 §15 | **Given** a student registering for a course that has an offering this semester **then** every broken rule is listed together (422, `failed_rules`): WINDOW (offering not PUBLISHED/ACTIVE), CAPACITY (all seats taken), PREREQUISITE (a required course not passed with 10/20 in an earlier period, e.g. TU student 2 for a course requiring CSC101), CREDIT_LIMIT (setting `max_credits_per_semester`, default 30). The registration page shows the list. |
| AC-OFF-07 | M | v3 §15 | **Given** TU student 1 (passed CSC101) and an open offering requiring CSC101 with seats left **then** registration succeeds and the offering's registered count rises by one. |
| AC-OFF-08 | S | – | **Given** a course without any offering this semester **then** registration works as before (no rule checks). |

### 30.1a Test University demonstration year

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-TU-01 | M | decision 6 | **Given** every Test University login in §2 **then** it signs in and opens on its role's home; the parent sees Brenda (mother) and Kevin (guardian) only. |
| AC-TU-02 | M | v1.2 | **Given** Brenda **then** her personal timetable lists only her registered courses (CSC101, MAT101, ENG101 in semester 1; CSC102, MAT102 in semester 2); Kevin has no CSC102. |
| AC-TU-03 | M | UNI §6 | **Given** Linda's semester-1 report card **then** it is a semester card with Coef., Credits, /20 average and grade per course (CSC201, STA201), credits earned 7/7, GPA 3.50 from the GPA scale, the school days equal present + absent + excused, and the school's logo, address and motto. |
| AC-TU-04 | M | UNI §7 | **Given** Year 1 report cards **then** they stay DRAFT and count only published, approved results (CSC101) while MAT101 and ENG101 are still in the chain. |
| AC-TU-05 | M | FR-8 | **Given** the TU bursar **then** invoices read: Brenda gross 350,000, scholarship −75,000, total 275,000, paid 175,000, balance 100,000 (PARTIAL); Kevin 350,000, paid 100,000, pending discount not applied (PARTIAL); Linda 370,000 PAID. |
| AC-TU-06 | M | – | **Given** the TU registrar **then** they can review the three applications and admit a student; the TU librarian sees Brenda's overdue loan and Linda's reservation; Brenda sees the returned ENG101 essay (15/20, not counted) and the open MAT101 worksheet. |

### 30.2 Results approval chain

Page `/university/results-approval`. API under `/academics/approval-stages` and `/academics/result-batches`. Data: Test University.

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-RES-01 | M | UNI §7 | **Given** a university without its own stages **then** the chain is Head of Department → Faculty Dean → Examination Officer → Academic Board / Senate; an admin can replace it (up to 10 stages) or go back to the default, but not while a batch is under review (409). |
| AC-RES-02 | M | UNI §7 | **Given** the lecturer of an offering **when** submitting its marks **then** they become one batch UNDER_REVIEW at stage 1 and the marks become SUBMITTED; only the subject's lecturer can submit (403 otherwise). |
| AC-RES-03 | M | UNI §7 | **Given** MAT101 waiting at stage 1 **then** it is in the Head of Department's "Waiting for me" list only; another stage's role cannot approve it (403). Approving moves it to the next stage; the last approval marks it and its marks APPROVED. |
| AC-RES-04 | M | UNI §7 | **Given** a stage returning a batch **then** a comment is required (422); it goes back one stage, and from stage 1 back to the lecturer as RETURNED with the marks REJECTED and the comment as reason (ENG101 in the seed). |
| AC-RES-05 | M | UNI §7 | **Given** an APPROVED batch **then** only the last stage (Senate) can publish it (403 for others) and students then see the marks; the Senate can withhold an approved or published batch with a reason (422 without), which hides the marks again. |
| AC-RES-06 | M | UNI §7 | **Given** an institution using the chain **then** approving a single mark (`/academics/grades/{id}/approve`) or publishing an assessment directly is refused (409), and the "Mark Approvals" menu is hidden; schools without a chain (Test School) are unchanged. |
| AC-RES-07 | M | UNI §7 | **Given** any batch **then** its history lists every submission, approval, return, publish and withhold with stage, actor, time and comment, and each is audited. |

## 31. Audit trail

Page: `/audit` (and `/proprietor/audit`).

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-AUD-01 | M | FR-1.6, v3 §23 | **Given** sign-in, admissions, enrolments, mark changes, term locks, report-card generation, payments, promotions and authorization changes **then** each writes an audit entry with actor, time and old/new values. |
| AC-AUD-02 | M | (seed) | **Given** Test School **then** the audit list shows the seeded entries: enrolment update for 1016, invoice creation, payments REC-2026-00001 and REC-2026-00002, and the term-1 lock. |
| AC-AUD-03 | M | academic-calendar-configuration.md | **Given** `GET /audit/logs?academic_year=2026-2027` **then** only that year's academic entries are returned. |
| AC-AUD-04 | M | security-audit.md | **Given** any user, including administrators **then** audit entries cannot be edited or deleted. |

## 32. User interface, language and accessibility

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-UI-01 | M | FR-1.5 | **Given** the language switch **then** every page, menu and document switches between English and French. |
| AC-UI-02 | M | – | **Given** the browser's own page translation **then** it is turned off for the app (the app translates itself), so React never crashes with "removeChild … not a child of this node". |
| AC-UI-03 | M | – | **Given** any page **then** the browser console shows no React errors (invalid element type, missing keys, static children). |
| AC-UI-04 | S | NFR-6 | **Given** mobile, tablet and desktop **then** the sidebar becomes a drawer on small screens and tables scroll or become cards. |
| AC-UI-05 | S | NFR-6 | **Given** the main tasks **then** Pay, View grades and Mark attendance are reachable in at most 3 clicks. |

## 33. Non-functional requirements

| ID | Pri | Ref | Criterion |
|---|---|---|---|
| AC-NFR-01 | S | NFR-1 | Page load under 2 s; mobile-money callback to receipt under 2 s; 45 report cards under 10 s; promotion of 1,000 students under 5 s. |
| AC-NFR-02 | M | NFR-4 | HTTPS only; passwords hashed; parameterised queries; rate limiting on sign-in. |
| AC-NFR-03 | M | NFR-8 | The backend test suite passes (`python -m pytest tests -q`) and the frontend builds (`npm run build`). |
| AC-NFR-04 | M | NFR-3 | Backups can be restored into a working system (AC-BKP-05). |
| AC-NFR-05 | M | NFR-9 | Generated PDFs render French accents correctly. |

## 34. End-to-end acceptance flows

Each flow must complete without errors, in the UI, using the seed data.

### E2E-01 · Term results to report card (Must)

1. Sign in as **teacher**. Open Mark registration for Form 1 A, a term-2 subject, and check that term-1 marks are read-only (locked).
2. Sign in as **principal**. In Mark approvals, confirm the term-2 marks are approved. In Academics → Report cards, generate term 2 with "regenerate".
3. Open the term-2 card of student 626 in English and French.
4. **Expected:**
   - The columns read Seq 3 /15, Seq 4 /15, Exam /70, Total /100, Grade, Remark.
   - Every row adds up and the TOTAL row is weighted by coefficient (53).
   - Average /20 = Total ÷ 265 = the stored average.
   - The mention and comment match the scale; school days = 34.
   - The logo watermark and header details are present.

### E2E-02 · Outstanding fee blocks the report card, payment releases it (Must)

1. Sign in as **student 626**. Open a report card → refused: "You cannot access this right now due to your outstanding fee."
2. Sign in as **bursar**. Record a cash payment of 33,000 for student 626 → invoice PAID, receipt REC-2026-NNNNN.
3. Sign in as **student 626** again → the report card opens; the receipt is downloadable and verifies through its QR.
4. Sign in as **student 1016** → all three report cards open (no balance).

### E2E-03 · Parent with two children (Must)

1. Sign in as **parent**. Both children appear; switch between them.
2. **Expected:**
   - Each child's results, attendance, timetable and fees belong to that child only.
   - 1016's timetable shows only the 3 S1 subjects.
   - Opening another student's id through the API → 403.

### E2E-04 · New school onboarding (Must)

1. Submit a registration request from the public page → the platform admin is notified.
2. The platform admin invites it → an invitation email arrives.
3. Register with the invited email (a different email → 401) → the school and its admin are created.
4. The new admin signs in, sets the profile and logo, creates a class, stream and subject, and admits a student. The invoice is created automatically.

### E2E-05 · Delegating permissions to a shared role (Must)

1. Sign in as **school admin**. Open Roles & Permissions → TEACHER (badge "System").
2. Remove `assessment.marks.import`, add `academics.group.manage`, then save. The badge reads "Customised" and both permissions are marked "Changed here".
3. Sign in as **teacher**. The teacher has the added permission and has lost the removed one.
4. Back as **school admin**, choose Reset to system default → the teacher's permissions are exactly the defaults again.

### E2E-06 · Subscription expiry (Should)

1. Platform admin sets Test School's subscription to expire yesterday, within the grace days.
2. **Expected:** the banner appears, downloads are refused, writes still work.
3. Move past the grace days → sign-in is refused with the support contacts.
4. Renew → access returns and the banner disappears.

### E2E-07 · Backup and restore (Should)

1. Platform admin: Back up now → READY with an email.
2. Download → confirm → DOWNLOADED and removed from the server.
3. Restore the downloaded file on a test environment → success is reported and Test School data is intact.

### E2E-08 · Owner overview (Should)

1. Sign in as **proprietor**. The year selector shows 2026-2027.
2. **Expected:**
   - Finance shows expected 173,000 (after the 10,000 scholarship), collected 140,000, outstanding 33,000.
   - Inventory shows 8 items with low and out-of-stock flags and expenses of 143,000.
   - Reports download with the logo.

## 35. Where the documents and the system differ

These criteria follow the **system as built and agreed**. Where the requirement documents say otherwise, the difference is listed here so testers do not raise it as a defect without a decision.

| Topic | Documents say | System does (and these criteria test) |
|---|---|---|
| Subject average | FR-5.5: term average = (Seq1 + Seq2) / 2; calendar plan: mean of normalised marks, **no coefficients** | Seq 15 + Seq 15 + Exam 70 = Total /100; subject /20 = Total ÷ 5; term average weighted by coefficient |
| Report card columns | FR-5.13: subjects, Seq1, Seq2, average | Seq /15, Seq /15, Exam /70, Total /100, Grade, Remark; weighted TOTAL row; class average |
| Grading scale labels | App 9.1: Très Bien, Assez Bien, Faible… (FR only) | Seeded bilingual scale with grades A+ to F (§2.7) |
| Attendance on report card | FR-6.3: present ÷ total periods | School days in the term, one status per day |
| Timetable by platform admin | FR-7.4 allows; FR-7.13 forbids | Platform admin can work in a tenant only after entering its scope (audited) |
| Password hashing | NFR-4: bcrypt; v3: Argon2 | v3 takes precedence |
| Mobile-money timeout | FR-8.10: 10 min; API section: 10–15 min | 10 minutes |
| Role "Proprietor" spec | `role_and_access.md` is the proprietor dashboard specification, not a role matrix | Proprietor is read-only (§24) |

## 36. Not covered by this version

The documents describe these, but the current version has no screens or endpoints for them, so they are **not testable yet**. Their designs, order and estimates are in [`planning/unbuilt-features-design-and-implementation-plan.md`](planning/unbuilt-features-design-and-implementation-plan.md); criteria will be added here as each is built:

- University CGPA and graduation (UNI §6, §8).

## 37. Running the automated checks

Most criteria marked as testable are automated in `backend/scripts/acceptance/`:

| Script | What it does |
|---|---|
| `run.py` | Creates the throwaway database `cbs_acceptance` on the configured PostgreSQL server, builds it like a new deployment (bootstrap + demo seed, a platform admin and a second school for the isolation checks), runs the two scripts below, then drops it. The application's own database is never touched; no real email is sent. Exit code 0 when nothing fails. |
| `integrity.py` | Read-only relationship checks on Test University (63 queries: memberships and roles, enrolments, offerings and lecturers, registrations and prerequisites, marks and result batches, attendance, invoices, payments and receipts, applications, coursework, library and stock). Can also run on its own against any database. |
| `checks.py` | One PASS / FAIL / NOT RUN line per criterion ID, with the evidence. It changes data (payments, approvals), so it only runs when started by `run.py`. |

```
cd backend
pip install -r requirements-dev.txt
python -m scripts.acceptance.run                        # a few minutes
python -m scripts.acceptance.run --output results.txt   # also keep the report
python -m scripts.acceptance.integrity                  # relationships only, read-only, current database
```

In the API container (dev or staging; the database user must be allowed to create databases):

```
docker compose exec api sh -c "pip install -r requirements-dev.txt && python -m scripts.acceptance.run"
```

Criteria that need a browser, real dumps, a payment provider sandbox or production-sized data are listed as NOT RUN with the reason.
