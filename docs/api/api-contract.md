# API Contract Document — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0 Section 7 (External Interfaces) + Section 9.4 (API Contract)  
**Base Path:** `/api/v1`  
**Auth:** `Authorization: Bearer <access_token>` (unless marked public/webhook)  
**Tenant Scope:** Every request scoped by `school_id` from JWT  
**Version:** 1.0
**Implementation note:** Live FastAPI routes use `snake_case` request and response fields. The camelCase examples below are from the original SRS and are not the wire format.

---

## 1. Standard Response Envelopes

### Success
```json
{
  "success": true,
  "data": { ... },
  "meta": { "page": 1, "limit": 20, "total": 142 },
  "error": null
}
```

### Error
```json
{
  "success": false,
  "data": null,
  "meta": null,
  "error": {
    "code": "PAYMENT_AMOUNT_MISMATCH",
    "message": "Human readable message",
    "details": { ... }
  }
}
```

### Standard HTTP Status Mapping
| Code | Meaning |
|------|---------|
| 200 | OK |
| 201 | Created |
| 204 | No Content |
| 400 | Validation error |
| 401 | Unauthorized (missing/invalid token) |
| 403 | Forbidden (insufficient role/tenant) |
| 404 | Not found |
| 409 | Conflict (duplicate, capacity full, term locked) |
| 422 | Business rule violation |
| 423 | Locked resource (term locked) |
| 429 | Rate limited |
| 500 | Internal server error |

---

## 2. Error Codes

| Code | HTTP | Meaning |
|------|------|---------|
| `AUTH_TOKEN_INVALID` | 401 | JWT invalid/expired |
| `AUTH_TOKEN_MISSING` | 401 | No Authorization header |
| `ROLE_FORBIDDEN` | 403 | Role not permitted on endpoint |
| `TENANT_MISMATCH` | 403 | Resource belongs to different school |
| `VALIDATION_ERROR` | 400 | Zod/class-validator failure |
| `RESOURCE_NOT_FOUND` | 404 | Entity does not exist |
| `STREAM_FULL` | 409 | Stream at capacity (FR-4.6) |
| `DUPLICATE_ENROLLMENT` | 409 | Student already enrolled this year (FR-4.7) |
| `TERM_LOCKED` | 423 | Term locked; grades not editable (FR-5.11) |
| `GRADE_OUT_OF_RANGE` | 422 | Mark not in [0, max_mark] (FR-5.4) |
| `PAYMENT_AMOUNT_MISMATCH` | 422 | Callback amount ≠ pending payment (FR-8.8) |
| `DUPLICATE_MOMO_TX` | 409 | momo_transaction_id already processed (FR-8.9) |
| `INSUFFICIENT_BALANCE` | 422 | Invoice balance < payment amount |
| `PROMOTION_NOT_RUN` | 409 | Promotion engine not yet executed |
| `RATE_LIMITED` | 429 | Too many requests |
| `TENANT_SUBSCRIPTION_HARD_BLOCKED` | 403 | Tenant subscription expired beyond grace; login/API access denied |
| `TENANT_DOWNLOADS_DISABLED` | 403 | Subscription expired; reads/writes allowed but downloads/exports blocked |
| `INSUFFICIENT_PERMISSIONS` | 403 | Role cannot perform the requested grading or admin action |

---

## 3. Authentication (M1 Identity & Tenancy)

### POST `/auth/register`
**Public.** Register a new school (self-onboarding) or school admin.
```json
// Request
{ "schoolName": "...", "section": "FR|EN|BILINGUAL", "city": "...", "adminName": "...", "adminPhone": "...", "adminEmail": "...", "password": "...", "language": "FR|EN" }
// Response 201
{ "accessToken": "...", "refreshToken": "...", "user": { "id", "role": "SCHOOL_ADMIN", "schoolId", "school" } }
```

