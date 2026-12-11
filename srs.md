Here is the complete SRS — Software Requirements Specification — for the system we designed together. This is the document a developer team can build from directly.

# SOFTWARE REQUIREMENTS SPECIFICATION (SRS)

## Cameroon Bilingual School Management System — Multi-Tenant SaaS

*Version:* 1.0 — POC 1+2+3 Consolidated
*Date:* 12 November 2026
*System Name:* CBS — Cameroon Bilingual School Management System
*Authors:* Product Owner + System Architect
*Status:* Approved for Development

---

### TABLE OF CONTENTS
1. Introduction
2. Overall Description
3. System Architecture
4. Functional Requirements
5. Database Design
6. Non-Functional Requirements
7. External Interfaces
8. Security & Audit
9. Appendices — Rules, Remarks, Promotion, MoMo

---

### 1. INTRODUCTION

#### 1.1 Purpose
This SRS defines the requirements for a multi-tenant, bilingual (FR/EN), school management system for Primary, Secondary (Francophone + Anglophone), and University institutions in Cameroon.

The system manages the full student lifecycle: Admission → Enrollment → Fees → Sequences/Exams → Grading → Remarks → Report Cards → Attendance → Timetable → Promotion → Graduation. All data is persisted, audited, and tracked from payment to receipt download.

#### 1.2 Scope
*In Scope:*
- Multi-tenant school management (many schools, isolated data)
- Admission with Cycle / Class / Track / Series / Stream logic
- Teacher management: Primary (Teacher = Class) vs Secondary (Teacher = Subject + Many Classes)
- Academics: Sequences, Exams, CA, Grading, Auto Remarks, Report Cards
- Attendance: Student + Teacher
- Timetable: Auto-built, conflict-free, for Student + Teacher
- Fees: Cash (manual by Bursar) + Mobile Money (MTN MoMo, Orange Money — automatic by System)
- Promotion: Automatic based on Admin rules
- Parent Portal: Grades, Fees, Attendance, Timetable, Promotion choice
- Bilingual FR/EN, Audit logs, PDF + QR receipts and bulletins

*Out of Scope (Future Versions):*
- Library, Transport, Hostel, Payroll (except Teacher Attendance report), HR, Inventory
- Offline mode (v2), Mobile native app (v2 — Web responsive in v1)

#### 1.3 Definitions
Term	Definition
**Tenant / School**	One school instance. All data filtered by `school_id`.
**Cycle**	1st Cycle / 2nd Cycle (Secondary), 1er Cycle / 2e Cycle (FR), Cycle for Primary
**Class**	Form 1, Form 5, 6e, 3e, Terminale, Lower Sixth — Stored once, without stream
**Stream**	A, B, C — Stored once, pure. Never holds teacher, classroom, or class.
**Track**	General / Général (Form 1-3, 6e-4e), Arts / Sciences (Form 4-5, 2nde-1ère)
**Series**	A1, A2, A3, A4, C, D, S1, S2, S3 (Lower Sixth / Terminale)
**Enrollment**	Student + Class + Stream + Cycle + Track + Series + Academic Year — One row per student per year
**Sequence**	Class test in Secondary/Primary. Term has 2 Sequences.
**CA**	Continuous Assessment in University
**Form Master / Prof Principal**	Teacher managing one stream for attendance/discipline, separate from subject teaching
**Bursar / Économe**	Staff who collects Cash fees, views MoMo fees (view-only)
**MoMo**	Mobile Money — MTN MoMo, Orange Money
#### 1.4 References
- Cameroon Education System: Francophone (6e → Terminale, BEPC, Probatoire, Bac) + Anglophone (Form 1 → Upper Sixth, GCE O-Level, A-Level)
- MTN MoMo API, Orange Money API Documentation
- GDPR / Cameroon Data Protection Law

---

### 2. OVERALL DESCRIPTION

#### 2.1 Product Perspective
Single SaaS platform. Each school is a tenant. One codebase, one database (PostgreSQL) with `school_id` isolation. Web responsive (desktop + mobile). No installation.

#### 2.2 User Classes & Roles
Role	Permissions	Cannot Do
**Super Admin (Platform)**	Create schools, manage tenants, view platform stats	See school internal grades without permission
**School Admin**	Create classes, streams, classrooms, subjects, teachers, students, fee structures, remark rules, promotion rules	Delete audit logs, edit MoMo payments
**Principal**	Lock terms, Generate report cards, Approve promotion, View all, Manage teacher attendance	Edit grades after lock without audit, Edit MoMo payments
**Bursar**	Create invoices, Record Cash payments, View MoMo payments, Export fee reports	Create/edit/delete MoMo payments, Edit grades
**Teacher**	Create assessments for assigned subject+streams, Enter marks for assigned streams, Mark student attendance for assigned streams, View own timetable + own attendance	Enter marks for unassigned subjects/streams, Edit grades after lock, See other teachers' salary
**Student**	View own grades, report cards, fees, receipts, timetable, attendance, promotion decision. Pay via MoMo. Download receipt + report card.	Edit grades/fees, See other students' data
**Parent**	View all children (linked), Pay via MoMo for children, Download receipts + report cards, Justify absence, Pick Track/Series for promotion, Message teacher (if enabled)	Edit grades/fees, See other students, See teacher attendance
#### 2.3 Operating Environment
- *Frontend:* Web browser (Chrome, Safari, Firefox) — Desktop + Mobile
- *Backend:* http://Node.js / NestJS or Django — REST API
- *Database:* PostgreSQL 15+
- *Hosting:* Cloud (Render / Railway / AWS)
- *External:* MTN MoMo API, Orange Money API, SMS Gateway (MTN/Orange), PDF Generator, File Storage

#### 2.4 Design Constraints
- *Decoupled DB:* No table holds another table's data. `streams` = A,B,C only. `teacher_id` lives only in `teacher_assignments` / `form_masters`, not in `streams` or `classes`.
- *No Bloat:* `Form 1B` never stored. Stored as `class_id=Form 1 + stream_id=B`. Display builds `Form 1B` on the fly.
- *One Enrollment Per Year:* Promotion creates new `enrollments` row, never overwrites old. History kept forever.
- *System as Source of Truth for MoMo:* MoMo payment created only by MoMo webhook + Transaction ID. Bursar view-only.
- *Admin Configures, System Executes:* Admin sets Remark Rules, Promotion Rules, Fee Structures once. System auto-applies.
- *No Delete:* No hard delete for payments, grades, enrollments. Only Reversal / Correction with reason + audit.

---

### 3. SYSTEM ARCHITECTURE

#### 3.1 High-Level Architecture
Clients (Web: Admin/Principal/Bursar/Teacher/Student/Parent)
  ↓ HTTPS
API Gateway + Auth (JWT, Role Check, Tenant Check school_id, Rate Limit, Audit)
  ↓
Core Services:
    1. Identity & Tenancy
    2. Admission & Enrollment
    3. Academics (Subjects, Assessments, Grades, Remarks)
    4. Attendance & Timetable
    5. Fees & Payments
    6. Promotion Engine
    7. Report Cards & PDFs
    8. Notifications (SMS / In-app)
    9. Parent Portal
  ↓
Data Layer: PostgreSQL (Decoupled, Normalized)
  ↓
External: MTN MoMo, Orange Money, SMS Gateway, PDF + QR, File Storage
#### 3.2 Module Decomposition
Module	Sub-Modules
**M1 Identity & Tenancy**	Schools, Users, Roles, Parent Links, Auth, Password Reset
**M2 Academic Structure**	Classes, Streams, Classrooms, Subjects, Stream Assignments
**M3 Teachers**	Teacher CRUD, Teacher Assignments (Subject+Classes), Form Masters
**M4 Admission & Enrollment**	Admission Wizard, Enrollment, Capacity Check, Transfer
**M5 Academics**	Assessments (Sequences/Exams/CA), Grades, Grade History, Remark Rules, Report Cards
**M6 Attendance & Timetable**	Student Attendance, Teacher Attendance, Timetable Generator
**M7 Fees & Payments**	Fee Structures, Invoices, Payments (Cash/MoMo), Receipts, Reconciliation
**M8 Promotion**	Promotion Rules, Promotion Engine, Promotion Results, Track/Series Choice
**M9 Notifications**	SMS, In-app Messages, Email (optional)
**M10 Parent Portal**	Multi-child Dashboard, Pay, Download, Justify, Choose Track
**M11 Audit & Reports**	Audit Logs, Export (CSV/PDF), Dashboard KPIs
---

### 4. FUNCTIONAL REQUIREMENTS

#### FR-1: Multi-Tenancy & Authentication
ID	Requirement
FR-1.1	System shall support multiple schools (tenants) in one database, isolated by `school_id` on every table.
FR-1.2	System shall require login with phone/email + password + role. JWT token with `school_id` + `role` + `user_id`.
FR-1.3	System shall enforce Role-Based Access Control (RBAC) on every API endpoint.
FR-1.4	System shall support password reset via SMS / email.
FR-1.5	System shall support FR/EN language toggle per user, and per school section.
FR-1.6	System shall log every login, logout, failed login in `audit_logs`.
#### FR-2: Academic Structure Management
ID	Requirement
FR-2.1	Admin shall create Classes: Name (Form 1, 6e, Terminale), Section (FR/EN/Bilingual), Level (Primary/Secondary/University), Cycle (1st/2nd).
FR-2.2	Admin shall create Streams: Name (A, B, C), Capacity (e.g., 45). Stream shall NOT contain teacher, classroom, or class.
FR-2.3	Admin shall create Classrooms: Name (Room 4), Capacity, Block.
FR-2.4	Admin shall create Subjects: Name (Maths, English), Code, Cycle.
FR-2.5	Admin shall create Stream Assignments: For academic year, link Class + Stream + Classroom. One row per Class+Stream+Year.
FR-2.6	System shall prevent duplicate Stream Assignment for same Class+Stream+Year.
FR-2.7	System shall prevent deletion of Stream if enrollments exist for that stream in any year.
#### FR-3: Teacher Management
ID	Requirement
FR-3.1	Admin shall create Teachers: Name, Phone, Email, Specialty Subject, Status.
FR-3.2	**Secondary Logic:** Admin shall assign Teacher to Subject + List of Classes/Streams. One teacher can teach one subject in many classes/streams. System creates one row in `teacher_assignments` per Class+Stream.
FR-3.3	**Primary Logic:** Admin shall assign Teacher to one Class+Stream (all subjects). System creates one row in `stream_assignments` with `class_teacher_id` OR in `form_masters` depending on level.
FR-3.4	Admin shall assign Form Master: Teacher + One Class + One Stream per year. Form Master is separate from subject teaching.
FR-3.5	System shall allow Teacher to view only his assigned subjects + streams.
FR-3.6	System shall allow Teacher to teach multiple subjects (e.g., Maths + Physics) — separate rows per subject.
FR-3.7	Admin shall deactivate Teacher (not delete). Deactivated teacher cannot log in, but history remains.
#### FR-4: Admission & Enrollment
ID	Requirement
FR-4.1	Admin shall admit Student via wizard: Student Info → Section → Class → Auto Cycle → Track → Series → Stream → Classroom (auto) → Confirm.
FR-4.2	System shall auto-assign Cycle based on Class: Form 1-3 → 1st Cycle / General; 6e-4e → 1er Cycle / Général; Form 4-5 → Track choice; 2nde-1ère → Track choice; Lower Sixth/Terminale → Track + Series choice.
FR-4.3	System shall require Track selection for Form 4, Form 5, 2nde, 1ère (Arts/Sciences).
FR-4.4	System shall require Track + Series selection for Lower Sixth, Upper Sixth, Terminale (e.g., Sciences S1, Arts A1, C, D).
FR-4.5	System shall show Stream capacity live: Form 1A 45/45 FULL, Form 1B 32/45 Available, and recommend stream with space.
FR-4.6	System shall prevent enrollment if Stream is full, unless Admin overrides with reason.
FR-4.7	System shall create ONE `enrollments` row per student per academic year: Student + Class + Stream + Cycle + Track + Series + Year.
FR-4.8	System shall build display name `Form 1B` on the fly from `class_id + stream_id`, never store it.
FR-4.9	System shall auto-create Invoice for student on admission, based on Fee Structure for that Class + Year.
FR-4.10	System shall assign Parent Link: Parent + Student + Relationship, verified by Admin.
FR-4.11	Admin shall transfer Student to another Stream/Class (with reason, audit log). Old enrollment marked Transferred, new enrollment created.
#### FR-5: Academics — Assessments, Grading, Remarks, Report Cards
ID	Requirement
FR-5.1	Teacher shall create Assessment: Year, Class, Stream, Subject, Term (1/2/3), Sequence (1-6), Type (Sequence/Exam/CA), Date, Max Mark.
FR-5.2	Primary/Secondary: Term 1 = Seq 1,2; Term 2 = Seq 3,4; Term 3 = Seq 5,6. University: Semester = CA + Exam.
FR-5.3	Teacher shall enter Grades: Student + Assessment + Subject + Mark + Max Mark. Teacher can only enter for assigned Subject+Stream.
FR-5.4	System shall validate Mark: 0 ≤ Mark ≤ Max Mark. Reject if out of range.
FR-5.5	System shall auto-calculate Term Average = (Seq1 + Seq2) / 2 per subject. Annual Average = (Term1+Term2+Term3)/3.
FR-5.6	System shall auto-calculate Rank per stream and per class, and Mention.
FR-5.7	System shall auto-add Remarks based on `remark_rules` configured by Admin (see Section 9.1). Teacher cannot invent remarks.
FR-5.8	Admin shall configure Remark Rules: Level, System (/20, /100, GPA), Min, Max, Grade, Mention FR/EN, Remark FR/EN.
FR-5.9	Teacher may add optional personal note (max 100 chars) if Admin allows (config: `allow_teacher_note = Yes/No`).
FR-5.10	System shall store Grade History: Every change logs Old Mark, New Mark, Changed By, Reason, Timestamp.
FR-5.11	Principal shall lock Term: After lock, Teacher cannot edit grades. Unlock requires Principal + reason + audit.
FR-5.12	Student shall view own grades: Sequence marks, Term Average, Rank, Remarks — Read-only.
FR-5.13	Principal shall generate Report Cards for a Term: System builds PDF for all students in a Stream/Class, with subjects, Seq1, Seq2, Average, Remark, Overall Average, Rank, Mention, Overall Remark, Principal signature, QR code.
FR-5.14	Student/Parent shall download Report Card PDF. System logs `downloaded_at`, `downloaded_by`.
FR-5.15	System shall support Bilingual Report Card: FR Bulletin if section=FR, EN Report Card if section=EN.
#### FR-6: Attendance — Student + Teacher
ID	Requirement
FR-6.1	Teacher shall mark Student Attendance: Year, Class, Stream, Subject, Date, Student, Status (Present/Absent/Late/Excused), Reason.
FR-6.2	Form Master shall mark Full-Day Attendance for his stream.
FR-6.3	System shall auto-calculate Attendance %: Present / Total Periods * 100 per student per term/year.
FR-6.4	System shall send SMS to Parent instantly on Absence: "Child absent in [Subject] — [Class] — [Date] — Reason?"
FR-6.5	Parent shall justify Absence: Upload medical note / reason. Form Master approves → Status becomes Excused.
FR-6.6	Teacher can edit attendance same day only. After 24h, edit requires Principal approval + audit.
FR-6.7	Principal/Admin shall mark Teacher Attendance: Date, Teacher, Status (Present/Absent/Late/On Leave), Check-in, Check-out, Taught Periods, Missed Periods, Reason.
FR-6.8	System shall flag if Teacher absent and has scheduled periods today: Notify Principal to assign Substitute.
FR-6.9	Substitute Teacher can take attendance for that stream, but marks remain linked to original Subject, not substitute.
FR-6.10	System shall generate Attendance Report: Per student, per stream, per teacher, per term.
FR-6.11	Attendance % shall feed Promotion Engine (FR-9) and Remark Engine (FR-5.7).
#### FR-7: Timetable
ID	Requirement
FR-7.1	Admin shall configure Timetable Settings: School Days (Mon-Fri), Periods per Day (e.g., 7), Start/End times, Break, Lunch.
FR-7.2	System shall auto-generate Draft Timetable from `teacher_assignments` + `stream_assignments` + `classrooms`.
FR-7.3	System shall prevent conflicts by clock time, not only by period number. One class stream cannot have two lessons whose times overlap on the same day, even when the teachers differ. One teacher cannot be allotted overlapping times for two classes on the same day. Different classes, such as Form 1 A and Form 1 B, may be taught by different teachers at the same time. A conflicting allocation is rejected.
FR-7.4	The tenant administrator allocates timetable slots, day by day, for an academic year. The administrator identifies the teacher by phone number or contract number. Both may be sent, and at least one is required. Principal and vice principal cannot create or change slots. A platform administrator can open an institution and create or update that institution's timetable lessons.
FR-7.5	Student shall view own Timetable: Day, Period, Subject, Teacher, Classroom. Download PDF.
FR-7.6	Teacher shall view only the slots assigned to that teacher, including the subject and class of each slot. The teacher does not see the rest of the school timetable. A student in a secondary school sees timetable lessons only for subjects attached to that student's class and stream. A second-cycle student sees only subjects that are offered for the class, that the student is registered for, and that the student's series can offer. A university student registers and unregisters for courses from the course registration screen. The student sees timetable lessons, class notes and assessments only for courses with an active registration. Grades already recorded for a course stay stored after the student unregisters, and those marks are left out of averages, report cards, transcripts, promotion and other academic evaluations. Parents see the same filtered timetable as the linked child. The server applies this filter before the response is sent.
FR-7.7	System shall notify Students + Teachers on Timetable change (in-app + SMS if enabled).
FR-7.8	System shall store Timetable per Academic Year. New year requires new timetable (or copy + adjust).
FR-7.9	A teacher may request a swap of one of their slots with one slot of another teacher, including a slot on a different day, and must attach a reason. The other teacher accepts or rejects the request.
FR-7.10	When a swap is accepted, the two teachers exchange those slots. The class, subject and time stay on the slot, and the teacher assigned to each slot changes. Example: Teacher A’s Monday 07:00–09:00 slot and Teacher B’s Monday 10:00–12:00 slot, or a Monday slot and a Friday slot, are exchanged. The same overlap rules are checked again and the swap is rejected if either teacher would then be double-booked.
FR-7.11	An accepted swap is written to the academic audit log and an in-app notification is sent to the tenant administrator, the principal and the vice principal.
FR-7.12	Tenant administrator, principal and vice principal see a swap tag on any slot that has been exchanged. They can view every teacher’s schedule or filter to one teacher. Teachers do not see that school-wide view.
FR-7.13	The academic calendar of a school is configured by the tenant administrator alone. Platform administrators do not see or edit that school’s timetable.
#### FR-8: Fees & Payments — Bursar + MoMo
ID	Requirement
FR-8.1	Admin shall create Fee Structures: Year, Class, Fee Type (Tuition, Registration, Uniform, etc.), Amount.
FR-8.2	System shall auto-create Invoice on Admission: Total = Sum of Fee Structures for Class, Paid=0, Balance=Total, Status=Unpaid.
FR-8.3	**Cash Payment (Bursar Manual):** Bursar shall record Payment: Invoice, Student, Amount, Method=Cash/Bank, Received By (Bursar), Date, Receipt Number. System updates Invoice: Paid += Amount, Balance -= Amount, Status = Partial/Paid.
FR-8.4	**MoMo Payment (System Automatic):** Student/Parent shall initiate Payment: Invoice, Amount, MoMo Number, Provider (MTN/Orange). System creates Payment with Status=Pending, MoMo Tx ID=NULL, Receipt=NULL.
FR-8.5	MoMo Provider shall send Push to parent phone: Approve payment + Enter PIN.
FR-8.6	MoMo Provider shall send Webhook Callback to System: Transaction ID, Amount, Status (SUCCESS/FAILED), Phone, Timestamp.
FR-8.7	System shall verify Callback via MoMo API: Check Transaction ID exists, Amount matches, Status=SUCCESS. If verified, System shall: (1) Update Payment to Confirmed, set MoMo Tx ID, Confirmed At, Receipt Number; (2) Update Invoice Paid/Balance/Status; (3) Generate Receipt PDF with QR; (4) Send SMS to Parent + Student + In-app to Bursar. All in <2 seconds, no human.
FR-8.8	System shall reject MoMo Callback if Amount mismatched: Mark Payment as Mismatch, Do NOT update Invoice, Alert Bursar + Admin.
FR-8.9	System shall prevent duplicate MoMo credit: Check `momo_transaction_id` uniqueness. If duplicate callback, ignore.
FR-8.10	System shall handle MoMo Failure: Timeout (10 mins) → Pending → Failed, Invoice unchanged, Student can retry. Insufficient Balance → Failed, No receipt.
FR-8.11	Bursar shall View MoMo Payments: Search by Student, Receipt, MoMo Tx ID, Download Receipt PDF, Export Report. Bursar shall NOT create/edit/delete MoMo payments.
FR-8.12	Bursar shall Request Reversal for MoMo payment: System sends request to MoMo, MoMo decides. System logs Reversal, old payment stays with Status=Reversed, new payment created if needed. No manual edit.
FR-8.13	System shall generate Receipt: Receipt Number (REC-YYYY-XXX), Student, Class, Amount, Method, MoMo Tx ID (if MoMo), Bursar/System, School Stamp, QR Code, PDF URL.
FR-8.14	Student/Parent shall download Receipt PDF. System logs `downloaded_at`, `downloaded_by`.
FR-8.15	Bursar shall NOT delete Payments. Only Reversal with reason + audit.
FR-8.16	System shall maintain Full Audit Trail: Admission → Invoice → Payment → Receipt → Download, with timestamps and actors.
#### FR-9: Promotion — Automatic
ID	Requirement
FR-9.1	Admin shall configure Promotion Rules: Year, Level, Class From, Min Average (10.00/20 or 50/100), Max Failed Subjects, Min Attendance %, Fees Must Be Paid (Yes/No), Exam Required (BEPC, GCE O-Level, Probatoire, Bac, A-Level, CEP, None), Repeat Limit.
FR-9.2	Principal shall click "Run Promotion" for Year From → Year To. System processes all students in <5 seconds for 1000 students.
FR-9.3	System shall for each student: (1) Calculate Annual Average; (2) Count Failed Subjects; (3) Check Attendance %; (4) Check Fees Balance; (5) Check Exam Result (if required); (6) Apply rules: If all pass → Promoted, Else → Repeat / Council / Blocked.
FR-9.4	System shall auto-assign Next Class: Form 1 → Form 2, Form 2 → Form 3, 6e → 5e, etc., based on Promotion Mapping Table (see Appendix).
FR-9.5	System shall auto-assign Next Stream: Based on space in next year's `stream_assignments`. Assign to stream with available capacity.
FR-9.6	System shall handle Track/Series Transition: Form 3 → Form 4: Mark Promoted — Awaiting Track Choice. Form 5 → Lower Sixth: Mark Promoted — Awaiting Track + Series. 1ère → Terminale: Keep Track + Series.
FR-9.7	Parent/Student shall pick Track/Series via Parent Portal (FR-10.4). System completes enrollment after choice.
FR-9.8	System shall handle Repeat Limit: If student failed same class twice, mark Council Review — Options: Repeat Exception / Transfer / Exclude. Principal + Council decide, system logs decision.
FR-9.9	System shall handle Fees Block: If Fees Must Be Paid=Yes and Balance>0, mark Promoted — Blocked by Fees. Student sees result but cannot enroll until fees cleared. Once payment confirmed, system auto-unblocks and creates enrollment.
FR-9.10	System shall handle Graduation: Terminale + Bac Passed → Graduated — Eligible for University. Upper Sixth + A-Level Passed → Graduated.
FR-9.11	System shall create New `enrollments` row for next year on approval. Old enrollment kept with Status=Promoted/Repeat/Graduated.
FR-9.12	Principal shall review Promotion Dashboard: Per Class, Total, Promoted, Repeat, Council, Blocked, Graduated. Approve or adjust one student (with reason).
FR-9.13	Student/Parent shall view Promotion Decision: Promoted to X, Repeat, Council, Blocked, Graduated, with Reason.
FR-9.14	System shall generate Promotion List PDF for staff meeting.
#### FR-10: Parent Portal
ID	Requirement
FR-10.1	Parent shall have one account, linked to multiple children via `parent_links`.
FR-10.2	Parent shall switch between children in dashboard.
FR-10.3	Parent shall view per child: Grades, Report Cards, Attendance, Timetable, Fees, Receipts, Promotion Decision, Teachers.
FR-10.4	Parent shall Pick Track/Series for promotion (Form 3→Form 4, Form 5→Lower Sixth) via portal.
FR-10.5	Parent shall Pay via MoMo for child (FR-8.4 flow).
FR-10.6	Parent shall Download Receipt + Report Card PDFs.
FR-10.7	Parent shall Justify Absence (upload note).
FR-10.8	Parent shall receive Notifications: Absence, Grade Published, Fee Receipt, Promotion Result, Meeting Invite.
FR-10.9	Parent shall Message Teacher (if Admin enables `allow_parent_teacher_messaging = Yes`).
FR-10.10	Parent shall NOT see other students, teacher attendance, or salary.
#### FR-11: Notifications & Reporting
ID	Requirement
FR-11.1	System shall send SMS on: Absence, MoMo Payment Confirmed, Grade Published, Report Card Published, Promotion Decision, Timetable Change.
FR-11.2	System shall send In-app notifications to Bursar on MoMo payment, to Principal on Council Review, to Teacher on Timetable change.
FR-11.3	System shall provide Dashboards: Admin (KPIs), Principal (Academics), Bursar (Fees), Teacher (My Classes), Student (My Grades), Parent (My Children).
FR-11.4	System shall export Reports: Fee Report, Attendance Report, Promotion List, Grade List — CSV/PDF.
---

### 5. DATABASE DESIGN

