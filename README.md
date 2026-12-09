# MediScan — AI Medical Report Analyzer (Educational)

**Live app: [mediscan-five-steel.vercel.app](https://mediscan-five-steel.vercel.app)** · [How it works (WORKFLOW.md)](WORKFLOW.md)

> ⚠️ **Not medical advice.** MediScan is an educational tool. It never diagnoses and never suggests
> medication or dosages. Reference ranges vary between laboratories — always discuss results with a
> qualified healthcare professional. All bundled demo data is **synthetic**.

MediScan lets you upload blood-test reports (PDF or photo), extracts every test into structured data,
normalises names and units, flags each value as low / normal / high, and explains it in plain language
(English, Hindi or Spanish) grounded in a curated medical knowledge base with citations. It tracks
biomarkers over time for every member of a family, generates neutral "questions for your doctor", and lets
you share an expiring read-only link with a clinician.

## Live demo

| | |
|---|---|
| **App** | [mediscan-five-steel.vercel.app](https://mediscan-five-steel.vercel.app) |
| **API docs** | [mediscan-api-avo4.onrender.com/api/docs/](https://mediscan-api-avo4.onrender.com/api/docs/) |
| **Health** | [mediscan-api-avo4.onrender.com/api/health/](https://mediscan-api-avo4.onrender.com/api/health/) |

### Demo account

The live app comes with a demo account that holds synthetic data only:

| Email | Password |
|-------|----------|
| `demo@mediscan.dev` | `MediScan-Demo-2026!` |

> Hosted on free tiers (Vercel + Render + Neon Postgres). The backend sleeps after 15 minutes idle, so the
> first request can take about a minute — open the health link first. Demo limits: offline LLM; reports are processed inline (no Celery worker); email verification off.

## Features

| # | Feature | Where |
|---|---------|-------|
| 1 | Upload PDF/PNG/JPEG → PyMuPDF text layer, Tesseract OCR for scans, vision-LLM extraction (name, value, unit, range, date) | `apps/reports/services/{ingest,pipeline}.py` |
| 2 | Name + unit normalisation (`Hb` → Hemoglobin, `FBS` → Fasting Glucose, mmol/L → mg/dL, µmol/L → mg/dL, HbA1c mmol/mol → %) | `apps/medical/{normalize,units}.py` |
| 3 | Low/normal/high flags (+ critical), colour coded, plain-English explanation grounded via pgvector RAG with cited sources | `apps/medical/rag.py`, `apps/reports/services/insights.py` |
| 4 | Trend charts per biomarker across reports (canonical units, reference band) | `/trends`, `apps/reports/services/trends.py` |
| 5 | Family profiles: one account manages many people, sex-specific ranges | `apps/profiles` |
| 6 | "Questions for your doctor" generated from abnormal results | `apps/ai/service.py` |
| 7 | Multilingual explanations: English, Hindi, Spanish | `?lang=en|hi|es` |
| 8 | Read-only share links for a doctor with expiry, revocation and view counts (token stored hashed) | `apps/reports/views.py` |
| 9 | Data export (full JSON, per-report PDF) and full account deletion (files included) | `/api/account/`, `/api/reports/{id}/export/` |
| 10 | Strict safety layer: guardrail prompts + output filter (no diagnosis, no dosage), prompt-injection hardening, tested | `apps/ai/{prompts,safety}.py`, `tests/test_safety.py` |

Plus: JWT auth with rotating refresh tokens (httpOnly cookie), django-allauth email verification and optional
Google login, RBAC (member/admin, admin-only audit log and reference-range curation), Fernet field-level and
file encryption, audit log, rate limiting, structured JSON logs with secret/PII redaction, OpenAPI docs,
stale-job recovery for the Celery worker, installable PWA, dark/light mode.

## Architecture

A detailed walkthrough of the architecture, request/data flow, data model, deployment and environment
variables is in [WORKFLOW.md](WORKFLOW.md).

```mermaid
flowchart LR
  subgraph Browser
    SPA["React PWA<br/>(Vite, Tailwind, Recharts)"]
  end
  subgraph Docker["docker compose (project: mediscan)"]
    NGINX["nginx (unprivileged)<br/>:20500 → SPA + /api proxy"]
    API["Django 5 + DRF<br/>gunicorn :20501"]
    WORKER["Celery worker + beat<br/>OCR · extraction · insights"]
    PG[("PostgreSQL 17<br/>+ pgvector :20510")]
    REDIS[("Redis :20511<br/>broker · cache · throttling")]
    MAIL["Mailpit :20525<br/>verification emails"]
    MEDIA[("Encrypted blobs<br/>volume")]
  end
  LLM["LLM provider (pluggable)<br/>fake · Anthropic · OpenAI · Gemini · Ollama"]

  SPA -->|HTTPS / JWT| NGINX --> API
  API -->|enqueue| REDIS --> WORKER
  API <--> PG
  WORKER <--> PG
  API --> MEDIA
  WORKER --> MEDIA
  WORKER -->|extract · explain| LLM
  API --> MAIL
```

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant W as Worker
  U->>A: POST /api/reports (PDF/image)
  A->>A: magic-byte check, SHA-256 dedupe, Fernet-encrypt file
  A-->>U: 202 Accepted (status=pending)
  A->>W: process_report_task
  W->>W: PyMuPDF text → (else) Tesseract OCR → provider.extract
  W->>W: normalise names/units → flag vs printed or curated range
  W->>W: RAG retrieve (pgvector) → explain + doctor questions → safety filter
  U->>A: GET /api/reports/{id} (polls) → results + /insights?lang=hi
```

## Tech stack

| Layer | Technology |
|-------|------------|
| Frontend | React 19, Vite 8, TypeScript, Tailwind CSS v4, shadcn-style components (Radix), TanStack Query, Recharts, vite-plugin-pwa |
| Backend | Python 3.12, Django 5.2, Django REST Framework, drf-spectacular, SimpleJWT, django-allauth, Celery 5 + Redis, structlog |
| AI / ML | PyMuPDF, Tesseract (pytesseract), pluggable LLMs (`anthropic` SDK `claude-opus-5-5`, `openai` `gpt-4o`, Gemini, Ollama), pgvector RAG with an offline feature-hashing embedder, rule-based offline extractor |
| Data | PostgreSQL 17 + pgvector, Redis 7, Fernet (cryptography) encryption at rest |
| Testing | pytest + pytest-django + coverage, Vitest + Testing Library, Playwright |
| DevOps | Docker (non-root images), docker compose, GitHub Actions, AWS deploy guide (ECS/EC2 + RDS) |

## Screenshots

Screenshots were taken from the live deployment and use only the synthetic demo data; `node scripts/screenshots.mjs`
regenerates the original set against a local compose stack.

![Dashboard, light theme](docs/screenshots/dashboard.png)
*Dashboard for one family member (light theme), showing how many values are outside the range in each report.*

![Dashboard, dark theme](docs/screenshots/dashboard-dark.png)
*The same dashboard in the dark theme. The sun/moon button in the header switches themes; the choice is saved and
defaults to the operating-system setting.*

![Report results](docs/screenshots/report-results.png)
*Report view: every test is flagged low/normal/high and explained in plain language with cited sources.*

![Report results, dark theme](docs/screenshots/report-dark.png)
*Report view in the dark theme.*

![Questions for your doctor](docs/screenshots/doctor-questions.png)
*Neutral "questions for your doctor", generated from the results outside the reference range.*

![Hindi explanation](docs/screenshots/report-hindi.png)
*The same report with explanations in Hindi (Spanish is also available).*

![Biomarker trends](docs/screenshots/trends.png)
*Trends per biomarker across reports, in consistent units, with the reference range shaded.*

![Family profiles](docs/screenshots/family-profiles.png)
*Family profiles: one account manages reports for several people.*

![Sign-in page](docs/screenshots/login.png)
*Sign-in page.*

<img src="docs/screenshots/mobile-report.png" alt="Mobile view" width="320">

*The installable PWA on a 390×844 phone screen.*

## Local setup

Requirements: Docker Desktop. For development without Docker: Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 24.

```bash
cp .env.example .env            # optional – every variable has a working default
docker compose up -d --build    # db, redis, mailpit, backend, worker, frontend
open http://localhost:20500     # demo@mediscan.dev / MediScan-Demo-2026!
```

The backend container runs migrations, loads the reference dataset and seeds synthetic demo data on first
start. Admin: `admin@mediscan.dev / MediScan-Admin-2026!` (Django admin at `/admin/`). Verification emails
for new sign-ups are visible in Mailpit at http://localhost:20525. Sample synthetic reports to upload are in
[`sample_data/`](sample_data/).

| Service | URL |
|---------|-----|
| Web app | http://localhost:20500 |
| API / Swagger | http://localhost:20501/api/docs/ (also proxied at :20500/api/docs/) |
| Mailpit | http://localhost:20525 |
| Postgres / Redis | localhost:20510 / localhost:20511 |

### Development without Docker for the app

```bash
docker compose up -d db redis
cd backend && uv sync -p 3.12
uv run python manage.py migrate && uv run python manage.py seed_demo --languages en,hi,es
CELERY_TASK_ALWAYS_EAGER=true uv run python manage.py runserver 20501
cd ../frontend && npm ci && VITE_API_PROXY=http://localhost:20501 npm run dev   # http://localhost:5173
```

### Tests and quality gates

```bash
cd backend
uv run ruff check . && uv run ruff format --check . && uv run mypy .
uv run pytest --cov                                   # needs the compose db on :20510
uv run python manage.py evaluate_extraction --reports 100   # synthetic extraction benchmark

cd ../frontend
npm run lint && npm run typecheck && npm test && npm run build
npx playwright test                                   # against the running compose stack

./scripts/smoke.sh                                    # live end-to-end walkthrough of every feature
```

### Measured results (local run, synthetic data)

| Check | Result |
|-------|--------|
| Backend tests | 205 passed, 1 skipped (real-Tesseract test skips when the binary is absent on the host), 97% coverage |
| Frontend component tests | 25 passed (Vitest) |
| Playwright e2e vs. compose stack | 4 passed (upload → flags → Hindi → share as anonymous doctor; trends; auth redirect on mobile) |
| Extraction benchmark, text PDFs (20 random reports, 211 tests) | 100% recall / precision / value / flag accuracy, ~40–100 ms per report |
| Extraction benchmark, scanned PNG via Tesseract in the worker image | 95.3% recall, 97.6% precision, 90.1% value accuracy, 95.0% flag accuracy, ~3.3 s per page |
| Worker SIGKILL mid-job | job recovered and completed by the stale-job reaper (268 s with `REPORT_STALE_MINUTES=1`) |

The benchmark reports are generated by this project, so they are easier than real-world lab layouts.

## Environment variables

See [`.env.example`](.env.example) for the full list.

| Variable | Default | Purpose |
|----------|---------|---------|
| `DJANGO_ENV` | `development` | `production` enforces HTTPS, real secrets and an encryption key at startup |
| `DJANGO_SECRET_KEY` | dev value | Django signing key |
| `FIELD_ENCRYPTION_KEY` | derived (dev only) | Fernet key(s) for field + file encryption; comma-separated for rotation |
| `DATABASE_URL` | `postgres://mediscan:mediscan@localhost:20510/mediscan` | PostgreSQL with pgvector |
| `REDIS_URL` / `CELERY_BROKER_URL` | `redis://localhost:20511/...` | cache/throttling and Celery broker |
| `LLM_PROVIDER` | `fake` | `fake`, `anthropic`, `openai`, `gemini`, `ollama` |
| `LLM_MODEL` | provider default | e.g. `claude-opus-5-5`, `gpt-4o` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` | empty | provider credentials |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | local Ollama |
| `EMBEDDING_PROVIDER` | `hashing` | `hashing` (offline) or `openai` |
| `OCR_ENABLED` | `true` | use Tesseract when the binary is present |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | empty | enable "Continue with Google" |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT` | console | verification email delivery |
| `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` | `http://localhost:20500` | allowed origins |
| `MAX_UPLOAD_BYTES`, `SHARE_LINK_MAX_HOURS` | 10 MB, 168 h | limits |
| `THROTTLE_*` | see file | per-scope rate limits |

## API docs

Interactive OpenAPI (Swagger UI) at **`/api/docs/`**, ReDoc at `/api/redoc/`, raw schema at `/api/schema/`.
Main endpoints: `/api/auth/*`, `/api/profiles/`, `/api/profiles/{id}/trends/`, `/api/reports/`,
`/api/reports/{id}/insights/?lang=`, `/api/reports/{id}/export/`, `/api/reports/{id}/shares/`,
`/api/public/shares/{token}/`, `/api/account/` (GET export, DELETE erase), `/api/biomarkers/`,
`/api/admin/audit-logs/`, `/api/health/`.

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for AWS (ECS Fargate or EC2 + RDS/ElastiCache, Secrets Manager,
ALB + ACM TLS). CI is in [.github/workflows/ci.yml](.github/workflows/ci.yml): lint, type-check, tests with
coverage gate, extraction benchmark, frontend build, Docker image builds and a Playwright run against compose.

## What I learned / Key engineering decisions

Full write-up in [docs/DECISIONS.md](docs/DECISIONS.md). Highlights:

- **Safety is layered, not a prompt.** Guardrail rules in every system prompt, report text quarantined as data
  against prompt injection, a multilingual output filter that strips diagnosis/dosage sentences, and tests that
  simulate a misbehaving model — the filter, not the model, is the last line of defence.
- **Offline-first AI makes everything testable.** A deterministic rule-based provider gives the whole product
  (seed data, CI, e2e) zero-key operation; real providers share one interface and fall back to it on failure.
- **Normalise before you compare.** Converting every value to a canonical unit (including affine conversions
  like HbA1c) is what makes cross-lab trends meaningful; printed lab ranges take precedence over curated ones.
- **Privacy by design costs query flexibility.** Field-level encryption means no SQL filtering on values; I kept
  only the derived flag in plaintext and dropped raw OCR text after extraction.
- **Async jobs need a recovery story.** `acks_late`, worker-lost redelivery and a stale-job reaper guarantee a
  report never stays "processing" forever. A partial unique index makes concurrent duplicate uploads race-free.
- **Small ops details matter:** Tesseract under Docker was 12× slower until OpenMP threads were limited.
