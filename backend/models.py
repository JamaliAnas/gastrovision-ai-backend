from datetime import datetime
from uuid import uuid4
from sqlalchemy import Column, String, DateTime, Boolean, ForeignKey, JSON, Text, Index
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    email = Column(String, unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    audits = relationship("Audit", back_populates="owner")


class Audit(Base):
    __tablename__ = "audits"
    __table_args__ = (
        Index("ix_audits_owner_id", "owner_id"),
        Index("ix_audits_created_at", "created_at"),
    )

    id = Column(String, primary_key=True)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    status = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    pdf_path = Column(Text, nullable=False)
    ppt_path = Column(Text, nullable=False)
    payload = Column(JSON, nullable=False)

    owner = relationship("User", back_populates="audits")


class AuditJob(Base):
    __tablename__ = "audit_jobs"
    __table_args__ = (Index("ix_audit_jobs_owner_id", "owner_id"),)

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    object_key = Column(String, nullable=False)
    status = Column(String, default="queued", nullable=False)
    error = Column(Text, nullable=True)
    audit_id = Column(String, ForeignKey("audits.id"), nullable=True)
    idempotency_key = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UploadRequest(Base):
    __tablename__ = "upload_requests"
    __table_args__ = (Index("ux_upload_requests_owner_key", "owner_id", "idempotency_key", unique=True),)

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    idempotency_key = Column(String, nullable=False)
    job_id = Column(String, ForeignKey("audit_jobs.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