#### 5.1 Core Tables (PostgreSQL, All with `school_id`, `created_at`, `updated_at`)

*Identity & Structure:*
- `schools(id, name, section, city, logo, phone, status)`
- `users(id, school_id, role, name, phone, email, password_hash, status)`
- `teachers(id, school_id, user_id, specialty, status)`
- `students(id, school_id, user_id, name, dob, gender, status)`
- `parents(id, school_id, user_id, name, phone)`
- `parent_links(id, parent_id, student_id, relationship, verified)`

*Academic Structure:*
- `classes(id, school_id, section, level, name, cycle)`
- `streams(id, school_id, name, capacity)` — *PURE, no teacher/class*
- `classrooms(id, school_id, name, capacity, block)`
- `subjects(id, school_id, name, code, cycle)`
- `stream_assignments(id, school_id, academic_year, class_id, stream_id, classroom_id)`
- `teacher_assignments(id, school_id, academic_year, teacher_id, subject_id, class_id, stream_id)`
- `form_masters(id, school_id, academic_year, class_id, stream_id, teacher_id)`
- `enrollments(id, school_id, academic_year, student_id, class_id, stream_id, cycle, track, series, status)`

*Academics:*
- `assessments(id, school_id, academic_year, class_id, stream_id, subject_id, term, sequence, type, date, max_mark)`
- `grades(id, student_id, assessment_id, subject_id, mark, max_mark, teacher_id, entered_at)`
- `grade_history(id, grade_id, old_mark, new_mark, changed_by, reason, at)`
- `remark_rules(id, school_id, level, system, min_mark, max_mark, grade, mention_fr, mention_en, remark_fr, remark_en)`
- `report_cards(id, student_id, academic_year, term, average, rank, total_students, mention, overall_remark, pdf_url, status)`

*Attendance & Timetable:*
- `student_attendance(id, school_id, academic_year, student_id, class_id, stream_id, subject_id, teacher_id, date, status, reason)`
- `teacher_attendance(id, school_id, date, teacher_id, status, check_in, check_out, taught_periods, missed_periods, reason)`
- `timetable(id, school_id, academic_year, day, period, start, end, class_id, stream_id, subject_id, teacher_id, classroom_id)`

*Fees:*
- `fee_structures(id, school_id, academic_year, class_id, fee_type, amount)`
- `invoices(id, student_id, academic_year, total_amount, paid_amount, balance, status)`
- `payments(id, invoice_id, student_id, amount, method, status, momo_transaction_id, receipt_number, created_by, confirmed_at)`
- `receipts(id, payment_id, receipt_number, pdf_url, downloaded_at, downloaded_by)`

*Promotion:*
- `promotion_rules(id, school_id, academic_year, level, class_from, min_average, max_failed_subjects, min_attendance, fees_must_be_paid, exam_required)`
- `promotion_results(id, student_id, year_from, year_to, class_from, class_to, average, decision, reason, approved_by)`

*Audit:*
- `audit_logs(id, school_id, user_id, action, entity, entity_id, old_value, new_value, ip, at)`

#### 5.2 Key Constraints
- Unique: `teacher_assignments(teacher_id, subject_id, class_id, stream_id, academic_year)`
- Unique: `payments(momo_transaction_id)` where not null
- Unique: `enrollments(student_id, academic_year)` — One enrollment per student per year
- Foreign Keys: All `school_id`, `class_id`, `stream_id`, `student_id` with ON DELETE RESTRICT (no cascade delete for history)
- Check: `grades.mark BETWEEN 0 AND max_mark`, `promotion_rules.min_average BETWEEN 0 AND 20`

---

### 6. NON-FUNCTIONAL REQUIREMENTS
ID	Requirement
NFR-1 Performance	Page load <2s, Promotion for 1000 students <5s, MoMo callback processing <2s, Report Card generation for 45 students <10s.
NFR-2 Scalability	Support 100 schools (tenants), 100,000 students, 10,000 concurrent users. Horizontal scaling via stateless API.
NFR-3 Availability	99.5% uptime. Daily backup, PITR (Point-in-time recovery) 7 days.
NFR-4 Security	Passwords hashed (bcrypt), JWT expiry 24h, HTTPS only, SQL injection prevention (parameterized queries), XSS prevention, Rate limiting, Tenant isolation enforced in every query.
NFR-5 Privacy	Students see only own data. Parents see only linked children. Teachers see only assigned streams. No cross-tenant data leak. Compliant with Cameroon Data Protection Law + GDPR principles.
NFR-6 Usability	Mobile-first, responsive, FR/EN toggle, 3-click max to any core task (Pay, View Grades, Mark Attendance). Accessible (WCAG AA).
NFR-7 Reliability	No data loss. All payments, grades, enrollments persisted. Audit logs immutable. MoMo duplicate callback idempotent.
NFR-8 Maintainability	Modular services, versioned API (/api/v1), migrations, automated tests (80% coverage for Fees, Promotion, Grading).
NFR-9 Compatibility	Works on Chrome, Safari, Firefox, Edge — Desktop + Mobile. PDF generation works for FR/EN characters (accents).
---

### 7. EXTERNAL INTERFACES

#### 7.1 MTN MoMo API
- *Initiate:* `POST /momo/pay` — Amount, Phone, Reference
- *Callback:* `POST /api/v1/momo/callback` — Transaction ID, Amount, Status, Phone, Timestamp
- *Verify:* `GET /momo/transaction/{id}` — Verify status
- *Reversal:* `POST /momo/reverse` — Transaction ID, Reason

#### 7.2 Orange Money API
- Same as MTN MoMo, with Orange endpoints. System abstracts provider.

#### 7.3 SMS Gateway
- *Send SMS:* `POST /sms/send` — To, Message (FR/EN), Priority
- Templates: Absence, Payment Confirmed, Grade Published, Promotion, Timetable Change

#### 7.4 PDF + QR
- Report Card PDF: A4, Bilingual, QR (verify URL: `https://school.com/verify/{report_id}`)
- Receipt PDF: Thermal + A4, QR (verify URL: `https://school.com/verify/receipt/{receipt_number}`)

---

### 8. SECURITY & AUDIT

- All actions logged in `audit_logs`: Who, What, When, Old Value, New Value, IP.
- Grade changes logged in `grade_history`.
- Payment reversals logged, never deleted.
- Promotion decisions logged with approver.
- MoMo payments immutable after Confirmed.
- Bursar cannot edit MoMo payments — enforced at API + DB (DB trigger: `BEFORE UPDATE ON payments WHERE method='MoMo' AND status='Confirmed' → REJECT`).
- Teacher cannot edit grades after Term Lock — enforced at API.

---

### 9. APPENDICES

#### 9.1 Remark Rules — Default Configuration
System	Range	Grade/Mention	Remark FR	Remark EN
/20	18-20	Excellent	Excellent travail, continue ainsi. Félicitations.	Excellent work, keep it up. Congratulations.
/20	16-17.99	Très Bien	Très bon travail, effort remarquable.	Very good work, remarkable effort.
/20	14-15.99	Bien	Bon travail, continue tes efforts.	Good work, keep up your efforts.
/20	12-13.99	Assez Bien	Résultat satisfaisant, peux mieux faire.	Satisfactory result, can do better.
/20	10-11.99	Passable	Passable, redouble d'efforts.	Passable, work harder.
/20	8-9.99	Insuffisant	Travail insuffisant, beaucoup d'efforts à fournir.	Insufficient work, much effort needed.
/20	0-7.99	Faible	Résultat très faible, convocation des parents.	Very weak result, parents to be invited.
/100	90-100	A	—	Excellent work, keep it up.
/100	80-89	A-	—	Very good work.
/100	70-79	B	—	Good work.
/100	60-69	C	—	Satisfactory, can do better.
/100	50-59	D	—	Passable, work harder.
/100	0-49	F	—	Fail, much effort needed.
GPA /4.0	3.60-4.00	A	—	First Class Honours. Excellent.
GPA /4.0	3.00-3.59	B	—	Second Class Upper. Very good.
Admin can edit text, add ranges, disable ranges. Changes apply to next term, not retroactively.

#### 9.2 Promotion Mapping — Default
From	To (If Promoted)	Exam Gate
CM2	6e	CEP
6e → 5e → 4e → 3e	Next class	None
3e	2nde	BEPC
2nde	1ère	None
1ère	Terminale	Probatoire
Terminale	Graduated	Bac
Form 1 → Form 2 → Form 3	Next Form	None
Form 3	Form 4 (Await Track)	None
Form 4 → Form 5	Next Form	None
Form 5	Lower Sixth (Await Track+Series)	GCE O-Level
Lower Sixth	Upper Sixth	None
Upper Sixth	Graduated	GCE A-Level
#### 9.3 Use Cases — Summary
UC-01	Admin creates school, classes, streams, teachers
UC-02	Admin admits student to Form 1B with capacity check
UC-03	Bursar records Cash payment, system generates receipt
UC-04	Student pays via MoMo, system auto-confirms, auto-generates receipt
UC-05	Teacher creates Sequence, enters marks, system adds auto remarks
UC-06	Student views grades, downloads report card
UC-07	Teacher marks attendance, parent gets SMS, parent justifies
UC-08	Admin publishes timetable, student + teacher view
UC-09	Principal runs promotion, system auto-promotes all, parent picks Track
UC-10	Parent views all children, pays, downloads receipts, justifies absence
#### 9.4 Acceptance Criteria — POC 1+2+3

- [ ] Admit student as Form 1B, enrollment created, invoice 290,000 created
- [ ] Pay via MoMo, receipt auto-generated in <2s, bursar did not touch, student downloads receipt
- [ ] Teacher enters 15/20, remark auto-appears, student sees it
- [ ] Teacher marks absent, parent SMS sent, attendance % updates
- [ ] Timetable generated, no double-booking, student + teacher can view
- [ ] Promotion run for 90 students in 1 click, Form 1 → Form 2 auto, Form 3 → Awaiting Track
- [ ] Parent sees 2 children, pays, downloads receipt + report card
- [ ] Audit log shows full history: Admission → Payment → Grade → Promotion → Download

---

*End of SRS — Version 1.0*

Want me to export this as a Word/PDF-ready document, or build the next version with real login + database (Next.js + PostgreSQL) from this SRS?





**API Contract Definition + Detailed MoMo Sequence Diagram**

### 1. API Contract Definition (Fees & Payments + Related)

Base path: `/api/v1`  
All endpoints require `Authorization: Bearer <access_token>` unless noted.  
Every request is automatically scoped by `school_id` from the JWT.  
Response envelope (standard):

```json
{
  "success": true,
  "data": { ... },
  "meta": { "page": 1, "limit": 20, "total": 142 },
  "error": null
}
```

Error envelope:

```json
{
  "success": false,
  "data": null,
  "meta": null,
  "error": {
    "code": "PAYMENT_AMOUNT_MISMATCH",
    "message": "Amount in callback does not match pending payment",
    "details": { ... }
  }
}
```

---

#### 1.1 Fee Structures

**POST `/fees/structures`**  
Role: School Admin  
Create fee structure for a class + year.

```json
// Request
{
  "academicYear": "2026-2027",
  "classId": "uuid",
  "feeType": "TUITION",          // TUITION | REGISTRATION | UNIFORM | PTA | OTHER
  "amount": 150000,              // in XAF
  "description": "Annual tuition"
}

// Response 201
{
  "id": "uuid",
  "academicYear": "2026-2027",
  "classId": "uuid",
  "feeType": "TUITION",
  "amount": 150000,
  "createdAt": "2026-11-12T14:22:00Z"
}
```

**GET `/fees/structures?academicYear=2026-2027&classId=uuid`**

---

#### 1.2 Invoices

**GET `/fees/invoices?studentId=uuid&academicYear=2026-2027&status=UNPAID`**  
Roles: Admin, Principal, Bursar, Parent (own children), Student (own)

**GET `/fees/invoices/:id`**

Response shape:

```json
{
  "id": "uuid",
  "studentId": "uuid",
  "studentName": "Jean Mbarga",
  "classDisplay": "Form 1B",
  "academicYear": "2026-2027",
  "totalAmount": 290000,
  "paidAmount": 100000,
  "balance": 190000,
  "status": "PARTIAL",           // UNPAID | PARTIAL | PAID | OVERPAID
  "items": [
    { "feeType": "TUITION", "amount": 200000 },
    { "feeType": "REGISTRATION", "amount": 50000 },
    { "feeType": "UNIFORM", "amount": 40000 }
  ],
  "createdAt": "..."
}
```

---

#### 1.3 Payments – Cash (Bursar only)

**POST `/fees/payments/cash`**  
Role: Bursar

```json
// Request
{
  "invoiceId": "uuid",
  "amount": 100000,
  "method": "CASH",              // CASH | BANK
  "receivedAt": "2026-11-12",
  "notes": "Paid by father"
}

// Response 201
{
  "id": "uuid",
  "invoiceId": "uuid",
  "amount": 100000,
  "method": "CASH",
  "status": "CONFIRMED",
  "receiptNumber": "REC-2026-00482",
  "receiptPdfUrl": "https://...",
  "confirmedAt": "2026-11-12T14:30:00Z",
  "createdBy": { "id": "...", "name": "Bursar Name" }
}
```

---

#### 1.4 Payments – MoMo (Core Contract)

**POST `/fees/payments/momo/initiate`**  
Roles: Student, Parent  
Creates a pending payment and returns the provider payment reference / USSD push trigger.

```json
// Request
{
  "invoiceId": "uuid",
  "amount": 50000,               // must be ≤ remaining balance
  "provider": "MTN",             // MTN | ORANGE
  "phoneNumber": "237670123456", // E.164 without +
  "idempotencyKey": "client-generated-uuid"  // required for safety
}

// Response 201
{
  "paymentId": "uuid",
  "status": "PENDING",
  "provider": "MTN",
  "phoneNumber": "237670123456",
  "amount": 50000,
  "expiresAt": "2026-11-12T14:40:00Z",   // ~10 min
  "message": "Approve the payment request on your phone"
}
```

**POST `/fees/payments/momo/callback`** (Webhook – No JWT)  
Called by MTN or Orange. Must be secured by signature verification + IP allowlist.

```json
// Typical payload (provider-specific, abstracted)
{
  "transactionId": "MOMO-TX-987654321",
  "externalId": "our-payment-uuid",     // we send this as reference
  "amount": 50000,
  "currency": "XAF",
  "status": "SUCCESSFUL",               // SUCCESSFUL | FAILED | PENDING
  "phoneNumber": "237670123456",
  "timestamp": "2026-11-12T14:32:15Z",
  "signature": "..."
}
```

Internal response: `200 OK` (always, for idempotency). Real work is done asynchronously.

**GET `/fees/payments/:id`**  
Roles: Bursar, Admin, Principal, Student/Parent (own)

**GET `/fees/payments?studentId=...&status=CONFIRMED&method=MOMO&from=...&to=...`**  
Bursar view + export.

**POST `/fees/payments/:id/request-reversal`**  
Role: Bursar  
Only for confirmed MoMo payments.

```json
{
  "reason": "Duplicate payment by parent"
}
```

---

#### 1.5 Receipts

**GET `/fees/receipts/:receiptNumber`**  
Public verification + authenticated download.

**GET `/fees/receipts/:id/download`**  
Returns signed URL or streams the PDF. Logs `downloaded_at` + `downloaded_by`.

---

#### 1.6 Other Important Endpoints (Summary)

| Method | Path | Role | Purpose |
|--------|------|------|---------|
| GET | `/students/:id/fees-summary` | Parent/Student | Quick balance + last payments |
| POST | `/promotion/run` | Principal | Trigger promotion engine |
| GET | `/promotion/results?yearFrom=...` | Principal | Dashboard |
| POST | `/parent/track-choice` | Parent | Choose Track/Series after promotion |
| GET | `/timetable/my` | Teacher / Student | Personal timetable |
| POST | `/attendance/student` | Teacher / Form Master | Mark attendance |
| GET | `/reports/fees` | Bursar | CSV/PDF export |

Full OpenAPI (Swagger) will be auto-generated from NestJS decorators.

---

### 2. Detailed Sequence Diagram – MoMo Payment Flow

```mermaid
sequenceDiagram
    autonumber
    actor Parent as Parent / Student
    participant FE as Frontend (Next.js)
    participant API as NestJS API
    participant DB as PostgreSQL
    participant Queue as BullMQ Worker
    participant MoMo as MTN / Orange API
    participant SMS as SMS Gateway
    participant S3 as File Storage
    participant Bursar as Bursar (In-app)

    Note over Parent,Bursar: 1. Initiation
    Parent->>FE: Select Invoice + Amount + Phone + Provider
    FE->>API: POST /fees/payments/momo/initiate<br/>{invoiceId, amount, provider, phone, idempotencyKey}
    
    API->>DB: Check invoice balance & ownership
    API->>DB: INSERT payments (status=PENDING, momo_tx_id=NULL)
    API->>MoMo: Initiate Payment Request<br/>(externalId = payment.id)
    MoMo-->>API: Accepted (requestId)
    API-->>FE: 201 {paymentId, status: PENDING, expiresAt}
    FE-->>Parent: "Approve on your phone"

    Note over Parent,MoMo: 2. User Approval
    MoMo->>Parent: Push / USSD "Confirm payment of 50,000 XAF"
    Parent->>MoMo: Enter PIN / Approve

    Note over MoMo,Queue: 3. Webhook + Verification
    MoMo->>API: POST /fees/payments/momo/callback<br/>{transactionId, externalId, amount, status, signature}
    
    API->>API: Verify signature + IP
    API->>Queue: Enqueue "ProcessMoMoCallback" job (idempotent)
    API-->>MoMo: 200 OK (immediate)

    Queue->>DB: SELECT payment WHERE id = externalId FOR UPDATE
    alt Already processed or duplicate tx_id
        Queue-->>Queue: Ignore (idempotent)
    else Status = SUCCESSFUL and amount matches
        Queue->>MoMo: GET /transaction/{transactionId} (verify)
        MoMo-->>Queue: Confirmed SUCCESSFUL
        Queue->>DB: UPDATE payments<br/>SET status=CONFIRMED,<br/>momo_transaction_id=..., confirmed_at=now()
        Queue->>DB: UPDATE invoices<br/>paid_amount += amount, balance -= amount, status=...
        Queue->>Queue: Generate Receipt Number (REC-YYYY-XXXXX)
        Queue->>S3: Generate PDF + QR → upload
        Queue->>DB: INSERT receipts + UPDATE payments.receipt_number
        Queue->>SMS: Send "Payment confirmed – Receipt REC-..." to Parent + Student
        Queue->>Bursar: In-app notification "New MoMo payment received"
        Queue->>DB: INSERT audit_logs
    else Amount mismatch or FAILED
        Queue->>DB: UPDATE payments SET status=FAILED or MISMATCH
        Queue->>Bursar: Alert "MoMo mismatch / failed"
        Queue->>DB: INSERT audit_logs
    end

    Note over Parent,FE: 4. Client Polling / Real-time
    FE->>API: GET /fees/payments/{paymentId} (polling or websocket)
    API-->>FE: {status: CONFIRMED, receiptNumber, receiptPdfUrl}
    FE-->>Parent: Show success + Download Receipt button

    Parent->>API: GET /fees/receipts/{id}/download
    API->>DB: Log downloaded_at + downloaded_by
    API-->>Parent: PDF stream / signed URL
```

---

### Key Design Guarantees in the MoMo Flow

- **Idempotency**: `momo_transaction_id` is unique. Duplicate webhooks are safely ignored.
- **Amount safety**: Callback amount must exactly match the pending payment amount, otherwise status = `MISMATCH` and invoice is **not** updated.
- **Speed**: Webhook returns 200 immediately; heavy work (PDF, SMS, invoice update) runs in the queue worker. Target end-to-end confirmation < 2 seconds under normal load.
- **No Bursar involvement**: Bursar only views confirmed MoMo payments and can request reversal.
- **Audit**: Every state change (Pending → Confirmed / Failed / Mismatch / Reversed) is logged.
- **Timeout**: Pending payments older than 10–15 minutes are marked `FAILED` by a scheduled job.

---

Would you like me to continue with any of these next?

1. Full OpenAPI YAML snippet for the payments module  
2. NestJS controller + service skeleton for MoMo  
3. Database migration / Drizzle schema for `payments`, `invoices`, `receipts`  
4. Sequence diagram for the **Promotion Engine**  
5. Sequence diagram for **Report Card generation**

Just say the word.



Design Specification Updates + Refined SRS v1.1

Cameroon Bilingual School Management System (CBS)Date: 14 November 2026

Focus: Notification Service Architecture, Multi-Channel Engine, Attendance Analysis & ReportingPART A — DESIGN SPECIFICATION UPDATES1. Notification Service Architecture1.1 High-Level ArchitectureText┌─────────────────────────────────────────────────────────────┐
│  Any Domain Module (Admission, Academics, Attendance,       │
│  Fees, Promotion, Assignments, Complaints, etc.)            │
└──────────────────────────┬──────────────────────────────────┘
                           │ emit(event)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              Notification Orchestrator                      │
│  • Loads school notification_settings                       │
│  • Resolves recipients                                      │
│  • Loads templates (FR/EN)                                  │
│  • Decides mode: Ordered Fallback  or  Broadcast            │
└──────────────────────────┬──────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
   │ Channel     │  │ Channel     │  │ Channel     │
   │ Dispatcher  │  │ Dispatcher  │  │ Dispatcher  │
   └─────────────┘  └─────────────┘  └─────────────┘
          │                │                │
          ▼                ▼                ▼
   SMS Provider    WhatsApp Provider   Email Provider
   (MTN/Orange)    (Meta Cloud API)    (SES / Resend)
          │                │                │
          └────────────────┼────────────────┘
                           ▼
                  In-App (WebSocket + DB)
                           │
                           ▼
                  notification_logs (immutable)1.2 Core Components
































ComponentResponsibilityNotificationOrchestratorEntry point. Receives domain events, loads settings & templates, decides strategy (Ordered / Broadcast), coordinates dispatchers.ChannelDispatcherAbstract interface. Concrete implementations: SmsDispatcher, WhatsAppDispatcher, EmailDispatcher, InAppDispatcher.TemplateEngineRenders personalised messages using variables ({{studentName}}, {{classDisplay}}, {{amount}}, etc.).RecipientResolverDetermines who should receive the notification (Parent, Student, Teacher, Bursar, Principal…) based on event type and relationships.DeliveryLoggerWrites every attempt (success/failure/skipped) into notification_logs.SettingsServiceCaches and serves per-school notification_settings (order, broadcast flag, activated channels, quiet hours).1.3 Notification ModesMode A — Ordered Fallback (Default)TextConfigured order: ["whatsapp", "sms", "email", "inapp"]

1. Try WhatsApp
   → Success → log SENT → STOP
   → Failure → log FAILED → continue
2. Try SMS
   → Success → STOP
   → Failure → continue
3. Try Email …
4. Try In-App (almost always succeeds)Mode B — BroadcastTextActivated channels: whatsapp, sms, email, inapp

Send to ALL activated channels in parallel (or sequential).
Success or failure of one channel does **not** affect the others.
Every attempt is logged.Admin can switch mode globally per school from the Dashboard.1.4 Event Catalogue (Examples)



























































Event TypeTypical RecipientsPriorityREGISTRATION_APPROVEDParent + StudentHighRESULTS_PUBLISHEDParent + StudentHighABSENCE_RECORDEDParentHighPAYMENT_CONFIRMEDParent + Student + Bursar (in-app)HighPROMOTION_DECISIONParent + StudentHighASSIGNMENT_SUBMITTEDTeacherMediumCOMPLAINT_SUBMITTEDPrincipal / AdminMediumCOMPLAINT_REPLIEDParent / StudentMediumTIMETABLE_CHANGEDTeachers + Students + ParentsMediumCLASS_COUNCIL_INVITETeachers + ParentsHigh2. Sequence Diagrams2.1 Ordered Fallback Mode (Absence Example)Mermaid1234567891011121314Mark student AbsentSave attendanceemit(ABSENCE_RECORDED, {studentId, date, subject…})Get notification_settings(schoolId)order=["whatsapp","sms","email","inapp"], broadcast=falseResolve recipients (Parents of student)Render templates (FR/EN)send(parentPhone, template){success: false, error: "Template not approved"}log FAILED (whatsapp)send(parentPhone, template){success: true, providerId: "MTN-123"}log SENT (sms)Notification processedOrdered Fallback startsSuccess → STOP (do not try Email or In-App)TeacherAttendance ServiceNotification OrchestratorSettings ServiceWhatsApp DispatcherSMS DispatcherEmail DispatcherIn-App DispatcherNotification LogsParentTeacherAttendance ServiceNotification OrchestratorSettings ServiceWhatsApp DispatcherSMS DispatcherEmail DispatcherIn-App DispatcherNotification LogsParent2.2 Broadcast ModeMermaidpar[Parallel dispatch]1234567891011121314broadcast_mode = trueactivated = [whatsapp, sms, email, inapp]send(...)success / faillog resultsend(...)success / faillog resultsend(...)success / faillog resultsend(...)successlog SENTNotification OrchestratorWhatsAppSMSEmailIn-AppLogsNotification OrchestratorWhatsAppSMSEmailIn-AppLogs2.3 Results Publication FlowMermaidPublish Report Cards (Term 1)Generate PDFs + update status = PUBLISHEDemit(RESULTS_PUBLISHED, {term, classIds…})For each student in scopeResolve Parent + StudentDispatch according to school mode & order"Results for Term 1 are now available. Download your bulletin."PrincipalReport Card ServiceNotification OrchestratorChannel DispatchersParents & StudentsPrincipalReport Card ServiceNotification OrchestratorChannel DispatchersParents & Students3. Attendance Analysis & Reporting Design3.1 Analysis Engine
Real-time aggregation using PostgreSQL views or materialized views for performance.
Metrics calculated:
Present / Absent / Late / Excused counts & percentages
Per student, per subject, per day-of-week, per period
Students below threshold (configurable, e.g. < 80%)
Comparative (Stream A vs Stream B, Term 1 vs Term 2)

