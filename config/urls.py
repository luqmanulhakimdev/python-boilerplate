from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest


def metrics_view(_request):
    """Expose Prometheus metrics in text exposition format."""
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)


api_v1_patterns = [
    path("auth/", include("apps.accounts.urls")),
    path("items/", include("apps.items.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    # Health & Observability
    path("health/", include("apps.health.urls")),
    path("metrics/", metrics_view, name="prometheus-metrics"),
    # OpenAPI / Swagger / ReDoc
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # Versioned REST API
    path("api/v1/", include(api_v1_patterns)),
]
