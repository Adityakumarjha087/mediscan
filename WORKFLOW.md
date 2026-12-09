# How MediScan works

MediScan is a React single-page app talking to a Django REST API. A user uploads a lab report (PDF or
image); the backend extracts every test, normalises names and units, flags each value against a reference
range, writes plain-language explanations grounded in a curated knowledge base, and stores everything
encrypted in PostgreSQL. Everything below is taken from the code in this repository.

## Architecture overview

| Part | Location | Runs on (live) | Runs on (local) |
|------|----------|----------------|-----------------|
| SPA (React 19, Vite, Tailwind v4, TanStack Query, Recharts, PWA) | `frontend/` | Vercel (static build) | Vite dev server or nginx container |
| API (Django 5.2, DRF, SimpleJWT, django-allauth, gunicorn) | `backend/` | Render web service (Docker, `backend/Dockerfile`) | `docker compose` or `manage.py runserver` |
| Background jobs (Celery worker + beat) | `backend/apps/reports/tasks.py` | not deployed: `CELERY_TASK_ALWAYS_EAGER=true`, jobs run inline in the request | `worker` compose service |
| Database (PostgreSQL + pgvector) | migrations in `backend/apps/*/migrations` | hosted Postgres (Neon) via `DATABASE_URL` | `pgvector/pgvector:pg17` container |
| Cache / broker (Redis) | `REDIS_URL`, `CELERY_BROKER_URL` | not configured: local-memory cache | `redis` compose service |
| Encrypted report files | `backend/apps/reports/storage.py` | container disk (`MEDIA_ROOT`) | `media` volume |

The SPA always calls relative URLs (`/api/...`). On Vercel, `frontend/vercel.json` rewrites `/api/*`,
`/accounts/*`, `/admin/*` and `/static/*` to the Render backend, so the browser sees one origin and the
refresh-token cookie stays first-party. Locally the Vite dev server (`VITE_API_PROXY`) or nginx
(`frontend/nginx.conf`) does the same proxying.

## Request and data flow

```mermaid
flowchart TD
  U[Browser: React SPA] -->|"/api/* (JWT access token in memory,<br/>refresh token in httpOnly cookie)"| V[Vercel rewrites / nginx / Vite proxy]
  V --> API[Django REST API<br/>gunicorn]
  API --> AUTH[accounts: register, login, refresh, Google OAuth]
  API --> PROF[profiles: family members]
  API --> REP[reports: upload, results, insights, trends, shares, export]
  REP -->|"enqueue on commit<br/>(inline when eager)"| TASK[process_report_task]
  TASK --> ING[ingest: PyMuPDF text layer<br/>else Tesseract OCR]
  ING --> EXT[LLM provider extract<br/>rule-based offline fallback]
  EXT --> NORM[medical: normalise names + units,<br/>flag vs printed or curated range]
  NORM --> RAG[RAG: pgvector similarity over KnowledgeChunk]
  RAG --> GEN[explanations + doctor questions]
  GEN --> SAFE[safety filter: strip diagnosis / dosage]
  SAFE --> DB[(PostgreSQL + pgvector<br/>Fernet-encrypted fields)]
  REP --> FILES[(Encrypted report blobs)]
  API --> DB
```

Upload sequence: `POST /api/reports/` checks magic bytes and size, de-duplicates by SHA-256, encrypts and
stores the file, creates a `LabReport` with status `pending` and returns `202`. After the transaction
commits, `process_report_task` runs `apps/reports/services/pipeline.py::process_report`. The SPA polls
`GET /api/reports/{id}/` until the status is final, then loads `/api/reports/{id}/insights/?lang=en|hi|es`.
A Celery beat job (`requeue_stale_reports`) re-queues reports stuck in processing for longer than
`REPORT_STALE_MINUTES`.

## Main components

### Backend (`backend/`)

| App | Responsibility |
|-----|----------------|
| `config/` | Settings (all configuration from environment variables), URL routing, Celery app, WSGI/ASGI |
| `apps/accounts` | Email-based `User` model, registration with email verification (allauth), JWT login with rotating refresh cookie, Google login adapter, account export and full deletion (`/api/account/`) |
| `apps/profiles` | `FamilyProfile`: one account manages several people; sex is used for sex-specific ranges |
| `apps/reports` | Upload/list/detail/delete of `LabReport`, results, insights, trends, share links, PDF/JSON export, demo seeding and the extraction benchmark (management commands) |
| `apps/reports/services` | `ingest` (text layer / OCR), `pipeline` (extract, normalise, flag), `insights` (explanations, doctor questions), `trends`, `export` |
| `apps/medical` | Biomarker catalogue, reference ranges, unit conversions, knowledge chunks for RAG; `load_reference_data` command; `normalize.py`, `units.py`, `rag.py` |
| `apps/ai` | Provider interface and implementations selected by `LLM_PROVIDER` (`fake` offline provider by default), prompts, response parsing, embeddings (offline hashing or hosted), output safety filter |
| `apps/core` | Health check, audit log, Fernet field/file encryption, JWT auth class, permissions (member/admin), JSON logging with redaction, middleware, production config checks |

### Frontend (`frontend/src/`)

