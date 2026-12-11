# System Architecture — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0 (POC 1+2+3 Consolidated)  
**Status:** Approved for Development  
**Version:** 1.0

---

## 1. Tech Stack

| Layer | Technology | Version | Rationale |
|-------|-----------|---------|-----------|
| Frontend | Next.js (App Router) | 14+ | SSR/SSG, mobile-responsive, FR/EN i18n, 3-click task goal |
| Frontend Language | TypeScript | 5.x | Type safety, shared types with backend via OpenAPI |
| UI Component Library | shadcn/ui + Tailwind CSS | latest | WCAG AA, accessible, dark/light ready |
| State Management | TanStack Query (Server) + Zustand (Client) | latest | Cache, sync, optimistic updates |
| Backend | NestJS | 10+ | Modular services, decorators, OpenAPI auto-gen, TypeScript |
| Backend Language | TypeScript | 5.x | Shared types with frontend |
| ORM / Migrations | Prisma | latest | Type-safe queries, PostgreSQL 15+, migration versioning |
| Database | PostgreSQL | 15+ | Multi-tenant (school_id isolation), JSONB for flexible audit |
| Cache / Queue | Redis + BullMQ | latest | MoMo callback processing, SMS, PDF generation jobs |
| Auth | JWT (access + refresh) + bcrypt | — | 24h access expiry, role + school_id in claims |
| PDF Generation | Puppeteer / pdfmake | latest | A4 bilingual report cards + receipts with QR |
| File Storage | S3-compatible (MinIO dev / AWS S3 prod) | — | Receipts, report cards, medical notes |
| SMS Gateway | MTN/Orange SMS provider | — | Absence, payment, grade, promotion alerts |
| Payments | MTN MoMo + Orange Money APIs | — | Provider-abstracted adapter pattern |
| API Docs | Swagger/OpenAPI (auto-generated from NestJS) | — | /api/v1, versioned |
| CI/CD | GitHub Actions | — | Lint, typecheck, test, migrate, deploy |

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLIENTS (Web Responsive)                 │
│  Admin / Principal / Bursar / Teacher / Student / Parent        │
│  Next.js App Router · Chrome/Safari/Firefox/Edge · Desktop+Mobile│
└─────────────────────────────────────────────────────────────────┘
                              ↓ HTTPS/WSS
