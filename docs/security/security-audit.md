# Security & Audit Document — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0 Section 8 (Security & Audit)  
**Version:** 1.0

---

## 1. Authentication

| Control | Requirement | Implementation |
|---------|-------------|----------------|
| Credentials | phone/email + password + role | `/auth/login` validates against `users` table |
| Password storage | bcrypt hashed | bcrypt salt 12; plaintext never logged |
| Token | JWT with `user_id`, `role`, `school_id` | Access: 24h expiry; Refresh: 7d, httpOnly cookie |
| Re-auth on sensitive ops | — | Re-enter password for deletion/reversal (future) |
| Failed login audit | Every failed login logged | `audit_logs` action = LOGIN_FAILURE |
| Password reset | SMS or email | Time-limited token (15 min), single-use |

---

## 2. Authorization (RBAC)

Roles and their boundaries (from SRS 2.2):

| Role | Can | Cannot |
|------|-----|--------|
| Super Admin (Platform) | Create schools, manage tenants, view platform stats | See school internal grades without permission |
| School Admin | Create classes, streams, classrooms, subjects, teachers, students, fee structures, remark rules, promotion rules | Delete audit logs, edit MoMo payments |
| Principal | Lock terms, generate report cards, approve promotion, view all, manage teacher attendance | Edit grades after lock without audit, edit MoMo payments |
| Bursar | Create invoices, record cash payments, view MoMo payments, export fee reports | Create/edit/delete MoMo payments, edit grades |
| Teacher | Create assessments, enter marks for assigned streams, mark attendance, view own timetable + attendance | Enter marks for unassigned subjects/streams, edit grades after lock, see other teachers' salary |
| Student | View own grades, report cards, fees, receipts, timetable, attendance, promotion decision; pay via MoMo; download | Edit grades/fees, see other students' data |
| Parent | View all linked children, pay via MoMo, download receipts + report cards, justify absence, pick Track/Series, message teacher (if enabled) | Edit grades/fees, see other students, see teacher attendance |

**Enforcement:** `RolesGuard` (NestJS) + `TenantGuard` (school_id from JWT). Denied = 403 `ROLE_FORBIDDEN` or `TENANT_MISMATCH`.

---

## 3. Tenant Isolation

- Single database, `school_id` on every core table.
- Prisma middleware auto-injects `WHERE school_id = :jwt.school_id` on all queries.
- Fail-closed: any query missing `school_id` is rejected.
- Foreign keys `ON DELETE RESTRICT` prevent cross-tenant orphan references.
- Super Admin cross-tenant access explicitly flagged and audit-logged.

---

## 4. Audit Logging (immutable, append-only)

**`audit_logs` table:**
- `id`, `school_id`, `user_id` (nullable), `action`, `entity`, `entity_id`, `old_value` (JSON), `new_value` (JSON), `ip`, `at`

Logged events (SRS Section 8):
- Every login, logout, failed login
- Every grade change (`grade_history`: old mark, new mark, changed by, reason, timestamp)
- Every payment state change (Pending → Confirmed / Failed / Mismatch / Reversed)
- Every promotion decision (with approver)
- Every admission, enrollment, transfer
- Every report card / receipt download (`downloaded_at`, `downloaded_by`)
- Every term lock/unlock

**Immutability:**
- No UPDATE/DELETE on `audit_logs` or `grade_history` (application-enforced; DB trigger recommended).
- Retention: indefinite (compliance with Cameroon Data Protection Law + GDPR principles).

---

## 5. Payment Security

| Control | Requirement | Implementation |
|---------|-------------|----------------|
| MoMo immutability | Confirmed MoMo payments cannot be edited | DB trigger: `BEFORE UPDATE ON payments WHERE method='MOMO' AND status='CONFIRMED' → REJECT` |
| MoMo creation | System only (webhook + tx ID); Bursar view-only | Bursar cannot create/edit/delete MoMo payments (API + DB enforced) |
| Idempotency | `momo_transaction_id` unique | Duplicate callbacks safely ignored |
| Amount safety | Callback amount must match pending payment | Mismatch → status = MISMATCH, invoice NOT updated, alert Bursar + Admin |
| Audit trail | Admission → Invoice → Payment → Receipt → Download | All with timestamps + actors |
| Reversal | System sends request to MoMo; MoMo decides | Old payment stays (Status=Reversed), new payment created if needed; logged |
| No hard delete | Payments never deleted | Only Reversal with reason + audit |

---

## 6. Grade Security

| Control | Requirement | Implementation |
|---------|-------------|----------------|
| Range validation | `0 <= Mark <= Max Mark` | API + DB CHECK constraint; reject out of range |
| Term lock | After lock, teacher cannot edit grades | API guard on `terms.locked`; unlock = Principal + reason + audit |
| Grade history | Every change logged | `grade_history` table; append-only |
| Teacher scope | Teacher enters marks only for assigned subject+stream | `teacher_assignments` enforced in API |
| Post-lock edit | Requires Principal approval + audit | Unlock flow audit-logged |

---

## 7. Data Privacy (NFR-5)

- Students see only own data.
- Parents see only linked children (`parent_links` verified).
- Teachers see only assigned streams.
- No cross-tenant data leak.
- Compliant with Cameroon Data Protection Law + GDPR principles (data minimization, purpose limitation, right to erasure via account deactivation — no hard delete of financial/academic history).

---

## 8. Network & Transport Security

- HTTPS only (TLS 1.2+); enforced at load balancer / ingress.
- HSTS header.
- CORS restricted to allowed origins.
- Rate limiting: auth endpoints 5 req/min; general API 100 req/min per IP/user.
- IP allowlist + signature verification for MoMo webhook.
- SQL injection prevention: Prisma parameterized queries only; no raw string concatenation.
- XSS prevention: Next.js auto-escapes output; content sanitized before render.

---

## 9. Non-Repudiation & Integrity

- All state-changing operations include `user_id` (actor), `ip`, `timestamp`.
- `old_value` / `new_value` JSON snapshots in audit logs.
- Receipt and report card PDFs contain QR code linking to verification URL (`/verify/{id}`).
- Promotion decisions include `approved_by` and `approved_at`.

---

## 10. Backup & Recovery (NFR-3)

- 99.5% uptime target.
- Daily database backup.
- Point-in-time recovery (PITR) 7 days.
- Encrypted backups at rest.

---

## 11. Security Checklist (Pre-Release)

- [ ] JWT secret strong, not committed; rotation plan
- [ ] bcrypt salt >= 12
- [ ] Prisma tenant middleware tested (fail-closed)
- [ ] DB trigger for MoMo immutability deployed
- [ ] Rate limiting on auth endpoints
- [ ] Webhook signature + IP allowlist
- [ ] Audit logs append-only verified
- [ ] Term lock enforced on grade writes
- [ ] HTTPS enforced in all environments
- [ ] CORS origins restricted
- [ ] S3 bucket private; presigned URLs for download
- [ ] Secrets injected via CI/CD / secret manager, not in repo

---

**End of Security & Audit Document.**