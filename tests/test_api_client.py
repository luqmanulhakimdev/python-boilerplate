"""Unit tests for BaseAPIClient retries, header propagation, and ExternalCatalogClient."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from core.exceptions import ExternalServiceError
from core.integrations.base_client import BaseAPIClient
from core.integrations.jsonplaceholder import ExternalCatalogClient
from core.logging import set_correlation_id, set_request_id


def _mock_response(status_code: int, json_data=None):
    req = httpx.Request("GET", "https://api.example.com/resource")
    return httpx.Response(status_code=status_code, json=json_data, request=req)


def test_base_api_client_get_and_post_with_headers():
    set_correlation_id("corr-http-1")
    set_request_id("req-http-1")

    client = BaseAPIClient(
        service_name="test-svc",
        base_url="https://api.example.com/",
        timeout=5.0,
        max_retries=2,
        default_headers={"X-Custom": "1"},
    )

    mock_http = MagicMock()
    mock_http.request.return_value = _mock_response(200, {"status": "ok"})

    with patch("core.integrations.base_client.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__.return_value = mock_http
        result = client.post("/items", json_body={"a": 1}, idempotency_key="idem-123", headers={"X-Extra": "2"})

    assert result == {"status": "ok"}
    sent_headers = mock_http.request.call_args.kwargs["headers"]
    assert sent_headers["X-Correlation-ID"] == "corr-http-1"
    assert sent_headers["X-Request-ID"] == "req-http-1"
    assert sent_headers["Idempotency-Key"] == "idem-123"
    assert sent_headers["X-Custom"] == "1"
    assert sent_headers["X-Extra"] == "2"


def test_base_api_client_retries_on_503_then_succeeds():
    client = BaseAPIClient(service_name="retry-svc", base_url="https://api.example.com", max_retries=3)
    mock_http = MagicMock()
    mock_http.request.side_effect = [
        _mock_response(503, {"error": "unavailable"}),
        _mock_response(200, {"recovered": True}),
    ]

    with (
        patch("core.integrations.base_client.httpx.Client") as mock_cls,
        patch("core.integrations.base_client.time.sleep") as mock_sleep,
    ):
        mock_cls.return_value.__enter__.return_value = mock_http
        result = client.get("/ping")

    assert result == {"recovered": True}
    assert mock_http.request.call_count == 2
    assert mock_sleep.call_count == 1


def test_base_api_client_raises_on_404_without_retry():
    client = BaseAPIClient(service_name="err-svc", base_url="https://api.example.com", max_retries=3)
    mock_http = MagicMock()
    mock_http.request.return_value = _mock_response(404, {"error": "not found"})

    with patch("core.integrations.base_client.httpx.Client") as mock_cls:
        mock_cls.return_value.__enter__.return_value = mock_http
        with pytest.raises(ExternalServiceError):
            client.get("/missing")

    assert mock_http.request.call_count == 1


def test_base_api_client_retries_network_errors_then_raises():
    client = BaseAPIClient(service_name="net-svc", base_url="https://api.example.com", max_retries=2)
    mock_http = MagicMock()
    mock_http.request.side_effect = httpx.ConnectError("connection refused")

    with (
        patch("core.integrations.base_client.httpx.Client") as mock_cls,
        patch("core.integrations.base_client.time.sleep"),
    ):
        mock_cls.return_value.__enter__.return_value = mock_http
        with pytest.raises(ExternalServiceError):
            client.get("/timeout")

    assert mock_http.request.call_count == 2


def test_external_catalog_client_methods():
    catalog = ExternalCatalogClient()
    with patch.object(catalog, "get", return_value={"id": 1}) as mock_get:
        assert catalog.fetch_post(1) == {"id": 1}
        mock_get.assert_called_with("/posts/1")

    with patch.object(catalog, "get", return_value=[{"id": 1}]) as mock_get:
        assert catalog.list_posts(limit=3) == [{"id": 1}]
        mock_get.assert_called_with("/posts", params={"_limit": 3})
