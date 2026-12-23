"""Application exception hierarchy and unified DRF exception handler."""

from typing import Any

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from core.logging import get_correlation_id, get_logger, get_request_id

logger = get_logger(__name__)


class ApplicationError(APIException):
    """Base domain/application exception with machine-readable error code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "application_error"
    default_detail = "An application error occurred."

    def __init__(
        self,
        detail: str | None = None,
        code: str | None = None,
        status_code: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        if status_code is not None:
            self.status_code = status_code
        self.error_code = code or self.default_code
        self.extra = extra or {}
        super().__init__(detail=detail or self.default_detail, code=self.error_code)


class ResourceNotFoundError(ApplicationError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "resource_not_found"
    default_detail = "The requested resource was not found."


class ConflictError(ApplicationError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "A resource conflict occurred."


class IdempotencyConflictError(ConflictError):
    default_code = "idempotency_conflict"
    default_detail = "A request with this Idempotency-Key is currently being processed or used a different payload."


class ExternalServiceError(ApplicationError):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "external_service_error"
    default_detail = "An upstream external service failed."


class ForbiddenError(ApplicationError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "forbidden"
    default_detail = "You do not have permission to perform this action."


def build_error_payload(
    *,
    code: str,
    message: str,
    details: Any = None,
    status_code: int = 500,
) -> dict[str, Any]:
    """Consistent error envelope returned across all API error responses."""
    error_body: dict[str, Any] = {
        "code": code,
        "message": message,
        "status": status_code,
    }
    if details is not None:
        error_body["details"] = details

    return {
        "success": False,
        "error": error_body,
        "meta": {
            "correlation_id": get_correlation_id(),
            "request_id": get_request_id(),
        },
    }


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Wrap all DRF, Django, and unhandled exceptions into a standard JSON envelope."""
    if isinstance(exc, DjangoValidationError):
        exc = DRFValidationError(
            detail=exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        )
    elif isinstance(exc, Http404):
        exc = ResourceNotFoundError()
    elif isinstance(exc, PermissionDenied):
        exc = ForbiddenError()

    response = drf_exception_handler(exc, context)

    if response is None:
        logger.exception(
            "unhandled_exception",
            exc_type=type(exc).__name__,
            view=context.get("view").__class__.__name__ if context.get("view") else None,
        )
        payload = build_error_payload(
            code="internal_server_error",
            message="An unexpected internal error occurred.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
        return Response(payload, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if isinstance(exc, ApplicationError):
        code = exc.error_code
        message = str(exc.detail)
        details = exc.extra or None
    elif isinstance(exc, DRFValidationError):
        code = "validation_error"
        message = "Input validation failed."
        details = response.data
    elif isinstance(exc, APIException):
        code = str(exc.get_codes()) if isinstance(exc.get_codes(), str) else "api_error"
        raw_detail = response.data.get("detail") if isinstance(response.data, dict) else response.data
        message = str(raw_detail) if raw_detail else "Request failed."
        details = None if isinstance(raw_detail, str) else response.data
    else:
        code = "api_error"
        message = "Request failed."
        details = response.data

    response.data = build_error_payload(
        code=code,
        message=message,
        details=details,
        status_code=response.status_code,
    )
    return response
