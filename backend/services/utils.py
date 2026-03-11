import re
from pathlib import Path
from fastapi import HTTPException, status, UploadFile

CHUNK_SIZE = 1024 * 1024  # 1MB
MAX_UPLOAD_SIZE = 25 * 1024 * 1024  # 25MB


def safe_filename(filename: str) -> str:
    """Strip directory parts and keep a filesystem-safe base name."""
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name or "upload"


async def save_upload_file_async(upload: UploadFile, destination: Path) -> int:
    """Stream an UploadFile on disk with a soft size limit."""
    bytes_written = 0
    destination.parent.mkdir(parents=True, exist_ok=True)

    with destination.open("wb") as buffer:
        while True:
            chunk = await upload.read(CHUNK_SIZE)
            if not chunk:
                break
            bytes_written += len(chunk)
            if bytes_written > MAX_UPLOAD_SIZE:
                destination.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="File too large",
                )
            buffer.write(chunk)

    return bytes_written
