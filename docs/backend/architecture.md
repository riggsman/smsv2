# Backend Architecture — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0, System Architecture, API Contract, Database Schema  
**Stack:** NestJS, TypeScript, Prisma, PostgreSQL 15+, Redis + BullMQ  
**Version:** 1.0

---

## 1. Tech Stack

| Concern | Choice | Version | Notes |
|---------|--------|---------|-------|
| Framework | NestJS | 10+ | Modular services, decorators, guards, pipes, interceptors |
| Language | TypeScript | 5.x | Strict mode; shared types with frontend via OpenAPI |
| ORM | Prisma | latest | Type-safe queries, migrations, PostgreSQL 15+ |
| Database | PostgreSQL | 15+ | Single DB, multi-tenant via `school_id`, read replicas optional |
| Cache / Job Queue | Redis + BullMQ | latest | MoMo callback processing, SMS, PDF generation, promotion engine |
| Auth | JWT (access 24h + refresh 7d) + bcrypt | — | `@nestjs/passport`, `@nestjs/jwt` |
| Validation | class-validator + class-transformer | — | DTO validation pipes |
| API Docs | @nestjs/swagger | latest | OpenAPI 3.0 at /api/docs |
| PDF | Puppeteer | latest | A4 bilingual report cards + receipts with QR |
| File Storage | @aws-sdk/client-s3 (MinIO dev, S3 prod) | — | Presigned URLs for download |
| SMS | HTTP client to SMS gateway | latest | Template-based |
| MoMo/Orange | HTTP client (adapter pattern) | latest | Provider-abstracted |
| Testing | Jest + Supertest | latest | 80% coverage: Fees, Promotion, Grading |
| Logging | pino | latest | Structured logs, request IDs |

---

## 2. Directory Structure (Backend)

```
backend/
├── src/
│   ├── common/
│   │   ├── decorators/         // CurrentUser, Roles, SchoolId, SkipAuth
│   │   ├── guards/             // AuthGuard, RolesGuard, TenantGuard, RateLimitGuard
│   │   ├── interceptors/       // TransformInterceptor (envelope), LoggingInterceptor, AuditInterceptor
│   │   ├── pipes/              // ValidationPipe, TrimPipe
│   │   ├── exceptions/         // HttpExceptionFilter, BusinessException, Error codes
│   │   ├── utils/              // uuid, date, hash, buildClassDisplay
│   │   └── constants/          // roles, statuses, fee types, attendance statuses
│   ├── config/
│   │   ├── configuration.ts    // env validation (joi/zod)
│   │   └── validation.schema.ts
│   ├── modules/
│   │   ├── auth/               // register, login, refresh, logout, password reset
│   │   ├── schools/            // CRUD schools (SUPER_ADMIN)
│   │   ├── users/              // CRUD users + roles
│   │   ├── academic-structure/ // classes, streams, classrooms, subjects, stream assignments
│   │   ├── teachers/           // teacher CRUD, assignments, form masters
│   │   ├── admission/          // students, enrollments, parent links, capacity check
│   │   ├── academics/          // assessments, grades, grade history, remark rules, report cards, term lock
│   │   ├── attendance/         // student attendance, teacher attendance
│   │   ├── timetable/          // settings, generate (conflict detection), publish
│   │   ├── fees/               // fee structures, invoices, cash payments, momo, receipts, reversal
│   │   ├── promotion/          // promotion rules, engine, results, track choice
│   │   ├── notifications/      // SMS, in-app
│   │   ├── parent-portal/      // children dashboard, justify absence, messages
│   │   ├── reports/            // CSV/PDF exports, dashboard KPIs
│   │   └── audit/              // audit logs
│   ├── jobs/                   // BullMQ processors
│   │   ├── process-momo-callback.job.ts
│   │   ├── generate-report-card.job.ts
│   │   ├── generate-receipt.job.ts
│   │   ├── run-promotion.job.ts
│   │   ├── generate-timetable.job.ts
│   │   ├── send-sms.job.ts
│   │   └── timeout-pending-payments.job.ts
│   ├── adapters/
│   │   ├── momo.adapter.ts     // MTN MoMo
│   │   ├── orange-money.adapter.ts
│   │   ├── sms-gateway.adapter.ts
│   │   ├── pdf-generator.adapter.ts
│   │   └── storage.adapter.ts  // S3
│   ├── prisma/
│   │   ├── prisma.service.ts
│   │   ├── prisma.middleware.ts // tenant scoping (auto school_id)
│   │   └── migrations/
│   ├── main.ts                 // Bootstrap, validation pipe, swagger, global filters
│   └── app.module.ts           // Module imports
├── test/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── prisma/
│   ├── schema.prisma
│   └── migrations/
├── .env.example
├── docker-compose.yml          // postgres + redis + minio
├── package.json
├── tsconfig.json
└── nest-cli.json
```

---

## 3. Module Architecture (NestJS)

Each module follows:
```
module/
├── module.module.ts            // Providers, imports, exports
├── module.controller.ts        // REST endpoints (@Controller, roles/guards)
├── module.service.ts           // Business logic (transactions)
├── module.repository.ts        // Prisma wrapper (optional; service calls prisma directly)
├── dto/                        // Create/Update/Response DTOs (class-validator)
├── entities/                   // TypeScript types (Prisma-generated)
├── guards/                     // Module-specific guards
├── interfaces/
└── module.spec.ts
```

**Cross-module calls:** via exported services only (no direct controller-to-controller). Event-driven where loose coupling needed (e.g., grade published → notification service).

---

## 4. Tenant Isolation Enforcement

