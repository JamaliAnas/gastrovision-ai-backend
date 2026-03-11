from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    sub: Optional[str] = None


class UserBase(BaseModel):
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class UserRead(UserBase):
    id: str
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditPayload(BaseModel):
    id: str
    status: str
    created_at: str
    links: Dict[str, str]
    kpis: Dict
    menu: Dict
    pricing: Dict
    trends: Dict


class AuditList(BaseModel):
    audits: List[AuditPayload]


class PresignedUploadResponse(BaseModel):
    object_key: str
    expires_at: str
    presigned: Dict


class UploadCommitRequest(BaseModel):
    object_key: str = Field(..., description="S3 object key returned during presign step")
    filename: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    audit_id: Optional[str] = None
    error: Optional[str] = None
