# EDUSPHERE — STUDENT & PARENT DASHBOARD DESIGN SPECIFICATION

**Document Type:** UI/UX Design Specification  
**Product:** EduSphere School Management SaaS  
**Modules:** Student Portal and Parent Portal  
**Design Style:** Modern, clean, responsive, green-and-white  
**Primary Users:** Students and Parents/Guardians  
**Platform:** Web application — Desktop, Laptop, Tablet and Mobile

---

# 1. DESIGN OVERVIEW

The Student and Parent Portals are separate user-facing interfaces within EduSphere.

Both dashboards should follow the existing EduSphere dashboard design pattern:

- Green-and-white visual theme.
- Lemon-green and light-green accents.
- Modern sidebar navigation.
- Responsive dashboard layout.
- KPI summary cards.
- Tables and charts for structured information.
- Clear notification indicators.
- Consistent typography, spacing, icons and buttons.
- Role-specific navigation and permissions.

Although both portals share the same design system, their functionality and data access must remain separate.

## 1.1 General Design Principles

1. Each user must see only the features relevant to their role.
2. Students must only access their own academic and personal records.
3. Parents must only access records belonging to children linked to their accounts.
4. Parent accounts must support multiple children.
5. The interface must be easy to navigate, including for users with limited technical experience.
6. All important information should be accessible without unnecessary navigation.
7. Dashboard data must update according to the active academic year, term and school configuration.
8. The interface must support the school's configured language and education system.

---

# 2. STUDENT DASHBOARD

## 2.1 Purpose

The Student Dashboard provides students with a central place to monitor their academic progress, access learning materials, view assignments, check examination schedules, monitor attendance and receive school announcements.

The dashboard should help students understand their academic responsibilities and stay informed about school activities.

## 2.2 Student Sidebar Navigation

The sidebar should be organized into logical sections.

### A. My Workspace

- Dashboard
- My Profile
- My Notifications

### B. Academics

- My Subjects
- My Class Timetable
- Assignments
- Assessments & Examinations
- My Results
- Report Cards

### C. School Life

- My Attendance
- Announcements
- School Calendar
- School Events

### D. Learning Resources

- Study Materials
- Learning Resources
- Downloaded Materials

### E. Account & Support

- My Account Settings
- Help & Support
- Contact School
- Sign Out

The sidebar must support active menu highlighting, collapsible sections and mobile navigation.

---

# 3. STUDENT DASHBOARD HOME PAGE

The dashboard home page should provide an overview of the student's academic and school activities.

## 3.1 Header Section

Display:

- Welcome message: "Good morning, [Student Name]"
- Student profile picture or initials.
- Current academic year.
- Current term.
- Student class and section.
- Notification icon.
- Profile menu.

Example:

**Welcome back, John!**

Class: Form 5 Science  
Academic Year: 2026/2027  
Current Term: First Term

## 3.2 Student KPI Cards

Display the following summary cards.

| KPI | Description |
|---|---|
| Current Class | Student's current registered class |
| Attendance Rate | Attendance percentage for the selected period |
| Academic Average | Average score across applicable subjects |
| Pending Assignments | Number of assignments not yet submitted |
| Upcoming Examinations | Number of scheduled examinations |
| Subjects Registered | Number of subjects assigned to the student |

Each card should include a relevant icon, prominent value, short description and optional comparison with the previous period.

Example:

- Attendance: 94%
- Academic Average: 76.5%
- Pending Assignments: 3
- Upcoming Exams: 2
- Subjects: 9

These are sample display values. Actual values must come from the school's records.

## 3.3 Academic Performance Overview

Provide a visual representation of the student's academic performance.

### Components

- Performance trend chart.
- Subject-by-subject performance.
- Current term average.
- Previous term average.
- Highest-performing subject.
- Subject requiring improvement.

### Filters

- Academic Year
- Term
- Examination Type

The chart should allow students to understand how their performance changes across terms.

Example subject performance table:

| Subject | Score | Grade | Teacher |
|---|---:|---|---|
| Mathematics | 82 | A | Mr. John |
| English Language | 75 | B | Mrs. Mary |
| Biology | 78 | B | Mr. Peter |
| Physics | 69 | C | Mrs. Anne |
| Chemistry | 80 | A | Mr. David |