3.2 Report Generation


































Report TypeAudienceFormatContentClass Council Attendance ReportPrincipal, Form Masters, CouncilPDFSummary + detailed list + % + remarksIndividual Student ReportParent / StudentPDFFull history + trend chartTeacher Attendance ReportPrincipalPDF / CSVPresent days, absences, substitutesComparative ReportAdmin / PrincipalPDF / CSVMultiple streams or termsReports are generated on-demand or scheduled and stored with download logging.PART B — REFINED SRS v1.1 (Key Updated Sections)Version: 1.1

Date: 14 November 2026

Status: Approved for DevelopmentMajor Changes from v1.0
Expanded Attendance with deep analysis and Class Council reports
Complete rewrite of Notification system → multi-channel engine with ordered fallback + broadcast mode
Added WhatsApp and Email as first-class channels
New events covered (registration approved, results published, assignments, complaints, etc.)
FR-6 Attendance (Updated)
FR-6.10: System shall provide rich Attendance Analysis (counts, percentages, trends, threshold alerts).
FR-6.11: System shall generate professional Attendance Reports (Class Council, Individual, Teacher, Comparative) in PDF and CSV.
FR-11 Notifications (Completely Revised)
FR-11.1 to FR-11.12 as previously defined (multi-channel, ordered fallback, broadcast mode, templates, logging, dashboard, event catalogue).
New Database Tables
notification_settings
notification_templates
notification_logs
Optional attendance_reports cache table
External Interfaces
WhatsApp Business API (Meta Cloud API or approved BSP)
Email provider (SES / Resend / SMTP)
Existing SMS gateways
Acceptance Criteria (New)
 Admin can configure channel order and toggle Broadcast Mode
 Absence triggers notification respecting the configured order/mode
 Registration approved and Results published trigger correct notifications
 Class Council Attendance Report can be generated with full statistics
 Every notification attempt is logged with status per channel
 In Broadcast mode all activated channels receive the message

 Consolidated Software Requirements & Design Specification

Feature: Personalized Timetable + University Course EnrollmentSystem: Cameroon Bilingual School Management System (CBS)

Document Version: 1.2

Date: 14 November 2026

Status: Ready for Implementation

Related Modules: Academic Structure, Enrollment, Teachers, Notification Engine1. Purpose & ScopeThis document consolidates the requirements and architectural design for the Personalized Timetable feature and the University Course Enrollment mechanism.Goals:
Primary & Secondary students see only subjects belonging to their Class + Stream.
Teachers see only subjects and streams assigned to them.
University students see only courses they have actively enrolled in.
University students must enroll in a course before it appears on their personal timetable.
Full integration with the existing multi-channel Notification Engine.
2. Architectural OverviewText┌─────────────────────────────────────────────────────────────┐
│ Clients (Student / Teacher / Parent / Admin)                │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│ Timetable Service                                           │
│  • Personalization Engine (role + level aware)              │
│  • Course Enrollment Manager (University only)              │
│  • Master Timetable Reader                                  │
└──────────────┬──────────────────────────────┬───────────────┘
               │                              │
               ▼                              ▼
┌──────────────────────────┐    ┌─────────────────────────────┐
│ Academic Data            │    │ Notification Orchestrator   │
│ • enrollments            │    │ (Ordered Fallback /         │
│ • teacher_assignments    │    │  Broadcast mode)            │
│ • student_course_        │    └─────────────────────────────┘
│   enrollments            │
│ • timetable (master)     │
└──────────────────────────┘Key Design Principle:

Personalization is enforced server-side at query time. The frontend never receives timetable rows the user is not allowed to see.3. Data Model3.1 New TableSQLstudent_course_enrollments (
  id                    UUID PRIMARY KEY,
  school_id             UUID NOT NULL REFERENCES schools(id),
  academic_year         VARCHAR(9) NOT NULL,          -- e.g. 2026-2027
  semester              VARCHAR(20),                  -- "Semester 1", "Semester 2", null for yearly
  student_id            UUID NOT NULL REFERENCES students(id),
  subject_id            UUID NOT NULL REFERENCES subjects(id),
  status                VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',  -- ACTIVE | DROPPED | COMPLETED
  enrolled_by           UUID REFERENCES users(id),
  enrollment_date       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  dropped_at            TIMESTAMPTZ,
  created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  UNIQUE (student_id, subject_id, academic_year, semester)
);3.2 Existing Tables Used




























TableUsageenrollmentsPrimary/Secondary → Class + Streamteacher_assignmentsTeacher visibilitytimetableMaster schedule (day, period, subject, teacher, classroom, class, stream)subjectsCourse cataloguenotification_logsDelivery tracking4. Personalization Rules (Core Logic)




























User TypeVisibility RulePrimary / Secondary Studenttimetable.class_id + stream_id = student’s active enrollmentUniversity Studenttimetable.subject_id IN student’s active student_course_enrollmentsTeachertimetable rows that match any of the teacher’s teacher_assignmentsParentSame rule as the linked childAdmin / PrincipalFull master timetable (with filters)5. API ContractBase path: /api/v15.1 Course Enrollment (University)POST /university/course-enrollments

Roles: University Student (own), Admin, Academic OfficeJSON// Request
{
  "subjectId": "uuid",
  "academicYear": "2026-2027",
  "semester": "Semester 1"
}

// Response 201
{
  "id": "uuid",
  "studentId": "uuid",
  "subjectId": "uuid",
  "subjectCode": "CS301",
  "subjectName": "Database Systems",
  "status": "ACTIVE",
  "enrollmentDate": "2026-11-14T12:00:00Z"
}DELETE /university/course-enrollments/:id (Drop course)

GET /university/course-enrollments/my

GET /university/course-enrollments?studentId=... (Admin)5.2 Personalized TimetableGET /timetable/my

Roles: Student, Teacher, ParentQuery params: weekStart, view=day|weekJSON// Response (Student example)
{
  "academicYear": "2026-2027",
  "level": "UNIVERSITY",
  "entries": [
    {
      "day": "Monday",
      "period": 3,
      "startTime": "10:00",
      "endTime": "11:00",
      "subjectCode": "CS301",
      "subjectName": "Database Systems",
      "teacherName": "Dr. Nkeng",
      "classroom": "Amphi A",
      "classDisplay": null          // null for University
    }
  ]
}GET /timetable/master (Admin / Principal only)6. Sequence Diagrams6.1 University Student Enrolls in a CourseMermaidSelect Course + Click EnrollPOST /university/course-enrollmentsCheck capacity, prerequisites, existing enrollmentINSERT student_course_enrollments (status=ACTIVE)emit(COURSE_ENROLLMENT_CONFIRMED, {studentId, subjectId…})Load school notification settingsDispatch according to Ordered Fallback or Broadcast mode"You have successfully enrolled in CS301 – Database Systems"201 Created + enrollment detailsSuccess + “Course added to your timetable”StudentFrontendTimetable / Enrollment APIPostgreSQLNotification OrchestratorSMS / WhatsApp / Email / In-AppStudentFrontendTimetable / Enrollment APIPostgreSQLNotification OrchestratorSMS / WhatsApp / Email / In-App6.2 Student Views Personalized Timetable (University)MermaidGET /timetable/myGet active student_course_enrollments for studentSELECT from timetableWHERE subject_id IN (enrolled subjects)AND academic_year = currentOnly enrolled coursesStudentTimetable ServicePostgreSQLStudentTimetable ServicePostgreSQL6.3 Primary/Secondary Student TimetableMermaidGET /timetable/myGet active enrollment (class_id + stream_id)SELECT from timetableWHERE class_id = ? AND stream_id = ?Only subjects of that Class + StreamStudentTimetable ServicePostgreSQLStudentTimetable ServicePostgreSQL7. Integration with Notification Engine


































EventTriggerRecipientsExample MessageCOURSE_ENROLLMENT_CONFIRMEDSuccessful enrollmentStudent (+ Parent if configured)“You are now enrolled in CS301 – Database Systems. It has been added to your timetable.”COURSE_DROPPEDStudent or Admin drops courseStudent“You have dropped CS301. It has been removed from your timetable.”TIMETABLE_PUBLISHEDAdmin publishes master timetableAll affected Students & Teachers“The new timetable is now available.”TIMETABLE_CHANGEDAdmin modifies published timetableAffected users“Your timetable has been updated. Please check the changes.”All events respect the school’s configured channel order (Ordered Fallback) or Broadcast mode.8. Security & Enforcement Rules
All timetable queries are filtered by the authenticated user’s identity and role.
University students receive 403 Forbidden if they attempt to query a subject they are not enrolled in.
Course enrollment capacity and prerequisite checks are performed server-side.
Every enrollment and drop action is written to audit_logs and notification_logs.
9. Acceptance Criteria
 Primary/Secondary student sees only subjects of their Class + Stream.
 Teacher sees only assigned subjects and streams.
 University student with zero enrollments sees an empty timetable + call-to-action.
 After enrolling in a course, the course appears immediately on the student’s timetable.
 After dropping a course, it disappears immediately.
 Notification is sent on successful course enrollment according to school channel configuration.
 Parent sees the correct filtered timetable of each linked child.
 Direct API access to another user’s timetable returns 403.
10. Summary of Business Rules
Primary & Secondary → Visibility driven by enrollments (Class + Stream).
Teachers → Visibility driven by teacher_assignments.
University → Visibility driven exclusively by student_course_enrollments.
University students must enroll before a course appears on their timetable.
Personalization is enforced on the server.
Course enrollment and timetable changes trigger the Notification Engine.
End of Consolidated SRS & Design Specification – Timetable + University Course Enrollment (v1.2)


Updated Plan, Models & Implementation Order

Feature: School Registration / Onboarding (Invite-Only)Date: 14 November 2026

Version: 1.3

Status: Design Update1. Summary of Changes







































