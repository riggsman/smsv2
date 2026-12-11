# Frontend Architecture — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0, System Architecture, API Contract  
**Stack:** Next.js 14+ (App Router), TypeScript, Tailwind CSS, shadcn/ui  
**Version:** 1.0

---

## 1. Tech Stack

| Concern | Choice | Version | Notes |
|---------|--------|---------|-------|
| Framework | Next.js (App Router) | 14+ | SSR/SSG, route handlers for webhooks, middleware for auth |
| Language | TypeScript | 5.x | Strict mode; shared types generated from OpenAPI |
| Styling | Tailwind CSS | latest | Utility-first, responsive, dark-mode ready |
| Components | shadcn/ui | latest | Accessible (WCAG AA), Radix primitives |
| Forms | React Hook Form + Zod | latest | Client validation mirroring backend |
| Server State | TanStack Query (v5) | latest | Caching, sync, optimistic updates, invalidation |
| Client State | Zustand | latest | Auth session, language toggle, sidebar, multi-child selection |
| Data Fetching | fetch + generated client (orval/openapi-gen) | latest | Guaranteed contract alignment with `/api/v1` |
| i18n | next-intl / custom | latest | FR/EN toggle per user + per school section |
| PDF View/Download | browser native + jsPDF (optional) | latest | Receipt/report card preview |
| State Sync | TanStack Query + polling (10s for MoMo status) | latest | Webhook-driven async payment confirmation |
| Testing | Vitest + React Testing Library + Playwright | latest | Unit + E2E for POC acceptance criteria |

---

## 2. Directory Structure (Frontend)

```
frontend/
├── app/
│   ├── (auth)/
│   │   ├── login/
│   │   ├── register/
│   │   ├── password-reset/
│   │   └── layout.tsx          // Auth layout (no sidebar)
│   ├── (app)/
│   │   ├── layout.tsx          // Root layout: sidebar, topbar, locale provider
│   │   ├── dashboard/          // Role-based dashboard (KPIs)
│   │   ├── school/             // School settings (SUPER_ADMIN/SCHOOL_ADMIN)
│   │   ├── users/              // User management
│   │   ├── academic/           // Classes, streams, classrooms, subjects, stream assignments
│   │   ├── teachers/           // Teacher CRUD, assignments, form masters
│   │   ├── admission/          // Admission wizard, students, enrollments, parent links
│   │   ├── academics/          // Assessments, grades, remark rules, report cards
│   │   ├── attendance/         // Student attendance, teacher attendance
│   │   ├── timetable/          // Timetable settings, generate, view, publish
│   │   ├── fees/               // Fee structures, invoices, payments, receipts
│   │   ├── promotion/          // Promotion rules, run, results, track choice
│   │   ├── parent/             // Multi-child dashboard, justify absence, messages
│   │   ├── reports/            // CSV/PDF exports
│   │   └── audit/              // Audit logs
│   ├── api/
│   │   └── webhooks/           // MoMo callback, SMS status (Next.js route handlers)
│   └── layout.tsx
├── components/
│   ├── ui/                     // shadcn/ui primitives (button, input, dialog, table, etc.)
│   ├── layout/                 // Sidebar, Topbar, Breadcrumb, LocaleToggle
│   ├── forms/                  // Domain forms (admission wizard, grade entry, payment)
│   ├── tables/                 // Data tables with pagination/filtering
│   ├── charts/                 // Dashboard KPI charts (recharts)
│   └── pdf/                    // PDF preview components
├── lib/
│   ├── api/                    // Generated API client + custom fetch wrapper
│   ├── auth/                   // Auth guard, session, middleware
│   ├── query/                  // TanStack Query keys + hooks per domain
│   ├── store/                  // Zustand stores (auth, language, sidebar, parent-child)
│   ├── validations/            // Zod schemas (mirror backend DTOs)
│   ├── utils/                  // cn(), date formatting, classDisplay builder (Form 1B on the fly)
│   └── i18n/                   // FR/EN translation resources
├── types/
│   └── generated/              // OpenAPI-generated TypeScript types
├── public/
│   ├── locales/                // fr.json, en.json
│   └── images/
├── middleware.ts               // Auth + tenant + language middleware
├── next.config.ts
├── tailwind.config.ts
├── tsconfig.json
└── package.json
```

---

