import importlib
import shutil
import sys
import textwrap
import time
from pathlib import Path
from fastapi.testclient import TestClient


def reload_app(monkeypatch, tmp_path, environment: str = "test", extra_env: dict | None = None):
    storage_dir = tmp_path / "storage"
    if storage_dir.exists():
        shutil.rmtree(storage_dir)
    storage_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{storage_dir/'app.db'}")
    monkeypatch.setenv("ENVIRONMENT", environment)
    if extra_env:
        for key, value in extra_env.items():
            monkeypatch.setenv(key, value)

    modules = [
        "settings",
        "config",
        "database",
        "models",
        "schemas",
        "services.analysis",
        "services.utils",
        "services.report_pdf",
        "services.report_ppt",
        "services.storage",
        "services.audit_store",
        "services.ia_agent",
        "services.jobs",
        "services.auth",
        "router.upload",
        "router.audit",
        "router.auth",
        "router.health",
        "main",
    ]

    for name in modules:
        if name in sys.modules:
            importlib.reload(sys.modules[name])
        else:
            importlib.import_module(name)

    from main import app

    return app


def register_and_login(client: TestClient, email="owner@example.com", password="ChangeMe123!"):
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert register.status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def sample_csv() -> str:
    return textwrap.dedent(
        """
        product,quantity,price,date
        Latte,50,4.5,2025-01-01
        Latte,30,4.5,2025-02-01
        Tea,40,3.0,2025-02-01
        Bowl,20,9.0,2025-02-01
        """
    ).strip()


def write_to_presigned(presigned: dict, data: str):
    url = presigned["url"]
    if url.startswith("file://"):
        path = Path(url[7:])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
    else:
        raise RuntimeError("S3 uploads not supported in test harness")


def wait_for_status(client: TestClient, job_id: str, headers, expected: str | None = None, timeout: float = 5.0):
    deadline = time.time() + timeout
    last_payload = None
    while time.time() < deadline:
        resp = client.get(f"/api/v1/audit/jobs/{job_id}", headers=headers)
        assert resp.status_code == 200
        last_payload = resp.json()
        if expected is None and last_payload["status"] not in {"queued", "running"}:
            return last_payload
        if expected and last_payload["status"] == expected:
            return last_payload
        time.sleep(0.1)
    return last_payload


def test_upload_and_download_flow(tmp_path, monkeypatch):
    app = reload_app(monkeypatch, tmp_path)
    client = TestClient(app)
    headers = register_and_login(client)

    presign = client.post("/api/v1/upload/presign", headers=headers)
    assert presign.status_code == 201
    presigned = presign.json()
    write_to_presigned(presigned["presigned"], sample_csv())

    commit = client.post(
        "/api/v1/upload/commit",
        json={"object_key": presigned["object_key"], "filename": "sales.csv"},
        headers={**headers, "X-Idempotency-Key": "demo-1"},
    )
    assert commit.status_code == 202
    job_id = commit.json()["job_id"]

    payload = wait_for_status(client, job_id, headers)
    assert payload["status"] == "completed", payload
    audit_id = payload["audit_id"]

    detail = client.get(f"/api/v1/audit/{audit_id}", headers=headers)
    assert detail.status_code == 200
    fetched = detail.json()
    assert fetched["id"] == audit_id

    listing = client.get("/api/v1/audit/", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["audits"]

    pdf = client.get(f"/api/v1/audit/{audit_id}/pdf", headers=headers)
    assert pdf.status_code == 200
    assert "url" in pdf.json()

    ppt = client.get(f"/api/v1/audit/{audit_id}/ppt", headers=headers)
    assert ppt.status_code == 200
    assert "url" in ppt.json()


def test_upload_rejects_bad_schema(tmp_path, monkeypatch):
    app = reload_app(monkeypatch, tmp_path)
    client = TestClient(app)
    headers = register_and_login(client, email="other@example.com")

    presign = client.post("/api/v1/upload/presign", headers=headers)
    assert presign.status_code == 201
    presigned = presign.json()
    write_to_presigned(presigned["presigned"], "product,price\nLatte,4.5")

    commit = client.post(
        "/api/v1/upload/commit",
        json={"object_key": presigned["object_key"], "filename": "bad.csv"},
        headers={**headers, "X-Idempotency-Key": "demo-2"},
    )
    assert commit.status_code == 202
    job_id = commit.json()["job_id"]

    payload = wait_for_status(client, job_id, headers, expected="failed")
    assert payload["status"] == "failed", payload
