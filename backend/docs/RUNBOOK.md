## GastroVision AI Runbook

### Deploy Checklist
1. Export required environment variables (examples):
   - `AUTH_JWKS_URL`, `AUTH_AUDIENCE`, `AUTH_ISSUER`, `AUTH_DOMAIN`
   - `DATABASE_URL` (e.g., `postgresql+psycopg2://.../?sslmode=require`)
   - `REDIS_URL`, `REDIS_RESULTS_URL`, `BROKER_URL`, `CELERY_RESULT_BACKEND`
   - `S3_BUCKET`, `S3_REGION`, `S3_KMS_KEY_ID`, `STORAGE_PREFIX`
   - `ALLOWED_ORIGINS`, `TRUSTED_HOSTS`, `RATE_LIMIT`
   - `ANTIVIRUS_ENDPOINT` if an external scanner is available.
2. Run database migrations: `cd backend && alembic upgrade head`.
3. Start the API (`uvicorn main:app --host 0.0.0.0 --port 8000`) behind your gateway/WAF.
4. Start background workers (Celery or equivalent) when those dependencies are available.

### Operational Tasks
- **Backups**: enable point-in-time recovery on Postgres and daily snapshots on S3 (versioning + lifecycle policies as per infra).
- **Secrets**: store JWT secrets, DB credentials, and API tokens in your secret manager (Vault, AWS SSM). Never commit `.env` with sensitive values.
- **Monitoring**: scrape `/metrics` for request counters, ship JSON logs to your SIEM, and hook APM/trace exporters if available.
- **Incident triage**:
  - Upload failures → inspect audit job status (`/api/v1/audit/jobs/{id}`) and storage permissions.
  - Auth errors → validate JWKS endpoints and audience/issuer values.
  - AV failures → consult the antivirus service responding via `ANTIVIRUS_ENDPOINT`.
- **Rotation**: rotate JWT secrets and database credentials quarterly; update the environment variables and trigger a rolling restart.
