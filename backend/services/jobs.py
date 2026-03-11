import logging
import os
import threading
from datetime import datetime
from typing import Tuple
from sqlalchemy.orm import Session
from database import SessionLocal
from models import AuditJob, UploadRequest
from schemas import UploadCommitRequest
from services.ia_agent import run_audit_analysis
from services.storage import fetch_object
from services.antivirus import scan_file
from settings import get_settings
from opentelemetry import trace
from opentelemetry.instrumentation.celery import CeleryInstrumentor

try:
    from celery import Celery
except ImportError:
    Celery = None  # type: ignore

settings = get_settings()
logger = logging.getLogger("gastrovision.jobs")
celery_app = Celery(
    "gastrovision",
    broker=settings.broker_url,
    backend=settings.celery_result_backend,
) if Celery else None
_use_celery = bool(
    celery_app and (settings.environment == "production" or os.getenv("FORCE_CELERY", "").lower() in {"1", "true"})
)


def enqueue_audit_job(owner_id: str, request: UploadCommitRequest, idempotency_key: str) -> Tuple[AuditJob, bool]:
    with SessionLocal() as db:
        existing = (
            db.query(UploadRequest)
            .filter(UploadRequest.owner_id == owner_id, UploadRequest.idempotency_key == idempotency_key)
            .first()
        )
        if existing:
            job = db.get(AuditJob, existing.job_id)
            return job, False

        job = AuditJob(owner_id=owner_id, object_key=request.object_key, status="queued", idempotency_key=idempotency_key)
        db.add(job)
        db.flush()
        db.add(UploadRequest(owner_id=owner_id, idempotency_key=idempotency_key, job_id=job.id))
        db.commit()
        db.refresh(job)

    if _use_celery:
        try:
            celery_app.send_task("gastrovision.process_audit_job", args=[job.id])
        except Exception as exc:  # broker down fallback
            logger.warning("Falling back to local worker because Celery broker is unavailable", extra={"_extra_error": str(exc)})
            threading.Thread(target=_execute_job, args=(job.id,), daemon=True).start()
    else:
        # Dev/test fallback: run asynchronously in-process to keep API non-blocking
        threading.Thread(target=_execute_job, args=(job.id,), daemon=True).start()
    return job, True


def get_job(job_id: str, owner_id: str | None = None) -> AuditJob | None:
    with SessionLocal() as db:
        job = db.get(AuditJob, job_id)
        if job and owner_id and job.owner_id != owner_id:
            return None
        return job


def _execute_job(job_id: str):
    tracer = trace.get_tracer("gastrovision.jobs")
    with tracer.start_as_current_span("process_audit_job", attributes={"job.id": job_id}):
        with SessionLocal() as db:
            job = db.get(AuditJob, job_id)
            if not job:
                return
            job.status = "running"
            job.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(job)

            try:
                source = fetch_object(job.object_key)
                scan_file(source)
                audit_record = run_audit_analysis(job.owner_id, job.object_key)
                job.status = "completed"
                job.audit_id = audit_record["id"]
            except Exception as exc:
                job.status = "failed"
                job.error = str(exc)

            job.updated_at = datetime.utcnow()
            db.commit()


def process_audit_job(job_id: str):
    _execute_job(job_id)


if celery_app:
    celery_app.task(name="gastrovision.process_audit_job")(_execute_job)
    CeleryInstrumentor().instrument()
