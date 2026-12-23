"""Resilient outbound HTTP client with retries, correlation headers, and Prometheus metrics."""

import time
from typing import Any

import httpx

from core.exceptions import ExternalServiceError
from core.logging import get_correlation_id, get_logger, get_request_id
from core.metrics import EXTERNAL_API_DURATION_SECONDS, EXTERNAL_API_REQUESTS_TOTAL

logger = get_logger(__name__)


class BaseAPIClient:
    """Reusable HTTP integration client built on httpx."""

    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(
        self,
        *,
        service_name: str,
        base_url: str,
        timeout: float = 10.0,
        max_retries: int = 3,
        default_headers: dict[str, str] | None = None,
    ) -> None:
        self.service_name = service_name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.default_headers = default_headers or {}

    def _build_headers(self, extra_headers: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "django-boilerplate-http-client/1.0",
            **self.default_headers,
        }
        correlation_id = get_correlation_id()
        request_id = get_request_id()
        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id
        if request_id:
            headers["X-Request-ID"] = request_id
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        req_headers = self._build_headers(headers)
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key

        last_exc: Exception | None = None

        for attempt in range(1, self.max_retries + 1):
            start = time.perf_counter()
            status_label = "error"
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.request(
                        method=method.upper(),
                        url=url,
                        params=params,
                        json=json_body,
                        headers=req_headers,
                    )
                status_label = str(response.status_code)

                if response.status_code in self.RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    logger.warning(
                        "external_api_retryable_status",
                        service=self.service_name,
                        url=url,
                        status_code=response.status_code,
                        attempt=attempt,
                    )
                    time.sleep(0.2 * (2 ** (attempt - 1)))
                    continue

                response.raise_for_status()
                return response.json() if response.content else None

            except httpx.HTTPStatusError as exc:
                last_exc = exc
                logger.error(
                    "external_api_http_error",
                    service=self.service_name,
                    url=url,
                    status_code=exc.response.status_code,
                )
                break
            except httpx.RequestError as exc:
                last_exc = exc
                logger.warning(
                    "external_api_network_error",
                    service=self.service_name,
                    url=url,
                    attempt=attempt,
                    error=str(exc),
                )
                if attempt < self.max_retries:
                    time.sleep(0.2 * (2 ** (attempt - 1)))
            finally:
                duration = time.perf_counter() - start
                EXTERNAL_API_REQUESTS_TOTAL.labels(
                    service=self.service_name,
                    method=method.upper(),
                    status_code=status_label,
                ).inc()
                EXTERNAL_API_DURATION_SECONDS.labels(
                    service=self.service_name,
                    method=method.upper(),
                ).observe(duration)

        raise ExternalServiceError(
            detail=f"External service '{self.service_name}' request failed.",
            extra={"service": self.service_name, "url": url, "reason": str(last_exc)},
        ) from last_exc

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self.request("POST", path, **kwargs)
