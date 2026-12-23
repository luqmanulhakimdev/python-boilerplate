"""Tests for health probes (healthy & degraded) and Prometheus metrics endpoint."""

from unittest.mock import patch

import pytest


@pytest.mark.django_db
def test_liveness_probe(api_client):
    response = api_client.get("/health/live/")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "alive"


@pytest.mark.django_db
def test_readiness_probe_healthy(api_client):
    response = api_client.get("/health/ready/")
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["status"] == "ready"
    assert body["data"]["checks"]["database"] == "ok"
    assert body["data"]["checks"]["redis"] == "ok"


@pytest.mark.django_db
def test_readiness_probe_unhealthy_db_and_kafka(api_client, settings):
    settings.KAFKA_ENABLED = True
    with (
        patch("apps.health.views.connection.cursor", side_effect=RuntimeError("db down")),
        patch("apps.health.views.kafka_service.health_check", return_value=False),
    ):
        response = api_client.get("/health/ready/")

    assert response.status_code == 503
    body = response.json()
    assert body["data"]["status"] == "unready"
    assert body["data"]["checks"]["database"].startswith("error:")
    assert body["data"]["checks"]["kafka"] == "error"


@pytest.mark.django_db
def test_prometheus_metrics_endpoint(api_client):
    api_client.get("/health/live/")
    response = api_client.get("/metrics/")
    assert response.status_code == 200
    assert b"app_http_requests_total" in response.content
