# Cameroon Bilingual School Management System (CBS)

Multi-tenant, bilingual (FR/EN) school management SaaS for Primary, Secondary, and University institutions in Cameroon.

## Stack

- **Backend:** FastAPI (Python 3.11) + SQLAlchemy 2.0 (async) + PostgreSQL 15 + Alembic + Redis + Celery
- **Frontend:** Next.js 15 (App Router) + TypeScript + Tailwind CSS + shadcn/ui + TanStack Query + Zustand
- **Auth:** JWT (access 24h + refresh 7d), bcrypt, RBAC + tenant scoping
- **Payments:** MTN MoMo + Orange Money (provider-abstracted, webhook-driven)
- **Storage:** S3-compatible (MinIO dev / AWS S3 prod)

## Project Structure

```
smsv2/
├── backend/                 # FastAPI API
│   ├── app/
│   │   ├── core/            # config, security, database, exceptions, tenant
│   │   ├── db/
│   │   │   └── models/      # SQLAlchemy models (identity, academic_structure, teachers, enrollment, academics, attendance, fees, promotion)
│   │   ├── modules/         # Route modules (auth, schools, users, academic_structure, teachers, admission, academics, attendance, timetable, fees, promotion, notifications, parent_portal, reports, audit)
│   │   └── main.py          # FastAPI app factory
│   ├── alembic/             # Database migrations
│   ├── docker-compose.yml   # Postgres + Redis + MinIO
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── .env.example
├── frontend/                # Next.js App Router
├── docs/                    # Specification documents
│   ├── architecture/
│   ├── api/
│   ├── database/
│   ├── frontend/
│   ├── backend/
│   ├── security/
│   └── planning/
├── srs.md                   # Software Requirements Specification
└── kilo.json                # Project config
```

## Quick Start

### Backend
```bash
cd backend
cp .env.example .env
# Edit .env with your values
docker compose up -d          # Start Postgres, Redis, MinIO
pip install -e .              # Install backend
alembic upgrade head          # Run migrations
uvicorn app.main:app --reload # Start API on :8000
```

API docs (when `DOCS_ENABLED=true`): http://localhost:8000/api/docs

### Frontend
```bash
cd frontend
npm install
npm run dev                   # Start on :3000
```

## Production (local, non-CI)

Prerequisites: Python 3.11 venv at `backend/env`, Node 20+, Docker for backing services. Runtime configuration must be supplied externally.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/build-prod.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migrate-prod.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-prod.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-prod.ps1
```

Stop with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/stop-prod.ps1
```

Logs: `backend/logs/backend.out.log`, `backend/logs/backend.err.log`, `frontend/logs/frontend.out.log`, `frontend/logs/frontend.err.log`.

Health: `GET http://127.0.0.1:8000/health`; readiness: `GET http://127.0.0.1:8000/ready`.

## Development Plan

See `docs/planning/development-phases.md` for the 10-phase dependency-first plan.

## POC Acceptance Criteria

See `docs/planning/development-phases.md` Phase 10 and SRS Section 9.4.

owner@edusphere.local
Owner#2026

principal@edusphere.local
Principal#2026

vice@edusphere.local
Vice#2026

bursar@edusphere.local
Bursar#2026

teacher@edusphere.local
Teacher#2026

Role	Email	Password
Student	student@edusphere.local	Student#2026
Parent	parent@edusphere.local	Parent#2026