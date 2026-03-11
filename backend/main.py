import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from router import upload, audit, health, auth
from settings import get_settings
from database import Base, engine
from logging_config import configure_logging
from middleware.request_context import RequestContextMiddleware
from middleware.security_headers import SecurityHeadersMiddleware
from observability import init_telemetry, metrics_middleware, metrics_response

settings = get_settings()
API_PREFIX = settings.api_prefix

configure_logging()
logger = logging.getLogger("gastrovision.app")

Base.metadata.create_all(bind=engine)

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.rate_limit])

app = FastAPI(
    title=settings.project_name,
    description="Plateforme d'audit IA pour restaurants et cafés avec génération de rapports PDF/PPT.",
    version="1.0.0",
    contact={"name": "GastroVision AI", "email": "support@gastrovision.ai"},
    license_info={"name": "Proprietary"},
)
app.logger = logger

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.middleware("http")(metrics_middleware)

if settings.environment == "production":
    if "*" in settings.allowed_origins:
        raise RuntimeError("Wildcard CORS is not permitted in production")
    if "*" in settings.trusted_hosts:
        raise RuntimeError("Wildcard TrustedHost is not permitted in production")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.allowed_origins],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key", "X-Request-ID"],
)

if settings.trusted_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)

app.include_router(auth.router, prefix=f"{API_PREFIX}/auth", tags=["Auth"])
app.include_router(upload.router, prefix=f"{API_PREFIX}/upload", tags=["Upload"])
app.include_router(audit.router, prefix=f"{API_PREFIX}/audit", tags=["Audit"])
app.include_router(health.router, prefix=f"{API_PREFIX}/health", tags=["Health"])


@app.get("/metrics")
def metrics():
    return metrics_response()


@app.get("/")
def index():
    return {
        "status": f"{settings.project_name} backend is running",
        "documentation": f"{API_PREFIX}/docs",
        "environment": settings.environment,
    }


init_telemetry(app, service_name=settings.project_name, environment=settings.environment, otlp_endpoint=settings.otel_exporter_otlp_endpoint, otlp_headers=settings.otel_exporter_otlp_headers)
