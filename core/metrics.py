"""Centralized Prometheus metrics definitions."""

from prometheus_client import Counter, Gauge, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "app_http_requests_total",
    "Total HTTP requests processed",
    ["method", "endpoint", "status_code"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "app_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "app_http_requests_in_progress",
    "Number of HTTP requests currently being processed",
    ["method"],
)

IDEMPOTENCY_HITS_TOTAL = Counter(
    "app_idempotency_hits_total",
    "Total idempotent request replays served from cache",
    ["endpoint"],
)

KAFKA_MESSAGES_PUBLISHED_TOTAL = Counter(
    "app_kafka_messages_published_total",
    "Total Kafka messages published",
    ["topic", "status"],
)

EXTERNAL_API_REQUESTS_TOTAL = Counter(
    "app_external_api_requests_total",
    "Total outbound external API requests",
    ["service", "method", "status_code"],
)

EXTERNAL_API_DURATION_SECONDS = Histogram(
    "app_external_api_duration_seconds",
    "Outbound external API latency in seconds",
    ["service", "method"],
)