┌─────────────────────────────────────────────────────────────────┐
│                   API GATEWAY + AUTH LAYER                        │
│  JWT validation · Role Check (RBAC) · Tenant Check (school_id)   │
│  Rate Limiting · Audit Logging · CORS · Compression              │
│  NestJS Guards: AuthGuard, RolesGuard, TenantGuard               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                     CORE SERVICES (NestJS Modules)               │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │
│  │ Identity│ │ Academic│ │ Teachers│ │ Admission │ │Academics│ │
│  │ & Tenan-│ │ Structure│ │ Mgmt    │ │ & Enroll-│ │ (Assess-│ │
│  │ cy      │ │         │ │         │ │ ment      │ │ ments,  │ │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘   │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │
│  │Attendance│ │  Fees & │ │ Promotion│ │  Report │ │Notifica- │ │
│  │ & Timeta-│ │ Payments│ │ Engine   │ │  Cards  │ │ tions   │ │
│  │ ble      │ │         │ │         │ │ & PDFs  │ │ & SMS   │ │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘   │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ Parent Portal Service (multi-child, messaging, justify)   │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    DATA LAYER (PostgreSQL 15+)                   │
│  All tables: school_id, created_at, updated_at                    │
│  Row-level tenant isolation via WHERE school_id = :jwt.school_id  │
│  No hard deletes for payments/grades/enrollments (Reversal only) │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                  EXTERNAL INTEGRATIONS                            │
│  MTN MoMo · Orange Money · SMS Gateway · S3 File Storage · PDF   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Module Decomposition (from SRS Section 3.2)

| Module | Sub-modules | Dependencies (must be built first) |
|--------|-------------|-------------------------------------|
| M1 Identity & Tenancy | Schools, Users, Roles, Parent Links, Auth, Password Reset | — (root) |
| M2 Academic Structure | Classes, Streams, Classrooms, Subjects, Stream Assignments | M1 |
| M3 Teachers | Teacher CRUD, Teacher Assignments, Form Masters | M1, M2 |
| M4 Admission & Enrollment | Admission Wizard, Enrollment, Capacity Check, Transfer | M1, M2, M7 (invoice auto-create) |
| M5 Academics | Assessments, Grades, Grade History, Remark Rules, Report Cards | M1, M2, M3 |
| M6 Attendance & Timetable | Student Attendance, Teacher Attendance, Timetable Generator | M1, M2, M3 |
| M7 Fees & Payments | Fee Structures, Invoices, Payments (Cash/MoMo), Receipts, Reconciliation | M1, M2, M4 |
| M8 Promotion | Promotion Rules, Promotion Engine, Promotion Results, Track/Series Choice | M1, M2, M4, M5, M7 |
| M9 Notifications | SMS, In-app Messages, Email | M1 |
| M10 Parent Portal | Multi-child Dashboard, Pay, Download, Justify, Choose Track | M1, M4, M5, M7, M8 |
| M11 Audit & Reports | Audit Logs, Export (CSV/PDF), Dashboard KPIs | M1 (all modules emit events) |

**Dependency rule:** A module's backend service is only scaffolded after all modules in its dependency column are stable. Frontend feature screens follow the same order — backend endpoints for a module must exist (or be mocked) before the corresponding frontend screen is built.

---

## 4. Data Flow

### 4.1 Authenticated Request Flow
1. Client sends request with `Authorization: Bearer <access_token>`
2. API Gateway validates JWT, extracts `user_id`, `role`, `school_id`
3. RBAC guard checks role permission on endpoint
4. Tenant guard injects `school_id` into every repository query (`WHERE school_id = ?`)
5. Controller → Service → Prisma → PostgreSQL
6. Side effects (SMS, email, PDF, queue job) dispatched after DB commit
7. Response envelope: `{ success, data, meta, error }`

### 4.2 MoMo Payment Flow (async)
1. Frontend → `POST /fees/payments/momo/initiate`
2. API validates invoice balance/ownership, inserts `payments` (PENDING)
3. API calls MoMo provider `initiate`, returns `201 {paymentId, status: PENDING}`
4. Parent approves on phone; MoMo sends webhook `POST /fees/payments/momo/callback`
5. API verifies signature/IP, enqueues `ProcessMoMoCallback` job (BullMQ), returns `200 OK` immediately
6. Worker verifies via MoMo API, updates payment/invoice, generates receipt PDF (S3), sends SMS, writes audit log
7. Frontend polls `GET /fees/payments/:id` or receives WS update → shows receipt download

### 4.3 Grade Entry Flow
1. Teacher → `POST /academics/grades` (only for assigned subject+stream)
2. API validates `0 <= mark <= max_mark`, term not locked
3. API inserts grade, writes `grade_history`
4. API auto-calculates term average, rank, mention; applies remark_rules
5. Frontend refreshes grade view via TanStack Query invalidation

### 4.4 Promotion Flow
1. Principal → `POST /promotion/run`
2. Engine processes all students: annual average, failed subjects, attendance, fees balance, exam gate
3. Writes `promotion_results`, creates new `enrollments` row for next year
4. Parents pick Track/Series via portal for transition years
5. Principal approves/adjusts on dashboard

---

## 5. Deployment Architecture

```
┌──────────────┐      ┌──────────────┐
│   CDN /      │      │  Load        │
│   Edge Cache │──────│  Balancer    │
└──────┬───────┘      └──────┬───────┘
       │                     │
       ▼                     ▼
┌───────────────────────────────────────┐
│   Frontend (Next.js) — Vercel/Railway │
│   (static + SSR edges, school subdom- │
│   ain or path-based tenant routing)   │
└───────────────────────────────────────┘
       │
       ▼
┌───────────────────────────────────────┐
│   Backend (NestJS) — stateless pods   │
│   Horizontal autoscaling (CPU/RAM)    │
└───────────────────────────────────────┘
       │
   ┌───┴───┬───┬───────────────┐
   ▼       ▼   ▼               ▼
 PostgreSQL   Redis         S3 / Object
 (Primary +   (Cache +      Storage
  Read Replica) BullMQ)      (Receipts, PDFs)
   │
   ▼
External: MTN MoMo, Orange Money, SMS Gateway
```

**Environments:** dev → staging → production  
**Migrations:** Prisma migrate deployed as part of backend release (one-shot, before pod rollout)  
**Backups:** Daily snapshot + PITR 7 days (NFR-3)

---

## 6. Tenant Isolation Strategy

- Single database, single schema, `school_id` column on every core table.
- Every repository method receives `school_id` from JWT; query builder auto-appends `WHERE school_id = $1`.
- DB-level: Foreign keys reference `school_id`-scoped parents; no cross-tenant joins possible by construction.
- Super Admin (platform) can view all tenants but school-internal grades require explicit grant (audit-logged).
- No hard delete: `status` soft-delete + `deleted_at` for audit; payments/grades/enrollments never hard-deleted.

---

## 7. Cross-Cutting Concerns

| Concern | Implementation |
|---------|---------------|
| AuthN/AuthZ | JWT access (24h) + refresh (7d), bcrypt hashing, RBAC guards, tenant scoping |
| Audit | `audit_logs` table + `grade_history` table; immutable append-only |
| Validation | Zod (frontend) + class-validator / Prisma constraints (backend) |
| Error handling | Standard envelope `{success, data, meta, error}`; HTTP status mapping |
| i18n | FR/EN toggle per user + per school section; resource files |
| Rate limiting | Per-IP + per-user (auth endpoints stricter) |
| Observability | Structured logs (pino), request IDs, health endpoints `/health`, `/ready` |

---

## 8. Non-Functional Requirement Mapping

| NFR | Target | Architectural Enforcement |
|-----|--------|--------------------------|
| NFR-1 Performance | Page <2s; Promotion 1000 students <5s; MoMo callback <2s; Report cards 45 students <10s | Stateless API, async queue for heavy work, DB indexes on `school_id` + foreign keys |
| NFR-2 Scalability | 100 schools, 100k students, 10k concurrent | Stateless pods, horizontal autoscaling, read replicas |
| NFR-3 Availability | 99.5%, daily backup, PITR 7d | Multi-AZ DB, daily snapshots, PITR |
| NFR-4 Security | bcrypt, JWT 24h, HTTPS, parameterized queries, rate limit, tenant isolation | Prisma parameterized queries, JWT guards, `school_id` on every query |
| NFR-5 Privacy | Role-scoped data, no cross-tenant leak | Tenant-scoped queries, RBAC, audit |
| NFR-6 Usability | Mobile-first, FR/EN, 3-click max, WCAG AA | Responsive shadcn/ui, i18n, navigation depth ≤ 3 |
| NFR-7 Reliability | No data loss, immutable audit, idempotent MoMo | `momo_transaction_id` unique, no hard deletes, audit logs |
| NFR-8 Maintainability | Modular, /api/v1, migrations, 80% test coverage (Fees, Promotion, Grading) | NestJS modules, Prisma migrations, Jest |
| NFR-9 Compatibility | Chrome/Safari/Firefox/Edge, desktop+mobile, PDF accents | Responsive web, Puppeteer PDF with UTF-8 fonts |

---

## 9. Interface Summary

| Interface | Protocol | Owner | Notes |
|-----------|----------|-------|-------|
| Client → API | HTTPS REST + JSON | Both | `/api/v1`, JWT auth |
| API → PostgreSQL | TCP/Prisma | Backend | Parameterized only |
| API → Redis/BullMQ | TCP | Backend | Async jobs |
| API → MTN MoMo / Orange Money | HTTPS REST | Backend | Adapter per provider, webhook callback |
| API → SMS Gateway | HTTPS REST | Backend | Template-based |
| API → S3 | HTTPS (S3 SDK) | Backend | Presigned URLs for download |
| Client → S3 (download) | HTTPS | Frontend | Presigned URL, logs download |

**End of System Architecture Document.**