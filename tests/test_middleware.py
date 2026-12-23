"""Tests for correlation IDs, standard headers, idempotency edge cases, and error handling."""

import pytest
from django.core.cache import cache


@pytest.mark.django_db
def test_correlation_and_standard_headers(api_client):
    custom_corr = "corr-test-12345"
    response = api_client.get(
        "/health/live/",
        HTTP_X_CORRELATION_ID=custom_corr,
    )
    assert response.status_code == 200
    assert response["X-Correlation-ID"] == custom_corr
    assert response["X-Request-ID"]
    assert response["X-Service-Name"]
    assert response["X-API-Version"]
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response.json()["meta"]["correlation_id"] == custom_corr


@pytest.mark.django_db
def test_idempotency_replay_and_payload_mismatch(auth_client):
    payload = {"sku": "IDEM-001", "name": "Idempotent Item", "price": "25.00"}
    headers = {"HTTP_IDEMPOTENCY_KEY": "idem-key-001"}

    # First request creates the resource
    first = auth_client.post("/api/v1/items/", payload, format="json", **headers)
    assert first.status_code == 201
    assert first["X-Idempotency-Replayed"] == "false"

    # Identical retry replays the cached response without creating a duplicate
    second = auth_client.post("/api/v1/items/", payload, format="json", **headers)
    assert second.status_code == 201
    assert second["X-Idempotency-Replayed"] == "true"
    assert second.json()["data"]["id"] == first.json()["data"]["id"]

    # Reusing the same key with a different payload returns 409 Conflict
    different_payload = {"sku": "IDEM-002", "name": "Different Item", "price": "30.00"}
    conflict = auth_client.post("/api/v1/items/", different_payload, format="json", **headers)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_payload_mismatch"


@pytest.mark.django_db
def test_idempotency_key_too_long_and_in_flight_lock(auth_client, user):
    # Key longer than 128 chars -> 400
    too_long = auth_client.post(
        "/api/v1/items/",
        {"sku": "LONG-1", "name": "Long Key", "price": "10.00"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="x" * 129,
    )
    assert too_long.status_code == 400
    assert too_long.json()["error"]["code"] == "invalid_idempotency_key"

    # Pre-seed in-flight lock to simulate concurrent duplicate request -> 409
    from core.helpers import sha256_hash

    auth_header = auth_client._credentials["HTTP_AUTHORIZATION"]
    scope = f"auth:{sha256_hash(auth_header)[:16]}"
    lock_key = f"idempotency:{scope}:POST:/api/v1/items/:in-flight-key:lock"
    cache.set(lock_key, "1", timeout=30)
    in_flight = auth_client.post(
        "/api/v1/items/",
        {"sku": "LOCK-1", "name": "Locked", "price": "10.00"},
        format="json",
        HTTP_IDEMPOTENCY_KEY="in-flight-key",
    )
    assert in_flight.status_code == 409
    assert in_flight.json()["error"]["code"] == "idempotency_in_progress"


@pytest.mark.django_db
def test_validation_error_envelope(auth_client):
    response = auth_client.post("/api/v1/items/", {"sku": ""}, format="json")
    assert response.status_code == 400
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "validation_error"
    assert "details" in body["error"]
    assert body["meta"]["correlation_id"]
