# Restore & DR Runbook

## Postgres PITR
- Ensure WAL archiving is enabled (e.g., `wal_level=replica`, `archive_mode=on`, `archive_command` to durable storage).
- To restore to a timestamp:
  1. Provision a fresh Postgres instance.
  2. Restore latest base backup.
  3. Copy WAL segments up to target timestamp; set `recovery_target_time`.
  4. Start instance in recovery; verify `pg_wal_replay_lag` drops to 0.
- Validate restore: run smoke migrations (`alembic current`), connect app in staging, and run representative read queries.

## S3 object versioning & restore
- Buckets must have versioning enabled and lifecycle to retain critical versions.
- To recover a deleted/overwritten artifact:
  1. List versions: `aws s3api list-object-versions --bucket $S3_BUCKET --prefix <key>`.
  2. Copy desired version to a new key or restore with `--version-id`.
  3. Re-point DB record if key changed.
- Run quarterly restore drills: pick a random audit artifact and prove end-to-end download works via presigned GET.

## Celery/Queue DR
- Monitor queue depth and oldest message age; if broker fails, switch to standby Redis/SQS endpoint via env (`BROKER_URL`, `CELERY_RESULT_BACKEND`).
- Requeue stuck tasks by replaying from dead-letter (if configured) or re-submitting job IDs.

## Backups verification cadence
- Nightly DB backup success alert; weekly automated restore test into isolated staging.
- S3 versioning check weekly; object restore drill quarterly.

## Rollback plan (app)
- Use blue/green: keep previous image + DB schema compatible; rollback by switching traffic at load balancer if health checks fail.
- If migrations include destructive changes, take pre-deploy snapshot; rollback by restore + deploy previous image.
