from fastapi import APIRouter, HTTPException, status, Depends
from services.audit_store import get_audit as fetch_audit, list_audits, artifact_key
from services.auth import get_current_active_user
from services.jobs import get_job
from services.storage import presign_download
from services.security import Principal
from schemas import JobStatusResponse

router = APIRouter()


@router.get("/")
def list_my_audits(current_user: Principal = Depends(get_current_active_user)):
    return {"audits": list_audits(current_user.id)}


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str, current_user: Principal = Depends(get_current_active_user)):
    job = get_job(job_id, owner_id=current_user.id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobStatusResponse(job_id=job.id, status=job.status, audit_id=job.audit_id, error=job.error)


@router.get("/{audit_id}")
def get_audit(audit_id: str, current_user: Principal = Depends(get_current_active_user)):
    record = fetch_audit(current_user.id, audit_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")
    return record


@router.get("/{audit_id}/pdf")
def download_pdf(audit_id: str, current_user: Principal = Depends(get_current_active_user)):
    key = artifact_key(current_user.id, audit_id, "pdf")
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")
    return {"url": presign_download(key, f"audit-{audit_id}.pdf")}


@router.get("/{audit_id}/ppt")
def download_ppt(audit_id: str, current_user: Principal = Depends(get_current_active_user)):
    key = artifact_key(current_user.id, audit_id, "ppt")
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit not found")
    return {
        "url": presign_download(key, f"audit-{audit_id}.pptx")
    }
