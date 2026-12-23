"""Liveness and readiness probe endpoints for Kubernetes / load balancers."""

from django.conf import settings
from django.db import connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from core.responses import api_response
from core.services.kafka_service import kafka_service
from core.services.redis_service import redis_service


class LivenessView(APIView):
    """Lightweight liveness probe confirming the Python process is responsive."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, _request: Request) -> Response:
        return api_response(
            data={
                "status": "alive",
                "service": settings.APP_NAME,
                "version": settings.APP_VERSION,
            }
        )


class ReadinessView(APIView):
    """Readiness probe verifying database, cache/Redis, and Kafka connectivity."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, _request: Request) -> Response:
        checks: dict[str, str] = {}
        overall_healthy = True

        # Database check
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = "ok"
        except Exception as exc:
            checks["database"] = f"error: {exc.__class__.__name__}"
            overall_healthy = False

        # Redis / Cache check
        checks["redis"] = "ok" if redis_service.health_check() else "degraded"

        # Kafka check (only required when KAFKA_ENABLED=True)
        if settings.KAFKA_ENABLED:
            checks["kafka"] = "ok" if kafka_service.health_check() else "error"
            if checks["kafka"] != "ok":
                overall_healthy = False
        else:
            checks["kafka"] = "disabled"

        http_status = status.HTTP_200_OK if overall_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        return api_response(
            data={
                "status": "ready" if overall_healthy else "unready",
                "checks": checks,
            },
            message="Ready" if overall_healthy else "One or more dependencies are unhealthy",
            status_code=http_status,
        )
