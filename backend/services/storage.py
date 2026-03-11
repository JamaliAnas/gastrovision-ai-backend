import mimetypes
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from pathlib import Path
from settings import get_settings
from config import STORAGE_DIR

try:
    import boto3  # type: ignore
except ImportError:
    boto3 = None

settings = get_settings()
_allow_insecure = os.getenv("ALLOW_INSECURE_STORAGE_FOR_TESTS", "").lower() in {"1", "true"}
_use_s3 = bool(
    boto3
    and settings.storage_bucket
    and (settings.environment == "production" or os.getenv("FORCE_S3", "").lower() in {"1", "true"})
    and not _allow_insecure
)
_s3 = boto3.client("s3", region_name=settings.s3_region) if _use_s3 else None

if settings.environment == "production" and not _allow_insecure:
    if not boto3:
        raise RuntimeError("boto3 is required for S3-backed storage in production")
    if not settings.storage_bucket:
        raise RuntimeError("S3_BUCKET must be configured in production")


def build_object_key(owner_id: str, suffix: str = ".csv") -> str:
    return f"{settings.storage_prefix}/{owner_id}/{uuid4()}{suffix}"


def presign_upload(owner_id: str, content_type: str = "text/csv") -> dict:
    if content_type not in settings.allowed_mime_types:
        raise ValueError("Unsupported content type")
    object_key = build_object_key(owner_id, ".csv")
    expires_in = settings.presign_ttl_seconds

    presigned = None
    if _s3:
        conditions = [{"Content-Type": content_type}, ["content-length-range", 1, settings.max_upload_bytes]]
        fields = {"Content-Type": content_type}
        if settings.s3_kms_key_id:
            conditions.extend(
                [
                    {"x-amz-server-side-encryption": "aws:kms"},
                    {"x-amz-server-side-encryption-aws-kms-key-id": settings.s3_kms_key_id},
                ]
            )
            fields["x-amz-server-side-encryption"] = "aws:kms"
            fields["x-amz-server-side-encryption-aws-kms-key-id"] = settings.s3_kms_key_id
        try:
            presigned = _s3.generate_presigned_post(
                Bucket=settings.storage_bucket,
                Key=object_key,
                Fields=fields,
                Conditions=conditions,
                ExpiresIn=expires_in,
            )
        except Exception:
            presigned = None

    if not presigned:
        if settings.environment not in {"development", "test"}:
            raise RuntimeError("S3 presign unavailable in production environment")
        local_path = STORAGE_DIR / object_key
        local_path.parent.mkdir(parents=True, exist_ok=True)
        presigned = {
            "url": f"file://{local_path}",
            "fields": {},
        }

    return {
        "object_key": object_key,
        "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat(),
        "presigned": presigned,
    }


def _head_object(object_key: str):
    if _s3:
        response = _s3.head_object(Bucket=settings.storage_bucket, Key=object_key)
        return response.get("ContentLength", 0), response.get("ContentType")
    path = STORAGE_DIR / object_key
    if not path.exists():
        raise FileNotFoundError(object_key)
    return path.stat().st_size, mimetypes.guess_type(path.name)[0]


def validate_object(object_key: str, filename: str) -> None:
    size, actual_mime = _head_object(object_key)
    if size > settings.max_upload_bytes:
        raise ValueError("File exceeds maximum allowed size")
    inferred = actual_mime or mimetypes.guess_type(filename)[0]
    if not inferred:
        raise ValueError("Unable to determine file type")
    if inferred not in settings.allowed_mime_types:
        raise ValueError("Unsupported file type")


def presign_download(object_key: str, filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    if _s3:
        try:
            return _s3.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": settings.storage_bucket,
                    "Key": object_key,
                    "ResponseContentDisposition": f'attachment; filename="{filename}"',
                    "ResponseContentType": mime or "application/octet-stream",
                },
                ExpiresIn=settings.artifact_ttl_minutes * 60,
            )
        except Exception:
            pass

    local_path = STORAGE_DIR / object_key
    if not local_path.exists():
        raise FileNotFoundError(object_key)
    return str(local_path)


def fetch_object(object_key: str) -> Path:
    local_path = STORAGE_DIR / object_key
    local_path.parent.mkdir(parents=True, exist_ok=True)
    if _s3:
        _s3.download_file(settings.storage_bucket, object_key, str(local_path))
    elif not local_path.exists():
        raise FileNotFoundError(object_key)
    return local_path


def store_artifact(local_path: Path, owner_id: str, suffix: str) -> str:
    object_key = f"{settings.storage_prefix}/{owner_id}/{local_path.stem}{suffix}"
    if _s3:
        try:
            extra = {}
            if settings.s3_kms_key_id:
                extra["ServerSideEncryption"] = "aws:kms"
                extra["SSEKMSKeyId"] = settings.s3_kms_key_id
            _s3.upload_file(str(local_path), settings.storage_bucket, object_key, ExtraArgs=extra or None)
            return object_key
        except Exception:
            pass

    destination = STORAGE_DIR / object_key
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(local_path.read_bytes())
    return object_key
