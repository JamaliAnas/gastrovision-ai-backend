import time
from typing import Callable

from fastapi import Request
from fastapi.responses import Response
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

# Prometheus metrics: low-cardinality labels (route template where available)
REQUEST_COUNTER = Counter(
    "gastrovision_requests_total",
    "Total number of API requests",
    labelnames=("method", "route", "status"),
)
REQUEST_LATENCY = Histogram(
    "gastrovision_request_duration_seconds",
    "API request latency in seconds",
    labelnames=("method", "route", "status"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)

_telemetry_initialized = False


def _route_label(request: Request) -> str:
    route = request.scope.get("route")
    if route and getattr(route, "path", None):
        return route.path
    return request.url.path


async def metrics_middleware(request: Request, call_next: Callable):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start

    labels = {
        "method": request.method,
        "route": _route_label(request),
        "status": str(response.status_code),
    }
    REQUEST_COUNTER.labels(**labels).inc()
    REQUEST_LATENCY.labels(**labels).observe(duration)
    return response


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def init_telemetry(app, service_name: str, environment: str, otlp_endpoint: str = "", otlp_headers: str = "") -> None:
    """
    Configure OpenTelemetry tracing (OTLP/HTTP) and instrument FastAPI + logging.
    Skips configuration when no endpoint is provided to keep dev/test lightweight.
    """
    global _telemetry_initialized
    if _telemetry_initialized or not otlp_endpoint:
        return

    resource = Resource.create(
        {
            "service.name": service_name,
            "service.namespace": "gastrovision",
            "deployment.environment": environment,
        }
    )
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(
        endpoint=otlp_endpoint,
        headers=dict(item.split("=", 1) for item in otlp_headers.split(",") if "=" in item) if otlp_headers else None,
    )
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
    LoggingInstrumentor().instrument(set_logging_format=True)
    _telemetry_initialized = True
