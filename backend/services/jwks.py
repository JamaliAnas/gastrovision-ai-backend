import json
import time
from typing import Any, Dict, Optional
from urllib.request import urlopen
from urllib.error import URLError
from settings import get_settings


settings = get_settings()
_cache: Dict[str, Any] = {}
_cache_expiry: float = 0


def _refresh_jwks() -> None:
    global _cache, _cache_expiry
    if not settings.auth_jwks_url:
        return
    try:
        with urlopen(settings.auth_jwks_url, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            _cache = {item["kid"]: item for item in data.get("keys", [])}
            _cache_expiry = time.time() + 3600
    except URLError:
        _cache = {}
        _cache_expiry = time.time() + 60


def get_jwk(kid: str) -> Optional[Dict[str, Any]]:
    if not settings.auth_jwks_url:
        return None
    if time.time() > _cache_expiry:
        _refresh_jwks()
    return _cache.get(kid)
