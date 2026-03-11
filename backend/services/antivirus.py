from pathlib import Path
import requests
from settings import get_settings

settings = get_settings()


def scan_file(path: Path) -> None:
    if not settings.antivirus_endpoint:
        return
    if path.stat().st_size > settings.max_upload_bytes:
        raise ValueError("File exceeds antivirus size limit")

    with path.open("rb") as handle:
        response = requests.post(
            settings.antivirus_endpoint,
            data=handle,
            headers={"Content-Type": "application/octet-stream"},
            timeout=10,
        )
    response.raise_for_status()
    result = response.json()
    if not result.get("clean", True):
        raise ValueError("File failed antivirus scan")
