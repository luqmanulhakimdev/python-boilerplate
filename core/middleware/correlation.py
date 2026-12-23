"""Middleware for propagating X-Correlation-ID and X-Request-ID across requests and logs."""

import uuid
from collections.abc import Callable

import structlog
from django.http import HttpRequest, HttpResponse

from core.logging import set_correlation_id, set_request_id

CORRELATION_ID_HEADER = "X-Correlation-ID"
REQUEST_ID_HEADER = "X-Request-ID"


class CorrelationIdMiddleware:
    """Attach correlation_id and request_id to every request, log context, and response."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        correlation_id = (
            request.headers.get(CORRELATION_ID_HEADER) or str(uuid.uuid4())
        ).strip()
        request_id = (request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())).strip()

        request.correlation_id = correlation_id  # type: ignore[attr-defined]
        request.request_id = request_id  # type: ignore[attr-defined]

        set_correlation_id(correlation_id)
        set_request_id(request_id)
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            request_id=request_id,
        )

        try:
            response = self.get_response(request)
        finally:
            structlog.contextvars.clear_contextvars()

        response[CORRELATION_ID_HEADER] = correlation_id
        response[REQUEST_ID_HEADER] = request_id
        return response
