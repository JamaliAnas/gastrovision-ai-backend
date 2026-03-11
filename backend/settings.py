import os
from functools import lru_cache
from typing import List
from pydantic import BaseModel, Field


def _list_env(key: str, fallback: List[str]) -> List[str]:
    raw = os.getenv(key)
    if not raw:
        return fallback
    return [item.strip() for item in raw.split(",") if item.strip()]


class AppSettings(BaseModel):
    project_name: str = "GastroVision AI"
    api_prefix: str = "/api/v1"
    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    otel_exporter_otlp_endpoint: str = Field(default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", ""))
    otel_exporter_otlp_headers: str = Field(default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_HEADERS", ""))

    database_url: str = Field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./storage/app.db"))
    redis_url: str = Field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    redis_results_url: str = Field(default_factory=lambda: os.getenv("REDIS_RESULTS_URL", "redis://localhost:6379/1"))
    broker_url: str = Field(default_factory=lambda: os.getenv("BROKER_URL", "redis://localhost:6379/0"))
    celery_result_backend: str = Field(default_factory=lambda: os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"))

    auth_jwks_url: str = Field(default_factory=lambda: os.getenv("AUTH_JWKS_URL", ""))
    auth_audience: str = Field(default_factory=lambda: os.getenv("AUTH_AUDIENCE", ""))
    auth_issuer: str = Field(default_factory=lambda: os.getenv("AUTH_ISSUER", ""))
    auth_domain: str = Field(default_factory=lambda: os.getenv("AUTH_DOMAIN", ""))

    s3_region: str = Field(default_factory=lambda: os.getenv("S3_REGION", "us-east-1"))
    storage_bucket: str = Field(default_factory=lambda: os.getenv("S3_BUCKET", "gastrovision-audits"))
    storage_prefix: str = Field(default_factory=lambda: os.getenv("STORAGE_PREFIX", "audits"))
    s3_kms_key_id: str = Field(default_factory=lambda: os.getenv("S3_KMS_KEY_ID", ""))

    jwt_secret_key: str = Field(default_factory=lambda: os.getenv("JWT_SECRET_KEY", "change-this-secret"))
    jwt_algorithm: str = Field(default_factory=lambda: os.getenv("JWT_ALGORITHM", "HS256"))
    jwt_access_minutes: int = Field(default_factory=lambda: int(os.getenv("JWT_ACCESS_MINUTES", "30")))

    allowed_origins: List[str] = Field(default_factory=lambda: _list_env("ALLOWED_ORIGINS", ["http://localhost:3000"]))
    trusted_hosts: List[str] = Field(default_factory=lambda: _list_env("TRUSTED_HOSTS", ["localhost", "127.0.0.1", "testserver"]))
    rate_limit: str = Field(default_factory=lambda: os.getenv("RATE_LIMIT", "60/minute"))

    presign_ttl_seconds: int = Field(default_factory=lambda: int(os.getenv("PRESIGN_TTL_SECONDS", "900")))
    artifact_ttl_minutes: int = Field(default_factory=lambda: int(os.getenv("ARTIFACT_TTL_MINUTES", "30")))
    max_upload_bytes: int = Field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024))))
    allowed_mime_types: List[str] = Field(default_factory=lambda: _list_env("ALLOWED_MIME_TYPES", ["text/csv", "text/plain", "application/vnd.ms-excel"]))
    antivirus_endpoint: str = Field(default_factory=lambda: os.getenv("ANTIVIRUS_ENDPOINT", ""))


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    return AppSettings()