## 3. Architecture Layers

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  Next.js App Router · Server Components (default)            │
│  Client Components only where interactivity needed          │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    State & Data Layer                        │
│  Zustand (auth, language, parent-child selection)            │
│  TanStack Query (server cache, mutations, polling)           │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    API Client Layer                          │
│  Generated OpenAPI client + fetch wrapper                    │
│  Automatic `Authorization: Bearer <token>` header            │
│  Automatic `school_id` from JWT (no client passes it)        │
│  Response envelope normalization                             │
└─────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────┐
│                    Integration Layer                         │
│  MoMo payment polling / webhook status                       │
│  PDF download (signed URL)                                   │
│  SMS/In-app notification badge                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. Auth & Route Protection

- **Middleware (`middleware.ts`):**
  - Public routes: `/auth/*`, `/api/webhooks/*`
  - Protected routes: everything under `/(app)/*` — requires valid JWT
  - Redirects unauthenticated to `/auth/login`
  - Sets `Accept-Language` / locale from user preference or cookie
  - Injects tenant context (school_id) from JWT into request headers for API calls

- **Auth state (Zustand `useAuthStore`):**
  - `accessToken`, `refreshToken`, `user` (id, role, schoolId, name, language)
  - `login()`, `logout()`, `refreshSession()`
  - Token stored in httpOnly cookie (set by backend) + memory store

- **Role-based UI:** Sidebar navigation items rendered conditionally by `user.role`:
  - SUPER_ADMIN: schools, users, platform dashboard
  - SCHOOL_ADMIN: users, academic, teachers, admission, fee structures, promotion rules, remark rules, audit
  - PRINCIPAL: admission, academics, attendance, timetable, promotion run/results, report cards, lock terms
  - BURSAR: fees, invoices, payments, receipts, reversal, fee reports
  - TEACHER: my assignments, assessments, grades, attendance, my timetable
  - STUDENT: my grades, my timetable, my fees, my receipts, my report cards
  - PARENT: children dashboard, pay, justify absence, track choice, messages

---

## 5. Key UI Patterns

| Pattern | Implementation |
|---------|---------------|
| Class/Stream display | `classDisplay = class.name + stream.name` built on the fly (never stored) — utility `buildClassDisplay(classId, streamId)` |
| Capacity indicator | `Form 1A 45/45 FULL` / `Form 1B 32/45 Available` with color badge |
| Admission wizard | Multi-step form (Student Info → Section → Class → Auto Cycle → Track → Series → Stream → Classroom → Confirm), Zod validation per step |
| Grade entry | Grid: students × assessments, inline edit, `0 <= mark <= max_mark` validation, auto-remark display |
| MoMo payment flow | Initiate → polling every 5s (or websocket) → status CONFIRMED → receipt download button |
| Report card PDF | Open in new tab from signed URL; print-friendly A4 |
| Bilingual toggle | FR/EN in header; persists to user preference + localStorage |

---

## 6. Forms & Validation

- All forms use **React Hook Form + Zod**.
- Zod schemas mirror backend DTOs exactly (amounts as number, dates as string, enums as union).
- Validation errors shown inline; backend error codes mapped to field errors.
- Async validation for: stream capacity check, duplicate enrollment, term lock status.

---

## 7. Performance Targets (NFR-1, NFR-6)

- First paint < 2s; Time to Interactive < 3s on 3G mobile.
- Page navigation < 1s (Next.js client-side transitions).
- 3 clicks max to core tasks: Pay, View Grades, Mark Attendance.
- Optimistic updates for grade entry and attendance marking (rollback on error).
- Polling interval 5s for MoMo payment status (target confirmation < 2s end-to-end via backend queue).

---

## 8. Mobile Responsiveness

- Mobile-first design; single-column layout on < 768px.
- Sidebar collapses to drawer on mobile.
- Tables scroll horizontally; critical cards stack vertically.
- Touch targets ≥ 44px.
- PWA-ready manifest (installable, offline shell — offline mode out of scope v1).

---

## 9. Testing Strategy

| Layer | Tool | Coverage Target |
|-------|------|-----------------|
| Unit (utils, validations) | Vitest | 80% |
| Component (RTL) | React Testing Library | 70% |
| E2E (critical paths) | Playwright | POC acceptance criteria (SRS 9.4) |

Critical E2E paths:
1. Admit student as Form 1B → enrollment + invoice created
2. Pay via MoMo → receipt auto-generated < 2s → download
3. Teacher enters 15/20 → remark auto-appears → student sees it
4. Teacher marks absent → parent SMS → attendance % updates
5. Timetable generated → no double-booking → view
6. Promotion run → Form 1 → Form 2 auto; Form 3 → Awaiting Track
7. Parent sees 2 children → pays → downloads receipt + report card

---

**End of Frontend Architecture Document.**