### POST `/auth/login`
**Public.**
```json
// Request
{ "identifier": "...", "password": "...", "language": "FR|EN" }
// Response 200
{ "accessToken": "...", "refreshToken": "...", "user": { "id", "role", "schoolId", "name", "language" } }
```

### POST `/auth/refresh`
**Public.**
```json
// Request
{ "refreshToken": "..." }
// Response 200
{ "accessToken": "...", "refreshToken": "..." }
```

### POST `/auth/logout`
**Auth: any authenticated.** Revokes refresh token.

### POST `/auth/password-reset/request`
**Public.** SMS or email reset code.

### POST `/auth/password-reset/confirm`
**Public.** `{ token, newPassword }`

### GET `/auth/me`
**Auth: any.** Returns current user + school + role + permissions.

---

## 4. Schools & Users (M1)

### POST `/schools` — Role: SUPER_ADMIN
Create a new school/tenant.
```json
{ "name": "...", "section": "FR|EN|BILINGUAL", "city": "...", "phone": "...", "logoUrl": "..." }
```

### GET `/schools` — Role: SUPER_ADMIN
List all schools with pagination.

### GET `/schools/:id` — Role: SUPER_ADMIN | SCHOOL_ADMIN (own)

### PATCH `/schools/:id` — Role: SUPER_ADMIN | SCHOOL_ADMIN (own)

### GET `/users` — Role: SCHOOL_ADMIN | PRINCIPAL
List users in school. Query: `?role=TEACHER&status=ACTIVE&page=1&limit=20`

### POST `/users` — Role: SCHOOL_ADMIN
Create user (teacher/student/parent/admin).

### PATCH `/users/:id` — Role: SCHOOL_ADMIN | PRINCIPAL (self allowed for profile)

### DELETE `/users/:id` — Role: SCHOOL_ADMIN
Soft delete (status = INACTIVE). No hard delete.

---

## 5. Academic Structure (M2)

### POST `/academic/classes` — Role: SCHOOL_ADMIN
```json
{ "name": "Form 1", "section": "FR|EN|BILINGUAL", "level": "PRIMARY|SECONDARY|UNIVERSITY", "cycle": "1st Cycle|2nd Cycle" }
```

### GET `/academic/classes?academicYear=2026-2027&level=SECONDARY`

### PATCH `/academic/classes/:id` — Role: SCHOOL_ADMIN

### DELETE `/academic/classes/:id` — Role: SCHOOL_ADMIN (RESTRICT if enrollments exist)

### POST `/academic/streams` — Role: SCHOOL_ADMIN
```json
{ "name": "A", "capacity": 45 }
```

### GET `/academic/streams`

### PATCH `/academic/streams/:id` — Role: SCHOOL_ADMIN (RESTRICT if enrollments exist — FR-2.7)

### DELETE `/academic/streams/:id` — Role: SCHOOL_ADMIN

### POST `/academic/classrooms` — Role: SCHOOL_ADMIN
```json
{ "name": "Room 4", "capacity": 45, "block": "A" }
```

### GET `/academic/classrooms`

### PATCH `/academic/classrooms/:id` — Role: SCHOOL_ADMIN

### DELETE `/academic/classrooms/:id` — Role: SCHOOL_ADMIN

### POST `/academic/subjects` — Role: SCHOOL_ADMIN
```json
{ "name": "Maths", "code": "MTH", "cycle": "SECONDARY" }
```

### GET `/academic/subjects?cycle=SECONDARY`

### PATCH `/academic/subjects/:id` — Role: SCHOOL_ADMIN

### DELETE `/academic/subjects/:id` — Role: SCHOOL_ADMIN

### POST `/academic/stream-assignments` — Role: SCHOOL_ADMIN
```json
{ "academicYear": "2026-2027", "classId": "uuid", "streamId": "uuid", "classroomId": "uuid" }
```
**Constraint:** Unique per Class+Stream+Year (FR-2.6). Returns 409 on duplicate.

