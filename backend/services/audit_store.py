from datetime import datetime
from typing import Dict, List
from sqlalchemy import select
from database import SessionLocal
from models import Audit
from services.storage import presign_download


def _serialize(audit: Audit) -> Dict:
    payload = dict(audit.payload)
    payload["links"] = {
        "pdf": presign_download(audit.pdf_path, f"audit-{audit.id}.pdf"),
        "ppt": presign_download(audit.ppt_path, f"audit-{audit.id}.pptx"),
    }
    return payload


def persist_audit(owner_id: str, payload: Dict, pdf_path: str, ppt_path: str, created_at: datetime) -> Dict:
    with SessionLocal() as db:
        db_obj = Audit(
            id=payload["id"],
            owner_id=owner_id,
            status=payload["status"],
            created_at=created_at,
            pdf_path=pdf_path,
            ppt_path=ppt_path,
            payload=payload,
        )
        db_obj = db.merge(db_obj)
        db.commit()
        db.refresh(db_obj)
        return _serialize(db_obj)


def get_audit(owner_id: str, audit_id: str):
    with SessionLocal() as db:
        audit = db.scalar(select(Audit).where(Audit.id == audit_id, Audit.owner_id == owner_id))
        return _serialize(audit) if audit else None


def list_audits(owner_id: str) -> List[Dict]:
    with SessionLocal() as db:
        audits = db.scalars(select(Audit).where(Audit.owner_id == owner_id).order_by(Audit.created_at.desc()))
        return [_serialize(audit) for audit in audits]


def artifact_key(owner_id: str, audit_id: str, artifact: str) -> str | None:
    if artifact not in {"pdf", "ppt"}:
        return None
    with SessionLocal() as db:
        audit = db.scalar(select(Audit).where(Audit.id == audit_id, Audit.owner_id == owner_id))
        if not audit:
            return None
        return getattr(audit, f"{artifact}_path")
