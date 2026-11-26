# Deploying MediScan to AWS

Two supported shapes. Both use **RDS for PostgreSQL 16+ with the `vector` extension** and **ElastiCache Redis**.

## Option A — ECS Fargate (recommended)
1. **Images**: push `backend/` and `frontend/` images to ECR (`docker build -t <acct>.dkr.ecr.<region>.amazonaws.com/mediscan-backend backend`).
2. **Data**: RDS PostgreSQL (Multi-AZ, encrypted, `CREATE EXTENSION vector;` is run by the first migration),
   ElastiCache Redis (TLS, auth token), and **EFS** (or swap `apps/reports/storage.py` to S3 with SSE-KMS) for the
   encrypted report blobs mounted at `/data/media`.
3. **Secrets**: store `DJANGO_SECRET_KEY`, `FIELD_ENCRYPTION_KEY`, `JWT_SIGNING_KEY`, provider API keys, Google
   OAuth credentials and SMTP (SES) credentials in **AWS Secrets Manager**; inject them as ECS task secrets.
4. **Services** (one task definition each, same backend image):
   - `web`: command `web` (runs migrations, loads reference data, starts gunicorn) — 2+ tasks behind an **ALB**.
   - `worker`: command `worker` (Celery worker + beat for stale-job recovery) — 1+ tasks.
   - `frontend`: nginx image (port 8080) behind the same ALB; route `/api/*`, `/accounts/*`, `/admin/*` to `web`.
5. **TLS**: ACM certificate on the ALB, HTTP→HTTPS redirect. Set `DJANGO_ENV=production` (enables
   `SECURE_SSL_REDIRECT`, HSTS, secure cookies, `SECURE_PROXY_SSL_HEADER`) and `DJANGO_ALLOWED_HOSTS`,
   `FRONTEND_URL`, `CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS` to your https domain. Startup fails if any
   production requirement is missing.
6. **Health checks**: ALB target group → `GET /api/health/` (web) and `/healthz` (frontend).
7. **Logs**: containers log JSON to stdout → CloudWatch Logs (tokens/emails are redacted by the app).
8. **Seed**: leave `SEED_DEMO=false` in production.

## Option B — single EC2 host + RDS
1. EC2 (t3.medium+) with Docker; RDS + ElastiCache as above (or the bundled Redis for small installs).
2. Copy the repo, create `.env` from `.env.example` with production values (`DJANGO_ENV=production`,
   `DATABASE_URL=postgres://...rds...`), remove the `db` service or point `DATABASE_URL` at RDS.
3. Put Caddy or nginx with Let's Encrypt in front of port 20500, forwarding `X-Forwarded-Proto`.
4. `docker compose up -d --build`; verify `curl https://<domain>/api/health/`.

## Checklist
- [ ] Generate a new Fernet key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
- [ ] Back up the Fernet key(s) — data is unrecoverable without them. Rotate by prepending a new key.
- [ ] RDS automated backups + point-in-time recovery; EFS/S3 versioning for blobs.
- [ ] Configure SES for verification emails (`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`).
- [ ] Review the "not medical advice" copy with legal/clinical stakeholders before any public launch.
