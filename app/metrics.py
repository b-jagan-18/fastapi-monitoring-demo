"""Prometheus metrics for the Task API."""
import time

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.routing import Match

REQUESTS = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)

# The default buckets start at 5ms. A fast API answers almost everything
# below that, so every request lands in one bucket and percentiles become
# guesses. These buckets start at 1ms for much finer resolution.
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "HTTP requests currently being processed",
)

TASKS_CREATED = Counter("tasks_created_total", "Tasks created")
TASKS_STORED = Gauge("tasks_stored", "Tasks currently stored")

# Never record these paths, so Prometheus scrapes don't skew the numbers
EXCLUDED_PATHS = {"/metrics"}


def route_template(request: Request) -> str:
    """Return the route pattern (e.g. /tasks/{task_id}), not the raw URL.

    Using raw URLs as labels would create a new time series for every task id,
    which is the classic Prometheus "high cardinality" mistake.

    Match.PARTIAL means the path matched but the HTTP method didn't (a 405),
    so it still belongs to that route. Anything else becomes "unmatched", so
    random URLs (404s from scanners, typos) can't create new series either.
    """
    partial = None
    for route in request.app.routes:
        match, _ = route.matches(request.scope)
        if match == Match.FULL:
            return getattr(route, "path", "unmatched")
        if match == Match.PARTIAL and partial is None:
            partial = getattr(route, "path", "unmatched")
    return partial or "unmatched"


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = route_template(request)
        if path in EXCLUDED_PATHS:
            return await call_next(request)

        IN_PROGRESS.inc()
        start = time.perf_counter()
        status = "500"
        try:
            response = await call_next(request)
            status = str(response.status_code)
            return response
        finally:
            LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
            REQUESTS.labels(request.method, path, status).inc()
            IN_PROGRESS.dec()
