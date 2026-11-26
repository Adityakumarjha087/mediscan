# Key engineering decisions

Each entry: the decision, why, and what was traded away. Scope cuts are listed at the end.

## Architecture
1. **Django 5 + DRF monolith with a Celery worker.** Upload returns `202 Accepted`; OCR/LLM work runs in
   Celery so slow providers never block gunicorn. In tests `CELERY_TASK_ALWAYS_EAGER` runs the same code path
   synchronously. `acks_late` + `reject_on_worker_lost` redeliver jobs if a worker dies, and a beat task
   (`requeue_stale_reports`, also run on worker start) requeues jobs stuck in `pending/processing` for >10 min,
   failing them after 3 attempts — no job can stay "processing" forever.
2. **Deterministic offline "fake" provider is the default.** No API keys exist in this environment, so the
   rule-based parser (rows rebuilt from PyMuPDF word coordinates or Tesseract output) plus templated, RAG-grounded
   explanations keep the app, seed data, tests and CI fully functional. Real providers (Anthropic `claude-opus-5-5`
   via the official SDK with structured outputs + server-side refusal fallbacks, OpenAI `gpt-4o`, Gemini REST,
   Ollama) implement one `complete()` method behind `BaseLLMProvider` and are selected with `LLM_PROVIDER`.
   If a real provider fails (timeout, 5xx, refusal, malformed JSON) the pipeline falls back to the rule engine.
3. **Text layer first, OCR second, vision LLM third.** PDFs with a text layer never touch OCR. Scanned PDFs are
   rasterised at 200 dpi. Images go to Tesseract (installed in the Docker image; tests mock it and the real-OCR
   test is skipped when the binary is missing). Vision-capable providers also receive the page images.
   Tesseract runs with `OMP_THREAD_LIMIT=1` — without it OpenMP oversubscription made one page take ~40 s
   instead of ~3 s on a 10-core host.

## Medical correctness
4. **Curated reference dataset in the DB** (25 biomarkers, sex-specific ranges, critical limits, unit
   conversions incl. affine HbA1c mmol/mol → %). Ranges printed on the report win over the curated ones because
   labs differ; the UI marks curated ranges as "typical range*". When sex is unspecified and only sex-specific
   ranges exist we use the union (most permissive) to avoid false "abnormal" flags.
5. **Values are converted to one canonical unit per biomarker** so trends are comparable across labs
   (e.g. glucose mmol/L → mg/dL). Unknown units keep the reported unit and are flagged only against the printed range.
6. **Boundary values are "normal"** (`low <= v <= high`), matching how labs print inclusive ranges.

## Safety (no diagnosis, no dosage)
7. **Defence in depth.** (a) `SAFETY_RULES` are embedded in every generative system prompt (tests assert it);
   (b) report text is wrapped in `<report>` tags and the model is told to treat it as data (prompt-injection);
   (c) every generated sentence passes an output filter that removes diagnosis, dosage and medication-instruction
   sentences in English/Spanish/Hindi and substitutes a "discuss with a professional" sentence;
   (d) unknown test names that contain unsafe text are dropped. Violations are written to the audit log.
   The offline provider is tested exhaustively (25 biomarkers × 3 flags × 3 languages) to never trigger the filter.
8. **Citations come from retrieval, not from the model.** Explanations cite the chunks actually retrieved with
   pgvector; citation URLs point to MedlinePlus pages. The knowledge text is an original plain-language summary
   written for this project (not copied MedlinePlus content) — see "Known gaps".

## Security & privacy
9. **Fernet field-level encryption** for every health value, names, filenames, lab names, explanations and
   questions; uploaded files are encrypted on disk. `MultiFernet` allows key rotation. Trade-off: encrypted
   columns cannot be filtered/sorted in SQL; flags (low/normal/high) stay plaintext so lists can be counted.
   Raw OCR text is **not retained** after extraction (data minimisation).
10. **JWT access token in memory + rotating refresh token in an httpOnly, SameSite=Strict cookie** scoped to
    `/api/auth/`; refresh tokens are blacklisted on rotation/logout. The SPA is served from the same origin as
    the API (nginx proxy), so no token is ever stored in `localStorage`.
11. **Share links store only a SHA-256 of the token**, expire (max 7 days), can be revoked, count views and are
    audited. Tokens, verification keys and email addresses are redacted from all logs by a structlog processor.
12. **Account deletion** removes the user, profiles, reports, files, explanations and share links; audit rows are
    kept but pseudonymised (`deleted-user`).
13. **Fail-fast configuration** (`apps/core/config_checks.py`): invalid Fernet keys, unknown providers, missing
    provider keys, and — with `DJANGO_ENV=production` — dev secret keys, missing encryption key, non-HTTPS,
    wildcard hosts or non-https CORS origins all stop the process at startup.
14. **Duplicate uploads** are rejected per profile by SHA-256, enforced by a partial unique constraint so two
    concurrent identical uploads cannot both succeed (tested with 4 racing threads).

## Frontend
15. React 19 + Vite + Tailwind v4 with hand-written shadcn-style components (no CLI generator needed offline).
    Recharts is lazy-loaded with the Trends page. The service worker uses `NetworkOnly` for `/api/` — health data
    is never cached offline.

## Scope cuts / known gaps (depth, not correctness)
- **Explanations from the offline provider are templated.** English uses the retrieved knowledge text verbatim;
  Hindi/Spanish use hand-written templates around localized biomarker names. Fully fluent translated
  explanations require a real LLM provider (`LLM_PROVIDER=anthropic|openai|gemini|ollama`) — those code paths are
  unit-tested with mocked HTTP transports but were **not** exercised against live APIs (no keys available).
- **Knowledge base is small** (25 biomarkers × 3 chunks + 3 general chunks) and paraphrased; a production system
  should ingest licensed MedlinePlus Connect content and have it clinically reviewed.
- **Google login** is wired through django-allauth (provider endpoint, callback → JWT swap, tests with a logged-in
  session) but was not tested against Google (no OAuth credentials).
- **Extraction accuracy numbers come from synthetic reports** generated by this project; real-world lab layouts
  (multi-column, handwritten, rotated photos) will score lower.
- PDF export uses base-14 fonts, so non-Latin characters (e.g. Hindi names) are replaced with "?" in the PDF;
  the JSON export preserves them.