Students should only see their own published results.

## 3.4 Today's Timetable

Display the student's daily timetable.

| Time | Subject | Teacher | Room |
|---|---|---|---|
| 8:00 - 9:00 | Mathematics | Mr. John | Room 4 |
| 9:00 - 10:00 | English | Mrs. Mary | Room 2 |
| 10:00 - 10:30 | Break | - | - |
| 10:30 - 11:30 | Biology | Mr. Peter | Laboratory |
| 11:30 - 12:30 | Physics | Mrs. Anne | Room 6 |

Features:

- Highlight the current lesson.
- Display the next lesson.
- Show timetable for other days.
- Indicate timetable changes.
- Display room or venue information.

If no timetable is configured, show a friendly empty state.

## 3.5 Assignment Overview

Display assignments that require the student's attention.

| Assignment | Subject | Due Date | Status |
|---|---|---|---|
| Algebra Exercises | Mathematics | 12 Dec 2026 | Pending |
| Essay Writing | English | 14 Dec 2026 | Submitted |
| Biology Notes | Biology | 16 Dec 2026 | Pending |

Status indicators:

- Pending
- Submitted
- Overdue
- Reviewed
- Graded

Available actions:

- View Assignment
- Download Attachment
- Submit Assignment, if online submission is enabled
- View Teacher Feedback
- View Grade

The assignment submission functionality should support file uploads where enabled by the school.

## 3.6 Upcoming Examinations

Display upcoming examinations.

| Examination | Subject | Date | Time |
|---|---|---|---|
| First Term Test | Mathematics | 15 Dec 2026 | 8:00 AM |
| First Term Test | English | 17 Dec 2026 | 10:00 AM |
| First Term Test | Biology | 19 Dec 2026 | 8:00 AM |

Include:

- Examination name.
- Subject.
- Date.
- Start time.
- Venue.
- Examination instructions.

The dashboard should highlight examinations happening soon.

## 3.7 Attendance Summary

Display:

- Total school days.
- Days present.
- Days absent.
- Days late.
- Attendance percentage.

Example:

| Attendance Metric | Value |
|---|---:|
| Total School Days | 90 |
| Present | 85 |
| Absent | 3 |
| Late | 2 |
| Attendance Rate | 94.4% |

Include a visual attendance chart showing attendance trends over time.

Students must not be allowed to modify their attendance records.

## 3.8 Recent Announcements

Display recent announcements from:

- School administration.
- Principal.
- Class teachers.
- Subject teachers.
- Other authorised school personnel.

Each announcement should display:

- Title.
- Message preview.
- Author.
- Publication date.
- Priority.
- Attachment, if available.

Allow students to open and read the full announcement.

## 3.9 Learning Materials

Display recently uploaded learning materials.

| Material | Subject | Uploaded By | Date |
|---|---|---|---|
| Algebra Notes | Mathematics | Mr. John | 8 Dec 2026 |
| Biology Revision | Biology | Mr. Peter | 7 Dec 2026 |
| English Grammar | English | Mrs. Mary | 6 Dec 2026 |

Actions:

- View Material.
- Download Material.
- Search Materials.
- Filter by Subject.

Students should only access resources made available to their class or assigned subjects.

---

# 4. STUDENT PORTAL — INDIVIDUAL PAGE SPECIFICATIONS

## 4.1 My Profile

Display:

- Student full name.
- Admission number.
- Profile photograph.
- Date of birth.
- Gender.
- Class.
- Academic year.
- Admission date.
- Guardian information, where permitted.
- Contact information.
- Residential address, where permitted.

Students should only be allowed to edit fields explicitly enabled by school administrators.

## 4.2 My Subjects

Display all registered subjects.

| Subject | Subject Code | Teacher | Status |
|---|---|---|---|
| Mathematics | MAT101 | Mr. John | Active |
| English | ENG101 | Mrs. Mary | Active |
| Biology | BIO101 | Mr. Peter | Active |

Include subject details and associated learning materials.