### GET `/academic/stream-assignments?academicYear=2026-2027&classId=...&streamId=...`

### DELETE `/academic/stream-assignments/:id` — Role: SCHOOL_ADMIN

---

## 6. Teacher Management (M3)

### POST `/teachers` — Role: SCHOOL_ADMIN
```json
{ "userId": "uuid", "specialty": "Maths", "status": "ACTIVE" }
```

### GET `/teachers?status=ACTIVE&subjectId=...`

### PATCH `/teachers/:id` — Role: SCHOOL_ADMIN

### DELETE `/teachers/:id` — Role: SCHOOL_ADMIN (deactivate, status = INACTIVE — FR-3.7)

### POST `/teachers/assignments` — Role: SCHOOL_ADMIN
**Secondary:** `{ academicYear, teacherId, subjectId, classId, streamId }` — one row per Class+Stream (FR-3.2).
**Primary:** `{ academicYear, teacherId, classId, streamId }` — all subjects (FR-3.3).

### GET `/teachers/assignments?academicYear=...&teacherId=...`

### DELETE `/teachers/assignments/:id` — Role: SCHOOL_ADMIN

### POST `/teachers/form-masters` — Role: SCHOOL_ADMIN
```json
{ "academicYear": "2026-2027", "classId": "uuid", "streamId": "uuid", "teacherId": "uuid" }
```

### GET `/teachers/form-masters?academicYear=...&classId=...&streamId=...`

### GET `/teachers/my-assignments` — Role: TEACHER
Returns only teacher's assigned subjects + streams (FR-3.5).

---

## 7. Admission & Enrollment (M4)

### POST `/admission/students` — Role: SCHOOL_ADMIN | PRINCIPAL
Student info create.

### GET `/admission/students?search=...&classId=...&streamId=...&status=ACTIVE`

### PATCH `/admission/students/:id` — Role: SCHOOL_ADMIN | PRINCIPAL

### POST `/admission/enroll` — Role: SCHOOL_ADMIN | PRINCIPAL
Admission wizard commit. Creates enrollment + auto-invoice (FR-4.9).
```json
{ "studentId": "uuid", "academicYear": "2026-2027", "classId": "uuid", "streamId": "uuid", "track": "...", "series": "..." }
```
**Constraint:** Unique per student+year (FR-4.7). Capacity check live (FR-4.5). 409 if full unless admin override.

### GET `/admission/enrollments?academicYear=...&classId=...&streamId=...&status=...`

### PATCH `/admission/enrollments/:id` — Role: SCHOOL_ADMIN | PRINCIPAL (transfer with reason — FR-4.11)

