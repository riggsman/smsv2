# Project Structure — CBS School Management System

**Repository:** Monorepo (recommended) or two repos  
**Version:** 1.0

---

## Option A: Monorepo (Recommended)

```
smsv2/
├── docs/                              # All specification documents
│   ├── architecture/system-architecture.md
│   ├── api/api-contract.md
│   ├── database/schema.md
│   ├── frontend/architecture.md
│   ├── backend/architecture.md
│   ├── security/security-audit.md
│   └── planning/development-phases.md
├── backend/                           # NestJS API
│   ├── src/
│   ├── prisma/
│   │   ├── schema.prisma
│   │   └── migrations/
│   ├── test/
│   ├── docker-compose.yml             # postgres + redis + minio (local dev)
│   ├── package.json
│   ├── tsconfig.json
│   ├── nest-cli.json
│   └── .env.example
├── frontend/                          # Next.js App Router
│   ├── app/
│   ├── components/
│   ├── lib/
│   ├── types/generated/               # OpenAPI-generated types
│   ├── public/locales/                # fr.json, en.json
│   ├── package.json
│   ├── next.config.ts
│   ├── tailwind.config.ts
│   └── tsconfig.json
├── shared/                            # (Optional) shared types, zod schemas, constants
├── .github/workflows/                 # CI: lint, typecheck, test, migrate, build
├── .kilo/                             # Kilo config (commands, agents, skills)
├── kilo.json
├── AGENTS.md
├── README.md
├── package.json                       # workspace root (if monorepo tool used)
└── .gitignore
```

## Option B: Two Repos

- `smsv2-backend` — NestJS API + Prisma + migrations
- `smsv2-frontend` — Next.js App Router

Shared contract via published OpenAPI spec or a `shared-types` package consumed by both.

---

## Environment Variables (Backend)

```
DATABASE_URL=postgresql://user:pass@localhost:5432/cbs?schema=public
REDIS_URL=redis://localhost:6379
JWT_SECRET=<strong-secret>
JWT_REFRESH_SECRET=<strong-secret>
MOMO_API_KEY=...
MOMO_API_USER=...
ORANGE_API_KEY=...
SMS_API_KEY=...
S3_BUCKET=cbs-receipts
S3_ENDPOINT=http://localhost:9000   # MinIO in dev
S3_ACCESS_KEY=...
S3_SECRET_KEY=...
BASE_URL=http://localhost:3000
FRONTEND_URL=http://localhost:3000
PORT=4000
```

## Environment Variables (Frontend)

```
NEXT_PUBLIC_API_URL=http://localhost:4000/api/v1
NEXT_PUBLIC_APP_NAME=CBS
NEXT_PUBLIC_DEFAULT_LANG=FR
```

---

## Recommended Local Dev Stack (docker-compose)

- PostgreSQL 15
- Redis 7
- MinIO (S3-compatible) for receipts/report cards in dev

Run: `docker compose up -d` in `backend/`

---

## CI Pipeline (GitHub Actions)

1. Lint (ESLint + Prettier check) — backend + frontend
2. Typecheck (`tsc --noEmit`) — backend + frontend
3. Prisma migrate (test DB)
4. Tests (Jest backend / Vitest frontend)
5. Build (Next.js build + NestJS build)
6. Deploy to staging on main merge

---

## Definition of Done (per phase)

- [ ] Backend endpoints implemented + Swagger documented
- [ ] Migrations applied + seed data
- [ ] Unit + integration tests passing (80% coverage for fees/promotion/grading)
- [ ] Frontend screens built consuming live endpoints
- [ ] Lint + typecheck clean
- [ ] Phase acceptance criteria demoed
- [ ] Security checklist items for phase reviewed

---

**End of Project Structure Document.**