## 4.3 My Results

This page should provide access to published academic results.

Filters:

- Academic Year.
- Term.
- Examination.
- Subject.

Display:

- Subject.
- Continuous assessment score.
- Examination score.
- Total score.
- Grade.
- Position, only where school policy permits.
- Teacher remarks.

Students must not see unpublished results or modify existing results.

## 4.4 Report Cards

Allow students to:

- View published report cards.
- Download report cards as PDF.
- View teacher remarks.
- View class teacher comments.
- View principal remarks, where configured.

Only approved and published report cards should be available.

## 4.5 My Attendance

Display attendance history by:

- Date.
- Subject or session, if applicable.
- Attendance status.
- Remarks.

Attendance statuses:

- Present
- Absent
- Late
- Excused

Students may view records but cannot change them.

## 4.6 Notifications

Display notifications related to:

- New assignments.
- Upcoming examinations.
- Published results.
- Attendance alerts.
- Timetable changes.
- School announcements.
- Learning materials.

Provide options to mark notifications as read.

## 4.7 Student Access Restrictions

Students must NOT have access to:

- Other students' private profiles.
- Other students' results.
- Staff management.
- School financial administration.
- School-wide admission management.
- Attendance modification.
- Result modification.
- User and role management.
- Administrative reports.

---

# 5. PARENT DASHBOARD

## 5.1 Purpose

The Parent Dashboard provides parents and guardians with a central place to monitor the academic performance, attendance, school activities and financial obligations of their children.

A parent should be able to manage multiple children from a single account without creating separate accounts for each child.

The portal should improve communication between parents and the school.

## 5.2 Parent Sidebar Navigation

### A. Overview

- Dashboard
- My Profile
- My Notifications

### B. My Children

- Children Profiles
- Academic Performance
- Attendance Overview
- Class Timetables
- Subjects & Teachers

### C. Academic Information

- Results & Report Cards
- Assignments
- Examination Schedules
- Teacher Remarks
- Learning Progress

### D. School Communication

- Announcements
- School Calendar
- School Events
- Messages
- Contact School

### E. Finance

- School Fees
- Outstanding Balances
- Payment History
- Download Receipts
- Fee Statements

### F. Account & Support

- Account Settings
- Help & Support
- Sign Out

The Finance section should only be visible where the relevant school financial features are enabled and the parent has the required permissions.

---

# 6. PARENT DASHBOARD HOME PAGE

## 6.1 Header Section

Display:

- Welcome message.
- Parent or guardian name.
- Profile picture.
- Notification icon.
- Current academic year.
- Parent account menu.

Example:

**Welcome back, Mr. Ashu!**

Monitor your children's academic progress and stay connected with their school.

## 6.2 Children Overview

This is one of the most important sections of the Parent Dashboard.

Display a child card for every student linked to the parent account.

Example:

### Child 1

- Name: John Ashu
- Admission Number: EDU/2026/001
- Class: Form 5 Science
- Attendance: 94%
- Academic Average: 76.5%
- Outstanding Fees: 15,000 FCFA

### Child 2

- Name: Mary Ashu
- Admission Number: EDU/2026/045
- Class: Form 2 Arts
- Attendance: 97%
- Academic Average: 82%
- Outstanding Fees: 0 FCFA

Each child card should provide an action:

**View Child Dashboard**

When a parent selects a child, the portal should load the information belonging to that child.

The selected child should remain clearly identifiable throughout the portal.

If the parent has only one child linked, the system may automatically select that child.

## 6.3 Parent KPI Cards

Display summary information across all linked children.

| KPI | Description |
|---|---|
| Children Enrolled | Total number of linked children currently enrolled |
| Average Performance | Combined academic summary, using a clearly defined calculation |
| Average Attendance | Attendance overview across linked children |
| Outstanding Fees | Total outstanding school fees |
| Upcoming Activities | Number of upcoming examinations and school activities |
| Unread Notifications | Number of unread school notifications |

Important: Financial totals must be calculated using the applicable fee records and payment allocations. The system must not treat a payment as completed until it has been confirmed.

## 6.4 Academic Performance Overview