### POST `/admission/parent-links` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "parentId": "uuid", "studentId": "uuid", "relationship": "FATHER|MOTHER|GUARDIAN" }
```

### GET `/admission/parent-links?parentId=...|studentId=...`

### GET `/students/:id/stream-capacity` — Public (auth optional)
Live capacity: `Form 1A 45/45 FULL`, recommend stream with space (FR-4.5).

---

## 8. Academics — Assessments, Grading, Remarks, Report Cards (M5)

### POST `/academics/assessments` — Role: TEACHER | SCHOOL_ADMIN | PRINCIPAL
```json
{ "academicYear": "...", "classId": "uuid", "streamId": "uuid", "subjectId": "uuid", "term": 1, "sequence": 1, "type": "SEQUENCE|EXAM|CA", "date": "2026-11-12", "maxMark": 20 }
```
**Constraint:** Teacher only for assigned subject+stream (FR-3.5).

### GET `/academics/assessments?academicYear=...&classId=...&streamId=...&subjectId=...&term=...`

### PATCH `/academics/assessments/:id` — Role: TEACHER (own) | SCHOOL_ADMIN | PRINCIPAL

### DELETE `/academics/assessments/:id` — Role: SCHOOL_ADMIN | PRINCIPAL (RESTRICT if grades exist)

### POST `/academics/grades` — Role: TEACHER
```json
{ "assessmentId": "uuid", "studentId": "uuid", "mark": 15, "maxMark": 20 }
```
**Constraints:** `0 <= mark <= max_mark` (FR-5.4); term not locked (FR-5.11); teacher assigned (FR-3.5). Writes grade_history.

### GET `/academics/grades?assessmentId=...&studentId=...&subjectId=...&term=...`

### PATCH `/academics/grades/:id` — Role: TEACHER (own, same day / before lock)

### GET `/academics/grades/history?gradeId=...` — Grade history (FR-5.10)

### Live grade fields (snake_case)

`GradeResponse` includes `approval_status`, `submitted_at`, `approved_by`, `approved_at` and `rejection_reason`. New grades start as `DRAFT`. Editing a submitted/approved grade resets it to `DRAFT` and unpublishes the assessment.

### POST `/academics/grades/submit` — Role: TEACHER
```json
{ "academic_year": "2026-2027", "term": 1, "class_id": 1, "stream_id": 1, "subject_id": 1 }
```
Submits the teacher's matching `DRAFT`/`REJECTED` grades for approval.

### GET `/academics/grades/pending` — Role: PRINCIPAL | SCHOOL_ADMIN | SUPER_ADMIN
Returns grades in `SUBMITTED` or `REJECTED` state for the caller's school.

### POST `/academics/grades/:id/approve` — Role: PRINCIPAL | SCHOOL_ADMIN | SUPER_ADMIN

### POST `/academics/grades/:id/reject` — Role: PRINCIPAL | SCHOOL_ADMIN | SUPER_ADMIN
```json
{ "reason": "Check the mark sheet" }
```
Approving every grade on an assessment publishes it. Rejecting unpublishes it and returns it to the teacher.

### POST `/academics/remark-rules` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "level": "SECONDARY", "system": "/20", "minMark": 18, "maxMark": 20, "grade": "Excellent", "mentionFr": "...", "mentionEn": "...", "remarkFr": "...", "remarkEn": "..." }
```

### GET `/academics/remark-rules?level=...&system=...`

### PATCH `/academics/remark-rules/:id` — Role: SCHOOL_ADMIN | PRINCIPAL

### POST `/academics/terms/:id/lock` — Role: PRINCIPAL
Lock term: teachers cannot edit grades after (FR-5.11).

### POST `/academics/terms/:id/unlock` — Role: PRINCIPAL (+ reason + audit)

### GET `/academics/report-cards?studentId=...&academicYear=...&term=...`

### POST `/academics/report-cards/generate` — Role: PRINCIPAL
Generate PDF for all students in Stream/Class + Term (FR-5.13). Async job; returns jobId.

### GET `/academics/report-cards/:id/pdf` — Role: STUDENT (own) | PARENT (own children) | TEACHER | SCHOOL_ADMIN | PRINCIPAL
Download PDF. Logs downloaded_at + downloaded_by (FR-5.14).

### GET `/students/:id/grades-summary` — Role: STUDENT (own) | PARENT (own children)
Sequence marks, term average, rank, remarks (FR-5.12).

---

## 9. Attendance & Timetable (M6)

### POST `/attendance/student` — Role: TEACHER | FORM_MASTER
```json
{ "academicYear": "...", "studentId": "uuid", "classId": "uuid", "streamId": "uuid", "subjectId": "uuid", "date": "2026-11-12", "status": "PRESENT|ABSENT|LATE|EXCUSED", "reason": "..." }
```
**Constraint:** Teacher only for assigned streams; same-day edit only unless principal approval (FR-6.6). Triggers SMS on absence (FR-6.4).

### GET `/attendance/student?studentId=...&classId=...&streamId=...&date=...&term=...`