AreaPrevious BehaviourNew BehaviourPublic UIRegister + LoginLogin only. “Request Registration” instead of RegisterSchool CreationDirect registration or Super Admin creates schoolInvite-only. School receives email invitation with a unique link tied to a specific emailRegistration FormSingle formMulti-step formCaptured DataBasic school info+ Address, City, Town, Email, Phone, Logo, Slogan, Has BranchesAccess ControlAnyone could registerLink is bound to the invited email. Mismatch → UnauthorizedRequest FlowNonePublic “Request Registration” → creates request → notifies Platform Admins → Admins decide (Send Invite / Call / Book Demo)2. Updated Data Model2.1 New / Extended TablesSQL-- Registration Requests (public side)
registration_requests (
  id                  UUID PRIMARY KEY,
  school_name         VARCHAR(255) NOT NULL,
  contact_person      VARCHAR(255) NOT NULL,
  contact_email       VARCHAR(255) NOT NULL,
  contact_phone       VARCHAR(30) NOT NULL,
  city                VARCHAR(100),
  town                VARCHAR(100),
  message             TEXT,
  status              VARCHAR(30) NOT NULL DEFAULT 'PENDING',  -- PENDING | INVITED | CONTACTED | DEMO_BOOKED | REJECTED | CONVERTED
  assigned_to         UUID REFERENCES users(id),               -- Platform Admin
  admin_notes         TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Invitations (sent by Platform Admin)
school_invitations (
  id                  UUID PRIMARY KEY,
  registration_request_id UUID REFERENCES registration_requests(id),
  invited_email       VARCHAR(255) NOT NULL,                  -- the only email allowed to register
  token               VARCHAR(255) NOT NULL UNIQUE,           -- secure random token
  expires_at          TIMESTAMPTZ NOT NULL,
  used_at             TIMESTAMPTZ,
  used_by_school_id   UUID REFERENCES schools(id),
  created_by          UUID REFERENCES users(id),              -- Platform Admin
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Extended schools table
schools (
  id                  UUID PRIMARY KEY,
  name                VARCHAR(255) NOT NULL,
  email               VARCHAR(255) NOT NULL UNIQUE,           -- school official email
  phone               VARCHAR(30),
  address             TEXT,
  city                VARCHAR(100),
  town                VARCHAR(100),
  logo_url            VARCHAR(500),
  slogan              VARCHAR(255),
  has_branches        BOOLEAN NOT NULL DEFAULT false,
  section             VARCHAR(20),                            -- FR / EN / Bilingual
  status              VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
  -- existing fields kept
  created_at, updated_at
);3. Functional Requirements (New / Updated)FR-REG-1: Public Request Registration
Public page shows only Login + Request Registration.
“Request Registration” form collects: School Name, Contact Person, Contact Email, Contact Phone, City, Town, optional message.
Submitting creates a registration_requests record with status PENDING.
Platform Super Admins are notified immediately (In-App + Email + optional SMS/WhatsApp according to platform notification settings).
FR-REG-2: Admin Handling of RequestsPlatform Admin can:
View all registration requests.
Change status.
Send Invitation → creates school_invitations record + sends email containing a unique link.
Mark as Contacted / Demo Booked / Rejected.
Add internal notes.
FR-REG-3: Invitation Email & Link
Invitation email is sent to the invited_email.
Link format: https://platform.com/register?token=XXXX
Token is single-use and time-limited (e.g. 7 days).
Link is cryptographically tied to the invited email.
FR-REG-4: Multi-Step School Registration Form (via Invite)When user opens a valid invitation link:Step 1 – Account & Verification
Email is pre-filled and locked (must match invited_email).
If user tries to change email or uses a different account → 401 Unauthorized – This invitation is tied to a different email.
Password creation + confirmation.
Step 2 – School Identity
School Name
Official School Email
Phone Number
Slogan
Logo upload
Step 3 – Location
Address
City
Town
Step 4 – Structure
Has Branches? (Yes/No)
Section (Francophone / Anglophone / Bilingual)
Confirm & Submit
On successful submission:
schools record is created.
Invitation is marked as used.
Registration request status → CONVERTED.
First user is created as School Admin.
Welcome notification is sent.
4. API Contract (Key Endpoints)TextPOST   /public/registration-requests          → Create request (public)
GET    /admin/registration-requests           → List requests (Super Admin)
PATCH  /admin/registration-requests/:id       → Update status / notes
POST   /admin/registration-requests/:id/invite → Send invitation email

GET    /auth/invitation/:token                → Validate token + return invited email
POST   /auth/register-with-invitation         → Multi-step registration (token required)5. Sequence – Full Happy PathMermaidClick “Request Registration”POST /public/registration-requestsINSERT registration_requests (PENDING)Notify (In-App + Email)POST /admin/.../inviteINSERT school_invitations (token, invited_email)Send invitation email with linkOpen link (?token=xxx)GET /auth/invitation/:token{invitedEmail, schoolName hint, valid: true}POST /auth/register-with-invitation (multi-step data + token)Verify token + email matchCREATE school + School Admin userMark invitation used + request CONVERTEDSend welcome emailSchool ContactPublic UIPlatform APIPlatform AdminEmail ServiceDatabaseSchool ContactPublic UIPlatform APIPlatform AdminEmail ServiceDatabase6. Updated Implementation Order (Revised Roadmap)Phase 0 – Foundation (already planned)
Auth, multi-tenancy, core tables
Phase 1 – School Onboarding (New Priority)
registration_requests + school_invitations tables
Public “Request Registration” page (remove public Register)
Super Admin Registration Request dashboard
Invitation email + token system
Multi-step registration form (4 steps) with email binding
Extended schools model (address, city, town, email, phone, logo, slogan, has_branches)
Notification to Platform Admins on new request
Welcome notification after successful registration
Phase 2 – Core Academic Structure
Classes, Streams, Subjects, Teachers, etc.
Phase 3 – Fees + MoMo

Phase 4 – Academics + Report Cards

Phase 5 – Attendance + Timetable + University Course Enrollment

Phase 6 – Promotion + Parent Portal

Phase 7 – Hardening & Polish7. Security Rules
Invitation token is single-use and expires.
Email on the registration form must exactly match invited_email → otherwise 401 Unauthorized.
Public cannot create a school directly.
Only Platform Super Admins can send invitations.
All invitation and registration actions are audited.
8. Acceptance Criteria
 Public homepage shows Login + “Request Registration” only (no Register).
 Submitting a registration request notifies Platform Admins.
 Admin can send an invitation email from a request.
 Opening the invitation link pre-fills and locks the email.
 Using a different email than the invited one returns Unauthorized.
 Multi-step form captures: Address, City, Town, Email, Phone, Logo, Slogan, Has Branches.
 Successful registration creates the school + first School Admin and marks invitation as used.
 Logo can be uploaded and stored.


 **Harmonised Software Requirements & Design Specification**  
**School Registration & Onboarding (Invite-Only)**

**System:** Cameroon Bilingual School Management System (CBS)  
**Document Version:** 1.3  
**Date:** 14 November 2026  
**Status:** Approved for Implementation  
**Module:** M1 – Identity & Tenancy (Onboarding)

---

### 1. Purpose

This document consolidates all requirements and design decisions for **School Registration and Onboarding**.  

Key principles:
- Public registration is **removed**.
- Schools can only join via an **invitation** sent by Platform Super Admins.
- Invitation is strictly bound to a specific email address.
- Registration form is multi-step and captures extended school information.
- Platform Admins manage incoming registration requests (Invite / Call / Book Demo).

---

### 2. Updated Overall System Architecture (Invite-Only Onboarding)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PUBLIC ZONE                                  │
│  ┌─────────────┐         ┌──────────────────────────────┐           │
│  │   Login     │         │   Request Registration       │           │
│  └─────────────┘         └──────────────┬───────────────┘           │
└─────────────────────────────────────────┼───────────────────────────┘
                                          │ creates
                                          ▼
                               registration_requests
                                          │
                                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     PLATFORM SUPER ADMIN ZONE                       │
│  • View Requests                                                    │
│  • Send Invitation (creates school_invitations + email)             │
│  • Call School / Book Demo / Reject                                 │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ sends invitation email
                               ▼
                     school_invitations (token + invited_email)
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    INVITED REGISTRATION ZONE                        │
│  Multi-step form (token required)                                   │
│  Email must match invited_email → otherwise 401 Unauthorized        │
│  Creates: schools + first School Admin user                         │
└─────────────────────────────────────────────────────────────────────┘
```

---

### 3. Multi-Step Registration Form – Field List & Validation Rules

The form is accessible **only** via a valid invitation link (`?token=...`).

#### Step 1 – Account Creation & Verification

| Field | Type | Required | Validation Rules | Notes |
|-------|------|----------|------------------|-------|
| Email | email | Yes | Must **exactly match** the `invited_email` of the token. Locked / read-only. | Pre-filled from invitation |
| Password | password | Yes | Min 8 characters, at least 1 uppercase, 1 number, 1 special character | — |
| Confirm Password | password | Yes | Must match Password | — |

**Error if email mismatch:**  
`401 Unauthorized – This invitation link is tied to a different email address.`

#### Step 2 – School Identity

| Field | Type | Required | Validation Rules | Notes |
|-------|------|----------|------------------|-------|
| School Name | text | Yes | 3–255 characters | Official name |
| Official School Email | email | Yes | Valid email format, unique across platform | Can be different from invited email |
| Phone Number | tel | Yes | Valid Cameroon format (e.g. 6XX XXX XXX) | — |
| Slogan | text | No | Max 255 characters | — |
| Logo | file | No | Image (JPG/PNG/WebP), max 2 MB, recommended square | Stored in S3-compatible storage |

#### Step 3 – Location

| Field | Type | Required | Validation Rules | Notes |
|-------|------|----------|------------------|-------|
| Address | textarea | Yes | 5–500 characters | Street / Quarter |
| City | text | Yes | 2–100 characters | e.g. Douala, Yaoundé |
| Town / District | text | No | 2–100 characters | Optional finer location |

#### Step 4 – Structure & Confirmation

| Field | Type | Required | Validation Rules | Notes |
|-------|------|----------|------------------|-------|
| Has Branches | boolean (Yes/No) | Yes | — | Default: No |
| Section | select | Yes | FR / EN / Bilingual | — |
| Terms & Conditions | checkbox | Yes | Must be checked | — |

On successful submit:
- `schools` record is created with all captured fields.
- First user is created as **School Admin**.
- Invitation is marked as `used`.
- Related `registration_request` status → `CONVERTED`.
- Welcome email + in-app notification are sent.

---

### 4. Email Templates

#### 4.1 Invitation Email (sent by Platform Admin)

**Subject (EN):**  
Invitation to join Cameroon Bilingual School Management System (CBS)

**Subject (FR):**  
Invitation à rejoindre le Système de Gestion des Établissements Bilingues du Cameroun (CBS)

**Body (EN):**
```
Dear [Contact Person / School Name],

You have been invited to create an account on the Cameroon Bilingual School Management System (CBS).

Please click the button below to complete your school registration.  
This link is valid for 7 days and is strictly tied to the email address: [invited_email].

[Create School Account]  ← link: https://app.cbs.cm/register?token=XXXX

If you did not request this invitation, you can safely ignore this email.

Best regards,  
CBS Platform Team
```

**Body (FR):** Equivalent French version.

#### 4.2 Welcome Email (after successful registration)

**Subject (EN):**  
Welcome to CBS – Your school account is ready

**Subject (FR):**  
Bienvenue sur CBS – Le compte de votre établissement est prêt

**Body (EN):**
```
Dear [School Admin Name],

Congratulations!  
The school “[School Name]” has been successfully registered on the Cameroon Bilingual School Management System.

You can now log in and start configuring your academic structure, teachers, and students.

Login: https://app.cbs.cm/login  
Email: [school admin email]

If you need any assistance, reply to this email or contact our support team.

Welcome aboard!  
CBS Platform Team
```

---

### 5. Functional Requirements (Harmonised)

| ID | Requirement |
|----|-------------|
| FR-ONB-1 | Public website shall display only **Login** and **Request Registration**. Public self-registration is removed. |
| FR-ONB-2 | “Request Registration” shall create a `registration_requests` record and notify all Platform Super Admins. |
| FR-ONB-3 | Platform Super Admins shall be able to send an invitation email from a registration request. The invitation is bound to a specific email address. |
| FR-ONB-4 | Registration is possible only via a valid, non-expired, unused invitation token. |
| FR-ONB-5 | The email used during registration **must** match the invited email. Any mismatch shall return `401 Unauthorized`. |
| FR-ONB-6 | Registration form shall be multi-step and capture: School Name, Official Email, Phone, Logo, Slogan, Address, City, Town, Has Branches, Section. |
| FR-ONB-7 | On successful registration the system shall create the school, the first School Admin user, mark the invitation as used, and send a Welcome email. |
| FR-ONB-8 | All invitation and registration actions shall be fully audited. |

---

### 6. Data Model (Final)

```sql
registration_requests (
  id, school_name, contact_person, contact_email, contact_phone,
  city, town, message, status, assigned_to, admin_notes,
  created_at, updated_at
)

school_invitations (
  id, registration_request_id, invited_email, token, expires_at,
  used_at, used_by_school_id, created_by, created_at
)

schools (
  id, name, email, phone, address, city, town,
  logo_url, slogan, has_branches, section, status,
  created_at, updated_at
)
```

---

### 7. Acceptance Criteria

- [ ] Public pages show only Login + Request Registration.
- [ ] Submitting a registration request notifies Platform Super Admins.
- [ ] Admin can send a time-limited invitation email tied to a specific email.
- [ ] Opening the invitation link locks the email field to the invited address.
- [ ] Attempting to register with a different email returns 401 Unauthorized.
- [ ] Multi-step form correctly captures and stores all new fields (address, city, town, logo, slogan, has_branches, etc.).
- [ ] Successful registration creates the school + School Admin and sends Welcome email.
- [ ] Invitation token cannot be reused.

---

**End of Harmonised SRS – School Registration & Onboarding (v1.3)**

This document is now the single source of truth for the invite-only onboarding flow.

**Harmonised Software Requirements & Design Specification**  
**Multi-Branch Management**

**System:** Cameroon Bilingual School Management System (CBS)  
**Version:** 1.4.1  
**Date:** 14 November 2026  
**Status:** Consolidated Design

---

### 1. Full System Architecture (with Branch Layer)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                        │
│  Platform Super Admin │ School Admin │ Branch Admin │ Teacher │ Student…   │
└─────────────────────────────────┬───────────────────────────────────────────┘
                                  │ HTTPS + JWT
┌─────────────────────────────────▼───────────────────────────────────────────┐
│                         API GATEWAY + AUTH                                  │
│  JWT contains: userId, schoolId, role, branchIds[]                          │
│  Guards: TenantGuard → BranchGuard → RoleGuard                              │
└─────────────────────────────────┬───────────────────────────────────────────┘
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        ▼                         ▼                         ▼
┌───────────────┐       ┌─────────────────┐       ┌──────────────────┐
│ Identity &    │       │ Branch Manager  │       │ All other modules│
│ Tenancy       │       │                 │       │ (Academics, Fees,│
│               │       │ • Branches      │       │  Attendance…)    │
│               │       │ • Branch Admins │       │                  │
└───────┬───────┘       └────────┬────────┘       └────────┬─────────┘
        │                        │                         │
        └────────────────────────┼─────────────────────────┘
                                 ▼
                    PostgreSQL (school_id + branch_id isolation)
```

**Visibility Rules enforced at every layer:**
- Branch Admin → `branch_id IN (user.branchIds)`
- School Admin → all branches of `school_id`
- Platform Super Admin → no restriction (or optional school filter)

---

### 2. Detailed API Contract – Branches & Branch Admins

Base path: `/api/v1`  
All endpoints require authentication.  
Branch isolation is enforced automatically by guards.

#### 2.1 Branches

**POST `/branches`**  
Roles: School Admin, Platform Super Admin

```json
// Request
{
  "name": "Douala – Akwa Campus",
  "code": "DLA-AKWA",
  "address": "Rue de la Joie, Akwa",
  "city": "Douala",
  "town": "Akwa",
  "phone": "233XXXXXX",
  "email": "akwa@school.cm",
  "isMain": false
}

// Response 201
{
  "id": "uuid",
  "schoolId": "uuid",
  "name": "Douala – Akwa Campus",
  "code": "DLA-AKWA",
  "isMain": false,
  "status": "ACTIVE",
  "createdAt": "..."
}
```

**GET `/branches`**  
Returns all branches of the current school (School Admin) or filtered list.

**GET `/branches/:id`**

**PATCH `/branches/:id`**  
Update name, address, status, isMain, etc.

**PATCH `/branches/:id/status`**  
Activate / Deactivate

#### 2.2 Branch Admins

**POST `/branch-admins`**  
Roles: School Admin, Platform Super Admin

```json
// Request
{
  "name": "Jean Mbarga",
  "email": "jean.mbarga@school.cm",
  "phone": "677XXXXXX",
  "password": "TempPass123!",          // or send invitation instead
  "branchIds": ["uuid-branch-1", "uuid-branch-2"]
}

// Response 201
{
  "id": "uuid",                        // user id
  "name": "Jean Mbarga",
  "email": "jean.mbarga@school.cm",
  "role": "BRANCH_ADMIN",
  "branches": [
    { "id": "uuid-branch-1", "name": "Douala – Akwa Campus" }
  ],
  "createdAt": "..."
}
```

**GET `/branch-admins`**  
List all Branch Admins of the school with their assigned branches.

**GET `/branch-admins/:id`**

**PATCH `/branch-admins/:id`**  
Update name, phone, assigned branches, status.

**POST `/branch-admins/:id/resend-invitation`**  
Resend welcome / setup email.

**DELETE `/branch-admins/:id`** (soft delete / deactivate)

#### 2.3 Current User Context

**GET `/me/branches`**  
Returns the list of branches the current user is allowed to see  
(useful for the branch switcher in the UI).

---

### 3. Frontend Component Structure – Branch Management UI

```
src/
└── features/
    └── branches/
        ├── components/
        │   ├── BranchList.tsx                 # Table of all branches
        │   ├── BranchFormDialog.tsx           # Create / Edit branch (modal or drawer)
        │   ├── BranchStatusBadge.tsx
        │   ├── BranchAdminList.tsx            # Table of Branch Admins
        │   ├── BranchAdminFormDialog.tsx      # Create / Edit Branch Admin + multi-select branches
        │   ├── BranchSwitcher.tsx             # Top-bar dropdown (School Admin only)
        │   └── BranchEmptyState.tsx
        │
        ├── pages/
        │   ├── BranchesPage.tsx               # Main page: list + “Add Branch”
        │   └── BranchAdminsPage.tsx           # Main page: list + “Add Branch Admin”
        │
        ├── hooks/
        │   ├── useBranches.ts
        │   ├── useBranchAdmins.ts
        │   └── useBranchContext.ts            # Current selected branch (All / specific)
        │
        ├── api/
        │   ├── branchApi.ts
        │   └── branchAdminApi.ts
        │
        └── types/
            └── branch.types.ts
```

**Key UI Behaviours**

- **BranchSwitcher** (top navigation – School Admin only):  
  `All Branches` | Branch A | Branch B | …

- When a specific branch is selected, all subsequent pages (Students, Classes, Fees, etc.) are automatically filtered.

- Branch Admin never sees the switcher (or sees only the branches assigned to him).

- Create Branch Admin form contains a multi-select of existing branches.

---

### 4. Harmonised Requirements Summary

| ID | Requirement |
|----|-------------|
| FR-BR-1 | School Admin can create, edit, activate/deactivate Branches when `has_branches = true`. |
| FR-BR-2 | School Admin can create Branch Admins and assign them to one or more branches. |
| FR-BR-3 | Branch Admin can only access data belonging to the branch(es) assigned to him. |
| FR-BR-4 | School Admin can view and manage data across all branches of the school. |
| FR-BR-5 | Platform Super Admin has full visibility across all schools and branches. |
| FR-BR-6 | All operational data is strictly isolated by `branch_id`. |
| FR-BR-7 | API and UI enforce branch isolation (403 on unauthorized access). |
| FR-BR-8 | School Admin has a Branch Switcher to filter the entire application by branch or view all. |

---

### 5. Acceptance Criteria

- [ ] School Admin can create and manage branches.
- [ ] School Admin can create Branch Admins and assign branches.
- [ ] Branch Admin only sees data of assigned branch(es).
- [ ] Branch Admin receives 403 when accessing another branch.
- [ ] School Admin Branch Switcher correctly filters all modules.
- [ ] API contract endpoints work with proper role and branch checks.
- [ ] Frontend structure supports clean separation of Branch and Branch Admin management.

---

**End of Harmonised Specification – Multi-Branch Management (v1.4.1)**

This document is now the single reference for Branches, Branch Admins, API, Frontend structure, and overall architecture.

Next possible deliverables:

4. Updated full system implementation roadmap

**Updated Data Model & UI Specifications**

**Version:** 1.5  
**Date:** 14 November 2026  
**Focus:** Payments, Teacher Profile, System & School Settings, Preferred Language

---

### 1. Updated Tables

#### 1.1 `payments` (New field)

```sql
payments (
  id,
  school_id,
  branch_id,                    -- already exists
  invoice_id,
  student_id,
  amount,
  method,                       -- CASH | BANK | MOMO | ORANGE
  status,
  purpose,                      -- NEW: SCHOOL_FEE | REGISTRATION | UNIFORM | PTA | EXAM | OTHER
  momo_transaction_id,
  receipt_number,
  created_by,
  confirmed_at,
  created_at,
  updated_at
)
```

**Notes:**
- `purpose` is mandatory on creation.
- Used for reporting, filtering, and reconciliation.
- Can be derived from `fee_structures.fee_type` when paying an invoice, but stored explicitly for flexibility (e.g. partial payments, manual adjustments).

---

#### 1.2 `teachers` (Extended profile)

```sql
teachers (
  id,
  school_id,
  branch_id,
  user_id,                      -- link to users table
  specialty,
  
  -- New / explicit fields
  grade,                        -- e.g. "Grade A", "Senior Teacher", "P1", "P2", etc.
  qualification,                -- e.g. "DIPES II", "Master’s Degree", "PhD", "B.Ed"
  phone,                        -- can also live in users, but kept here for quick access
  email,
  address,
  
  status,                       -- ACTIVE | SUSPENDED | DEACTIVATED
  suspension_reason,            -- NEW: filled when status becomes SUSPENDED or DEACTIVATED
  suspended_at,
  suspended_by,
  
  created_at,
  updated_at
)
```

**Rules:**
- When a teacher is suspended or deactivated, `suspension_reason` becomes **required**.
- `phone`, `email`, and `address` are stored on the teacher record for operational convenience (can be synced with `users` table).

---

#### 1.3 `users` (Preferred language)

```sql
users (
  id,
  school_id,                    -- null for Platform Super Admins
  role,
  name,
  phone,
  email,
  password_hash,
  preferred_language,           -- NEW: 'fr' | 'en'  (default according to school section or platform default)
  status,
  created_at,
  updated_at
)
```

---

#### 1.4 New Table: `platform_settings` (System / Platform level)

```sql
platform_settings (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  key                 VARCHAR(100) NOT NULL UNIQUE,   -- e.g. 'default_language', 'maintenance_mode'
  value               TEXT,
  description         TEXT,
  preferred_language  VARCHAR(5) DEFAULT 'en',        -- platform default language
  updated_by          UUID REFERENCES users(id),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
```

**Typical keys:**
- `default_language`
- `maintenance_mode`
- `support_email`
- `max_schools`
- `invitation_expiry_days`
- etc.

---

#### 1.5 New Table: `school_settings` (School-specific configurations)

```sql
school_settings (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  school_id           UUID NOT NULL REFERENCES schools(id),
  key                 VARCHAR(100) NOT NULL,
  value               TEXT,
  description         TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),

  UNIQUE (school_id, key)
)
```

**Typical keys:**
- `academic_year_current`
- `allow_parent_teacher_messaging`
- `allow_teacher_note_on_report`
- `default_attendance_threshold`
- `notification_channel_order`
- `broadcast_notifications`
- `report_card_template`
- `currency` (XAF)
- `timezone`
- etc.

---

### 2. UI Updates Required

#### 2.1 Payments UI
- When recording a **Cash** payment or initiating **MoMo**, a **Purpose** dropdown is mandatory:
  - School Fee
  - Registration
  - Uniform
  - PTA
  - Exam Fee
  - Other (with optional free-text note)
- Payment lists and reports can be filtered/grouped by `purpose`.
- Receipt PDF should display the purpose.

#### 2.2 Teacher Profile UI
- Teacher create / edit form now includes:
  - Grade
  - Qualification
  - Phone
  - Email
  - Address
- When changing status to **Suspended** or **Deactivated**:
  - A required **Suspension Reason** textarea appears.
  - The reason is stored and visible in the teacher’s history / audit log.

#### 2.3 User Preferences
- In the user profile / account settings page:
  - Preferred Language selector (`Français` / `English`)
  - Saved to `users.preferred_language`
  - Immediately switches the UI language for that user.

#### 2.4 Settings Pages

**A. Platform Settings (Super Admin only)**
- Page: `/admin/platform-settings`
- Manage global configurations
- Preferred platform language
- Maintenance mode, support contacts, invitation expiry, etc.

**B. School Settings (School Admin)**
- Page: `/settings/school`
- Key-value style or grouped form for school-specific options
- Notification channel order & broadcast mode (already designed)
- Academic preferences, thresholds, feature toggles

---

### 3. Summary of Model Changes

| Table              | Change                                      | Type      |
|--------------------|---------------------------------------------|-----------|
| `payments`         | Added `purpose`                             | New field |
| `teachers`         | Added grade, qualification, phone, email, address, suspension_reason, suspended_at, suspended_by | Extended  |
| `users`            | Added `preferred_language`                  | New field |
| `platform_settings`| New table                                   | New       |
| `school_settings`  | New table                                   | New       |

---

### 4. Acceptance Criteria

- [ ] Payment creation requires a `purpose` value.
- [ ] Teacher form captures Grade, Qualification, Phone, Email, Address.
- [ ] Suspending/deactivating a teacher requires a suspension reason.
- [ ] Users can set and persist their preferred language.
- [ ] Platform Super Admin can manage `platform_settings`.
- [ ] School Admin can manage `school_settings`.
- [ ] UI language respects `users.preferred_language` (fallback to school or platform default).

---

These changes are now part of the official data model.

Would you like me to also provide:

1. Updated full Drizzle / Prisma schema snippets for these tables,
2. API contract additions for the new fields and settings endpoints, or
3. Revised implementation order incorporating these model updates?



# SECTION :: PLATFORM CONFIGURATION UI
# PLATFORM CONFIGURATION UI
For **EduSphere**, I recommend a unified Configuration Center with two interfaces: Platform Administration and Institution Administration.

The key architectural principle is configuration inheritance:

- **Platform Admin:** Defines global defaults, available features, security policies and tenant-wide restrictions.
- **Tenant Admin:** Customizes institution-specific settings within the limits established by the platform.
- **System:** Resolves the effective configuration by combining platform defaults with tenant overrides.

For example, the platform may enable the Fees module, but an institution decides whether to activate it for its own operations.

## **1. Platform Admin – Configuration Center**

Global scope

[SaaS Admin Dashboard for Multi-Tenant Platform UX/UI Design by Atiq Ahmad on Dribbble](https://images.openai.com/static-rsc-4/jSa0zfAPsICPgdGv_FAALMctyHhH2AggrbH9QuCeZZz3ZvOmqSINkWgApJf9IQnafSOxr4QFGSoAZdKpsCUKo8dYRF7vQX8HKCNwaSqUdO8zBKNQzuBwoYUfX6cTX2SosNVSImyb2hL2SAogwMj3BqdoFUBjzjN-_Hgs1hXiT2o?purpose=inline)

[dribbble.com](https://dribbble.com/shots/27211115-SaaS-Admin-Dashboard-for-Multi-Tenant-Platform-UX-UI-Design?utm_source=chatgpt.com)

### **Navigation structure**

| Section                  | Configuration areas                                       |
| ------------------------ | --------------------------------------------------------- |
| General                  | Platform profile, localization, date/time, currencies     |
| Tenant Management        | Institutions, tenant provisioning, domains, subscriptions |
| Module Management        | Academic, Students, Finance, HR, Library, Transport       |
| Feature Management       | Feature flags, module availability, beta features         |
| Access Control           | Roles, permissions, password policies, MFA                |
| Academic Defaults        | Academic structure, grading defaults, education levels    |
| Communication            | Email, SMS, notification templates, WhatsApp              |
| Integrations             | Payment providers, APIs, webhooks, external services      |
| Documents                | Templates, numbering, verification, print policies        |
| System                   | Storage, backups, audit logs, maintenance                 |
| Configuration Governance | Configuration versions, overrides, change history         |

### **Main workspace**

The Platform Admin should see:

- Total registered institutions.
- Active and suspended tenants.
- Globally enabled modules.
- Pending tenant configuration changes.
- System-wide configuration health.
- Recent administrative activity.

A configuration editor should support:

- Global default values.
- Whether tenants can override a setting.
- Whether a setting is mandatory.
- Which tenant groups or subscription plans it applies to.
- Configuration versioning and rollback.

## **2. Tenant Admin – Institution Configuration**

Tenant scope

[System Configuration ui :: Behance](https://images.openai.com/static-rsc-4/ILBa5Zej87vocR4dipM4NCjWWdTSjzHL-J2s8sMinAMh8Zz_E-9lWdF1KhtetYvRK-UnyLkI0RW4BTwEVVbAVA2ryHzaNopYKh21x2lCRXnmsL-cue-EHouOdytasWz5AE-u5PA6GLvGbavcQkVhsSyENPdLLZ79-uUmg3xtZWM?purpose=inline)

[behance.net](https://www.behance.net/gallery/244732223/System-Configuration-ui?utm_source=chatgpt.com)

### **Navigation structure**

| Section             | Configuration areas                                      |
| ------------------- | -------------------------------------------------------- |
| Institution Profile | Name, logo, address, contact information                 |
| Academic Setup      | Academic years, terms, classes, levels, subjects         |
| School Structure    | Departments, faculties, campuses, houses                 |
| Users & Access      | Staff, roles, permissions, account policies              |
| Student Management  | Admission rules, registration, student identifiers       |
| Finance             | Fee categories, fee structures, discounts, payment rules |
| Assessment          | Grading scales, examination types, report cards          |
| Communication       | Email settings, SMS preferences, notification templates  |
| Documents           | Certificates, transcripts, report cards, ID cards        |
| Localization        | Language, timezone, currency, date formats               |
| Integrations        | Institution-specific payment and external integrations   |
| Preferences         | Attendance, academic workflows, operational preferences  |

### **Main workspace**

The tenant administrator should have an overview showing:

- Institution profile completion.
- Academic year configuration status.
- Active modules.
- Pending setup requirements.
- Configuration warnings.
- Recent configuration changes.

## **3. Shared UI design language**

Both interfaces should use the same layout so administrators don't have to learn two different systems.

[WeaveAI SAAS - AI Chat, Image, Video, Audio, Code / 65+ Models Available by enigmaWorld](https://images.openai.com/static-rsc-4/_KG2Q-Jm6w3zmvfe2SyGtGwYyAx8uLaFD9FF-LRabqSSWNKgLq15BWSOGyDn1Gupp48_FyJBClBapt7MOOBX_Q5gDGFa2sVq8ewGtu1FFQp2biRCV7E6DQdxPlcJu0G4xjSRWaT-y06ynL1xQOeqEXduCB2mgoQWP6XPnVnABzc?purpose=inline)

[codecanyon.net](https://codecanyon.net/item/weaveai-saas-ai-chat-image-video-code-65-models-available/60039844?utm_source=chatgpt.com)

Recommended layout:

1. Left sidebar: configuration navigation.
2. Top bar: search, notifications, account profile and tenant selector where applicable.
3. Main content: configuration cards and forms.
4. Right-side contextual panel: descriptions, inheritance information and configuration constraints.
5. Bottom action area: Save changes, Discard and Reset to default.

## **4. Important configuration inheritance model**

This is particularly important for EduSphere's multi-tenant architecture.

| Setting         | Platform Admin                    | Tenant Admin                 |
| --------------- | --------------------------------- | ---------------------------- |
| Currency        | Defines allowed currencies        | Selects allowed currency     |
| Academic levels | Defines supported levels          | Activates applicable levels  |
| Grading         | Defines default grading templates | Customizes grading scales    |
| Modules         | Controls availability             | Activates available modules  |
| Permissions     | Defines permission boundaries     | Assigns institution roles    |
| SMS             | Configures provider               | Controls institutional usage |
| Branding        | Defines platform identity         | Defines institution identity |
| Security        | Defines minimum requirements      | Applies permitted policies   |

A tenant must never be able to override a platform-enforced restriction.

Let's make this a proper EduSphere design rather than a generic SaaS settings page.

Would you prefer the deliverable to be:

- **Visual UI mockup:** High-fidelity dashboard designs for both administrators.
- **Functional HTML prototype:** Clickable interfaces with navigation, configuration forms, toggles and save interactions.

I recommend the functional HTML prototype so we can inspect and refine both interfaces before implementation in React/Vite.



# EDUSPHERE
# MASTER SOFTWARE REQUIREMENTS SPECIFICATION (SRS)

**Document Version:** 3.0  
**Document Status:** Consolidated Master Specification  
**Product:** EduSphere – Cloud School Management Platform  
**Product Category:** Multi-tenant Education Management SaaS  
**Architecture:** Multi-tenant, Modular Monolith, API-first  
**Backend:** Python, FastAPI, SQLAlchemy, Alembic  
**Frontend:** React JavaScript, Vite  
**Database:** PostgreSQL production; SQLite for development and automated testing where compatible  
**Background Processing:** Redis and Celery  
**Authentication:** JWT access and refresh tokens, Argon2 password hashing  
**Primary Key Strategy:** Integer IDs  
**Target Institution Types:** Primary, Secondary, Technical/Vocational and Higher Education

---

# 1. INTRODUCTION

## 1.1 Purpose

This document defines the consolidated functional, technical, architectural, security, data and operational requirements for EduSphere.

It combines the requirements previously discussed for:

- Platform administration.
- Institution and tenant management.
- System-wide and institution-specific module configuration.
- Feature toggles and dependency management.
- User authentication and authorization.
- Role-based access control (RBAC).
- Academic structure and academic year management.
- Admissions and student registration.
- Student academic placement and progression.
- Staff registration and management.
- Course catalogue and course delivery.
- Teacher assignment and approval.
- Student course enrolment.
- Timetable and attendance.
- Assessment, grading and results.
- Finance and fee management.
- Document management.
- Notifications and communication.
- Reporting and analytics.
- Audit and operational management.
- Database design and implementation architecture.

This document supersedes the previously discussed EduSphere SRS and architecture drafts. Where earlier drafts conflict, the decisions and requirements in this master specification take precedence.

## 1.2 Product vision

EduSphere is a configurable, cloud-based school management platform that enables educational institutions to manage their academic, administrative and operational activities through a unified platform.

The platform must support different institution types without requiring separate applications or fundamentally different database architectures.

Its central design principle is:

**One platform, multiple institution types, configurable academic structures, configurable modules and institution-specific workflows.**

## 1.3 Objectives

EduSphere shall:

1. Provide centralized management of educational institutions.
2. Support primary, secondary, technical and higher education from the initial release.
3. Allow platform administrators to control available platform capabilities.
4. Allow institution administrators to configure their enabled capabilities.
5. Provide granular, configurable permissions for different users.
6. Support complete academic management from admission through graduation.
7. Separate academic course definitions, course delivery, teacher assignments and student enrolments.
8. Preserve historical academic and administrative records.
9. Support institution-specific terminology, academic structures and workflows.
10. Provide a scalable foundation for additional education modules.

---

# 2. PRODUCT SCOPE

## 2.1 Initial institution types

The platform shall support all four institution categories from the beginning.

| Institution type | Examples of supported academic structures |
|---|---|
| Primary | Classes, streams, levels and subjects |
| Secondary | Forms, cycles, arts/science streams and subjects |
| Technical/Vocational | Trade areas, technical levels, programmes, workshops and practical groups |
| Higher Education | Faculties, departments, programmes, levels, semesters, cohorts and specialisations |

These are supported through a common academic engine with institution-specific configuration.

The application must not assume that every institution uses the same academic hierarchy.

## 2.2 Product scope

The product is divided into three major administrative layers.

### A. Platform administration

Responsible for the overall SaaS platform:

- Institution onboarding and management.
- Institution type management.
- Module catalogue management.
- Feature catalogue management.
- System-wide module and feature activation.
- Platform-wide permission definitions.
- Platform-level role management.
- Tenant capability restrictions.
- Global configuration.
- Subscription and entitlement extension points.
- Platform monitoring and audit.
- Global reporting.

### B. Institution administration

Responsible for each institution's configuration and daily operations:

- Institution profile.
- Institution users and memberships.
- Institution roles and permissions.
- Enabled modules and features.
- Academic configuration.
- Admission configuration.
- Student management.
- Staff management.
- Course and academic delivery configuration.
- Teacher assignment.
- Student enrolment.
- Institutional documents.
- Notifications.
- Reporting.

### C. Operational users

These are users who perform assigned academic or administrative tasks:

- Students.
- Teachers.
- Guardians.
- Principals.
- Registrars.
- Bursars.
- Academic officers.
- Department heads.
- Faculty administrators.
- Other institution-defined roles.

---

# 3. SYSTEM ARCHITECTURE

## 3.1 Architectural approach

EduSphere shall use a **modular monolithic architecture**.

The application will have one backend deployment initially, internally separated into logical business modules.

This avoids the operational complexity of microservices during the initial development stage while preserving clear module boundaries.

## 3.2 High-level architecture

```mermaid
flowchart TB
    subgraph CLIENTS["Client Applications"]
        WEB["React Web Application"]
        MOBILE["Future Mobile Applications"]
    end

    subgraph BACKEND["FastAPI Application"]
        API["API Gateway / Routing"]
        AUTH["Authentication and RBAC"]
        TENANT["Tenant Context"]
        CONFIG["Module and Feature Configuration"]

        subgraph MODULES["Business Modules"]
            PLATFORM["Platform Management"]
            ACADEMIC["Academic Management"]
            ADMISSION["Admissions"]
            STUDENT["Student Management"]
            STAFF["Staff Management"]
            COURSE["Course Management"]
            FINANCE["Finance"]
            ATTENDANCE["Attendance"]
            ASSESSMENT["Assessment and Results"]
            REPORT["Reporting"]
        end

        SHARED["Shared Services"]
        AUDIT["Audit Service"]
        OUTBOX["Transactional Outbox"]
    end

    subgraph INFRA["Infrastructure"]
        DB[("PostgreSQL")]
        REDIS[("Redis")]
        CELERY["Celery Workers"]
        STORAGE["Private Object Storage"]
        PROVIDERS["Email / SMS / WhatsApp Providers"]
    end

    WEB --> API
    MOBILE --> API
    API --> AUTH
    API --> TENANT
    API --> CONFIG
    API --> MODULES
    MODULES --> SHARED
    MODULES --> AUDIT
    MODULES --> OUTBOX
    AUTH --> DB
    CONFIG --> DB
    MODULES --> DB
    OUTBOX --> DB
    OUTBOX --> REDIS
    REDIS --> CELERY
    CELERY --> PROVIDERS
    SHARED --> STORAGE
```

## 3.3 Technology stack

| Layer | Technology |
|---|---|
| Frontend | React JavaScript |
| Frontend tooling | Vite |
| Backend | Python FastAPI |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Database | PostgreSQL |
| Development/test database | SQLite where compatible |
| Authentication | JWT |
| Password hashing | Argon2 |
| Background jobs | Celery |
| Queue/cache | Redis |
| File storage | Private object storage |
| API documentation | OpenAPI/Swagger |
| Deployment | Docker-compatible deployment |
| Reverse proxy | Nginx or equivalent |

The frontend must use JavaScript, not TypeScript/TSX.

The application shall not require a microservices architecture or a PWA implementation for its initial release.

## 3.4 Architecture principles

- API-first development.
- Shared database with logical tenant separation.
- Modular business domains.
- Centralized authentication and authorization.
- Configuration-driven module activation.
- Reusable shared services.
- Database-enforced relationships.
- Transactional consistency.
- Auditable operations.
- Extensible academic structures.
- No institution-specific hardcoding in core business logic.

---

# 4. MULTI-TENANT MANAGEMENT

## 4.1 Tenant model

Each institution shall be represented as an independent tenant.

The initial implementation shall use a shared database and shared application deployment.

Every institution-owned record must be associated with an `institution_id`.

## 4.2 Tenant isolation requirements

**TEN-001:** Every tenant-owned record shall contain an institution reference.

**TEN-002:** Users must only access records belonging to institutions for which they have valid membership and permissions.

**TEN-003:** Backend services must derive tenant context from the authenticated membership and validated request context, not blindly trust a client-supplied institution ID.

**TEN-004:** Tenant ownership must be enforced through application authorization and database referential integrity.

**TEN-005:** Cross-institution relationships must be rejected.

**TEN-006:** Platform administrators may access institution data only through explicitly authorized platform-level operations.

**TEN-007:** Institution data must remain isolated in search, reporting, exports, document access and background processing.

## 4.3 Institution management

The platform administrator shall be able to:

- Create institutions.
- Update institution profiles.
- Activate institutions.
- Suspend institutions.
- Deactivate institutions.
- Assign institution types.
- Configure available modules.
- Configure available features.
- View institution usage.
- View institution configuration.
- Manage institution-level administrative access.

## 4.4 Institution lifecycle

Suggested statuses:

- PENDING
- ACTIVE
- SUSPENDED
- INACTIVE

Suspending an institution must prevent ordinary institutional access without deleting its records.

---

# 5. PLATFORM MODULE AND FEATURE CONFIGURATION

This is a foundational requirement of EduSphere.

Every major platform capability must be configurable and independently manageable.

## 5.1 Central module registry

The system shall maintain a centralized registry of available modules.

Examples:

- Dashboard
- Admissions
- Academic Management
- Students
- Staff
- Courses
- Teacher Management
- Student Enrolment
- Timetable
- Attendance
- Assessment
- Results
- Finance
- Library
- Documents
- Notifications
- Reporting
- Communication
- Administration

A module definition shall contain:

- Module name.
- Unique module code.
- Description.
- Availability status.
- Default activation status.
- Dependencies.
- Configuration metadata.
- Version information where needed.

## 5.2 Feature registry

Each module may contain independently configurable features.

Example:

**Student Management**

- Student registration.
- Student profile management.
- Student promotion.
- Student transfer.
- Guardian management.
- Student document verification.
- Student portal.
- Student status management.

**Academic Management**

- Academic year management.
- Academic period management.
- Class management.
- Stream management.
- Programme management.
- Academic placement.
- Academic progression.
- Class notes. Teachers upload a file for a class they teach, and students in that class download it. The capability code is `teacher_notes`. University institutions have it enabled by default. Secondary and every other institution type have it disabled until a platform administrator enables it for that institution. Institution administrators cannot turn it on.

**Course Management**

- Course catalogue.
- Course offering creation.
- Offering group management.
- Teacher assignment.
- Teacher assignment approval.
- Student course enrolment.
- Enrolment approval.

Features must be independently toggleable where their dependencies permit it.

## 5.3 System-wide activation

The platform administrator shall be able to:

- Enable a module globally.
- Disable a module globally.
- Enable an individual feature globally.
- Disable an individual feature globally.
- Define default activation for new institutions.
- Define module dependencies.
- Restrict which modules an institution may activate.
- Enable or disable a capability for one institution, including a capability the institution is not allowed to toggle itself. Class notes for a secondary institution are granted this way.
- View institutions using a module or feature.
- View the impact of disabling a module.

## 5.4 Institution-specific activation

The institution administrator shall have a configuration interface that allows them to:

- View available modules.
- View available features.
- Enable permitted modules.
- Disable permitted modules.
- Enable permitted features.
- Disable permitted features.
- Configure module-specific settings.
- View dependency restrictions.
- View inherited platform restrictions.

Institution administrators must not activate modules or features that are unavailable or prohibited by platform configuration.

The institution Features page, and every other tenant-facing feature list, shows a capability only when both of the following are true:

1. The platform has made it available (`AVAILABLE` or `FORCED_ON`).
2. It is enabled for that institution.

A capability that is disabled by the platform, missing a platform policy, reserved for the platform, or not enabled for the institution is omitted. It is not shown as off, locked, or unavailable. Navigation follows the same rule: a menu entry appears only for an enabled, platform-available capability.

Class notes follow this rule. A secondary institution does not see Class notes on the Features page, in the teacher portal, or in the student portal until a platform administrator enables `teacher_notes` for that school. A university institution sees it without that extra step, because the capability is enabled for universities by default. The notes API rejects upload and download when the capability is not enabled.

## 5.5 Configuration hierarchy

The configuration hierarchy shall follow:

```mermaid
flowchart TD
    A["Platform Administrator"] --> B["Platform Module Registry"]
    B --> C["Platform Feature Registry"]
    C --> D["Platform Availability and Restrictions"]
    D --> E["Institution Configuration"]
    E --> F["Institution Module Activation"]
    F --> G["Institution Feature Activation"]
    G --> H["Role Permissions"]
    H --> I["User Access"]
    I --> J["Record-Level Scope"]
```

A capability is usable only when all relevant conditions are satisfied.

The effective access decision must consider:

1. Platform availability.
2. Platform restrictions.
3. Institution module activation.
4. Institution feature activation.
5. User membership.
6. Role and permission assignments.
7. Record-level scope.

## 5.6 Dependency management

Modules and features may depend on other modules or features.

Example:

- Student course enrolment depends on Students and Courses.
- Teacher assignment depends on Staff and Course Offerings.
- Attendance depends on academic delivery or scheduled sessions.
- Results depend on course offerings and assessment configuration.

The platform must maintain dependency definitions.

When an administrator attempts to disable a dependency, the system shall:

- Identify dependent modules and features.
- Display the impact.
- Prevent an invalid configuration.
- Require dependent capabilities to be disabled or reconfigured first.

Disabling a module must never delete its data.

Existing records must remain preserved and inaccessible through disabled operational interfaces until the module is re-enabled or the data is accessed through an authorized administrative process.

## 5.7 Configuration versioning and audit

Every important configuration change must record:

- Previous value.
- New value.
- Administrator.
- Institution, where applicable.
- Date and time.
- Reason, where required.

The system should support configuration version tracking so that administrators can identify when and how a capability changed.

---

# 6. ROLE-BASED ACCESS CONTROL (RBAC)

## 6.1 General requirement

EduSphere shall provide a granular permission system rather than relying exclusively on fixed user roles.

Roles are collections of permissions.

Permissions determine what a user can do.

Access scopes determine which records the user can operate on.

## 6.2 Roles

The platform shall support:

- System-defined platform roles.
- System-defined institution roles.
- Institution-created custom roles.

Examples:

Platform roles:

- Platform Super Administrator.
- Platform Administrator.
- Platform Support Administrator.
- Platform Auditor.

Institution roles:

- Institution Administrator.
- Principal.
- Vice Principal.
- Registrar.
- Teacher.
- Bursar.
- Student.
- Guardian.
- Department Head.

These are examples and must not be hardcoded as the only supported roles.

## 6.3 Permission structure

Permissions shall use the following format:

`module.resource.action`

Examples:

```text
students.profile.view
students.profile.create
students.profile.update
students.profile.delete

students.placement.view
students.placement.create
students.placement.approve

academics.course.view
academics.course.create
academics.course.update
academics.course.delete

courses.offering.view
courses.offering.create
courses.offering.update
courses.offering.activate

courses.teacher_assignment.view
courses.teacher_assignment.create
courses.teacher_assignment.approve

courses.enrolment.view
courses.enrolment.create
courses.enrolment.approve

finance.payment.view
finance.payment.create
finance.payment.update
finance.payment.delete
```

## 6.4 Separate module access from actions

The system must distinguish:

- Access to a module.
- Access to a resource.
- Permission to perform an action.
- Scope of the action.

For example, a bursar may have:

| Permission | Allowed |
|---|---|
| Finance module access | Yes |
| View payment records | Yes |
| Create payment records | Yes |
| Update payment records | No |
| Delete payment records | No |
| View student academic records | No |

Module access does not automatically grant all CRUD permissions.

## 6.5 Permission matrix

Institution administrators shall have a role-permission management interface.

The interface must:

- List available modules.
- List resources under each module.
- List supported actions.
- Allow permissions to be enabled or disabled.
- Display inherited restrictions.
- Prevent assignment of unavailable permissions.
- Show the effective permission set.
- Support custom roles.
- Support role duplication where authorized.

The permission matrix must be generated from the registered modules, resources and actions, not from a fixed frontend list.

When a new module or feature introduces permissions, the permission catalogue must be updated and the role-management interface must be able to display the new permissions.

## 6.6 Permission scopes

Permissions should support scopes such as:

- Institution-wide.
- Department-specific.
- Faculty-specific.
- Programme-specific.
- Academic-group-specific.
- Assigned-records-only.
- Own-records-only.

Examples:

- A teacher can view students enrolled in their assigned course offerings.
- A department head can view records within their department.
- A student can view their own results.
- A guardian can view records of linked students where authorized.

## 6.7 Authorization rules

**RBAC-001:** Default access is denied.

**RBAC-002:** The backend is the authority for permission enforcement.

**RBAC-003:** Hiding a frontend button is not sufficient authorization.

**RBAC-004:** Platform restrictions override tenant role assignments.

**RBAC-005:** Disabled modules and features cannot be accessed through direct API calls. Tenant screens list a capability only when it is enabled for that institution and available platform-wide. Class notes stay off the Features page, the teacher portal, and the student portal until that condition is met.

**RBAC-006:** Permissions must be validated on every protected operation.

**RBAC-007:** Role and permission changes must be audited.

**RBAC-008:** A user may have multiple roles within an institution where permitted.

**RBAC-009:** A user may belong to multiple institutions with different roles in each.

**RBAC-010:** Permission evaluation must include tenant context and record scope.

---

# 7. AUTHENTICATION AND IDENTITY MANAGEMENT

## 7.1 User accounts

The system shall provide:

- User registration where enabled.
- User account creation by authorized administrators.
- Login.
- Logout.
- Password reset.
- Password change.
- Email or phone verification where configured.
- Account activation and deactivation.
- Session and token management.

## 7.2 Authentication technology

- JWT access tokens.
- Refresh tokens.
- Argon2 password hashing.
- Configurable token expiry.
- Secure refresh-token handling.
- Rate limiting for authentication operations.

## 7.3 Identity relationships

A user account must remain separate from institution-specific business records.

A user can have:

- One or more institution memberships.
- Different roles across institutions.
- A staff record.
- A student record.
- A guardian record.

A staff member or student may exist without a login account.

## 7.4 Institution membership

The platform shall use an institution membership relationship to associate users with tenants.

Institution-level authorization must be based on a valid membership.

---

# 8. ACADEMIC MANAGEMENT

## 8.1 General requirement

EduSphere shall provide a unified academic management engine capable of supporting the academic structures of all four institution types.

The platform must support configurable academic terminology, levels, periods, groups and progression rules.

## 8.2 Academic years

Institution administrators shall be able to:

- Create academic years.
- Define start and end dates.
- Activate an academic year.
- Close an academic year.
- Archive academic years.
- Define the current academic year.

The system must prevent invalid overlapping academic-year configurations where institutional policy prohibits them.

## 8.3 Academic periods

The system shall support configurable academic periods, including:

- Terms.
- Semesters.
- Trimesters.
- Quarters.
- Full-year periods.
- Other institution-defined periods.

Each academic period must belong to an academic year.

The system must not assume that all institutions use terms or semesters.

## 8.4 Academic organizational structures

The system shall support optional structures such as:

- Faculties.
- Departments.
- Programmes.
- Specialisations.
- Trade areas.
- Academic levels.

These structures must be configurable and related through explicit relationships.

## 8.5 Academic levels

Institutions shall be able to define levels such as:

- Class 1.
- Class 2.
- Form 1.
- Form 5.
- Lower Sixth.
- Upper Sixth.
- Year 1.
- Year 2.
- Level 1.
- Level 2.

Level ordering and progression must be configurable.

## 8.6 Academic groups

The system shall support learner groups such as:

- Classes.
- Streams.
- Cohorts.
- Tutorial groups.
- Practical groups.
- Workshop groups.
- Institution-defined groups.

An academic group may have a parent group where a hierarchy is required.

Academic groups must be separate from organizational structures such as faculties and departments.

## 8.7 Student academic placement

Academic placement shall be handled independently of student registration.

The system shall allow authorized administrators to:

- Place students in academic groups.
- Approve placements where required.
- Change student placement.
- Promote students.
- Transfer students.
- Retain placement history.
- View previous academic placements.

Placement rules must support different institution types and may vary by academic year and academic context.

A student may have more than one placement where the institution's academic model requires it.

## 8.8 Academic progression

The system shall support:

- Promotion.
- Repetition.
- Transfer.
- Programme progression.
- Graduation eligibility.
- Withdrawal.
- Academic suspension.

Progression rules must be configurable rather than hardcoded to one education system.

---

# 9. ADMISSIONS MANAGEMENT

## 9.1 General requirement

Admission applications must be managed independently from student records.

Submitting an application must not automatically create a student.

## 9.2 Admission application management

Authorized users shall be able to:

- Create admission applications.
- Submit applications.
- Review applications.
- Request additional documents.
- Verify submitted documents.
- Record application decisions.
- Approve applications.
- Reject applications.
- View application history.

## 9.3 Admission workflow

The default workflow shall support:

```mermaid
flowchart TD
    A["Draft Application"] --> B["Submitted"]
    B --> C["Under Review"]
    C --> D{"Documents Complete?"}
    D -->|No| E["Awaiting Documents"]
    E --> C
    D -->|Yes| F{"Payment Required?"}
    F -->|Yes| G["Awaiting Payment"]
    G --> C
    F -->|No| H["Approval Review"]
    H --> I{"Decision"}
    I -->|Approved| J["Create Student Record"]
    I -->|Rejected| K["Rejected"]
    J --> L["Student Created"]
```

The institution may configure whether document verification, application fees or other conditions are required before approval.

## 9.4 Admission-to-student conversion

Only an approved application may be converted into a student record through the admission workflow.

The conversion process shall:

1. Validate application approval.
2. Validate required documents and conditions.
3. Check for duplicate applicants according to institution policy.
4. Create the student record.
5. Generate or assign an admission number.
6. Record the originating application.
7. Create an audit record.
8. Trigger configured notifications.

The conversion must be transactional and idempotent.

An approved application must not create multiple student records.

## 9.5 Manual student registration

Authorized administrators may create student records independently of admissions.

This supports:

- Historical student imports.
- Transfers.
- Special institutional arrangements.
- Manual registration where admission applications are not required.

---

# 10. STUDENT MANAGEMENT

## 10.1 Student registration

The system shall provide student record management.

Student records shall include:

- Admission number.
- Personal information.
- Contact information.
- Date of birth.
- Gender where required.
- Admission date.
- Student status.
- Institution association.
- Optional user account association.

## 10.2 Student lifecycle

Supported statuses should include:

- ACTIVE
- SUSPENDED
- WITHDRAWN
- TRANSFERRED
- GRADUATED
- DECEASED

Transitions must be validated and audited.

## 10.3 Student profiles

Authorized users shall be able to view and manage:

- Personal information.
- Academic placements.
- Course enrolments.
- Guardian relationships.
- Academic history.
- Documents.
- Attendance.
- Assessment results.
- Financial information where authorized.

Access to each section must be independently permission-controlled.

## 10.4 Student promotion and transfer

The platform shall support:

- Promotion to another level.
- Transfer between academic groups.
- Transfer between programmes.
- Transfer out of an institution.
- Repetition.
- Historical placement retrieval.

Historical academic records must not be overwritten by a promotion or transfer.

## 10.5 Guardian management

The system shall support multiple guardians per student and multiple students per guardian.

Guardian relationships shall include:

- Relationship type.
- Primary contact designation.
- Notification preference.
- Financial responsibility designation.

Guardians may receive portal access if the institution enables the guardian portal and grants appropriate permissions.

---

# 11. STAFF MANAGEMENT

## 11.1 Staff registration

The system shall support independent staff registration.

A staff record must not require a user account.

Staff details shall include:

- Staff number.
- Personal details.
- Contact details.
- Employment type.
- Employment status.
- Employment dates.
- Institution association.

## 11.2 Staff lifecycle

Supported statuses should include:

- ACTIVE
- INACTIVE
- ON_LEAVE
- SUSPENDED
- TERMINATED

## 11.3 Staff roles and responsibilities

Staff may be associated with operational roles such as:

- Teacher.
- Principal.
- Registrar.
- Bursar.
- Department Head.
- Academic Officer.
- Librarian.

These responsibilities must be represented through roles, assignments or organizational relationships rather than duplicating staff records.

## 11.4 Staff account association

An authorized administrator may link a staff record to an existing user account or create a user account for the staff member.

This must not automatically grant unrestricted access.

Roles and permissions must be assigned separately.

---

# 12. COURSE MANAGEMENT

## 12.1 Course catalogue

The course catalogue shall contain reusable course definitions.

Examples:

- Mathematics.
- English Language.
- Physics.
- Computer Programming.
- Database Systems.
- Electrical Installation.

A course is not itself a class, teacher assignment or student enrolment.

## 12.2 Course management operations

Authorized users shall be able to:

- Create courses.
- Update courses.
- Activate or deactivate courses.
- Define course codes.
- Define descriptions.
- Define course categories.
- Define credit values where applicable.
- Associate courses with departments or programmes.
- Define course prerequisites where required.

## 12.3 Course prerequisites

Higher education and other institutions may define prerequisites.

The system shall validate prerequisite completion during enrolment where prerequisite enforcement is enabled.

---

# 13. COURSE OFFERINGS

## 13.1 Course offering definition

A course offering represents the delivery of a course during a specific academic period and institutional context.

A course can have multiple offerings.

Example:

```text
Course Catalogue:
  Mathematics

Course Offerings:
  Mathematics - First Term 2026/2027
  Mathematics - Second Term 2026/2027
  Mathematics - First Semester 2027/2028
```

## 13.2 Offering creation

Authorized users shall be able to:

- Create an offering from an existing course.
- Select an academic period.
- Associate a programme or academic level where applicable.
- Define an offering code.
- Define offering groups.
- Publish an offering.
- Activate an offering.
- Complete an offering.
- Cancel an offering.

## 13.3 Multiple academic groups per offering

One course offering may cover multiple classes, streams, cohorts or other academic groups.

Example:

```text
Mathematics - First Term
  ├── Form 1
  ├── Form 2
  ├── Form 3
  └── Form 4
```

The system must use a separate offering-group relationship rather than storing only one class ID on the offering.

## 13.4 Offering lifecycle

Suggested statuses:

- DRAFT
- PUBLISHED
- ACTIVE
- COMPLETED
- CANCELLED

An offering may be created and published without an assigned teacher.

However, it must not become operationally ACTIVE unless it has exactly one active primary teacher.

---

# 14. TEACHER ASSIGNMENT

## 14.1 General requirement

Teacher assignment must be an independent workflow.

Staff registration must not automatically assign a staff member to a course.

Course creation must not automatically assign a teacher.

Student enrolment must not automatically assign a teacher.

## 14.2 Assignment workflow

Authorized users shall be able to:

- Select a course offering.
- Select an eligible staff member.
- Create an assignment.
- Submit an assignment for approval.
- Approve or reject an assignment.
- Activate an assignment.
- End an assignment.
- Replace a teacher.
- View assignment history.

## 14.3 One primary teacher rule

Each operational course offering must have exactly one active primary teacher.

This is a mandatory business rule.

An offering may have zero primary teachers while it is in DRAFT or PUBLISHED status.

Before activation, the system must verify that exactly one valid primary teacher assignment is active.

## 14.4 Teacher assignment types

The system may support:

- PRIMARY
- ASSISTANT
- SUPPORTING

Only one active PRIMARY assignment may exist for a given offering.

## 14.5 Teacher assignment approval

Approval shall be configurable per institution.

When approval is disabled:

- Authorized users may activate assignments directly.

When approval is enabled:

- New assignments enter PENDING status.
- An authorized approver reviews the assignment.
- Approved assignments may become ACTIVE.
- Rejected assignments cannot be activated without a new valid submission.

## 14.6 Assignment history

The system must preserve:

- Previous teachers.
- Assignment dates.
- Assignment status.
- Approval details.
- Replacement history.
- User who initiated the change.

Replacing a primary teacher must be performed transactionally to prevent an offering from ending up with zero or multiple active primary teachers.

---

# 15. STUDENT COURSE ENROLMENT

## 15.1 General requirement

Student course enrolment is a separate process from:

- Student registration.
- Academic placement.
- Course creation.
- Course offering creation.
- Teacher assignment.

It must not be performed automatically when a student is registered or placed in a class.

## 15.2 Enrolment destination

Students shall enrol into a specific course offering group.

This ensures that the system knows the particular class, stream, cohort or group in which the student participates.

## 15.3 Enrolment workflow

Authorized users shall be able to:

- Initiate enrolment.
- Select a student.
- Select a course offering.
- Select an offering group.
- Submit enrolment.
- Approve or reject enrolment.
- Withdraw enrolment.
- Transfer the student to another group.
- View enrolment history.

## 15.4 Enrolment approval

Approval shall be configurable per institution.

If approval is disabled, authorized enrolments may become active directly.

If approval is enabled, enrolments must pass through the configured approval process.

## 15.5 Enrolment integrity

A student must not have two active enrolments in different groups of the same offering.

A student may enrol in multiple different offerings.

A transfer between groups must preserve the old enrolment and create a new historical record.

If a transfer requires approval, the old active enrolment must remain valid until the transfer is approved and completed.

---

# 16. TIMETABLE AND SCHEDULING

The platform shall support a configurable timetable module.

## 16.1 Timetable requirements

Authorized users shall be able to:

- Create teaching sessions.
- Associate sessions with offering groups.
- Define date and time.
- Assign locations or rooms.
- View timetable by student group.
- View timetable by teacher.
- View timetable by room.
- Update or cancel sessions.

## 16.2 Conflict validation

The system should validate:

- Teacher scheduling conflicts.
- Room scheduling conflicts.
- Group scheduling conflicts.
- Overlapping teaching sessions.

Conflict rules must be configurable where institution policy requires exceptions.

Timetable activation must validate the relevant resource constraints.

---

# 17. ATTENDANCE MANAGEMENT

Attendance shall be implemented as a configurable module.

## 17.1 Attendance requirements

The system shall support:

- Attendance sessions.
- Student attendance records.
- Present.
- Absent.
- Late.
- Excused.
- Other institution-defined statuses.

## 17.2 Attendance context

Attendance must be linked to an appropriate academic context, such as:

- Academic group.
- Course offering group.
- Scheduled teaching session.

The institution shall determine which attendance model applies.

## 17.3 Attendance permissions

Teachers may record attendance only for authorized groups or sessions.

Authorized administrators may review and correct attendance records according to permission policy.

Changes must be audited.

---

# 18. ASSESSMENT AND RESULTS MANAGEMENT

Assessment and grading shall be configurable across institution types.

## 18.1 Assessment management

The system shall support:

- Assessment creation.
- Assessment categories.
- Assessment components.
- Maximum scores.
- Weighting.
- Assessment schedules.
- Student assessment results.

Examples:

- Tests.
- Assignments.
- Examinations.
- Practical assessments.
- Continuous assessment.
- Projects.

## 18.2 Grading configuration

Institutions shall be able to define:

- Grading scales.
- Grade boundaries.
- Grade labels.
- Pass marks.
- Weighted assessment rules.
- Rounding rules where required.

The system must not hardcode one grading system for every institution.

## 18.3 Results workflow

Suggested workflow:

- DRAFT
- SUBMITTED
- UNDER_REVIEW
- APPROVED
- PUBLISHED
- AMENDED

Results must not be published before the required approval process is completed.

Amendments to published results must be permission-controlled and audited.

## 18.4 Result access

Students and guardians may view results only where their permissions and institution configuration permit it.

Teachers should access results for their assigned academic responsibilities.

---

# 19. FINANCE AND FEE MANAGEMENT

Finance shall be a configurable institution module.

## 19.1 Fee configuration

The system should support:

- Fee categories.
- Fee structures.
- Academic-year fee definitions.
- Programme-specific fees.
- Class or level-specific fees.
- Student-specific charges.
- Payment schedules.
- Discounts.
- Scholarships.
- Waivers.

## 19.2 Student accounts

The system shall support:

- Student financial accounts.
- Invoices.
- Payments.
- Receipts.
- Outstanding balances.
- Adjustments.
- Refunds where enabled.
- Payment history.

## 19.3 Payment permissions

Finance access must be permission-controlled independently of other student records.

For example, a bursar may have permission to view and create payment records without permission to update or delete them.

## 19.4 Financial visibility

Financial information must be exposed only to authorized roles.

Student-facing and guardian-facing financial information must follow institution configuration.

Sensitive financial fields must not be exposed through unrelated student or academic APIs.

---

# 20. DOCUMENT MANAGEMENT

## 20.1 Document requirements

The system shall provide centralized document management.

Documents may be associated with:

- Institutions.
- Admission applications.
- Students.
- Staff.
- Academic records.
- Other supported business entities.

## 20.2 Document operations

Authorized users shall be able to:

- Upload documents.
- View documents.
- Download documents.
- Verify documents.
- Reject documents.
- Record document types.
- View verification history.

## 20.3 Storage

The database shall store document metadata and storage references.

Actual file content should be stored in private object storage or an equivalent secure file store.

Documents must not be publicly accessible through predictable file URLs.

## 20.4 Document verification

Document verification shall support:

- PENDING
- VERIFIED
- REJECTED
- EXPIRED, where applicable

Verification actions must be audited.

---

# 21. NOTIFICATION AND COMMUNICATION MANAGEMENT

## 21.1 Notification channels

The system shall support a provider-based notification architecture.

Supported channels may include:

- Email.
- SMS.
- WhatsApp.
- In-app notifications.

## 21.2 Notification events

Notifications may be generated for:

- Admission submission.
- Admission approval.
- Admission rejection.
- Missing documents.
- Student registration.
- Student placement.
- Teacher assignment.
- Enrolment approval.
- Attendance alerts.
- Results publication.
- Payment confirmation.
- Important institution announcements.

## 21.3 Notification configuration

The platform shall support global provider configuration.

Institutions may override permitted notification settings.

Notification provider priority and fallback order should be configurable.

## 21.4 Delivery tracking

The system shall record:

- Recipient.
- Channel.
- Provider.
- Delivery status.
- Retry count.
- Provider reference.
- Failure reason.
- Delivery timestamp.

## 21.5 Transactional outbox

Business operations that generate external notifications must use a transactional outbox.

Notifications must be processed after the business transaction commits.

Failed deliveries should follow configurable retry policies.

---

# 22. REPORTING AND ANALYTICS

## 22.1 Institution reports

The platform shall support reports such as:

- Student enrolment reports.
- Admission reports.
- Student placement reports.
- Staff reports.
- Course offering reports.
- Teacher assignment reports.
- Student course enrolment reports.
- Attendance reports.
- Assessment and results reports.
- Financial reports.
- Outstanding fee reports.
- Academic progression reports.

## 22.2 Platform reports

Platform administrators may view authorized aggregated information such as:

- Number of institutions.
- Active institutions.
- Suspended institutions.
- Module adoption.
- Feature usage.
- User statistics.
- Operational usage metrics.

Platform-level reports must not expose tenant data to unauthorized users.

## 22.3 Reporting controls

Reports must respect:

- Tenant boundaries.
- User permissions.
- Academic scope.
- Financial access restrictions.
- Institution configuration.

The system should support PDF and spreadsheet export where enabled.

---

# 23. AUDIT AND ACTIVITY MANAGEMENT

## 23.1 Audit requirements

The system shall maintain an audit trail for important actions.

Examples:

- User login and account changes.
- Role and permission changes.
- Module activation and deactivation.
- Institution configuration changes.
- Admission decisions.
- Student creation and status changes.
- Academic placement changes.
- Teacher assignment and replacement.
- Student enrolment and transfers.
- Results publication and amendments.
- Financial transactions.
- Document verification.

## 23.2 Audit data

Each audit entry should capture:

- Institution.
- User.
- Action.
- Entity type.
- Entity ID.
- Previous values where appropriate.
- New values where appropriate.
- Timestamp.
- Request metadata where appropriate.

Audit records should be append-only through normal application operations.

---

# 24. USER INTERFACE REQUIREMENTS

The platform shall provide separate configuration experiences for platform administrators and institution administrators.

## 24.1 Platform administrator interface

The platform administrator dashboard shall provide access to:

1. Platform overview.
2. Institution management.
3. Institution types.
4. Module registry.
5. Feature registry.
6. Module dependency configuration.
7. System-wide activation controls.
8. Permission catalogue.
9. Platform roles.
10. Global settings.
11. Audit logs.
12. Platform reports.

### Platform module configuration interface

The interface must display:

- Module name.
- Description.
- Availability.
- Global enabled/disabled status.
- Default tenant status.
- Dependencies.
- Dependent modules.
- Institutions using the module.
- Last configuration update.

The administrator must be able to view the effect of disabling a module before confirming the operation.

## 24.2 Institution administrator interface

The institution administrator dashboard shall provide:

1. Institution overview.
2. Institution profile.
3. Academic configuration.
4. Module management.
5. Feature management.
6. User management.
7. Role management.
8. Permission matrix.
9. Admissions configuration.
10. Student management.
11. Staff management.
12. Course management.
13. Teacher assignment.
14. Student enrolment.
15. Document configuration.
16. Notification configuration.
17. Reporting.

### Institution module configuration interface

The Features view lists only capabilities that are enabled for the institution and available platform-wide. It does not list disabled modules, platform-disabled capabilities, or capabilities the platform has not granted to that institution.

Where the institution is allowed to turn an enabled capability off, the control remains on that enabled capability. Turning it off removes it from the list. Capabilities the institution cannot toggle, including class notes, are shown only while they are enabled, with no control that would let the institution turn them on.

The institution administrator must not be shown controls that imply authority to override platform restrictions.

## 24.3 Dynamic navigation

Navigation menus must be generated from:

- Enabled modules.
- Enabled features.
- User permissions.
- User scope.

A user should not see inaccessible module navigation entries.

Direct API access must still be protected independently.

## 24.4 Permission management interface

The permission matrix must be dynamic.

Example:

| Module | Resource | View | Create | Update | Delete | Approve |
|---|---|---:|---:|---:|---:|---:|
| Students | Profiles | Yes | Yes | No | No | — |
| Students | Placements | Yes | Yes | No | No | Yes |
| Courses | Offerings | Yes | Yes | Yes | No | Yes |
| Finance | Payments | Yes | Yes | No | No | No |

This is an example of a role configuration, not a fixed permission template.

---

# 25. DATABASE AND ENTITY RELATIONSHIP REQUIREMENTS

## 25.1 Database architecture

The database shall use a shared-database, multi-tenant model.

All primary keys shall use integer identifiers.

The database shall use SQLAlchemy models and Alembic migrations.

## 25.2 Core entity groups

The database shall be organized into the following domains.

### Platform and identity

- `institutions`
- `institution_types`
- `users`
- `institution_memberships`
- `roles`
- `permissions`
- `role_permissions`
- `membership_role_assignments`
- `permission_scopes`

### Module configuration

- `module_definitions`
- `feature_definitions`
- `module_dependencies`
- `feature_dependencies`
- `institution_modules`
- `institution_features`
- `institution_settings`

### Academic management

- `academic_years`
- `academic_periods`
- `academic_faculties`
- `academic_departments`
- `academic_programmes`
- `academic_levels`
- `academic_specialisations`
- `academic_trade_areas`
- `academic_groups`
- `student_academic_placements`

### Admissions and students

- `admission_applications`
- `admission_application_documents`
- `students`
- `guardians`
- `student_guardians`
- `student_documents`

### Staff

- `staff`
- `staff_documents`
- Staff organizational assignments where required.

### Courses and delivery

- `courses`
- `course_prerequisites`
- `course_offerings`
- `course_offering_groups`
- `teacher_assignments`
- `student_course_enrolments`

### Timetable and attendance

- `course_offering_sessions`
- `attendance_sessions`
- `attendance_records`
- Room and location entities where required.

### Assessment and results

- `assessment_types`
- `assessments`
- `assessment_components`
- `student_assessment_results`
- `grading_scales`
- `grading_scale_ranges`

### Finance

- `fee_categories`
- `fee_structures`
- `student_fee_accounts`
- `invoices`
- `invoice_items`
- `payments`
- `payment_allocations`
- `discounts`
- `scholarships`
- `financial_adjustments`

### Shared infrastructure

- `documents`
- `notification_templates`
- `notification_deliveries`
- `outbox_events`
- `audit_logs`

## 25.3 Important relationships

The core relationships must include:

- Institution 1:N InstitutionMembership.
- User 1:N InstitutionMembership.
- InstitutionMembership N:M Role through membership role assignments.
- Role N:M Permission through role permissions.
- Institution N:M Module through institution modules.
- Institution N:M Feature through institution features.
- Institution 1:N AcademicYear.
- AcademicYear 1:N AcademicPeriod.
- Institution 1:N AcademicGroup.
- AcademicGroup 1:N Child AcademicGroup, optionally.
- Student 1:N StudentAcademicPlacement.
- AcademicGroup 1:N StudentAcademicPlacement.
- Institution 1:N AdmissionApplication.
- AdmissionApplication 0..1:0..1 originating Student relationship.
- Institution 1:N Student.
- Student N:M Guardian through StudentGuardian.
- Institution 1:N Staff.
- Staff optionally associated with User.
- Course 1:N CourseOffering.
- AcademicPeriod 1:N CourseOffering.
- CourseOffering 1:N CourseOfferingGroup.
- AcademicGroup 1:N CourseOfferingGroup.
- CourseOffering 1:N TeacherAssignment.
- Staff 1:N TeacherAssignment.
- Student 1:N StudentCourseEnrolment.
- CourseOffering 1:N StudentCourseEnrolment.
- CourseOfferingGroup 1:N StudentCourseEnrolment.

## 25.4 Core ERD

```mermaid
erDiagram
    INSTITUTION ||--o{ INSTITUTION_MEMBERSHIP : has
    USER ||--o{ INSTITUTION_MEMBERSHIP : belongs_to

    INSTITUTION_MEMBERSHIP ||--o{ MEMBERSHIP_ROLE_ASSIGNMENT : receives
    ROLE ||--o{ MEMBERSHIP_ROLE_ASSIGNMENT : assigned
    ROLE ||--o{ ROLE_PERMISSION : has
    PERMISSION ||--o{ ROLE_PERMISSION : included

    INSTITUTION ||--o{ INSTITUTION_MODULE : activates
    MODULE_DEFINITION ||--o{ INSTITUTION_MODULE : configures
    INSTITUTION ||--o{ INSTITUTION_FEATURE : activates
    FEATURE_DEFINITION ||--o{ INSTITUTION_FEATURE : configures

    INSTITUTION ||--o{ ACADEMIC_YEAR : defines
    ACADEMIC_YEAR ||--o{ ACADEMIC_PERIOD : contains

    INSTITUTION ||--o{ ACADEMIC_GROUP : defines
    ACADEMIC_GROUP o|--o{ ACADEMIC_GROUP : parent_of

    STUDENT ||--o{ STUDENT_ACADEMIC_PLACEMENT : placed
    ACADEMIC_GROUP ||--o{ STUDENT_ACADEMIC_PLACEMENT : receives

    INSTITUTION ||--o{ ADMISSION_APPLICATION : receives
    ADMISSION_APPLICATION o|--o| STUDENT : originates

    INSTITUTION ||--o{ STUDENT : registers
    STUDENT ||--o{ STUDENT_GUARDIAN : linked
    GUARDIAN ||--o{ STUDENT_GUARDIAN : linked

    INSTITUTION ||--o{ STAFF : employs
    STAFF o|--o| USER : may_have_account

    INSTITUTION ||--o{ COURSE : owns
    COURSE ||--o{ COURSE_OFFERING : delivered_as
    ACADEMIC_PERIOD ||--o{ COURSE_OFFERING : scheduled_for

    COURSE_OFFERING ||--o{ COURSE_OFFERING_GROUP : contains
    ACADEMIC_GROUP ||--o{ COURSE_OFFERING_GROUP : receives

    COURSE_OFFERING ||--o{ TEACHER_ASSIGNMENT : assigned
    STAFF ||--o{ TEACHER_ASSIGNMENT : teaches

    STUDENT ||--o{ STUDENT_COURSE_ENROLMENT : participates
    COURSE_OFFERING ||--o{ STUDENT_COURSE_ENROLMENT : contains
    COURSE_OFFERING_GROUP ||--o{ STUDENT_COURSE_ENROLMENT : destination
```

## 25.5 Tenant-safe relationships

Every institution-owned relationship must be validated to prevent cross-tenant references.

For example, a student enrolment must not reference a student from Institution A and an offering from Institution B.

Use composite foreign keys such as:

`(institution_id, student_id)`

referencing:

`students(institution_id, id)`.

Apply the same approach to staff assignments, academic groups, placements and document ownership.

## 25.6 Critical uniqueness rules

The database must enforce:

- Unique institution codes.
- Unique institution membership per user.
- Unique institution admission numbers.
- Unique institution staff numbers.
- Unique course codes within the relevant institutional scope.
- Unique course offering groups within an offering.
- At most one active primary teacher per offering.
- At most one active enrolment per student per course offering.

For student enrolment, store both `course_offering_id` and `course_offering_group_id` so a composite foreign key can guarantee that the selected group belongs to the selected offering.

Use a partial unique index for active enrolments.

## 25.7 Important business constraints

The database must enforce at-most-one active primary teacher through a partial unique index.

The application service must enforce at-least-one active primary teacher before activating an offering.

The combination ensures exactly one active primary teacher for an operational offering.

Student transfers must preserve historical enrolments.

Academic placement uniqueness must be based on institution-defined academic context. A blanket one-placement-per-student rule must not be imposed.

---

# 26. API REQUIREMENTS

## 26.1 General API standards

All frontend operations shall communicate with the backend through documented APIs.

The backend shall expose RESTful endpoints.

The API must:

- Validate input.
- Enforce tenant isolation.
- Enforce permissions.
- Validate module and feature activation.
- Return consistent response structures.
- Return meaningful error messages.
- Support pagination.
- Support filtering and sorting where applicable.
- Document endpoints through OpenAPI.

## 26.2 Suggested API organization

```text
/api/v1/
    auth/
    platform/
        institutions/
        institution-types/
        modules/
        features/
        permissions/
        roles/
        configuration/

    institution/
        profile/
        users/
        memberships/
        roles/
        permissions/
        modules/
        features/
        settings/

    academics/
        years/
        periods/
        faculties/
        departments/
        programmes/
        levels/
        groups/
        placements/

    admissions/
        applications/
        documents/
        approvals/

    students/
        profiles/
        guardians/
        placements/

    staff/
        profiles/
        assignments/

    courses/
        catalogue/
        offerings/
        offering-groups/
        teacher-assignments/
        enrolments/

    timetable/
    attendance/
    assessments/
    results/
    finance/
    documents/
    notifications/
    reports/
    audit/
```

## 26.3 API authorization pipeline

Every protected request must pass through:

1. Authentication.
2. User account status validation.
3. Institution membership validation.
4. Tenant context validation.
5. Module availability validation.
6. Institution module activation validation.
7. Feature activation validation where applicable.
8. Permission validation.
9. Record-scope validation.
10. Business rule validation.

---

# 27. NON-FUNCTIONAL REQUIREMENTS

## 27.1 Security

- Passwords must be hashed using Argon2.
- Authentication tokens must be handled securely.
- APIs must use HTTPS in production.
- Sensitive endpoints must be rate-limited.
- Tenant isolation must be enforced on the backend.
- Permissions must be checked server-side.
- Documents must use private storage.
- Sensitive actions must be audited.
- Secrets must not be committed to source control.
- Database credentials must be managed through environment configuration.
- Input validation must be applied to all external requests.

## 27.2 Performance

The platform should:

- Use database indexes for frequently queried fields.
- Use pagination for large result sets.
- Avoid unnecessary database queries.
- Use efficient SQLAlchemy loading strategies.
- Use background workers for long-running operations.
- Cache suitable configuration and lookup data.
- Avoid blocking API requests with external notification delivery.
- Support growth in institutions, students and academic records.

Performance targets should be validated through load testing before production launch.

## 27.3 Reliability

- Critical business operations must be transactional.
- Background tasks must support retries.
- Duplicate processing must be prevented where operations are idempotent.
- Important records must not be deleted accidentally.
- Database backups must be maintained.
- Database restoration must be tested.
- Failed notifications must not roll back completed business transactions.

## 27.4 Scalability

The architecture should support:

- Increasing numbers of institutions.
- Increasing numbers of students.
- Large academic record volumes.
- Multiple background workers.
- Additional modules.
- Future mobile applications.
- Additional notification providers.

## 27.5 Usability

- Responsive interface.
- Consistent navigation.
- Clear validation feedback.
- Role-aware dashboards.
- Dynamic module navigation.
- Search and filtering.
- Accessible forms and tables.
- Clear approval and status indicators.

## 27.6 Connectivity resilience

The application should be designed for institutions with unreliable or low-bandwidth connectivity.

Requirements include:

- Efficient API payloads.
- Pagination.
- Request retry handling where safe.
- Draft preservation for important forms.
- Clear handling of interrupted submissions.
- Idempotency for critical operations.
- Offline-tolerant workflows where explicitly supported.

The initial product does not require a PWA architecture.

## 27.7 Maintainability

- Business modules must have clear boundaries.
- Models must be organized by domain.
- Shared services must be reusable.
- Database migrations must be version-controlled.
- Automated tests must cover critical business rules.
- API documentation must remain synchronized with implementation.

---

# 28. BACKGROUND PROCESSING

The system shall use Redis and Celery for asynchronous operations.

Suitable tasks include:

- Notification delivery.
- Bulk student imports.
- Report generation.
- Document processing.
- Scheduled academic tasks.
- Background data validation.
- Large exports.

Critical business events shall be written to the transactional outbox.

Celery workers shall process outbox events and other background jobs.

Background jobs must carry validated tenant context and must never bypass tenant authorization rules.

---

# 29. TESTING REQUIREMENTS

## 29.1 Unit testing

Test:

- Business services.
- Academic progression rules.
- Admission state transitions.
- Teacher assignment rules.
- Enrolment rules.
- Permission evaluation.
- Module dependency validation.
- Tenant-context resolution.

## 29.2 Integration testing

Test:

- Database relationships.
- Tenant-safe foreign keys.
- Authentication and memberships.
- Module activation.
- Permission matrix behavior.
- Admission-to-student conversion.
- Teacher assignment approval.
- Student enrolment and transfers.
- Transactional outbox processing.

## 29.3 API testing

Test:

- Valid requests.
- Invalid payloads.
- Missing authentication.
- Insufficient permissions.
- Disabled modules.
- Disabled features.
- Cross-tenant access attempts.
- Duplicate submissions.
- Concurrent assignment operations.
- Concurrent enrolment operations.
- Database failures.
- Background job failures.

## 29.4 Frontend testing

Test:

- Role-specific navigation.
- Platform configuration interfaces.
- Institution configuration interfaces, including that the Features page lists only capabilities enabled for the institution and available on the platform.
- Class notes for a university institution by default, and for a secondary institution only after a platform administrator enables them.
- Dynamic permission matrices.
- Academic configuration forms.
- Admission workflows.
- Teacher assignment workflows.
- Student enrolment workflows.
- Validation and error handling.

## 29.5 Security testing

Verify:

- Tenant isolation.
- IDOR prevention.
- Role escalation prevention.
- Unauthorized API access prevention.
- Token validation.
- Sensitive data exposure prevention.
- Document access control.
- Cross-tenant background job isolation.

---

# 30. IMPLEMENTATION PHASES

Development shall follow dependency-first implementation.

## Phase 1 — Platform foundation

Implement:

- Project structure.
- Database configuration.
- SQLAlchemy base models.
- Alembic.
- Institution types.
- Institution management.
- User accounts.
- Authentication.
- Institution memberships.
- Tenant context.

**Exit condition:** Users can authenticate and access only institutions for which they have valid membership.

## Phase 2 — RBAC and configuration engine

Implement:

- Role definitions.
- Permission catalogue.
- Role permissions.
- Membership role assignments.
- Permission scopes.
- Module definitions.
- Feature definitions.
- Module dependencies.
- Feature dependencies.
- Institution module activation.
- Institution feature activation.
- Institution settings.
- Platform configuration UI.
- Institution configuration UI.

**Exit condition:** Platform and institution administrators can configure capabilities, and the backend enforces effective permissions and feature availability.

## Phase 3 — Academic foundation

Implement:

- Academic years.
- Academic periods.
- Faculties.
- Departments.
- Programmes.
- Levels.
- Specialisations.
- Trade areas.
- Academic groups.
- Academic placements.

**Exit condition:** All four institution types can configure their academic structures without hardcoded institution-specific logic.

## Phase 4 — Student, staff and admissions

Implement:

- Student records.
- Staff records.
- Guardian records.
- Student-guardian relationships.
- Admission applications.
- Admission documents.
- Admission workflows.
- Student conversion.
- Academic placement workflows.

**Exit condition:** Admission, student registration, staff registration and academic placement operate as independent but interconnected processes.

## Phase 5 — Course catalogue and delivery

Implement:

- Course catalogue.
- Course prerequisites.
- Course offerings.
- Offering groups.
- Offering lifecycle.

**Exit condition:** One course can have multiple offerings, and one offering can cover multiple academic groups.

## Phase 6 — Teacher assignments

Implement:

- Teacher eligibility.
- Assignment creation.
- Configurable approval.
- Primary teacher validation.
- Assignment history.
- Teacher replacement.
- Concurrency protection.

**Exit condition:** Every active operational offering has exactly one active primary teacher.

## Phase 7 — Student course enrolment

Implement:

- Enrolment creation.
- Configurable approval.
- Enrolment validation.
- Group transfers.
- Duplicate prevention.
- Enrolment history.

**Exit condition:** Students can independently enrol in offering groups without the process depending on teacher assignment creation.

## Phase 8 — Operational academic modules

Implement:

- Timetable.
- Attendance.
- Assessment.
- Grading.
- Results.
- Academic reporting.

**Exit condition:** Institutions can manage the operational academic lifecycle using their configured structures.

## Phase 9 — Finance and shared services

Implement:

- Fee structures.
- Student financial accounts.
- Invoices.
- Payments.
- Discounts.
- Scholarships.
- Documents.
- Notifications.
- Transactional outbox.
- Audit logs.

**Exit condition:** Finance and shared services operate with tenant isolation and configurable permissions.

## Phase 10 — Reporting, optimization and production readiness

Implement:

- Platform reporting.
- Institution reporting.
- Exports.
- Performance optimization.
- Security testing.
- Backup and restoration validation.
- Deployment automation.
- Monitoring.

**Exit condition:** The platform satisfies the defined production acceptance criteria.

---

# 31. GLOBAL ACCEPTANCE CRITERIA

The following criteria define the minimum expected behavior of the consolidated platform.

### Platform and tenant management

- [ ] Platform administrators can create and manage institutions.
- [ ] All four institution types are supported.
- [ ] Tenant data is isolated.
- [ ] Users can belong to multiple institutions.
- [ ] Institutions cannot access each other's records.

### Configuration

- [ ] Platform administrators can enable and disable modules globally.
- [ ] Platform administrators can enable and disable features globally.
- [ ] Institution administrators can enable and disable permitted modules.
- [ ] Institution administrators can enable and disable permitted features.
- [ ] Platform restrictions cannot be bypassed.
- [ ] Module dependencies are enforced.
- [ ] Disabling modules preserves their data.
- [ ] Configuration changes are audited.

### RBAC

- [ ] Roles can be created and managed.
- [ ] Custom permissions can be assigned through the permission matrix.
- [ ] Module access is separate from CRUD permissions.
- [ ] Permission scopes are supported.
- [ ] The backend enforces permissions.
- [ ] Default access is denied.
- [ ] New module permissions can be reflected dynamically.

### Academic management

- [ ] Primary institutions can configure classes and streams.
- [ ] Secondary institutions can configure forms and streams.
- [ ] Technical institutions can configure trade areas and technical groups.
- [ ] Higher institutions can configure faculties, departments, programmes and cohorts.
- [ ] Academic years and periods are configurable.
- [ ] Student placements retain historical records.
- [ ] Academic progression rules are configurable.

### Admissions and students

- [ ] Applications can be submitted without creating students.
- [ ] Applications can be reviewed and approved or rejected.
- [ ] Approved applications can create student records.
- [ ] Approved applications cannot create duplicate students.
- [ ] Manual student registration is supported.
- [ ] Student and guardian relationships are supported.
- [ ] Student promotion and transfer preserve history.

### Staff and courses

- [ ] Staff can be registered independently of user accounts.
- [ ] Staff can be linked to user accounts.
- [ ] Courses are separate from course offerings.
- [ ] Course offerings can cover multiple academic groups.
- [ ] Teacher assignment is independent of staff registration.
- [ ] Teacher assignment is independent of student enrolment.

### Teacher assignment

- [ ] One active primary teacher is enforced per operational offering.
- [ ] Assignment approval is configurable per institution.
- [ ] Teacher replacement preserves history.
- [ ] Concurrent operations cannot create multiple active primary assignments.

### Student course enrolment

- [ ] Student enrolment is a separate workflow.
- [ ] Students enrol into offering groups.
- [ ] Enrolment approval is configurable per institution.
- [ ] Students cannot have two active enrolments in different groups of the same offering.
- [ ] Group transfers preserve history.

### Shared services

- [ ] Documents are access-controlled.
- [ ] Notifications use configurable providers.
- [ ] Notifications are processed asynchronously.
- [ ] Important operations are audited.
- [ ] Background tasks preserve tenant context.

---

# 32. FINAL ARCHITECTURAL DECISIONS AND NON-NEGOTIABLE RULES

The following decisions are authoritative for EduSphere development.

1. EduSphere is a multi-tenant SaaS platform using a shared database.
2. The initial architecture is a modular monolith.
3. The frontend uses React JavaScript and Vite, not TypeScript/TSX.
4. The backend uses FastAPI, SQLAlchemy and Alembic.
5. The production database is PostgreSQL; SQLite may be used for compatible development and testing scenarios.
6. All primary keys use integer IDs.
7. Primary, Secondary, Technical/Vocational and Higher Education are supported from the initial release.
8. Academic structures must be configurable rather than hardcoded.
9. All modules and features must support platform-wide and institution-specific configuration.
10. Platform restrictions take precedence over institution configuration.
11. Module activation is separate from permission assignment.
12. Module access is separate from CRUD/action permissions.
13. Backend authorization is mandatory, with default-deny behavior.
14. Staff records are independent of user accounts.
15. Student registration is independent of admission application submission.
16. Admission approval must precede admission-based student creation.
17. Academic placement is separate from student registration.
18. Courses are separate from course offerings.
19. One course offering may cover multiple academic groups.
20. Teacher assignment is separate from staff registration and course creation.
21. Every operational course offering must have exactly one active primary teacher.
22. Teacher assignment approval is configurable per institution.
23. Student course enrolment is a separate workflow.
24. Students enrol into course offering groups.
25. Student course enrolment approval is configurable per institution.
26. Student transfers and teacher replacements must preserve history.
27. Tenant-safe database relationships must prevent cross-institution references.
28. Disabling modules or features must not delete their existing records.
29. Notifications and background events must use reliable asynchronous processing.
30. Critical operations must be auditable and transactionally consistent.

---

# 33. FINAL PRODUCT DEFINITION

EduSphere shall be developed as a configurable educational management platform, not as four separate school management applications.

The platform must provide a common foundation for institutions while allowing each institution to configure its academic structure, enabled modules, features, roles, permissions and operational workflows.

The core academic delivery model is:

**Academic Structure → Student Placement → Course Catalogue → Course Offering → Offering Groups → Teacher Assignment → Student Course Enrolment → Teaching and Assessment → Results and Progression.**

These processes are connected through well-defined relationships but remain independently managed.

The platform configuration model is:

**Platform Capability Registry → Platform Availability and Restrictions → Institution Module and Feature Configuration → Role Permissions → User Access → Record-Level Authorization.**

This ensures that EduSphere can evolve into a comprehensive education management ecosystem while maintaining consistent data integrity, tenant isolation, extensibility and centralized governance.

**This document is the consolidated master SRS and is the baseline specification for subsequent system design, database implementation, API development, frontend development, testing and deployment.**


# **EduSphere – University Academic Management Workflow**

For EduSphere, I recommend designing this as an integrated **University Academic Management Module** that connects course registration, assignment management, assessment, marks management, academic results and report generation.

Since course management is already implemented, we should build on the existing course structure rather than duplicate it.

The important distinction is that the university academic workflow should cover the entire student academic lifecycle, from registering for a course to receiving a final academic result.

## **1. Overall academic workflow**

## **University academic lifecycle**

1. **Course registration**

   Students register for available course offerings for a particular semester. Registration may require academic or administrative approval.
2. **Course enrolment validation**

   The system validates prerequisites, course eligibility, credit limits and registration status.
3. **Lecturer assignment**

   Approved lecturers are assigned to course offerings and their associated classes or streams.
4. **Assignment management**

   Lecturers create assignments, publish instructions, set deadlines and attach learning materials.
5. **Student assignment submission**

   Students view assignments, work on them, upload their answers and submit before the deadline.
6. **Assessment and marking**

   Lecturers review submissions, grade assignments, provide feedback and record marks.
7. **Examination management**

   Examination scores and other assessment components are captured and validated.
8. **Academic result computation**

   The system calculates continuous assessment, examination totals, grades, GPA and semester results according to institutional rules.
9. **Result approval and publication**

   Authorized academic officers review and approve results before students can access them.
10. **Academic reports**

    Generate student result slips, semester transcripts, course performance reports and cumulative academic records.

## **2. Course registration and student enrolment**

This is the entry point into the academic delivery process.

A student should not automatically become enrolled in every course simply because the institution has created a course or course offering.

**Recommended workflow:**

1. Academic administrator creates course offerings for an academic year and semester.
2. Offerings are associated with programmes, levels and eligible classes/streams.
3. Student views available courses based on programme and academic level.
4. Student selects courses and submits a registration request.
5. System validates:
   - Course prerequisites.
   - Maximum and minimum credit load.
   - Duplicate registration.
   - Course availability.
   - Academic eligibility.
6. Registration is approved or rejected according to institutional configuration.
7. Approved courses become part of the student's academic enrolment.
8. The student gains access to the course materials, assignments, assessments and other academic activities.

**Important:** Student enrolment and lecturer assignment must remain independent workflows.

A course offering can exist without an assigned lecturer, and a lecturer can be assigned without students having completed enrolment.

## **3. Assignment management**

[Assignments & Submissions - NimbusLearn Docs](https://images.openai.com/static-rsc-4/OWsROhKj-vpdP_vqKhqXTH7NCGrv-I7hF0GA_M9swl5zoNN96EwfGuO5qTbUZTPnY3hrik4tlwYExXVS5k2zCAFkPEctZf7BLralRO8zF1fL0SPplD6t7Y6Gq6WjpEkZaeUTP7OPGPhEYffNY4KVLUdI1hTWXMZ8OsCYxmPjuRw?purpose=inline)

[ALMS - Basic Student User Manual (English)](https://images.openai.com/static-rsc-4/7CFtSJmP0G9xLaABuPyb4-0kOkuwy2ZqSkb8W5KMcPP3uud3Ev4DYr_3pUF1ujncyNCh4zw7PGvqm40Vf8XG3vB5kHxSEOurYwo3ajTWnWK0ttaaUkAp3bubjRiTdj0n-g5euLf5fFtV1LB8quxZcvEETtuQv-GMjL_4F1nH5LE?purpose=inline)

[Assignment | marking - Guides for Online Learning Tools at University of York, UK](https://images.openai.com/static-rsc-4/kWV5HMEe7uQNAdWRcOQaphzn6g7QjCHiFbS1Y3A05akr9N0q-DOfEO0FViN7EMBvb0N_Vzj8gPm7-G4DANNAGQuCdaGl3OJQiopmsrA26FJr1bAEnkpbuIOE66wxGA_vv8SXtwIUY9s_TATCzCKmNDnCr3MKCVjgMEW1nTsTC6Q?purpose=inline)

9

This module should support the complete assignment lifecycle, from creation by the lecturer to submission, grading and feedback.

### **3.1 Lecturer assignment creation**

An authorized lecturer should be able to create assignments under an assigned course offering.

Each assignment should contain:

| Field                     | Description                             |
| ------------------------- | --------------------------------------- |
| Assignment title          | Name of the assignment                  |
| Course offering           | Associated course offering              |
| Description               | Instructions and requirements           |
| Assignment type           | Individual, group or practical          |
| Maximum marks             | Total obtainable marks                  |
| Publication date          | Date students can view it               |
| Submission deadline       | Final submission date and time          |
| Allowed submission format | PDF, DOCX, XLSX, ZIP, images, etc.      |
| Submission method         | File upload, text response or both      |
| Attachments               | Supporting documents                    |
| Late submission           | Whether late submissions are permitted  |
| Resubmission              | Whether students can submit corrections |
| Grading rubric            | Optional marking criteria               |
| Visibility                | Draft, published or archived            |

The lecturer should be able to save an assignment as a draft before publishing it.

### **3.2 Assignment approval**

Assignment publication should respect institutional configuration.

For example:

- Institution A: Lecturers can publish assignments directly.
- Institution B: Head of Department must approve assignments.
- Institution C: Faculty administrator must approve assignments.

The approval workflow should be configurable without changing the underlying application code.

### **3.3 Student assignment access**

Once published, the assignment becomes available to students enrolled in the relevant course offering.

Students should be able to:

- View assignment instructions.
- Download attached resources.
- See the maximum obtainable marks.
- View the submission deadline.
- Save their work as a draft.
- Upload files.
- Submit their work.
- View submission confirmation.
- Track submission and grading status.
- View lecturer feedback and awarded marks when released.

Students must not see assignments belonging to courses for which they are not enrolled.

### **3.4 Assignment submission lifecycle**

## **Assignment lifecycle**

**DRAFT**

Lecturer prepares assignment

**PUBLISHED**

Assignment becomes visible to enrolled students

**IN PROGRESS**

Student views instructions and works on submission

**SUBMITTED**

Submission is recorded with timestamp and version

**UNDER REVIEW**

Lecturer evaluates the submitted work

**GRADED**

Marks and feedback are recorded

Additional submission states should include:

- Not submitted.
- Submitted late.
- Returned for correction.
- Resubmitted.
- Rejected.
- Missing submission.

**Important technical requirement:** Every submission should preserve its submission timestamp, version number, original file and submission history. A subsequent submission must not silently overwrite an earlier submission.

### **3.5 Lecturer assignment marking**

Lecturers should have a marking dashboard showing:

- Total students enrolled.
- Number of submissions received.
- Number of pending submissions.
- Number of late submissions.
- Number of assignments marked.
- Number awaiting publication of results.

The lecturer opens a submission, reviews the student's work, awards marks and provides feedback.

The marking interface should support:

1. Direct score entry.
2. Rubric-based marking.
3. Written feedback.
4. Attachment of annotated documents.
5. Save as draft.
6. Submit marks for approval, where required.
7. Release marks to students.

The system must validate that the awarded mark does not exceed the assignment's maximum mark.

## **4. Assessment and examination management**

Assignments should be part of a broader assessment structure.

A university course should support multiple assessment components.

For example:

## **Example: Continuous assessment and examination**

Illustrative grading configuration for a course

**Assignments**\
**10%**

**Class tests / quizzes**\
**20%**

**Mid-semester examination**\
**20%**

**Final examination**\
**50%**

**Total**

# **100%**

These percentages are examples, not fixed platform rules.

The institution should be able to configure its own assessment components, weights, grading scales and calculation rules.

### **4.1 Assessment types**

The system should support:

- Assignments.
- Quizzes.
- Class tests.
- Practical assessments.
- Laboratory assessments.
- Presentations.
- Projects.
- Mid-semester examinations.
- Final examinations.
- Other institution-defined assessments.

Each assessment should be associated with a course offering and an academic period.

### **4.2 Examination management**

The examination module should support:

- Examination creation and scheduling.
- Examination type and duration.
- Course and eligible student selection.
- Examination venue and timetable.
- Examination attendance.
- Marks entry.
- Absence recording.
- Special examination status.
- Marks verification and approval.

Examination marks may be entered individually or through a bulk-entry interface.

An absent student should not automatically receive zero without considering the institution's configured examination and absence policies. The system should distinguish absent, excused, withheld and actual zero marks.

## **5. Marks management**

This is one of the most important modules because it connects individual assessments to the final academic result.

I recommend keeping raw assessment scores separate from calculated academic results.

### **5.1 Marks entry**

Lecturers should access marks entry based on their assigned course offerings.

For example:

| Student   | Assignment /10 | Test /20 | Exam /70 |
| --------- | -------------- | -------- | -------- |
| Student A | 8              | 15       | 55       |
| Student B | 7              | 12       | 48       |
| Student C | 9              | 18       | 60       |

The marks interface should provide:

- Individual marks entry.
- Bulk marks entry.
- Excel/CSV import.
- Marks validation.
- Draft saving.
- Marks submission for approval.
- Marks correction requests.
- Marks audit history.

### **5.2 Automatic result computation**

Using the example above:

| Student   | Assignment | Test | Exam | Final mark |
| --------- | ---------- | ---- | ---- | ---------- |
| Student A | 8          | 15   | 55   | 78/100     |
| Student B | 7          | 12   | 48   | 67/100     |
| Student C | 9          | 18   | 60   | 87/100     |

The platform calculates the final score according to the assessment weights.

The system should also support:

- Configurable grading scales.
- Letter grades.
- Grade points.
- GPA computation.
- CGPA computation.
- Pass/fail rules.
- Minimum examination requirements.
- Carry-over courses.
- Supplementary examinations.
- Repeated courses.
- Exemptions and waivers.

Grading policies must be configurable at the institutional level, with the ability to define programme-specific rules where necessary.

## **6. Academic results management**

After all assessment marks have been entered, validated and approved, the system should generate the academic results.

There are three levels of results:

### **6.1 Course-level results**

This represents the student's performance in an individual course.

A course result should contain:

- Student information.
- Course code and course title.
- Academic year.
- Semester.
- Credit units.
- Continuous assessment score.
- Examination score.
- Total score.
- Letter grade.
- Grade point.
- Result status.

Example:

| Course               | Credits | Score | Grade | Grade point |
| -------------------- | ------- | ----- | ----- | ----------- |
| Database Systems     | 3       | 78    | B     | 3.0         |
| Software Engineering | 4       | 87    | A     | 4.0         |
| Computer Networks    | 3       | 67    | C     | 2.0         |

The grades and grade points above are illustrative.

### **6.2 Semester results**

The semester result aggregates all approved course results for a student.

It should contain:

- Registered courses.
- Completed courses.
- Passed courses.
- Failed courses.
- Credits registered.
- Credits earned.
- Total grade points.
- Semester GPA.
- Academic standing.

For GPA calculation, the institution must configure its credit-weighted formula. A common model is:

\\[ GPA = \frac{\sum (GradePoint_i \times Credit_i)} {\sum Credit_i} \\]

The system must not assume that every university uses the same grading or GPA rules.

### **6.3 Cumulative academic results**

The system should maintain the student's academic history across semesters and academic years.

It should calculate:

- Cumulative GPA (CGPA).
- Total credits attempted.
- Total credits earned.
- Outstanding courses.
- Failed courses.
- Repeated courses.
- Academic progression.
- Graduation eligibility.

This is particularly important for students moving from one academic level to another.

## **7. Result verification, approval and publication**

Marks entered by lecturers should not automatically become official university results.

I recommend a configurable approval workflow.

## **Result approval workflow**

1. **Lecturer submits marks**

   Lecturer completes assessment and examination marks for the course offering.
2. **Head of Department verification**

   Reviews scores, missing marks, abnormal distributions and grading accuracy.
3. **Faculty / Examination Officer review**

   Checks course results and verifies compliance with institutional assessment policies.
4. **Academic Board / Senate approval**

   Where required, the appropriate academic authority approves official results.
5. **Results publication**

   Approved results are made visible to eligible students.
6. **Archiving**

   Official results are preserved as part of the student's permanent academic record.

The approval chain should be configurable because not every university uses the same organizational structure.

### **Result lifecycle**

I recommend these states:

`DRAFT → SUBMITTED → UNDER_REVIEW → APPROVED → PUBLISHED → ARCHIVED`

Additional states:

- REJECTED.
- RETURNED_FOR_CORRECTION.
- WITHHELD.
- REOPENED.

**Critical rule:** Once results have been approved or published, changes must require an authorized correction process. The original mark, revised mark, reason, author and approval history must be retained.

## **8. Academic report generation**

This should be a dedicated reporting component rather than simply exporting marks from a spreadsheet.

[BRUNO FUGA ADV](https://images.openai.com/static-rsc-4/Y1s7VxDwuPnYx5n6PAjqxFwr2sc0cY07X4DuJlHx1OsaFrAAT4bor8rc_0pC50tS0ME6T5XvA6nUPzNkSpSFobLYZQxlfRH7sBO17o9PkVQk4IZc7F6DJhkQGTytniYPyVYHOptrnr3weuGsKhVkdt53Y7U5VxAZSn4TUT_5kdg?purpose=inline)

[Unsupported client – Canva](https://images.openai.com/static-rsc-4/dO0Kfxmke6HKBQh8kqeFx_nHAsolf0tVMrA_jalesWey-FOkCjtqHCxoDtfeQUUU-lZB6ofIY3FSmT_vk0bHtgWD5OHdrnmQz0JL0vMjc8g_9wGhu5tpA9ZqgT6MnlTWr5AOwour54Buz4gtsBouHrVHEZYmtza3Y7veDcrt7fQ?purpose=inline)

[BRUNO FUGA ADV](https://images.openai.com/static-rsc-4/MeMcphSmJLp95GpB7BJrU6LgzLTeAWgwr3r3KV7RPQRKQORec9NjHOqV2nRzl9Q_Rb-Xd5AD0NPwVxOrlZdF011VinmNv8_RUNofL1UMaMCS274taZ2wXDCQKoBPDKK8PCwx0q3ZDJQllpaWqc5yyo09Be3G2C6n4IRtaVqcI2c?purpose=inline)

6

### **8.1 Student reports**

| Report                        | Description                                   |
| ----------------------------- | --------------------------------------------- |
| Course result slip            | Individual course performance                 |
| Semester result slip          | All course results for one semester           |
| Academic transcript           | Complete academic history                     |
| Cumulative GPA report         | Academic performance across semesters         |
| Academic progression report   | Promotion, carry-over and progression status  |
| Graduation eligibility report | Whether graduation requirements are satisfied |

### **8.2 Lecturer reports**

- Course class list.
- Assignment submission report.
- Assignment performance report.
- Marks entry completion report.
- Course result sheet.
- Student performance analysis.
- Grade distribution.

### **8.3 Department and faculty reports**

- Course performance statistics.
- Semester grade distribution.
- Pass/fail analysis.
- Students with outstanding results.
- Students with carry-over courses.
- Lecturer assessment completion.
- Course-level performance comparison.
- Academic progression statistics.

### **8.4 University administration reports**

- Total registered students.
- Students registered per programme.
- Course enrolment statistics.
- Semester examination performance.
- Faculty performance.
- Department performance.
- Graduation eligibility.
- Academic history and transcripts.

### **8.5 Report approval lifecycle**

Generated reports should follow a controlled lifecycle:

`DRAFT → GENERATED → REVIEWED → APPROVED → PUBLISHED → ARCHIVED`

Reports should support PDF generation, printing and controlled downloads.

Student result slips should only be generated from approved and published results unless an authorized draft or provisional report is explicitly requested.

## **9. User roles and responsibilities**

The academic management module should have clearly separated permissions.

| Role                    | Responsibilities                                                                            |
| ----------------------- | ------------------------------------------------------------------------------------------- |
| Student                 | Register for courses, view assignments, submit work, view released marks and results        |
| Lecturer                | Manage assigned course assignments, mark submissions, enter examination marks               |
| Course Coordinator      | Coordinate assessment and course result submission                                          |
| Head of Department      | Verify assignments, marks and course results                                                |
| Faculty Dean            | Review faculty-level academic performance and results                                       |
| Examination Officer     | Coordinate examinations, validate marks and manage result processing                        |
| Registrar               | Manage academic records, transcripts and approved academic reports                          |
| Academic Board / Senate | Approve results according to institutional policy                                           |
| Tenant Administrator    | Configure academic workflows, permissions and institutional settings                        |
| Platform Administrator  | Manage platform-level configuration without automatically accessing tenant academic records |

The RBAC model should remain granular.

For example, permission to enter marks must be different from permission to approve marks. Similarly, the ability to generate a transcript must be different from the ability to publish an official transcript.

## **10. Recommended data structure**

The following is a conceptual data model that builds on the existing course management structure.

| Entity                  | Purpose                                              |
| ----------------------- | ---------------------------------------------------- |
| AcademicYear            | Academic calendar                                    |
| AcademicTerm            | Semester or academic period                          |
| Programme               | Degree or academic programme                         |
| Course                  | Existing course catalogue                            |
| CourseOffering          | Course offered during a particular academic period   |
| TeacherAssignment       | Lecturer assigned to course offering                 |
| StudentCourseEnrollment | Student registration for a course offering           |
| Assignment              | Assignment information                               |
| AssignmentAttachment    | Supporting assignment files                          |
| AssignmentSubmission    | Student submission                                   |
| SubmissionVersion       | Submission version history                           |
| Assessment              | Assignment, test, practical or examination component |
| AssessmentRubric        | Marking criteria                                     |
| AssessmentScore         | Individual student assessment score                  |
| Examination             | Examination details                                  |
| ExaminationAttendance   | Student examination attendance                       |
| GradeScale              | Institutional grading configuration                  |
| CourseResult            | Final result for an individual course                |
| SemesterResult          | Student semester result                              |
| AcademicRecord          | Longitudinal academic history                        |
| ResultApproval          | Approval and verification history                    |
| AcademicReport          | Generated academic reports                           |
| ResultCorrection        | Authorized mark and result corrections               |

Every tenant-owned record must be scoped to its institution. Academic records must also retain their relevant academic year, term and course offering associations.

## **11. Important business rules and safeguards**

These rules should be part of the SRS because they prevent inconsistencies in academic records.

1. A student can only submit assignments for a course in which they are actively enrolled.
2. A lecturer can only manage assessments and marks for authorized course offerings.
3. One course offering may cover multiple classes or streams, consistent with the existing offering structure.
4. An offering may remain unassigned until a lecturer is assigned.
5. Assignment publication and approval must follow institution-specific configuration.
6. Assessment weights must add up to the configured total, normally 100%.
7. Marks must be validated against maximum obtainable scores.
8. Missing marks must be distinguishable from zero marks.
9. Published marks and results must have an audit trail.
10. Students cannot modify submitted assignments unless resubmission is permitted.
11. Results must not be published before the required approval process is completed.
12. Course registration, enrolment, assessment, grading and result publication must remain separate but interconnected workflows.
13. Historical academic results must remain accessible even when a student changes programme, level or academic year.
14. GPA, grading and academic progression calculations must follow institution-configured rules.

## **12. Complete integrated workflow**

Here is how I would connect all the components into one academic process.

## **EduSphere university academic operations**

**ACADEMIC CONFIGURATION**

Academic year · Semester · Programme · Level · Grading policies

**Course management**

Course catalogue and offerings

**Staff management**

Lecturer assignment and approval

**STUDENT COURSE ENROLMENT**

Course selection · Validation · Approval

**ACADEMIC DELIVERY**

Lectures · Learning materials · Attendance · Assignments

**Assignment management**

Creation · Submission · Marking · Feedback

**Examination management**

Scheduling · Attendance · Marks entry

**MARKS CONSOLIDATION**

Continuous assessment + Examination + Validation

**RESULT COMPUTATION**

Final scores · Grades · GPA · CGPA · Progression

**ACADEMIC VERIFICATION AND APPROVAL**

Department · Faculty · Examination Office · Senate

**OFFICIAL ACADEMIC RECORDS**

Published results · Transcripts · Semester reports · Graduation records

## **13. My architectural recommendation**

I would implement this as interconnected modules rather than one large academic management component.

| Module                | Main responsibility                                   |
| --------------------- | ----------------------------------------------------- |
| Course Registration   | Student course selection and enrolment                |
| Lecturer Assignment   | Allocation of lecturers to course offerings           |
| Assignment Management | Assignment creation, distribution and submission      |
| Assessment Management | Tests, quizzes, practicals and examination components |
| Marks Management      | Score entry, validation and approval                  |
| Grading Engine        | Grades, GPA, CGPA and result calculations             |
| Academic Results      | Semester and cumulative results                       |
| Result Approval       | Verification and official publication                 |
| Academic Reporting    | Transcripts, result slips and institutional reports   |

This preserves the existing Course → Course Offering → Teacher Assignment → Student Course Enrolment architecture, while extending it into assessment, grading and reporting.&#x20;

**One particularly important architectural decision:** The Grading Engine should be independent of the Marks Management module. Marks Management captures and validates scores; the Grading Engine calculates results using institutional policies. This makes it possible to change grading policies without rewriting assignment or examination functionality.

### **Recommended implementation order**

1. Student course registration and enrolment.
2. Lecturer assignment integration.
3. Assignment creation and publication.
4. Student submission and submission history.
5. Assignment marking and feedback.
6. Assessment configuration.
7. Examination and marks management.
8. Grading and GPA computation.
9. Result verification and approval.
10. Transcript and academic report generation.

This gives EduSphere a complete higher-education academic lifecycle rather than just a course and marks management system.

The next useful step is to merge these requirements into the master EduSphere SRS as a formal Higher Education Academic Management specification, including functional requirements, workflows, permissions, entities, API requirements and acceptance criteria.

🎓Continue EduSphere academic SRSTap to set up

Absolutely. EduSphere should use a **unified Academic Management Engine** that supports both secondary schools and universities, with institution-specific academic features enabled or disabled through configuration.

I recommend making this a platform-level capability configuration rather than developing separate academic management systems for each institution type.

# **1. Unified academic management architecture**

## **EduSphere Academic Management Engine**

**CORE ACADEMIC ENGINE**

Shared academic processing, assessment, grading and reporting

Secondary

**Secondary School**

- Classes and streams
- Subject registration
- Teacher assignment
- Homework
- Continuous assessment
- Examinations
- Report cards
- Promotion

Higher Education

**University**

- Programmes and levels
- Course registration
- Lecturer assignment
- Assignments
- Continuous assessment
- Examinations
- GPA / CGPA
- Transcripts

**SHARED SERVICES**

Marks engine · Grading engine · Approval workflows · Academic reports · Audit trail · Notifications

The distinction is in the academic structure and institutional policies, not in duplicated functionality.

# **2. Configurable academic features**

Every institution should have an Academic Configuration section.

The tenant administrator should be able to activate or deactivate individual capabilities.

For example:

| Academic feature       | Secondary    | University   |
| ---------------------- | ------------ | ------------ |
| Class management       | On           | Optional     |
| Stream management      | On           | Optional     |
| Programme management   | Optional     | On           |
| Course registration    | Configurable | On           |
| Subject registration   | On           | Configurable |
| Lecturer assignment    | Off          | On           |
| Teacher assignment     | On           | Optional     |
| Assignment management  | On           | On           |
| Assignment submission  | On           | On           |
| Continuous assessment  | On           | On           |
| Examination management | On           | On           |
| Marks management       | On           | On           |
| GPA / CGPA             | Off          | On           |
| Term report cards      | On           | Configurable |
| Semester transcripts   | Off          | On           |
| Academic progression   | On           | On           |
| Graduation eligibility | Configurable | On           |

These are suggested defaults, not hard-coded restrictions.

# **3. Proposed configuration UI**

[System Configuration ui :: Behance](https://images.openai.com/static-rsc-4/ILBa5Zej87vocR4dipM4NCjWWdTSjzHL-J2s8sMinAMh8Zz_E-9lWdF1KhtetYvRK-UnyLkI0RW4BTwEVVbAVA2ryHzaNopYKh21x2lCRXnmsL-cue-EHouOdytasWz5AE-u5PA6GLvGbavcQkVhsSyENPdLLZ79-uUmg3xtZWM?purpose=inline)

[behance.net](https://www.behance.net/gallery/244732223/System-Configuration-ui?utm_source=chatgpt.com)

The tenant administrator should have a screen similar to this:

**Academic feature configuration**

Illustrative preview

Institution type: Secondary school · Changes shown locally in this preview

**Academic structure**

Class management

Enabled

Stream management

Enabled

Programme management

Disabled

Course registration

Disabled

Subject registration

Enabled

**Academic delivery**

Teacher / lecturer assignment

Enabled

Assignment management

Enabled

Student assignment submission

Enabled

Learning materials

Enabled

Attendance management

Enabled

**Assessment and grading**

Continuous assessment

Enabled

Examination management

Enabled

Marks management

Enabled

Configurable grading engine

Enabled

GPA / CGPA computation

Disabled

**Results and reporting**

Result approval workflow

Enabled

Term report cards

Enabled

Semester transcripts

Disabled

Academic progression

Enabled

Graduation eligibility

Disabled

15 of 20 features enabled

Save configuration

# **4. Important architectural rules**

I recommend the following requirements for implementation.

**A. Institution-level configuration**

Each tenant must have its own feature configuration.

For example:

- Secondary School A enables assignment submission.
- Secondary School B disables online assignment submission.
- University A enables GPA and CGPA.
- University B uses a different grading and result calculation policy.

**B. Feature dependencies**

Some features depend on others.

| Feature                | Dependency                               |
| ---------------------- | ---------------------------------------- |
| Assignment submission  | Assignment management                    |
| Assignment marking     | Assignment management + marks management |
| GPA computation        | Marks management + grading engine        |
| Semester transcripts   | Academic results                         |
| Result publication     | Result approval                          |
| Graduation eligibility | Academic progression + academic records  |

The system should prevent disabling a required dependency while dependent features remain active, or guide the administrator through the necessary changes.

**C. Disabling must not delete data**

If an institution disables assignment management:

- Existing assignments remain stored.
- Previous submissions remain accessible to authorized administrators.
- Historical marks are preserved.
- The feature is hidden or made read-only according to policy.
- Re-enabling the feature restores access to its existing records.

**D. Feature configuration versus permissions**

These must remain separate:

- Feature configuration determines whether a capability exists for the institution.
- RBAC determines which users can access and perform actions within that capability.

An enabled module does not automatically grant every user access.

# **5. SRS requirements to add**

I would introduce a dedicated section:

**Institution-Level Academic Feature Configuration**

| ID      | Requirement                                                                                                    |
| ------- | -------------------------------------------------------------------------------------------------------------- |
| ACF-001 | The system shall support a unified academic management engine for secondary and higher education institutions. |
| ACF-002 | The system shall allow each institution to enable or disable academic capabilities independently.              |
| ACF-003 | The system shall provide institution-type-based default configurations.                                        |
| ACF-004 | The system shall support custom academic feature configurations irrespective of institution type.              |
| ACF-005 | The system shall enforce feature dependencies.                                                                 |
| ACF-006 | Disabling a feature shall not delete its historical records.                                                   |
| ACF-007 | Re-enabling a feature shall restore access to existing records.                                                |
| ACF-008 | Feature configuration shall be tenant-isolated.                                                                |
| ACF-009 | Feature changes shall be audited with actor, timestamp and previous/new values.                                |
| ACF-010 | Feature availability and user permissions shall be evaluated independently.                                    |

## **6. One additional recommendation**

Do not make `institution_type` the condition that determines which code executes.

Instead, use:

- `institution_type` for initial defaults and academic terminology.
- `feature_configuration` for enabling/disabling functionality.
- `academic_policy_configuration` for grading, promotion, GPA and assessment rules.
- `RBAC` for user access control.

This is important because a secondary school might eventually introduce university-style course registration, while a higher education institution might use classes and streams.

**My recommendation:** Keep one shared academic engine, provide secondary and university presets, and let each institution customize its own academic capabilities. This will also make EduSphere easier to extend to primary and technical education without building another academic system.


# **EduSphere – Unified Feature Management and Hierarchical Role-Based Access Control (RBAC)**

I recommend making this a **core architectural capability of EduSphere**, not something implemented independently inside each module.

What you're describing is a centralized, hierarchical access-control system where:

1. The platform administrator controls which features exist and are available across the entire platform.
2. The platform administrator controls which features and permissions are available to each tenant.
3. The tenant administrator decides which enabled features are available to their institution's users.
4. Roles determine what users can do within those features.
5. Individual user permissions can further restrict or extend access within the limits established by higher-level administrators.

The most important principle is:

**Access to a module does not automatically grant permission to perform operations inside that module.**

Likewise, permission granted at a lower administrative level must never override a restriction imposed at a higher level.

I would call this architecture the **EduSphere Centralized Feature Management and Hierarchical Authorization Engine**.

# **1. The complete authorization hierarchy**

## **EduSphere access-control hierarchy**

**LEVEL 1 – PLATFORM ADMINISTRATOR**

Global feature availability · Platform restrictions · Permission ceilings

Establishes maximum allowed capabilities

**LEVEL 2 – TENANT CONFIGURATION**

Tenant feature activation · Tenant permission boundaries

Determines what the institution can use and delegate

**LEVEL 3 – TENANT ADMINISTRATOR**

Module access · Role creation · Permission assignment

Assigns permitted capabilities to institutional roles

**LEVEL 4 – ROLE AND USER AUTHORIZATION**

Bursar · Teacher · Student · Registrar · Lecturer

**LEVEL 5 – RESOURCE-LEVEL AUTHORIZATION**

Own records · Assigned classes · Assigned courses · Specific students

Every authorization decision must respect all applicable levels.

A user cannot gain a capability simply because a lower-level administrator grants it.

# **2. Centralized feature toggle management**

This must apply to every module, submodule and individual feature developed on EduSphere.

It should not be limited to academic management.

Examples include:

- Finance.
- Student management.
- Staff management.
- Admissions.
- Academic management.
- Course management.
- Assignment management.
- Examination management.
- Attendance.
- Library.
- Inventory.
- Human resources.
- Communication.
- Reporting.
- Parent portal.
- Student portal.
- Payment integrations.

## **2.1 Three levels of feature control**

**A. Platform-wide configuration**

Platform administrator

The platform administrator controls whether a module or feature is available across EduSphere.

Example: Disable the inventory module globally. No tenant can use it.

**B. Tenant-specific configuration**

Platform administrator / tenant policy

The platform administrator determines whether a tenant can use the feature. The tenant administrator can activate or deactivate it only when permitted by platform policy.

Example: Finance is available globally, but only School A and University B have it enabled.

**C. Role and user-level availability**

Tenant administrator

The tenant administrator decides which roles and individual users can access the enabled functionality.

Example: Finance is enabled for a school, but only the bursar, principal and authorized finance staff can access it.

## **2.2 Recommended global feature states**

I recommend three platform-level modes rather than a simple Boolean toggle.

| Platform mode | Behaviour                                                                                      |
| ------------- | ---------------------------------------------------------------------------------------------- |
| DISABLED      | Feature is unavailable to every tenant                                                         |
| AVAILABLE     | Feature is available for tenant-specific activation                                            |
| FORCED_ON     | Feature is enabled for every applicable tenant and cannot be disabled by tenant administrators |

The platform administrator should also be able to define the default state for newly created tenants.

For example:

| Feature                | Global mode | School A | University B |
| ---------------------- | ----------- | -------- | ------------ |
| Finance                | AVAILABLE   | On       | On           |
| Library                | AVAILABLE   | On       | Off          |
| GPA                    | AVAILABLE   | Off      | On           |
| Assignment management  | FORCED_ON   | On       | On           |
| Experimental AI module | DISABLED    | Off      | Off          |

This provides more control than ordinary feature flags.

## **2.3 Feature hierarchy**

Features should be organized hierarchically:

```
Platform
 ├── Finance Module
 │    ├── Fee Management
 │    │    ├── Fee Categories
 │    │    ├── Fee Structures
 │    │    └── Fee Collection
 │    ├── Transactions
 │    ├── Expenses
 │    ├── Financial Reports
 │    └── Payment Reconciliation
 │
 ├── Academic Module
 │    ├── Course Management
 │    ├── Course Registration
 │    ├── Assignment Management
 │    │    ├── Assignment Creation
 │    │    ├── Assignment Submission
 │    │    └── Assignment Marking
 │    ├── Examination Management
 │    ├── Marks Management
 │    └── Academic Reports
 │
 └── Student Management
      ├── Admissions
      ├── Student Records
      ├── Student Promotion
      └── Student Transfers
```

A parent feature being disabled must disable all its dependent children.

An administrator should not be able to activate Assignment Submission when Assignment Management itself is disabled.

# **3. RBAC: separate module access from CRUD permissions**

This is the most important part of your proposed permission architecture.

I recommend separating the following concepts:

| Permission category | Meaning                                                     |
| ------------------- | ----------------------------------------------------------- |
| Module access       | Can the user enter or access the module?                    |
| Read                | Can the user view records?                                  |
| Create              | Can the user create records?                                |
| Update              | Can the user modify existing records?                       |
| Delete              | Can the user delete records?                                |
| Other actions       | Can the user approve, publish, export, print, assign, etc.? |

These permissions must be independent.

## **3.1 Bursar example**

Suppose the Finance module is enabled for a tenant.

The platform administrator allows the tenant to use Finance but explicitly disables the `finance.delete` permission.

The tenant administrator creates a Bursar role.

**Bursar – Finance permissions**

Module enabled

**Module access**

**finance.access**

Granted

**Data operations**

**Read records**

finance.read

Granted

**Create records**

finance.create

Granted

**Update records**

finance.update

Denied

**Delete records**

finance.delete

Denied

Illustrative Bursar role configuration

The bursar can:

- Open the Finance module.
- View financial records.
- Register new fee collections.
- Create new financial transactions.

The bursar cannot:

- Modify an existing transaction.
- Delete a transaction.

This is exactly how the permission engine should behave.

**Important distinction:** `finance.access` does not imply `finance.read`, and `finance.read` does not imply `finance.update` or any other action.

## **3.2 Permission naming convention**

Use a consistent, extensible permission code convention:

```
module.submodule.action
```

Examples:

```
finance.access
finance.fees.read
finance.fees.create
finance.fees.update
finance.fees.delete
finance.expenses.approve

academic.access
academic.assignments.read
academic.assignments.create
academic.assignments.update
academic.assignments.delete
academic.assignments.publish
academic.submissions.read
academic.submissions.grade

students.access
students.records.read
students.records.create
students.records.update
students.records.delete

examinations.access
examinations.marks.read
examinations.marks.create
examinations.marks.update
examinations.results.approve
examinations.results.publish
```

This allows the permission engine to support CRUD and additional business actions without changing its architecture.

# **4. Platform administrator permission boundaries**

This is where your example becomes particularly important.

The platform administrator must be able to control not only whether a module is available, but also which individual actions a tenant is allowed to delegate.

Consider this scenario.

The platform administrator enables Finance for School A but restricts the available actions:

| Finance permission | Platform allows tenant? |
| ------------------ | ----------------------- |
| Access             | Yes                     |
| Read               | Yes                     |
| Create             | Yes                     |
| Update             | Yes                     |
| Delete             | No                      |
| Approve            | Yes                     |
| Export             | No                      |

The tenant administrator then creates the Bursar role.

The tenant administrator must only see the permissions that the platform has made available.

## **Tenant permission configuration**

Finance enabled

**Available permissions for tenant delegation**

**Access Finance**

finance.access

Available

**Read transactions**

finance.transactions.read

Available

**Create transactions**

finance.transactions.create

Available

**Update transactions**

finance.transactions.update

Available

**Delete transactions**

finance.transactions.delete

Restricted

**Approve transactions**

finance.transactions.approve

Available

**Export transactions**

finance.transactions.export

Restricted

Platform-defined permission ceiling. Restricted actions cannot be delegated by the tenant.

The tenant administrator may assign `finance.transactions.update` to the Bursar if desired, but cannot assign `finance.transactions.delete` or `finance.transactions.export`.

This restriction must apply everywhere:

- Role creation.
- Role editing.
- Individual user permission assignment.
- Frontend navigation and action buttons.
- Backend APIs.
- Bulk operations.
- Background jobs and integrations.

The frontend must not be the only place where this restriction is implemented.

**The backend must reject unauthorized requests even if someone manually constructs an API request.**

# **5. Tenant administrator and role management**

The tenant administrator should have the ability to create custom roles rather than relying exclusively on fixed system roles.

Suggested default roles:

| Role                       | Typical access                               |
| -------------------------- | -------------------------------------------- |
| Institution Administrator  | Institutional configuration                  |
| Principal / Head of School | School administration and academic oversight |
| Bursar                     | Finance                                      |
| Teacher                    | Assigned classes and academic activities     |
| Student                    | Own academic and personal records            |
| Parent / Guardian          | Linked children's records                    |
| Librarian                  | Library operations                           |
| Registrar                  | Student admissions and academic records      |
| Lecturer                   | Assigned courses and academic activities     |
| HOD                        | Departmental academic administration         |
| Examination Officer        | Examination and result management            |

These should be role templates, not rigid permissions.

A tenant administrator can:

1. Create a role.
2. Select the modules the role can access.
3. Select individual submodules.
4. Select permitted actions.
5. Assign the role to users.
6. Modify the role later.
7. Revoke the role.

## **5.1 Role assignment example**

## **Create role – Bursar**

Role name

Bursar

**Available modules**

Finance

Selected

Students

Not selected

Academic

Not selected

Reports

Selected

**Finance permissions**

Access module

Granted

Read

Granted

Create

Granted

Update

Not granted

Delete

Not granted

Approve

Not granted

Export

Not granted

Illustrative role setup. Actual selectable permissions are restricted by platform policy.

## **5.2 Users can have multiple roles**

A user may hold multiple roles within the same institution.

For example, a staff member could be:

- Teacher.
- Examination Officer.
- Department Coordinator.

Their effective permissions are derived from all their active roles, subject to the platform restrictions and individual overrides.

I recommend:

- Multiple role grants combine.
- An explicit user-level deny overrides a role grant.
- An explicit user-level grant can extend role permissions only where the platform and tenant allow it.
- No user-level override can bypass a disabled feature or platform restriction.

This allows administrators to manage permissions through reusable roles without losing the ability to handle special cases.

# **6. Apply RBAC to every module and every client**

The authorization engine must be centralized in EduSphere Core.

It should not be independently implemented in Finance, Academic Management, Library or other modules.

## **Centralized authorization architecture**

**EduSphere Core**

Feature Registry · Tenant Configuration · RBAC · Policy Engine · Audit

**Central Access Decision Engine**

Evaluates features, permissions, user roles, tenant and resource scope

**Backend**

API authorization and data protection

**Frontend**

Navigation, pages and action visibility

**Mobile clients**

Feature and permission-aware screens

**Background services**

Jobs, events and integrations

### **6.1 Frontend behaviour**

When a user logs in, the frontend should receive an authorization configuration from the backend.

For example:

```
{
  "tenant_id": "school_001",
  "modules": {
    "finance": {
      "enabled": true,
      "access": true,
      "permissions": {
        "read": true,
        "create": true,
        "update": false,
        "delete": false,
        "approve": false,
        "export": false
      }
    }
  }
}
```

This is an illustrative response structure.

The frontend uses the returned permissions to determine:

- Whether a module appears in the navigation.
- Whether a page can be opened.
- Whether a Create button is displayed.
- Whether an Edit button is displayed.
- Whether a Delete button is displayed.
- Whether approval actions are available.

For example:

```
if (permissions.finance?.access) {
  showFinanceModule();
}

if (permissions.finance?.create) {
  showCreateTransactionButton();
}

if (permissions.finance?.update) {
  showEditTransactionButton();
}
```

This logic should be reusable in your React frontend and any future Flutter mobile application.

### **6.2 Backend behaviour**

Every protected endpoint must use the same authorization engine.

For example:

```
@require_permission("finance.transactions.create")async def create_transaction(...):    ...
```

```
@require_permission("finance.transactions.update")async def update_transaction(...):    ...
```

```
@require_permission("finance.transactions.delete")async def delete_transaction(...):    ...
```

The authorization dependency should resolve:

1. Authenticated user.
2. Active tenant.
3. User's active roles.
4. Global feature status.
5. Tenant feature status.
6. Platform permission restrictions.
7. Tenant role and user permissions.
8. Resource-level access.
9. Requested operation.

If any required condition fails, access is denied.

Use HTTP 401 for unauthenticated requests and HTTP 403 for authenticated users without the required authorization.

# **7. Resource-level permissions**

There is another layer I strongly recommend: access to records within a module.

Having `academic.assignments.read` does not necessarily mean a teacher should see every assignment across the university.

For example:

| User     | Permission            | Data scope                   |
| -------- | --------------------- | ---------------------------- |
| Teacher  | Assignment read       | Assigned classes/courses     |
| Lecturer | Assignment read       | Assigned course offerings    |
| Student  | Assignment read       | Enrolled courses             |
| Bursar   | Finance read          | Authorized financial records |
| Parent   | Student records read  | Linked children only         |
| HOD      | Academic results read | Assigned department          |

Therefore, the final authorization decision must consider both the action and the resource being accessed.

For EduSphere, I recommend supporting these scopes:

- `TENANT`: All permitted records within an institution.
- `FACULTY`: Records within a faculty.
- `DEPARTMENT`: Records within a department.
- `CLASS`: Records within assigned classes.
- `COURSE`: Records within assigned course offerings.
- `SELF`: The user's own records.
- `LINKED`: Records linked to the user, such as their children.
- `ASSIGNED`: Records explicitly assigned to the user.

Scopes should be configurable per role and permission where appropriate.

# **8. Database architecture**

I recommend centralizing the following structures inside EduSphere Core.

| Table                          | Responsibility                                  |
| ------------------------------ | ----------------------------------------------- |
| `modules`                      | Registered platform modules                     |
| `features`                     | Modules, submodules and individual capabilities |
| `feature_dependencies`         | Dependencies between features                   |
| `platform_feature_policies`    | Global enablement and rollout modes             |
| `tenant_feature_configs`       | Tenant-specific feature states                  |
| `permissions`                  | Central permission catalogue                    |
| `platform_permission_policies` | Maximum actions available to tenants            |
| `tenant_permission_policies`   | Tenant-specific delegation restrictions         |
| `roles`                        | System and custom roles                         |
| `role_permissions`             | Permissions assigned to roles                   |
| `user_roles`                   | User-to-role assignments                        |
| `user_permission_overrides`    | Individual allow/deny overrides                 |
| `role_resource_scopes`         | Resource-level role restrictions                |
| `user_resource_scopes`         | Individual resource-level restrictions          |
| `authorization_audit_logs`     | Permission and access configuration changes     |

Every tenant-owned configuration must be tenant-scoped. Platform-level policies must remain protected from tenant modification.

### **Module registration**

Every module should register its capabilities through a module manifest.

For example:

```
module:
  code: finance
  name: Finance
  version: 1.0.0

features:
  - code: fee_management
    permissions:
      - access
      - read
      - create
      - update
      - delete

  - code: transactions
    permissions:
      - access
      - read
      - create
      - update
      - delete
      - approve
      - export

dependencies:
  - students

navigation:
  icon: wallet
  route: /finance
```

The module should register its own permissions and feature metadata, while EduSphere Core manages the policies and authorization decisions.

This makes the system extensible: a newly developed module can register its permissions without requiring the RBAC engine to be rewritten.

# **9. How the authorization engine makes its decision**

I recommend having one central authorization formula.

### **9.1 Feature availability**

A feature is available to a user only when:

\\[ F = G \land T \land D \land E \\]

Where:

- \\(G\\): Global feature policy permits availability.
- \\(T\\): Tenant configuration enables the feature.
- \\(D\\): Required parent features and dependencies are enabled.
- \\(E\\): Applicable subscription or entitlement permits the feature.

A platform-forced feature still requires the other applicable conditions, such as entitlement and dependencies, unless the platform explicitly configures otherwise.

### **9.2 Permission authorization**

\\[ P = F \land C \land R \land U \land S \\]

Where:

- \\(F\\): Feature is available.
- \\(C\\): Platform permits the requested action.
- \\(R\\): Tenant policy permits delegation of that action and the user's role grants it.
- \\(U\\): User-level overrides have been evaluated.
- \\(S\\): Resource-level scope permits the operation.

An explicit user-level deny overrides role grants.

**Default rule: DENY.**

If a permission has not explicitly been granted, the operation must be denied.

# **10. Configuration management interfaces**

I recommend two distinct configuration interfaces.

## **10.1 Platform administration – Global configuration**

The platform administrator should have:

- Module registry.
- Feature registry.
- Global feature switches.
- Tenant feature availability.
- Platform permission policies.
- Tenant permission ceilings.
- Feature dependency management.
- Feature rollout management.
- Tenant configuration overview.
- Authorization audit logs.

The platform administrator should be able to inspect a particular tenant and understand exactly which capabilities are enabled and which permissions the tenant can delegate.

## **10.2 Tenant administration – Institutional configuration**

The tenant administrator should have:

- Available modules.
- Enabled modules.
- Submodule configuration.
- Individual feature switches.
- Role management.
- Permission assignment.
- User-specific permission overrides.
- Resource-level access configuration.
- Permission audit history.

The tenant administrator should only see and configure capabilities permitted by the platform.

# **11. Configuration changes and synchronization**

This is particularly important because EduSphere will have different clients and interfaces.

When the platform administrator disables Finance globally:

1. The global feature registry changes.
2. The effective tenant configurations are recalculated.
3. Finance navigation disappears from tenant clients.
4. Finance APIs reject new operations.
5. Background jobs and integrations respect the disabled state.
6. Existing financial records remain preserved.
7. Audit records capture the configuration change.

The same applies when a tenant administrator disables a module or when a role's permissions are changed.

I recommend implementing:

- Backend-driven feature registry.
- Authorization configuration endpoint.
- Permission and feature versioning.
- Cache invalidation on configuration changes.
- Client configuration refresh.
- Real-time synchronization where appropriate.
- Audit logging.

Do not rely on frontend hardcoding to determine which features are available.

The client should render its navigation and actions dynamically using the configuration returned by EduSphere Core.

# **12. Formal SRS requirements**

I would add the following as a new core section in the master EduSphere SRS.

| ID       | Requirement                                                                                         |
| -------- | --------------------------------------------------------------------------------------------------- |
| FMS-001  | The platform shall provide centralized feature management for all registered modules and features.  |
| FMS-002  | Platform administrators shall enable or disable features globally.                                  |
| FMS-003  | Platform administrators shall control feature availability per tenant.                              |
| FMS-004  | Tenant administrators shall configure tenant features within platform-defined boundaries.           |
| FMS-005  | The platform shall support DISABLED, AVAILABLE and FORCED_ON global feature modes.                  |
| FMS-006  | Parent feature restrictions shall cascade to dependent features.                                    |
| FMS-007  | Disabling features shall not delete historical data.                                                |
| FMS-008  | All registered modules shall expose their features and permissions through a standardized registry. |
| RBAC-001 | The platform shall implement a centralized authorization engine.                                    |
| RBAC-002 | Module access shall be independent of CRUD permissions.                                             |
| RBAC-003 | The permission engine shall support custom actions beyond CRUD.                                     |
| RBAC-004 | Platform administrators shall define maximum permissions available to tenants.                      |
| RBAC-005 | Tenant administrators shall assign only permissions allowed by platform policies.                   |
| RBAC-006 | The platform shall support custom roles.                                                            |
| RBAC-007 | Users shall support multiple role assignments.                                                      |
| RBAC-008 | Individual user permission overrides shall be supported.                                            |
| RBAC-009 | Explicit user-level denials shall override role grants.                                             |
| RBAC-010 | The system shall implement default-deny authorization.                                              |
| RBAC-011 | Resource-level access restrictions shall be supported.                                              |
| RBAC-012 | Backend APIs shall enforce authorization independently of frontend visibility.                      |
| RBAC-013 | All authorization configurations and changes shall be auditable.                                    |
| RBAC-014 | The same authorization engine shall serve web, mobile, APIs and background services.                |
| RBAC-015 | Tenant boundaries shall be enforced for all tenant-owned resources.                                 |
| RBAC-016 | Permission changes shall invalidate affected authorization caches and configurations.               |

# **13. Mandatory acceptance scenarios**

These scenarios should become automated integration and security tests.

| Scenario                                                   | Expected outcome                                                            |
| ---------------------------------------------------------- | --------------------------------------------------------------------------- |
| Platform disables Finance                                  | Finance unavailable to all tenants                                          |
| Platform enables Finance                                   | Tenants can activate it according to policy                                 |
| Tenant disables Finance                                    | Finance unavailable to that tenant                                          |
| Tenant enables Finance                                     | Only authorized users can access it                                         |
| Bursar receives Finance access and read/create             | Can view and create transactions                                            |
| Bursar attempts to update                                  | Denied                                                                      |
| Bursar attempts to delete                                  | Denied                                                                      |
| Platform blocks Finance delete                             | Tenant cannot grant delete to any role                                      |
| Tenant admin attempts to grant blocked permission          | Rejected by backend                                                         |
| Student attempts to view another student's private records | Denied                                                                      |
| Teacher views an unassigned class                          | Denied                                                                      |
| Platform disables assignment management                    | Assignment functionality unavailable to all tenants                         |
| Tenant disables assignment management                      | Assignment functionality unavailable within that tenant                     |
| Feature is re-enabled                                      | Historical records become accessible again according to permissions         |
| User has two roles                                         | Allowed grants combine, subject to explicit denials and policy restrictions |

# **14. Final architectural decision for EduSphere**

I would establish these as mandatory architectural principles for all future development.

## **EduSphere Core – Mandatory architecture**

1. **Centralized Feature Registry**

   Every module, submodule and individual feature must be registered centrally and be configurable.
2. **Hierarchical Feature Control**

   Platform-wide configuration takes precedence over tenant-specific configuration.
3. **Centralized RBAC**

   All modules use the same authorization engine rather than implementing their own permission logic.
4. **Independent Access and CRUD Permissions**

   Module visibility, data reading, creation, updating and deletion are separate permissions.
5. **Permission Ceiling**

   Tenant administrators cannot grant permissions prohibited by the platform administrator.
6. **Granular Custom Actions**

   Support approval, publication, grading, export, printing, assignment, submission and other module-specific operations.
7. **Resource-Level Authorization**

   Permissions must respect classes, departments, courses, ownership and assigned records.
8. **Multi-Client Enforcement**

   The same rules apply to the web application, mobile applications, APIs and background services.
9. **Auditing and Historical Integrity**

   Permission changes, feature changes and sensitive operations must be traceable.

## **15. Recommended implementation ownership**

Given your existing EduSphere architecture with FastAPI, React, a multi-tenant shared database and centralized configuration, I would assign responsibilities as follows:

| Component                      | Ownership                                 |
| ------------------------------ | ----------------------------------------- |
| Authentication                 | EduSphere Core                            |
| Tenant resolution              | EduSphere Core                            |
| Module registry                | EduSphere Core                            |
| Feature management             | EduSphere Core                            |
| Permission catalogue           | EduSphere Core                            |
| RBAC engine                    | EduSphere Core                            |
| Access decision engine         | EduSphere Core                            |
| Audit logging                  | EduSphere Core                            |
| Finance business permissions   | Finance module registers them             |
| Academic business permissions  | Academic module registers them            |
| Student business permissions   | Student module registers them             |
| Frontend permission rendering  | Shared frontend authorization library     |
| Backend permission enforcement | Shared FastAPI authorization dependencies |

This preserves modular development while maintaining centralized control.

**One final architectural distinction:** Modules own their business operations and register their permissions, but they never own the authority to decide whether a tenant or user is allowed to use those operations. That authority belongs to EduSphere Core.

This also preserves the earlier decisions on module/submodule permissions, database-driven feature configuration, tenant isolation, resource scopes and client-side synchronization.&#x20;

My recommendation is to treat this entire design as a foundational, non-optional part of the EduSphere SRS. Every future module must comply with it before being considered complete.

🏗️Continue master EduSphere SRSTap to set up