**Prisma Middleware (`prisma.middleware.ts`):**
- On every query, injects `school_id` from `REQUEST` context (set by `TenantGuard` from JWT).
- Auto-appends `WHERE school_id = $1` to all find queries on models with `school_id`.
- Blocks any query missing `school_id` (fail-closed).
- Super Admin can bypass with explicit `bypassTenant: true` flag (audit-logged).

**Repository pattern:** all find methods accept `schoolId: string` as first param; service layer never omits it.

---

## 5. Auth & Authorization

- **AuthGuard:** validates JWT access token; populates `req.user` (`userId`, `role`, `schoolId`).
- **RolesGuard:** matches `req.user.role` against endpoint-required roles (set via `@Roles()` decorator).
- **TenantGuard:** extracts `schoolId` from JWT, sets Prisma context, rejects cross-tenant resource access.
- **SkipAuth:** public endpoints (register, login, MoMo webhook, receipt public verification).

**JWT payload:**
```json
{ "userId": "uuid", "schoolId": "uuid", "role": "TEACHER", "iat": ..., "exp": ... }
```
Access: 24h. Refresh: 7d. Refresh token stored httpOnly cookie + hashed in DB (or Redis blocklist on logout).

---

## 6. Job Queue (BullMQ + Redis)

| Job | Trigger | Concurrency | Retries |
|-----|---------|-------------|---------|
| `process-momo-callback` | MoMo webhook | 10 | 3 (exponential) |
| `generate-receipt` | Payment confirmed | 5 | 3 |
| `generate-report-card` | Principal generate | 3 | 2 |
| `run-promotion` | Principal run promotion | 1 | 2 |
| `generate-timetable` | Admin generate | 2 | 2 |
| `send-sms` | Attendance absence, payment, grade, promotion | 20 | 3 |
| `timeout-pending-payments` | Scheduled (every 10 min) | 1 | 1 |

**MoMo callback processing (NFR-1: <2s):**
1. Webhook controller verifies signature + IP → enqueues job → returns `200 OK` immediately.
2. Job locks payment row (`FOR UPDATE`), checks idempotency (`momo_transaction_id` unique).
3. Verifies with provider API; if SUCCESS + amount match → confirm payment, update invoice, generate receipt (S3), send SMS, notify bursar, write audit log.

---

## 7. Transactions & Data Integrity

- All multi-table writes wrapped in Prisma `$transaction`.
- Admission: create student → enrollment → invoice → fee structure line items → audit log (one transaction).
- Grade entry: insert grade → insert grade_history → update assessment stats → audit log (one transaction).
- Payment cash: insert payment → update invoice paid/balance → generate receipt → audit log (one transaction).
- Promotion: read all students → compute decisions → write promotion_results → create new enrollments → audit log (one transaction per school/year).

---

## 8. PDF Generation

- **Receipt PDF:** Thermal + A4, receipt number, student, class, amount, method, MoMo Tx ID, bursar/system, school stamp, QR code (verify URL).
- **Report Card PDF:** A4, bilingual (FR/EN per section), subjects, Seq1/Seq2, average, remark, overall average, rank, mention, overall remark, principal signature, QR code.
- Generated asynchronously (BullMQ), uploaded to S3, presigned URL returned to client.
- Fonts: UTF-8 capable for French accents (NFR-9).

---

## 9. Security Controls

| Control | Implementation |
|---------|---------------|
| Password hashing | bcrypt (salt 12) |
| JWT | access 24h, refresh 7d, signed RS256/HS256 |
| HTTPS only | Enforced at load balancer / proxy |
| SQL injection | Prisma parameterized queries only |
| XSS | Output encoding; Angular-style sanitization not needed (Next.js auto-escapes) |
| Rate limiting | `@nestjs/throttler` — auth endpoints stricter (5/min) |
| Tenant isolation | Prisma middleware + DB FKs `ON DELETE RESTRICT` |
| Immutable payments | DB trigger: `BEFORE UPDATE ON payments WHERE method='MOMO' AND status='CONFIRMED' → REJECT` (SRS 8) |
| Term lock | API guard: no grade writes after `terms.locked = true` |
| Audit | `audit_logs` append-only; `grade_history` append-only |
| MoMo idempotency | `momo_transaction_id` unique; duplicate webhooks ignored |

---

## 10. Health & Observability

- `GET /health` — DB connectivity (Prisma `$queryRaw 'SELECT 1'`), Redis ping.
- `GET /ready` — Same + migrations applied check.
- Structured logs with `requestId`, `userId`, `schoolId`, `action`, `duration`.
- Error filter maps business exceptions to standard envelope `{success, data, meta, error}`.

---

## 11. Testing Strategy (NFR-8)

| Layer | Tool | Target Coverage |
|-------|------|-----------------|
| Unit (services, adapters) | Jest | 80% overall; 100% for fees, promotion, grading |
| Integration (controllers + DB) | Jest + Supertest (test DB) | All happy paths + error codes |
| E2E (critical flows) | Jest + Supertest | POC acceptance criteria (SRS 9.4) |

Critical test suites:
- `fees.module.spec.ts` — cash payment, MoMo initiate, callback (success/mismatch/duplicate), reversal
- `promotion.module.spec.ts` — engine decisions (promoted/repeat/council/blocked/graduated), fees block, exam gate
- `academics.module.spec.ts` — grade entry range, auto-average, rank, remark rules, term lock

---

## 12. Deployment & Release

- Stateless API pods; horizontal autoscaling (CPU > 70%).
- Prisma migrations run as one-shot job before pod rollout (`prisma migrate deploy`).
- Environment variables: `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET`, `MOMO_API_KEY`, `ORANGE_API_KEY`, `SMS_API_KEY`, `S3_BUCKET`, `S3_ENDPOINT`, `BASE_URL`.
- Secrets never committed; injected via CI/CD or secret manager.

---

**End of Backend Architecture Document.**