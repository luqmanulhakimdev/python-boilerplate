"""Unit tests for custom exceptions, error envelopes, and api_response helper."""

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework.exceptions import AuthenticationFailed

from core.exceptions import (
    ApplicationError,
    ConflictError,
    ExternalServiceError,
    ForbiddenError,
    IdempotencyConflictError,
    ResourceNotFoundError,
    custom_exception_handler,
)
from core.logging import set_correlation_id, set_request_id
from core.responses import api_response


def test_application_error_hierarchy():
    err = ApplicationError(detail="Custom failure", code="custom_code", status_code=422, extra={"field": "sku"})
    assert err.status_code == 422
    assert err.error_code == "custom_code"
    assert err.extra == {"field": "sku"}

    assert ResourceNotFoundError().status_code == 404
    assert ConflictError().status_code == 409
    assert IdempotencyConflictError().error_code == "idempotency_conflict"
    assert ExternalServiceError().status_code == 502
    assert ForbiddenError().status_code == 403


def test_custom_exception_handler_maps_django_and_drf_errors():
    set_correlation_id("corr-exc-1")
    set_request_id("req-exc-1")

    # ApplicationError
    res_app = custom_exception_handler(
        ApplicationError(detail="Bad state", code="bad_state", extra={"hint": "retry"}),
        {"view": None},
    )
    assert res_app.status_code == 400
    assert res_app.data["success"] is False
    assert res_app.data["error"]["code"] == "bad_state"
    assert res_app.data["error"]["details"] == {"hint": "retry"}
    assert res_app.data["meta"]["correlation_id"] == "corr-exc-1"

    # Django ValidationError
    res_val = custom_exception_handler(DjangoValidationError({"name": ["Required"]}), {"view": None})
    assert res_val.status_code == 400
    assert res_val.data["error"]["code"] == "validation_error"

    # Http404
    res_404 = custom_exception_handler(Http404(), {"view": None})
    assert res_404.status_code == 404
    assert res_404.data["error"]["code"] == "resource_not_found"

    # PermissionDenied
    res_403 = custom_exception_handler(PermissionDenied(), {"view": None})
    assert res_403.status_code == 403
    assert res_403.data["error"]["code"] == "forbidden"

    # Standard DRF APIException
    res_auth = custom_exception_handler(AuthenticationFailed("Invalid credentials"), {"view": None})
    assert res_auth.status_code == 401
    assert res_auth.data["error"]["message"] == "Invalid credentials"

    # Unhandled exception -> 500
    res_500 = custom_exception_handler(RuntimeError("boom"), {"view": None})
    assert res_500.status_code == 500
    assert res_500.data["error"]["code"] == "internal_server_error"


def test_api_response_helper_with_custom_meta():
    set_correlation_id("corr-resp-1")
    response = api_response(data={"ok": True}, message="Created", status_code=201, meta={"version": "v1"})
    assert response.status_code == 201
    assert response.data["success"] is True
    assert response.data["message"] == "Created"
    assert response.data["meta"]["version"] == "v1"
    assert response.data["meta"]["correlation_id"] == "corr-resp-1"