Display academic performance for each child.

Provide:

- Child selector.
- Academic year filter.
- Term filter.
- Subject performance chart.
- Overall average.
- Previous term comparison.
- Teacher remarks.
- Published report cards.

Example:

| Subject | Score | Grade | Teacher |
|---|---:|---|---|
| Mathematics | 82 | A | Mr. John |
| English | 75 | B | Mrs. Mary |
| Biology | 78 | B | Mr. Peter |
| Physics | 69 | C | Mrs. Anne |

Parents should be able to open the complete report card for the selected child.

## 6.5 Attendance Overview

Display attendance information for each child.

| Attendance Metric | Value |
|---|---:|
| Total School Days | 90 |
| Present | 85 |
| Absent | 3 |
| Late | 2 |
| Attendance Rate | 94.4% |

Include:

- Attendance chart.
- Attendance history.
- Absence dates.
- Late arrival records.
- Excused absence information.
- Relevant school remarks.

The parent should be able to identify attendance problems early.

Where school policy permits, parents may submit an explanation or request regarding a child's absence. Such submissions must not automatically change the official attendance record.

## 6.6 Financial Overview

The financial section should give parents a clear picture of their children's financial obligations.

Display:

- Total fees charged.
- Total amount paid.
- Outstanding balance.
- Upcoming fee deadlines.
- Payment status.
- Available payment options.

Example:

| Fee Description | Amount |
|---|---:|
| Tuition Fees | 100,000 FCFA |
| PTA Fees | 10,000 FCFA |
| Examination Fees | 5,000 FCFA |
| Total Fees | 115,000 FCFA |
| Amount Paid | 100,000 FCFA |
| Outstanding Balance | 15,000 FCFA |

Available actions:

- View Fee Breakdown.
- Make Payment, if online payment is enabled.
- View Payment History.
- Download Receipt.
- Download Fee Statement.

Payment statuses:

- Paid
- Partially Paid
- Pending
- Failed
- Overdue
- Waived, where applicable

Financial information must be limited to the children linked to the parent account and any other financial accounts the parent is authorised to access.

## 6.7 Payment History

Display all payments associated with the selected child or linked children.

| Transaction Reference | Date | Description | Amount | Status |
|---|---|---|---:|---|
| EDU-PAY-001 | 02 Dec 2026 | First Term Fees | 50,000 FCFA | Successful |
| EDU-PAY-002 | 05 Dec 2026 | PTA Fees | 10,000 FCFA | Successful |
| EDU-PAY-003 | 08 Dec 2026 | Tuition Balance | 40,000 FCFA | Pending |

Actions:

- View Transaction.
- Download Receipt.
- View Payment Details.

Only confirmed payments should be displayed as successful.

## 6.8 Upcoming School Activities

Display important upcoming activities.

Examples:

- Parent-Teacher Association Meeting.
- Examination Period.
- Sports Day.
- School Open Day.
- Graduation Ceremony.
- School Fees Deadline.
- Academic Term Resumption.

Each activity should display:

- Activity title.
- Date.
- Time.
- Location.
- Description.
- Relevant child or class, if applicable.

## 6.9 Teacher Feedback and Remarks

Parents should be able to view feedback from authorised school personnel.

Display:

- Teacher name.
- Subject.
- Child's name.
- Feedback date.
- Academic observations.
- Behavioural observations, where permitted.
- Recommended actions.

This section should help parents understand areas where their children need support.

## 6.10 School Announcements

Display announcements relevant to:

- The entire school.
- Specific classes.
- Specific student groups.
- Parents and guardians.
- Individual children, where authorised.

Each announcement should include:

- Title.
- Message.
- Author.
- Publication date.
- Priority.
- Attachments.

---

# 7. PARENT PORTAL — INDIVIDUAL PAGE SPECIFICATIONS

## 7.1 Children Profiles

Display all children linked to the parent's account.

Each profile should contain:

- Student full name.
- Admission number.
- Profile photograph.
- Class.
- Academic year.
- Date of admission.
- Enrollment status.
- Relevant school contact information.

Parents should be able to switch between children without signing out.

