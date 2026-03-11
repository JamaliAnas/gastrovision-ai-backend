from fastapi import APIRouter, Depends, Header, HTTPException, status
from services.auth import get_current_active_user
from services.storage import presign_upload, validate_object
from services.jobs import enqueue_audit_job
from services.security import Principal
from schemas import PresignedUploadResponse, UploadCommitRequest, JobStatusResponse

router = APIRouter()


@router.post("/presign", response_model=PresignedUploadResponse, status_code=status.HTTP_201_CREATED)
def create_presigned_upload(current_user: Principal = Depends(get_current_active_user)):
    return presign_upload(current_user.id)


@router.post("/commit", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
def submit_job(
    payload: UploadCommitRequest,
    current_user: Principal = Depends(get_current_active_user),
    x_idempotency_key: str = Header(default=""),
):
    if not x_idempotency_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing X-Idempotency-Key header")

    try:
        validate_object(payload.object_key, payload.filename)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    job, _ = enqueue_audit_job(current_user.id, payload, x_idempotency_key)
    return JobStatusResponse(job_id=job.id, status=job.status, audit_id=job.audit_id, error=job.error)
