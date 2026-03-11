import importlib
import sys
from fastapi.testclient import TestClient
from jose import jwt
import rsa


def reload_app(monkeypatch, env: dict):
    for key, val in env.items():
        monkeypatch.setenv(key, val)

    modules = [
        "settings",
        "config",
        "database",
        "models",
        "schemas",
        "services.auth",
        "router.auth",
        "main",
    ]

    for name in modules:
        if name in sys.modules:
            importlib.reload(sys.modules[name])
        else:
            importlib.import_module(name)

    from main import app

    return app


def test_prod_requires_idp(monkeypatch, tmp_path):
    env = {
        "ENVIRONMENT": "production",
        "DATABASE_URL": f"sqlite:///{tmp_path/'app.db'}",
        "STORAGE_DIR": str(tmp_path / "storage"),
        "ALLOW_INSECURE_STORAGE_FOR_TESTS": "1",
    }
    app = reload_app(monkeypatch, env)
    client = TestClient(app)

    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "user@example.com", "password": "ChangeMe123!"},
    )
    # Local auth must be disabled in prod when no JWKS is configured
    assert resp.status_code == 500


def test_jwks_requires_rs256(monkeypatch, tmp_path):
    env = {
        "ENVIRONMENT": "test",
        "AUTH_JWKS_URL": "https://example.com/jwks.json",
        "JWT_ALGORITHM": "HS256",
        "DATABASE_URL": f"sqlite:///{tmp_path/'app.db'}",
        "STORAGE_DIR": str(tmp_path / "storage"),
    }
    app = reload_app(monkeypatch, env)
    client = TestClient(app)

    # Provide any bearer token; RS256 enforcement should trigger before network calls
    resp = client.post("/api/v1/upload/presign", headers={"Authorization": "Bearer fake"})
    assert resp.status_code == 500


def _make_rsa_jwk(pub_key):
    numbers = pub_key.save_pkcs1().decode()
    # python-jose accepts PEM directly as key input; returning PEM string is enough
    return numbers


def _token(private_key, aud="expected-aud", iss="https://issuer.example.com", alg="RS256"):
    return jwt.encode(
        {"sub": "user-1", "aud": aud, "iss": iss},
        private_key,
        algorithm=alg,
    )


def test_rejects_bad_audience(monkeypatch, tmp_path):
    pub, priv = rsa.newkeys(2048)
    env = {
        "ENVIRONMENT": "test",
        "AUTH_JWKS_URL": "https://example.com/jwks.json",
        "JWT_ALGORITHM": "RS256",
        "AUTH_AUDIENCE": "expected-aud",
        "AUTH_ISSUER": "https://issuer.example.com",
        "DATABASE_URL": f"sqlite:///{tmp_path/'app.db'}",
        "STORAGE_DIR": str(tmp_path / "storage"),
    }
    app = reload_app(monkeypatch, env)
    client = TestClient(app)

    # Monkeypatch JWKS to return our generated key
    import services.jwks as jwks_mod

    jwks_mod._cache = {"kid1": {"kid": "kid1", "kty": "RSA", "pem": pub.save_pkcs1().decode()}}
    jwks_mod._cache_expiry = 9999999999

    token = _token(priv, aud="wrong-aud")
    resp = client.post("/api/v1/upload/presign", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_rejects_bad_issuer(monkeypatch, tmp_path):
    pub, priv = rsa.newkeys(2048)
    env = {
        "ENVIRONMENT": "test",
        "AUTH_JWKS_URL": "https://example.com/jwks.json",
        "JWT_ALGORITHM": "RS256",
        "AUTH_AUDIENCE": "expected-aud",
        "AUTH_ISSUER": "https://issuer.example.com",
        "DATABASE_URL": f"sqlite:///{tmp_path/'app.db'}",
        "STORAGE_DIR": str(tmp_path / "storage"),
    }
    app = reload_app(monkeypatch, env)
    client = TestClient(app)

    import services.jwks as jwks_mod

    jwks_mod._cache = {"kid1": {"kid": "kid1", "kty": "RSA", "pem": pub.save_pkcs1().decode()}}
    jwks_mod._cache_expiry = 9999999999

    token = _token(priv, iss="https://other-issuer.com")
    resp = client.post("/api/v1/upload/presign", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_rejects_hs256_token_when_jwks_enabled(monkeypatch, tmp_path):
    env = {
        "ENVIRONMENT": "production",
        "AUTH_JWKS_URL": "https://example.com/jwks.json",
        "JWT_ALGORITHM": "RS256",
        "AUTH_AUDIENCE": "expected-aud",
        "AUTH_ISSUER": "https://issuer.example.com",
        "DATABASE_URL": f"sqlite:///{tmp_path/'app.db'}",
        "STORAGE_DIR": str(tmp_path / "storage"),
        "ALLOW_INSECURE_STORAGE_FOR_TESTS": "1",
    }
    app = reload_app(monkeypatch, env)
    client = TestClient(app)

    token = jwt.encode({"sub": "user-1"}, "shared-secret", algorithm="HS256")
    resp = client.post("/api/v1/upload/presign", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code in (401, 500)