## 7.2 Academic Performance

Provide a detailed academic view for the selected child.

Filters:

- Academic year.
- Term.
- Subject.
- Assessment type.

Display:

- Continuous assessment.
- Examination score.
- Total score.
- Grade.
- Teacher remarks.
- Performance trends.

## 7.3 Results & Report Cards

Parents should be able to:

- View published results.
- Download report cards.
- Review subject grades.
- Review class teacher remarks.
- Review principal remarks, where configured.
- Compare performance across terms and academic years.

Unpublished results must not be exposed.

## 7.4 Assignments

Display assignments for each selected child.

| Assignment | Subject | Due Date | Status |
|---|---|---|---|
| Algebra Exercises | Mathematics | 12 Dec 2026 | Pending |
| Essay Writing | English | 14 Dec 2026 | Submitted |
| Biology Notes | Biology | 16 Dec 2026 | Pending |

Parents should be able to monitor assignment completion and teacher feedback.

Where enabled, parents may receive notifications about overdue assignments.

## 7.5 Examination Schedules

Display examination information for each child.

Include:

- Examination name.
- Subject.
- Date.
- Time.
- Venue.
- Examination instructions.

## 7.6 Attendance History

Parents should be able to view detailed attendance history.

Include:

- Date.
- Attendance status.
- Session.
- Remarks.
- Recorded by.

Where permitted, parents may submit absence explanations for review by the school.

## 7.7 School Fees

Display fee accounts for each linked child.

Include:

- Fee categories.
- Fee amounts.
- Discounts and waivers, where applicable.
- Amount paid.
- Outstanding balance.
- Due dates.
- Payment status.

Allow parents to download fee statements and receipts.

## 7.8 Messages and Communication

Provide a controlled communication channel between parents and authorised school personnel.

Possible recipients:

- Class teacher.
- Principal.
- School administration.
- Bursar, for financial enquiries.

Features:

- View conversations.
- Send messages.
- Receive responses.
- View message timestamps.
- Receive message notifications.

Communication permissions should be configurable by the school.

---

# 8. MULTIPLE CHILDREN MANAGEMENT

The parent portal must support multiple children under one parent account.

## 8.1 Child Selector

Provide a child selector in the dashboard header or main content area.

Example:

**Currently Viewing:** John Ashu — Form 5 Science

[Switch Child]

When the parent switches children, the following information must update:

- Academic performance.
- Attendance.
- Timetable.
- Assignments.
- Examination schedules.
- Report cards.
- Fee accounts.
- Teacher remarks.

The parent must never see mixed academic or financial information belonging to different children without clear identification.

## 8.2 Parent-to-Student Relationships

The backend must support:

- One parent linked to multiple children.
- One child linked to multiple authorised parents or guardians.
- Different relationship types.
- Relationship verification.
- Relationship activation and deactivation.

Possible relationship types:

- Father.
- Mother.
- Guardian.
- Other authorised representative.

A relationship must be verified before the parent receives access to a student's private information.

## 8.3 Suggested Database Entity

### parent_student_relationship

| Field | Type | Description |
|---|---|---|
| id | UUID | Primary key |
| institution_id | UUID | School tenant |
| parent_user_id | UUID | Parent account |
| student_id | UUID | Linked student |
| relationship_type | VARCHAR | Father, Mother, Guardian, Other |
| is_primary | BOOLEAN | Primary guardian indicator |
| verification_status | VARCHAR | Pending, Verified, Rejected |
| verified_by | UUID | Authorised staff member |
| verified_at | DATETIME | Verification timestamp |
| status | VARCHAR | Active, Inactive, Revoked |
| created_at | DATETIME | Creation timestamp |
| updated_at | DATETIME | Last update |

Recommended database constraints:

- Foreign keys for institution, parent and student.
- Prevent duplicate active relationships for the same parent/student pair.
- Ensure both parent and student belong to the same institution.
- Record who verified or revoked a relationship.
- Enforce tenant isolation.

---

# 9. SHARED DESIGN SYSTEM

Both portals must follow the same design language as the existing EduSphere staff dashboards.

## 9.1 Colour Palette

