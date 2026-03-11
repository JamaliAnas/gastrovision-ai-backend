import os
from pathlib import Path
from settings import get_settings

settings = get_settings()

BASE_DIR = Path(__file__).resolve().parent
storage_root = Path(os.getenv("STORAGE_DIR", str(BASE_DIR / "storage")))
STORAGE_DIR = storage_root
UPLOAD_DIR = STORAGE_DIR / "uploads"
REPORT_DIR = STORAGE_DIR / "reports"

for directory in (STORAGE_DIR, UPLOAD_DIR, REPORT_DIR):
    directory.mkdir(parents=True, exist_ok=True)