### PATCH `/attendance/student/:id` — Role: TEACHER (same day) | PRINCIPAL (after 24h + audit)

### POST `/attendance/teacher` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "date": "2026-11-12", "teacherId": "uuid", "status": "PRESENT|ABSENT|LATE|ON_LEAVE", "checkIn": "...", "checkOut": "...", "taughtPeriods": 5, "missedPeriods": 0, "reason": "..." }
```

### GET `/attendance/teacher?teacherId=...&from=...&to=...`

### POST `/timetable/settings` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "academicYear": "2026-2027", "schoolDays": [1,2,3,4,5], "periodsPerDay": 7, "startTime": "08:00", "endTime": "15:30", "breakTime": "10:30-10:45", "lunchTime": "12:30-13:30" }
```

### POST `/timetable/generate` — Role: SCHOOL_ADMIN | PRINCIPAL
Auto-generate draft from teacher_assignments + stream_assignments + classrooms (FR-7.2). Conflict detection (FR-7.3). Async job.

### GET `/timetable?academicYear=...&classId=...&streamId=...&teacherId=...`

### PATCH `/timetable/:id` — Role: SCHOOL_ADMIN | PRINCIPAL (drag to adjust)

### POST `/timetable/:id/publish` — Role: SCHOOL_ADMIN | PRINCIPAL
Publish + notify students/teachers (FR-7.7).

### GET `/timetable/my` — Role: TEACHER | STUDENT
Personal timetable + PDF download (FR-7.5, FR-7.6).

---

## 10. Fees & Payments (M7)