| Path | Responsibility |
|------|----------------|
| `lib/api.ts` | Typed fetch wrapper; keeps the access token in memory and transparently calls `/api/auth/refresh/` on `401` |
| `lib/auth.tsx` | Auth context (current user, login, logout, social login completion) |
| `lib/theme.tsx`, `components/ThemeToggle.tsx` | Light/dark theme stored in `localStorage` (`mediscan-theme`), defaulting to the OS preference; an inline script in `index.html` applies it before first paint |
| `components/Layout.tsx` | Header navigation, mobile menu, disclaimer banner, footer |
| `pages/` | Login/register/verify, Dashboard, Upload, Report (results, explanations, sharing, export), Trends, Family profiles, Settings, public shared-report view |
| `components/` | Results table with flag badges, trend charts (Recharts), profile picker, UI primitives |

## Data model

```mermaid
erDiagram
  User ||--o{ FamilyProfile : owns
  FamilyProfile ||--o{ LabReport : has
  User ||--o{ LabReport : uploaded_by
  LabReport ||--o{ TestResult : contains
  Biomarker ||--o{ TestResult : "normalised to"
  TestResult ||--o{ ResultExplanation : "per language"
  LabReport ||--o{ ReportInsight : "per language"
  LabReport ||--o{ ShareLink : "shared via"
  Biomarker ||--o{ ReferenceRange : has
  Biomarker ||--o{ UnitConversion : has
  Biomarker ||--o{ KnowledgeChunk : "RAG source"
  User ||--o{ AuditLog : actor
```

- Values and other sensitive fields are encrypted with Fernet (`FIELD_ENCRYPTION_KEY`); only the derived
  flag is stored in plaintext so lists can be filtered. Raw OCR text is dropped after extraction.
- Share links store only a hash of the token, with expiry, revocation and a view counter.
- `KnowledgeChunk` holds embeddings in a pgvector column used for retrieval.

## External services

- **PostgreSQL with the `vector` extension** (required).
- **Redis** (optional): cache, throttling store and Celery broker. Without it the API uses an in-memory
  cache and must run Celery tasks eagerly.
- **LLM provider** (optional): the default `fake` provider is deterministic and offline; hosted or local
  providers are configured with `LLM_PROVIDER`, `LLM_MODEL` and the matching API key or base URL. Failures
  fall back to the offline provider.
- **Tesseract** (optional, bundled in the backend image) for scanned reports.
- **SMTP** for verification emails and **Google OAuth** for "Continue with Google" (both optional).

## Local setup

```bash
cp .env.example .env
docker compose up -d --build      # db, redis, mailpit, backend, worker, frontend on ports 20500-20525
open http://localhost:20500
```

On first start the backend container migrates, loads reference data and (with `SEED_DEMO=true`) seeds the
synthetic demo account. For a non-Docker workflow see "Development without Docker" in the README.

## Tests

```bash
cd backend
uv sync -p 3.12
uv run ruff check . && uv run ruff format --check . && uv run mypy .
DATABASE_URL=postgres://mediscan:mediscan@localhost:20510/mediscan uv run pytest   # needs Postgres + pgvector

cd ../frontend
npm ci
npm run lint && npm run typecheck && npm test && npm run build
npx playwright test               # end-to-end, against the running compose stack
```

CI (`.github/workflows/ci.yml`) runs the backend checks against a pgvector service container, the frontend
checks, Docker image builds and the Playwright suite against `docker compose`.

## Deployment

- **Frontend: Vercel**, project `mediscan`, built from `frontend/` (`npm run build`, output `dist`).
  `frontend/vercel.json` holds the API rewrites and security headers. The Vercel project's root directory
  is the repository root, so Git-triggered builds cannot find `package.json`; production deploys are made
  with the Vercel CLI from `frontend/` (`vercel deploy --prod`). Setting the project's Root Directory to
  `frontend` in Vercel would make pushes deploy automatically.
- **Backend: Render** web service `mediscan-api` (free plan, Docker, root directory `backend/`), auto-deployed
  from `main` when files under `backend/` change. The container entrypoint runs migrations, loads reference
  data, optionally seeds the demo account, then starts gunicorn on `$PORT`. Health: `/api/health/`
  (reports database and cache status). Free instances sleep when idle; the first request can take a minute.
- **Database:** hosted PostgreSQL with pgvector (Neon), connected through `DATABASE_URL`.
- An AWS deployment guide (ECS Fargate or EC2 with RDS and ElastiCache) is in
  [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Environment variables

Names only; see [`.env.example`](.env.example) for descriptions and development defaults.

| Area | Variables |
|------|-----------|
| Django | `DJANGO_ENV`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECURE_SSL`, `LOG_LEVEL`, `LOG_JSON` |
| Origins | `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` |
| Data | `DATABASE_URL`, `REDIS_URL`, `MEDIA_ROOT`, `FIELD_ENCRYPTION_KEY` |
| Auth | `JWT_SIGNING_KEY`, `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` |
| Jobs | `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CELERY_TASK_ALWAYS_EAGER`, `REPORT_STALE_MINUTES`, `CELERY_CONCURRENCY` |
| AI | `LLM_PROVIDER`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, provider API keys (`*_API_KEY`), `OLLAMA_BASE_URL`, `EMBEDDING_PROVIDER`, `OCR_ENABLED` |
| Email | `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` |
| Limits | `MAX_UPLOAD_BYTES`, `SHARE_LINK_MAX_HOURS`, `THROTTLE_ANON`, `THROTTLE_USER`, `THROTTLE_AUTH`, `THROTTLE_UPLOAD`, `THROTTLE_INSIGHTS`, `THROTTLE_SHARE_PUBLIC` |
| Container | `PORT`, `WEB_CONCURRENCY`, `SEED_DEMO` |
| Frontend dev | `VITE_API_PROXY` (Vite dev server proxy target) |
