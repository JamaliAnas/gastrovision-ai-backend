# GastroVision AI – Alerting Baseline

- 5xx error rate: alert if >2% over 5 minutes or >10 errors/min. Source: API gateway logs or Prometheus counter `gastrovision_requests_total{status=~"5.."}`.
- Latency: p95 `gastrovision_request_duration_seconds` > 750ms for 5 minutes.
- Queue health: Celery queue depth > 100 messages or oldest message age > 2 minutes; worker offline for >2 minutes.
- Antivirus: count of AV failures > 0 in 5 minutes or AV service unreachable for >1 minute.
- Auth errors: spike in 401/403 > 20 per 5 minutes (possible abuse or config drift).
- Storage: S3 upload/download error rate > 1% or presign failures > 5/min.
- DB: connection errors or pool exhaustion; replicas lag > 30s (if applicable).
- Capacity: CPU > 80% for 10 minutes, memory > 85%, disk > 80%, Redis memory > 80%.
- Backups/versioning: daily backup job success flag; alert on missing backup > 26 hours or failed restore drill.
- Deploy safety: alert on migration failures or rollout errors; auto-pause deploys when alerts are firing.
