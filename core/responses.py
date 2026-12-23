"""Standardized JSON response helpers."""

from typing import Any

from rest_framework import status
from rest_framework.response import Response

from core.logging import get_correlation_id, get_request_id


def api_response(
    data: Any = None,
    *,
    message: str = "OK",
    status_code: int = status.HTTP_200_OK,
    meta: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Response:
    """Return a uniform success response envelope."""
    response_meta: dict[str, Any] = {
        "correlation_id": get_correlation_id(),
        "request_id": get_request_id(),
    }
    if meta:
        response_meta.update(meta)

    payload: dict[str, Any] = {
        "success": True,
        "message": message,
        "data": data,
        "meta": response_meta,
    }
    return Response(payload, status=status_code, headers=headers)
