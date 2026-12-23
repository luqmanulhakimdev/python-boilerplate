"""Middleware that injects standard API version and security headers."""

from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse


class StandardHeadersMiddleware:
    """Ensure every response carries consistent service metadata and safe default headers."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response.setdefault("X-Service-Name", getattr(settings, "APP_NAME", "django-boilerplate"))
        response.setdefault("X-API-Version", getattr(settings, "APP_VERSION", "1.0.0"))
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")

        if request.path.startswith("/api/") and "Cache-Control" not in response:
            response["Cache-Control"] = "no-store"

        return response
