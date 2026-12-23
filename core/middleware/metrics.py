"""Prometheus HTTP metrics middleware."""

import time
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from core.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_IN_PROGRESS,
    HTTP_REQUESTS_TOTAL,
)


class PrometheusMetricsMiddleware:
    """Record Prometheus counters, histograms, and in-flight gauges for HTTP requests."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path == "/metrics/":
            return self.get_response(request)

        method = request.method
        HTTP_REQUESTS_IN_PROGRESS.labels(method=method).inc()
        start = time.perf_counter()
        status_code = 500

        try:
            response = self.get_response(request)
            status_code = response.status_code
            return response
        finally:
            duration = time.perf_counter() - start
            endpoint = self._resolve_endpoint(request)
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                endpoint=endpoint,
                status_code=str(status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                endpoint=endpoint,
            ).observe(duration)
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method).dec()

    @staticmethod
    def _resolve_endpoint(request: HttpRequest) -> str:
        match = getattr(request, "resolver_match", None)
        if match and match.route:
            return f"/{match.route}"
        return request.path