| Element | Suggested Colour |
|---|---|
| Primary Green | #16A34A |
| Dark Green | #15803D |
| Lemon Green | #A3E635 |
| Light Green Background | #F0FDF4 |
| White | #FFFFFF |
| Main Text | #1F2937 |
| Secondary Text | #6B7280 |
| Border | #E5E7EB |
| Warning | #F59E0B |
| Danger | #DC2626 |
| Success | #16A34A |

Use green for primary actions and important indicators. Use neutral backgrounds for tables, content panels and secondary sections.

## 9.2 Dashboard Layout

The layout should contain:

1. Left sidebar navigation.
2. Top navigation/header.
3. Main dashboard content.
4. KPI cards.
5. Charts and data visualisations.
6. Tables and information panels.
7. Notifications.
8. User profile menu.

## 9.3 Sidebar Behaviour

The sidebar should:

- Display the EduSphere logo.
- Display the current user's role.
- Organise links into sections.
- Highlight the active page.
- Support collapsible groups.
- Support mobile drawer navigation.
- Provide a sign-out action.

## 9.4 Responsive Behaviour

### Desktop and Laptop

- Fixed or collapsible sidebar.
- Multi-column KPI cards.
- Two-column content sections.
- Full data tables.

### Tablet

- Collapsible sidebar.
- Two-column KPI cards where space permits.
- Responsive charts.
- Scrollable tables.

### Mobile

- Sidebar becomes a navigation drawer.
- KPI cards stack vertically or use compact grids.
- Tables become horizontally scrollable or card-based.
- Charts resize to screen width.
- Touch-friendly controls.
- Important actions remain easily accessible.

---

# 10. ROLE-BASED ACCESS CONTROL

The frontend must not be the only layer enforcing access restrictions. All permissions must also be validated by the backend API.

## 10.1 Student Permissions

Students may:

- View their own profile.
- View their registered subjects.
- View their timetable.
- View published results.
- View report cards.
- View attendance.
- View assignments.
- Submit assignments where enabled.
- Download authorised learning materials.
- View announcements.
- Manage permitted account settings.

Students may not:

- Modify examination scores.
- Modify attendance records.
- Access another student's records.
- Manage school staff.
- Access administrative financial records.
- Manage school configuration.

## 10.2 Parent Permissions

Parents may:

- View linked children's profiles.
- View published academic results.
- View attendance.
- View assignments.
- View timetables.
- View examination schedules.
- View teacher remarks.
- View school announcements.
- View authorised fee accounts.
- Make payments where enabled.
- Download receipts.
- Contact authorised school personnel.
- Submit permitted requests or absence explanations.

Parents may not:

- Modify examination results.
- Modify official attendance records.
- Modify student profiles without explicit permission.
- Access unrelated students' information.
- Access staff administration.
- Access school-wide financial administration.
- Change student class placement.
- Modify school configuration.

## 10.3 Backend Security Requirements

Every API request must validate:

1. Authenticated user.
2. User role.
3. Institution/tenant.
4. Resource ownership or authorised relationship.
5. Feature availability.
6. Specific permission.
7. Resource publication or approval status, where applicable.

Never rely on a student ID or parent ID supplied by the frontend as proof of access.

For parent requests, the backend must verify the active, verified parent-student relationship before returning student information.

For student requests, the backend must verify that the requested resource belongs to the authenticated student.

---

# 11. SUGGESTED API ENDPOINTS

These are proposed REST API routes for the FastAPI backend. They should be aligned with the existing EduSphere API conventions.

## 11.1 Student APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/student/dashboard | Student dashboard summary |
| GET | /api/student/profile | Student profile |
| GET | /api/student/subjects | Registered subjects |
| GET | /api/student/timetable | Student timetable |
| GET | /api/student/assignments | Student assignments |
| GET | /api/student/examinations | Examination schedule |
| GET | /api/student/results | Published results |
| GET | /api/student/report-cards | Published report cards |
| GET | /api/student/attendance | Attendance history |
| GET | /api/student/materials | Available learning materials |
| GET | /api/student/announcements | Relevant announcements |
| GET | /api/student/notifications | Student notifications |
| POST | /api/student/assignments/{id}/submit | Submit assignment, if enabled |

