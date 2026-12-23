"""Structured HTTP access logging middleware."""

import time
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from core.logging import get_logger

logger = get_logger("core.http")


class RequestLoggingMiddleware:
    """Log every HTTP request with timing, status code, user ID, and client IP."""

    SKIP_PATHS = ("/health/live/", "/metrics/")

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path in self.SKIP_PATHS:
            return self.get_response(request)

        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        user_id = (
            str(request.user.pk)
            if hasattr(request, "user") and request.user.is_authenticated
            else None
        )
        client_ip = (
            request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
            or request.META.get("REMOTE_ADDR")
        )

        log_method = logger.warning if response.status_code >= 400 else logger.info
        log_method(
            "http_request_completed",
            method=request.method,
            path=request.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            user_id=user_id,
            client_ip=client_ip,
        )
        return response