### POST `/fees/structures` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "academicYear": "2026-2027", "classId": "uuid", "feeType": "TUITION|REGISTRATION|UNIFORM|PTA|OTHER", "amount": 150000, "description": "..." }
```
(amount in XAF)

### GET `/fees/structures?academicYear=...&classId=...`

### PATCH `/fees/structures/:id` — Role: SCHOOL_ADMIN | PRINCIPAL

### GET `/fees/invoices?studentId=...&academicYear=...&status=UNPAID|PARTIAL|PAID`

### GET `/fees/invoices/:id`
Response:
```json
{ "id", "studentId", "studentName", "classDisplay": "Form 1B", "academicYear", "totalAmount", "paidAmount", "balance", "status", "items": [{ "feeType", "amount" }], "createdAt" }
```

### POST `/fees/payments/cash` — Role: BURSAR
```json
{ "invoiceId": "uuid", "amount": 100000, "method": "CASH|BANK", "purpose": "TUITION|REGISTRATION|UNIFORM|PTA|EXAM|OTHER", "receivedAt": "2026-11-12", "notes": "..." }
```
`purpose` is optional and defaults to `TUITION`.
Response 201: `{ id, invoiceId, amount, method, purpose, status: "CONFIRMED", receiptNumber, receiptPdfUrl, confirmedAt, createdBy }`

### POST `/fees/payments/momo/initiate` — Role: STUDENT | PARENT
```json
{ "invoiceId": "uuid", "amount": 50000, "provider": "MTN|ORANGE", "phoneNumber": "237670123456", "idempotencyKey": "client-uuid" }
```
Response 201: `{ paymentId, status: "PENDING", provider, phoneNumber, amount, expiresAt, message }`

### POST `/fees/payments/momo/callback` — Public (webhook, signature + IP allowlist)
No JWT. Provider posts `{ transactionId, externalId, amount, currency, status, phoneNumber, timestamp, signature }`.
Always returns 200 OK. Heavy work async via BullMQ.

### GET `/fees/payments/:id` — Role: BURSAR | SCHOOL_ADMIN | PRINCIPAL | STUDENT/PARENT (own)

### GET `/fees/payments?studentId=...&status=CONFIRMED&method=MOMO&from=...&to=...` — Role: BURSAR | SCHOOL_ADMIN | PRINCIPAL

### POST `/fees/payments/:id/request-reversal` — Role: BURSAR
```json
{ "reason": "Duplicate payment" }
```
Only for confirmed MoMo payments (FR-8.14).

### GET `/fees/receipts/:receiptNumber` — Public verification + authenticated download

### GET `/fees/receipts/:id/download` — Authenticated
Streams PDF / signed URL. Logs downloaded_at + downloaded_by (FR-8.14).

### GET `/students/:id/fees-summary` — Role: PARENT | STUDENT (own)
Quick balance + last payments.

---

## 11. Promotion Engine (M8)

### POST `/promotion/rules` — Role: SCHOOL_ADMIN | PRINCIPAL
```json
{ "academicYear": "...", "level": "...", "classFrom": "...", "minAverage": 10.00, "maxFailedSubjects": 2, "minAttendance": 75, "feesMustBePaid": true, "examRequired": "BEPC|None", "repeatLimit": 2 }
```

### GET `/promotion/rules?academicYear=...&level=...`

### POST `/promotion/run` — Role: PRINCIPAL
Triggers promotion engine for Year From → Year To (FR-9.2). Async; returns jobId. <5s for 1000 students (NFR-1).

### GET `/promotion/results?yearFrom=...&yearTo=...&classId=...&decision=...` — Role: PRINCIPAL | SCHOOL_ADMIN

### PATCH `/promotion/results/:id` — Role: PRINCIPAL
Approve or adjust one student with reason (FR-9.12).

### POST `/parent/track-choice` — Role: PARENT
Pick Track/Series after promotion (FR-9.7, FR-10.4).
```json
{ "studentId": "uuid", "yearFrom": "...", "yearTo": "...", "track": "...", "series": "..." }
```

### GET `/promotion/results/:studentId` — Role: PARENT | STUDENT (own)
View promotion decision + reason (FR-9.13).

### GET `/promotion/list/pdf` — Role: PRINCIPAL | SCHOOL_ADMIN
Promotion List PDF for staff meeting (FR-9.14).

---

## 12. Parent Portal (M10)

### GET `/parent/children` — Role: PARENT
All linked children (FR-10.1, FR-10.2).

### GET `/parent/children/:childId/dashboard` — Role: PARENT
Per-child: grades, report cards, attendance, timetable, fees, receipts, promotion, teachers (FR-10.3).

### POST `/parent/absence/justify` — Role: PARENT
```json
{ "studentAttendanceId": "uuid", "reason": "...", "noteUrl": "..." }
```
Upload medical note/reason (FR-10.7).

### GET `/parent/notifications` — Role: PARENT
Absence, grade published, receipt, promotion, meeting invite (FR-10.8).

### POST `/parent/messages` — Role: PARENT (if `allow_parent_teacher_messaging = Yes`)
Message teacher (FR-10.9).

---

## 13. Notifications (M9)

### GET `/notifications/settings` — Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN
Returns the school's notification routing configuration. `smtp_password` is masked as `********` when set.

### POST `/notifications/settings` — Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN
```json
{
  "school_id": 1,
  "mode": "ordered_fallback",
  "channel_order": ["email", "sms"],
  "activated_channels": ["email", "sms"],
  "smtp_host": "smtp.example.com",
  "smtp_port": 587,
  "smtp_username": "sender",
  "smtp_password": "secret",
  "smtp_from_email": "school@example.com",
  "smtp_from_name": "School",
  "sms_webhook_url": "https://provider.example/sms",
  "sms_webhook_token": "token",
  "whatsapp_webhook_url": "https://provider.example/whatsapp",
  "whatsapp_webhook_token": "token"
}
```
Email uses the configured SMTP server. SMS and WhatsApp post JSON to the configured webhooks; unset channels report `failed`.

### POST `/notifications/send` — Auth: school roles / internal dispatch
Sends via the configured provider. Module events call `dispatch_event` in-process rather than this HTTP route.

### GET `/notifications/in-app?userId=...&unreadOnly=true` — Auth: any
In-app notifications (FR-11.2).

### PATCH `/notifications/in-app/:id/read` — Auth: any

---

## 14. Audit & Reports (M11)

### GET `/audit/logs?entity=...&entityId=...&from=...&to=...&userId=...` — Role: SCHOOL_ADMIN | PRINCIPAL | SUPER_ADMIN
Full audit trail (FR-8.16, Section 8).

### GET `/audit/grade-history?gradeId=...` — Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER (own)

### GET `/reports/fees?from=...&to=...&classId=...&format=CSV|PDF` — Role: BURSAR | SCHOOL_ADMIN | PRINCIPAL (FR-11.4)

### GET `/reports/attendance?classId=...&streamId=...&term=...&format=CSV|PDF` — Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER

### GET `/reports/grades?classId=...&streamId=...&subjectId=...&term=...&format=CSV|PDF` — Role: SCHOOL_ADMIN | PRINCIPAL | TEACHER

### GET `/reports/promotion?yearFrom=...&yearTo=...&format=CSV|PDF` — Role: PRINCIPAL | SCHOOL_ADMIN

### GET `/dashboard/kpis` — Role: depends on role
Admin (platform KPIs), Principal (academics), Bursar (fees), Teacher (my classes), Student (my grades), Parent (my children) (FR-11.3).

---

## 15. Subscriptions and Admin Operations

### Tenant subscription APIs

- `GET /subscriptions/current` — current plan, expiry and derived access state.
- `GET /subscriptions/plans` — active platform plans.
- `POST /subscriptions/checkout` — roles `SUPER_ADMIN | SCHOOL_ADMIN | PRINCIPAL`. Body uses `snake_case`: `plan_id`, `action`, `method`, optional `phone_number`. Actions are `NEW | RENEW | UPGRADE`; methods are `MOMO | ORANGE | CASH | BANK`.
- `GET /subscriptions/payments/{payment_id}` — payment status for polling.

### Platform subscription APIs

- `GET|POST /platform/subscription-plans` — list/create plans; `?include_inactive=true` for administration.
- `GET|PATCH|DELETE /platform/subscription-plans/{plan_id}` — plan detail, edit, deactivation/delete.
- `GET /platform/subscriptions` — tenant subscriptions.
- `PATCH /platform/subscriptions/{subscription_id}` — support adjustment.
- `POST /platform/subscriptions/payments/{payment_id}/confirm` and `/fail` — platform finance confirmation.
- `GET /platform/subscription-policy` — read-only grace/reminder policy derived from environment settings.

### Admin screens backed by live endpoints

- Tenant dashboard: `GET /reports/dashboard/kpis`, `/admission/students`, `/teachers`, `/fees/invoices`, `/academics/assessments`, `/audit/logs`.
- Platform dashboard: `GET /schools`, `/platform/subscriptions`.
- Fee structures: `GET|POST /fees/structures`, `PATCH /fees/structures/{structure_id}`; classes from `GET /academic/classes`.
- Term locks: `GET /academics/terms/locks`, `POST /academics/terms/lock`, `POST /academics/terms/unlock`; options from `/academic/classes`, `/academic/streams`, `/academic/subjects`.
- Grade records: `GET /academics/assessments`; school administrators, principals and bursars receive read-only mark views.

Grade entry authorization: only `TEACHER` may `POST/PATCH` grades and submit marks for approval. Approval remains a principal/admin workflow. Attempts by non-teachers return `INSUFFICIENT_PERMISSIONS`.

---

## 16. OpenAPI Note

The FastAPI OpenAPI 3.0 spec is auto-generated and served at `/api/docs` (Swagger UI) and `/api/openapi.json`. Request and response field names follow `snake_case`; camelCase examples elsewhere in this document are historical SRS examples and are not the live wire format.

---

**End of API Contract Document.**