## 11.2 Parent APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/parent/dashboard | Parent dashboard summary |
| GET | /api/parent/profile | Parent profile |
| GET | /api/parent/children | Linked children |
| GET | /api/parent/children/{student_id} | Selected child profile |
| GET | /api/parent/children/{student_id}/performance | Child performance |
| GET | /api/parent/children/{student_id}/results | Published results |
| GET | /api/parent/children/{student_id}/report-cards | Report cards |
| GET | /api/parent/children/{student_id}/attendance | Attendance |
| GET | /api/parent/children/{student_id}/timetable | Timetable |
| GET | /api/parent/children/{student_id}/assignments | Assignments |
| GET | /api/parent/children/{student_id}/examinations | Examinations |
| GET | /api/parent/children/{student_id}/fees | Fee account |
| GET | /api/parent/children/{student_id}/payments | Payment history |
| GET | /api/parent/children/{student_id}/remarks | Teacher remarks |
| GET | /api/parent/announcements | Parent announcements |
| GET | /api/parent/notifications | Parent notifications |
| GET | /api/parent/messages | Parent conversations |
| POST | /api/parent/messages | Send message |
| POST | /api/parent/absence-requests | Submit absence explanation |

All endpoints must enforce authentication, tenant isolation and resource-level authorisation.

---

# 12. FUNCTIONAL REQUIREMENTS

## 12.1 Student Dashboard

- The student dashboard must load information for the authenticated student.
- Academic data must respect the active academic year and term.
- Unpublished results must remain hidden.
- Assignments must show accurate submission status.
- Timetable changes must be reflected.
- Students must receive relevant notifications.
- Learning resources must be restricted to authorised classes and subjects.

## 12.2 Parent Dashboard

- The parent dashboard must load only verified linked children.
- Parents must be able to switch between children.
- Child-specific information must update when switching.
- Fee information must reflect confirmed transactions and approved fee adjustments.
- Parents must receive relevant academic and financial notifications.
- Parents must be able to download available receipts and report cards.
- Parent-child relationships must be verified and auditable.

## 12.3 Empty States

Every page should have a meaningful empty state.

Examples:

- "No assignments available at the moment."
- "No examination has been scheduled."
- "Your results have not yet been published."
- "No learning materials have been uploaded."
- "No outstanding fees."
- "No children are currently linked to this account. Please contact the school."

Empty states should include a helpful next action where appropriate.

## 12.4 Loading and Error States

The application should include:

- Loading indicators.
- Skeleton cards.
- Empty states.
- API error messages.
- Retry actions.
- Session-expiry handling.
- Permission-denied messages.

Do not display misleading zero values when data has not yet loaded or when an API request has failed.

---

# 13. NOTIFICATION REQUIREMENTS

## Student Notifications

Notify students about:

- New assignments.
- Assignment deadlines.
- Upcoming examinations.
- Published results.
- New learning materials.
- Attendance issues.
- Timetable changes.
- Important announcements.

## Parent Notifications

Notify parents about:

- Child absence.
- Repeated lateness.
- Published results.
- New teacher remarks.
- Upcoming examinations.
- Assignment deadlines.
- School announcements.
- Fee deadlines.
- Successful payments.
- Failed or pending payment updates.
- Upcoming school activities.

Notification delivery channels should be configurable based on school subscription and enabled features.

---

# 14. REPORTING AND DATA VISUALISATION

## Student Reports

Students should be able to view:

- Academic performance by term.
- Academic performance by subject.
- Attendance summary.
- Assignment completion.
- Examination results.
- Published report cards.

## Parent Reports

Parents should be able to view:

- Academic performance per child.
- Performance trends across academic years.
- Attendance trends.
- Subject-level performance.
- Fee statements.
- Payment history.
- Report cards.

Charts should have clear labels, legends, tooltips and accessible colour contrast.

---

# 15. ACCEPTANCE CRITERIA

## Student Dashboard Acceptance Criteria

- [ ] Student can log in successfully.
- [ ] Student sees only the student dashboard.
- [ ] Sidebar displays only student-related menu items.
- [ ] Dashboard displays the authenticated student's information.
- [ ] KPI values are calculated from the correct records.
- [ ] Student can view registered subjects.
- [ ] Student can view their timetable.
- [ ] Student can view assignments and submission status.
- [ ] Student can view examination schedules.
- [ ] Student can view published results.
- [ ] Student can download available report cards.
- [ ] Student can view attendance history.
- [ ] Student can access authorised learning materials.
- [ ] Student can view relevant announcements.
- [ ] Student cannot access another student's private data.
- [ ] Student cannot modify official results or attendance.
- [ ] Dashboard works on desktop, tablet and mobile.

## Parent Dashboard Acceptance Criteria

- [ ] Parent can log in successfully.
- [ ] Parent sees only the parent dashboard.
- [ ] Sidebar displays only parent-related menu items.
- [ ] Parent sees only verified linked children.
- [ ] Parent can switch between linked children.
- [ ] Child-specific information updates correctly.
- [ ] Parent can view published results.
- [ ] Parent can view report cards.
- [ ] Parent can view attendance history.
- [ ] Parent can view examination schedules.
- [ ] Parent can view assignments and teacher remarks.
- [ ] Parent can view authorised fee information.
- [ ] Parent can view payment history.
- [ ] Parent can download available receipts.
- [ ] Parent receives relevant notifications.
- [ ] Parent cannot access unrelated student records.
- [ ] Parent cannot modify official academic records.
- [ ] Dashboard works on desktop, tablet and mobile.

---

# 16. IMPLEMENTATION GUIDELINES

## Frontend

Use the existing EduSphere React JavaScript/Vite application.

Recommended implementation structure:

```text
src/
├── modules/
│   ├── student/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── layouts/
│   │   ├── services/
│   │   ├── hooks/
│   │   └── routes/
│   │
│   └── parent/
│       ├── components/
│       ├── pages/
│       ├── layouts/
│       ├── services/
│       ├── hooks/
│       └── routes/
│
├── components/
│   ├── dashboard/
│   ├── charts/
│   ├── tables/
│   ├── notifications/
│   └── common/
│
├── services/
├── contexts/
├── hooks/
└── routes/
```

## Backend

Use the existing FastAPI application and database architecture.

Recommended backend module structure:

```text
app/
├── modules/
│   ├── student/
│   │   ├── routes.py
│   │   ├── schemas.py
│   │   ├── services.py
│   │   └── permissions.py
│   │
│   └── parent/
│       ├── routes.py
│       ├── schemas.py
│       ├── services.py
│       └── permissions.py
│
├── models/
├── core/
│   ├── security.py
│   ├── permissions.py
│   └── tenant.py
└── database/
```

## Implementation Rules

1. Reuse the existing EduSphere design system and shared components.
2. Avoid duplicating sidebar, header, chart and table components.
3. Keep student and parent business logic separate.
4. Use reusable components for KPI cards and data visualisations.
5. Enforce permissions on the backend.
6. Use institution-level tenant filtering in every relevant query.
7. Apply pagination to large tables.
8. Use server-side filtering for academic year, term and subject.
9. Use audit logs for sensitive parent-child relationship changes.
10. Do not hardcode sample dashboard values in production.

---

# 17. FINAL DESIGN EXPECTATION

EduSphere should have six distinct role-based dashboard experiences:

1. Proprietor Dashboard.
2. Principal Dashboard.
3. Vice Principal Dashboard.
4. Bursar Dashboard.
5. Staff Dashboard.
6. Student Dashboard.
7. Parent Dashboard.

Each role must have its own navigation, dashboard widgets, permitted actions and data access rules.

The Student Portal should focus on **learning, academic performance, assignments, examinations and school participation**.

The Parent Portal should focus on **children's academic progress, attendance, school communication, financial obligations and parental involvement**.

Both portals must remain visually consistent with the existing EduSphere interface while providing a simple, secure and professional experience.

**Design principle:** One EduSphere platform, multiple role-specific experiences, one consistent design system, and strict separation of responsibilities and data access.