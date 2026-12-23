# Django Production Boilerplate

A modern, clean-architecture **Django REST Framework** boilerplate engineered for production readiness. It comes pre-configured with JWT authentication & RBAC, CRUD with a service layer, database migrations, Redis, Kafka, Celery + Beat scheduler, idempotency, correlation IDs, structured logging, Prometheus metrics, resilient external API integration, unified error handling, Docker Compose, and a comprehensive pytest unit test suite.

---

## Table of Contents

1. [Tech Stack](#tech-stack)
2. [Architecture & Request Lifecycle](#architecture--request-lifecycle)
3. [Project Structure](#project-structure)
4. [Quick Start](#quick-start)
   - [Local Development](#local-development)
   - [Docker Compose (Full Stack)](#docker-compose-full-stack)
5. [Environment Variables Reference](#environment-variables-reference)
6. [API Reference & Examples](#api-reference--examples)
7. [Standard Response & Error Envelopes](#standard-response--error-envelopes)
8. [Headers, Correlation ID & Idempotency](#headers-correlation-id--idempotency)
9. [Authentication & RBAC Authorization](#authentication--rbac-authorization)
10. [Redis, Kafka & Celery Scheduler](#redis-kafka--celery-scheduler)
11. [External API Integration](#external-api-integration)
12. [Observability: Logging, Health & Metrics](#observability-logging-health--metrics)
13. [Utility Helpers](#utility-helpers)
14. [Testing, Coverage & Linting](#testing-coverage--linting)
15. [Production Deployment Checklist](#production-deployment-checklist)

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Web Framework** | Django + Django REST Framework (DRF) |
| **Auth & Security** | `djangorestframework-simplejwt` (rotation + blacklist), `django-cors-headers`, WhiteNoise |
| **API Docs** | `drf-spectacular` (OpenAPI 3, Swagger UI, ReDoc) |
| **Database** | PostgreSQL (`psycopg[binary]`) / SQLite fallback for local & tests |
| **Cache & Locks** | Redis (`django-redis`, `redis`) |
| **Event Streaming** | Apache Kafka (`confluent-kafka`) |
| **Background Jobs & Scheduler** | Celery + `django-celery-beat` |
| **HTTP Client** | `httpx` with retry & exponential backoff |
| **Observability** | `structlog` (JSON/Console) + `prometheus-client` |
| **Testing & Quality** | `pytest`, `pytest-django`, `pytest-cov`, `ruff` |
| **Containerization** | Docker + Docker Compose (Postgres, Redis, Kafka KRaft, Web, Worker, Beat) |

---

## Architecture & Request Lifecycle

The codebase follows a clean layered design:
- **`config/`**: Environment-split Django settings (`base`, `local`, `production`, `test`), URL routing, WSGI/ASGI, and Celery configuration.
- **`core/`**: Cross-cutting infrastructure (middleware, exceptions, logging, metrics, base models, Redis/Kafka services, outbound HTTP client, helpers).
- **`apps/`**: Domain-focused Django applications (`health`, `accounts`, `items`), keeping views thin and encapsulating business logic, caching, events, and async jobs inside **service classes**.

```mermaid
flowchart LR
    Client["Client"] --> Corr["CorrelationIdMiddleware"]
    Corr --> Metrics["PrometheusMetricsMiddleware"]
    Metrics --> Log["RequestLoggingMiddleware"]
    Log --> Auth["Auth / CORS / Security"]
    Auth --> Headers["StandardHeadersMiddleware"]
    Headers --> Idem["IdempotencyMiddleware (Redis)"]
    Idem --> View["DRF ViewSet / APIView"]
    View --> Service["Service Layer"]
    Service --> DB[("PostgreSQL")]
    Service --> Redis[("Redis Cache")]
    Service --> Kafka[["Kafka Events"]]
    Service --> Celery[["Celery Tasks"]]
    Service --> ExtAPI["External API (httpx)"]
```

---

## Project Structure

```text
python-boilerplate/
├── manage.py
├── pyproject.toml                  # Dependencies, Ruff linter & Pytest config
├── Makefile                        # Developer workflow shortcuts
├── Dockerfile                      # Production container image (Gunicorn)
├── docker-compose.yml              # Full stack: Postgres, Redis, Kafka, Web, Worker, Beat
├── .env.example                    # Environment configuration template
├── config/
│   ├── celery.py                   # Celery app & periodic beat schedule
│   ├── urls.py                     # Root routing (/api/v1, /api/docs, /health, /metrics)
│   ├── asgi.py / wsgi.py
│   └── settings/
│       ├── base.py                 # Shared settings
│       ├── local.py                # Local dev overrides (console logs, browsable API)
│       ├── production.py           # Production hardening (HSTS, SSL, JSON logs)
│       └── test.py                 # Fast isolated test settings (in-memory SQLite & cache)
├── core/
│   ├── exceptions.py               # Domain exception hierarchy & DRF exception handler
│   ├── helpers.py                  # Pure utility functions
│   ├── logging.py                  # Structlog setup + correlation contextvars
│   ├── metrics.py                  # Prometheus counters, histograms, gauges
│   ├── models.py                   # Abstract UUIDModel, TimeStampedModel, BaseModel (soft-delete)
│   ├── pagination.py               # StandardPageNumberPagination
│   ├── responses.py                # api_response() envelope helper
│   ├── middleware/
│   │   ├── correlation.py          # X-Correlation-ID & X-Request-ID
│   │   ├── headers.py              # X-Service-Name, X-API-Version, security headers
│   │   ├── idempotency.py          # Idempotency-Key enforcement & replay
│   │   ├── logging.py              # Structured HTTP access logs
│   │   └── metrics.py              # Prometheus HTTP instrumentation
│   ├── services/
│   │   ├── redis_service.py        # Redis wrapper (cache, counters, distributed locks)
│   │   └── kafka_service.py        # Kafka producer & consumer
│   ├── integrations/
│   │   ├── base_client.py          # Resilient httpx BaseAPIClient
│   │   └── jsonplaceholder.py      # Example third-party API client
│   └── management/commands/
│       └── consume_kafka.py        # `python manage.py consume_kafka` worker
├── apps/
│   ├── health/                     # Liveness & readiness probes
│   ├── accounts/                   # Custom User, JWT Auth, RBAC permissions
│   └── items/                      # CRUD feature, FilterSet, Service layer, Celery tasks
└── tests/                          # Unit & integration test suite
```

---

## Quick Start

### Local Development

```bash
# 1. Clone and enter the repository
cp .env.example .env

# 2. Create virtual environment and install dependencies (including dev tools)
make install

# 3. Apply database migrations
make migrate

# 4. (Optional) Create an admin superuser
.venv/bin/python manage.py createsuperuser

# 5. Start the development server
make run
```

Optional local background workers (in separate terminals):

```bash
make worker          # Start Celery worker
make beat            # Start Celery Beat scheduler
make kafka-consumer  # Start Kafka consumer worker
```

### Docker Compose (Full Stack)

Run PostgreSQL, Redis, Apache Kafka (KRaft), Django Web, Celery Worker, and Celery Beat together:

```bash
make docker-up
```

To stop and remove volumes:

```bash
make docker-down
```

Once running, open:
- **Swagger UI**: `http://localhost:8000/api/docs/`
- **ReDoc**: `http://localhost:8000/api/redoc/`
- **OpenAPI Schema**: `http://localhost:8000/api/schema/`
- **Health (Readiness)**: `http://localhost:8000/health/ready/`
- **Prometheus Metrics**: `http://localhost:8000/metrics/`

---

## Environment Variables Reference

All configuration is driven via `.env` (see `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | Settings module (`local`, `production`, `test`) |
| `DJANGO_SECRET_KEY` | *(dev placeholder)* | Cryptographic secret key (must be set in prod) |
| `DJANGO_DEBUG` | `False` | Enable Django debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hostnames |
| `APP_NAME` | `django-boilerplate` | Service name used in headers, logs, cache prefix |
| `APP_VERSION` | `1.0.0` | API/service version exposed via `X-API-Version` |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | Database DSN (e.g., `postgres://user:pass@host:5432/db`) |
| `DB_CONN_MAX_AGE` | `60` | Persistent DB connection lifetime in seconds |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis cache URL |
| `REDIS_CACHE_TTL` | `300` | Default cache TTL in seconds |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Celery message broker URL |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/2` | Celery result backend URL |
| `CELERY_TASK_ALWAYS_EAGER` | `False` | Execute Celery tasks synchronously (used in tests) |
| `KAFKA_ENABLED` | `False` | Toggle Kafka publishing & readiness check |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Kafka broker address(es) |
| `KAFKA_CLIENT_ID` | `django-boilerplate` | Kafka client identifier |
| `KAFKA_CONSUMER_GROUP` | `django-boilerplate-group` | Kafka consumer group ID |
| `KAFKA_DEFAULT_TOPIC` | `app.events` | Default topic for domain events |
| `JWT_ACCESS_TOKEN_LIFETIME_MINUTES` | `30` | Access token TTL in minutes |
| `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | `7` | Refresh token TTL in days |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | Comma-separated allowed CORS origins |
| `IDEMPOTENCY_TTL_SECONDS` | `86400` | How long idempotency responses are cached (24h) |
| `IDEMPOTENCY_LOCK_TIMEOUT_SECONDS` | `30` | Lock timeout for in-flight idempotent requests |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `LOG_FORMAT` | `json` | Log renderer (`json` or `console`) |
| `EXTERNAL_API_BASE_URL` | `https://jsonplaceholder.typicode.com` | Base URL for the sample external API client |
| `EXTERNAL_API_TIMEOUT_SECONDS` | `10.0` | Outbound HTTP request timeout |
| `EXTERNAL_API_MAX_RETRIES` | `3` | Retry attempts for transient upstream failures |

---

## API Reference & Examples

### Endpoints Overview

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health/live/` | Public | Liveness probe |
| `GET` | `/health/ready/` | Public | Readiness probe (DB, Redis, Kafka) |
| `GET` | `/metrics/` | Public | Prometheus metrics exposition |
| `GET` | `/api/docs/` | Public | Swagger UI |
| `GET` | `/api/redoc/` | Public | ReDoc UI |
| `POST` | `/api/v1/auth/register/` | Public | Register a new user & return JWT pair |
| `POST` | `/api/v1/auth/login/` | Public | Obtain JWT access & refresh tokens |
| `POST` | `/api/v1/auth/refresh/` | Public | Rotate refresh token & obtain new access token |
| `POST` | `/api/v1/auth/logout/` | Bearer | Blacklist refresh token |
| `GET` / `PATCH` | `/api/v1/auth/me/` | Bearer | Get or update current user profile |
| `POST` | `/api/v1/auth/change-password/` | Bearer | Change current user password |
| `GET` | `/api/v1/auth/users/` | Admin | List all users (RBAC demo) |
| `GET` / `POST` | `/api/v1/items/` | Bearer | List (filtered/paginated) or create an item |
| `GET` / `PATCH` / `DELETE` | `/api/v1/items/{id}/` | Owner/Admin | Retrieve (cached), update, or soft-delete item |
| `POST` | `/api/v1/items/import-external/` | Bearer | Fetch from external API and save as Item |

### Example `curl` Workflow

```bash
# 1. Register a user
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"email": "dev@example.com", "full_name": "Dev User", "password": "StrongPassword123!"}'

# 2. Login and capture access token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "dev@example.com", "password": "StrongPassword123!"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access'])")

# 3. Create an item with Idempotency-Key & X-Correlation-ID
curl -X POST http://localhost:8000/api/v1/items/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "X-Correlation-ID: trace-abc-123" \
  -H "Idempotency-Key: create-item-001" \
  -d '{"sku": "KB-001", "name": "Mechanical Keyboard", "price": "149.99", "quantity": 10}'

# 4. List items with search, price filters, and pagination
curl "http://localhost:8000/api/v1/items/?search=Keyboard&min_price=100&max_price=200&page=1&page_size=10" \
  -H "Authorization: Bearer $TOKEN"
```

---

## Standard Response & Error Envelopes

### Success Response

```json
{
  "success": true,
  "message": "Item created successfully.",
  "data": {
    "id": "c7b8c1d4-...",
    "sku": "KB-001",
    "name": "Mechanical Keyboard"
  },
  "meta": {
    "correlation_id": "trace-abc-123",
    "request_id": "8f2a9b10-..."
  }
}
```

### Paginated Response

```json
{
  "success": true,
  "message": "OK",
  "data": [],
  "meta": {
    "correlation_id": "trace-abc-123",
    "request_id": "8f2a9b10-...",
    "pagination": {
      "count": 42,
      "total_pages": 3,
      "current_page": 1,
      "page_size": 20,
      "next": "http://localhost:8000/api/v1/items/?page=2",
      "previous": null
    }
  }
}
```

### Error Response

All Django, DRF, validation, domain (`ApplicationError`), and unhandled 500 errors are normalized by `core.exceptions.custom_exception_handler`:

```json
{
  "success": false,
  "error": {
    "code": "validation_error",
    "message": "Input validation failed.",
    "status": 400,
    "details": {
      "sku": ["An item with this SKU already exists."]
    }
  },
  "meta": {
    "correlation_id": "trace-abc-123",
    "request_id": "8f2a9b10-..."
  }
}
```

---

## Headers, Correlation ID & Idempotency

### Standard Headers

Every response automatically includes:
- `X-Correlation-ID`: Echoed from incoming request or generated as UUIDv4; injected into every log line and forwarded to Kafka & outbound HTTP calls.
- `X-Request-ID`: Unique per-request UUIDv4.
- `X-Service-Name`: Configured `APP_NAME`.
- `X-API-Version`: Configured `APP_VERSION`.
- `X-Content-Type-Options: nosniff` & `Referrer-Policy: strict-origin-when-cross-origin`.
- `Cache-Control: no-store` on `/api/` routes.

### Idempotency (`Idempotency-Key`)

For mutating requests (`POST`, `PUT`, `PATCH`), clients may supply an `Idempotency-Key` header (up to 128 chars):
1. **First request**: Acquires a short Redis lock, executes the request, caches the response (status < 500) along with a SHA-256 hash of the request body, and returns `X-Idempotency-Replayed: false`.
2. **Exact retry**: Returns the cached response immediately with `X-Idempotency-Replayed: true` and increments `app_idempotency_hits_total`.
3. **Different payload with same key**: Returns `409 Conflict` (`idempotency_payload_mismatch`).
4. **Concurrent in-flight duplicate**: Returns `409 Conflict` (`idempotency_in_progress`).

---

## Authentication & RBAC Authorization

- **Custom User Model** (`apps.accounts.models.User`): Uses UUID primary keys, email as `USERNAME_FIELD`, and a `role` field (`admin`, `manager`, `user`).
- **JWT**: Access & refresh tokens via `SimpleJWT` with automatic refresh rotation and blacklisting on logout. Custom claims (`email`, `role`) are embedded in tokens.
- **Permission Classes** (`apps.accounts.permissions`):
  - `IsAdminUserRole`: Admin or superuser only.
  - `IsManagerOrAdmin`: Manager, admin, or superuser.
  - `IsOwnerOrAdmin`: Read access for authenticated users; write/delete restricted to object owner or admin.

---

## Redis, Kafka & Celery Scheduler

### Redis (`core.services.redis_service`)

```python
from core.services.redis_service import redis_service

redis_service.set("profile:123", {"name": "Alice"}, ttl=300)
data = redis_service.get_or_set("profile:123", loader=lambda: {"name": "Alice"})

with redis_service.distributed_lock("sync-inventory", timeout=30) as acquired:
    if acquired:
        ...
```

### Kafka (`core.services.kafka_service`)

```python
from core.services.kafka_service import kafka_service

kafka_service.publish(
    event_type="item.created",
    payload={"item_id": "123", "sku": "KB-001"},
    key="123",
)
```

Run the consumer worker:

```bash
python manage.py consume_kafka --topics app.events
```

When `KAFKA_ENABLED=False` (default for local/tests), publishing safely no-ops without failing requests.

### Celery Worker & Beat Scheduler (`config/celery.py`)

Scheduled periodic tasks defined out of the box:
- `apps.items.tasks.cleanup_archived_items`: Daily at 02:00 UTC to purge soft-deleted items older than 30 days.
- `apps.items.tasks.emit_inventory_heartbeat`: Every 5 minutes to log active inventory counts.

Async background task:
- `apps.items.tasks.process_item_created`: Enqueued automatically via `transaction.on_commit(...)` after item creation, with automatic exponential backoff retries.

---

## External API Integration

Subclass `BaseAPIClient` (`core/integrations/base_client.py`) for any third-party REST service:

```python
from core.integrations.base_client import BaseAPIClient

class PaymentGatewayClient(BaseAPIClient):
    def __init__(self) -> None:
        super().__init__(
            service_name="payment-gateway",
            base_url="https://payments.example.com",
            timeout=10.0,
            max_retries=3,
        )

    def charge(self, amount: int, idempotency_key: str) -> dict:
        return self.post("/v1/charges", json_body={"amount": amount}, idempotency_key=idempotency_key)
```

Automatically handles:
- `X-Correlation-ID` and `X-Request-ID` propagation
- Exponential backoff retries on `429`, `500`, `502`, `503`, `504`, and network errors
- Prometheus counters (`app_external_api_requests_total`) and latency histograms (`app_external_api_duration_seconds`)
- Translating upstream failures into `ExternalServiceError` (HTTP `502`)

---

## Observability: Logging, Health & Metrics

- **Structured Logging**: Configured with `structlog` in `core/logging.py`. Outputs colored console logs in `local` and JSON logs in `production`, automatically including `correlation_id`, `request_id`, `timestamp`, `level`, and `logger`.
- **Health Probes**:
  - `GET /health/live/`: Always returns `200` when the process is alive.
  - `GET /health/ready/`: Verifies database, Redis, and (when enabled) Kafka; returns `503` if a required dependency fails.
- **Prometheus Metrics (`GET /metrics/`)**:
  - `app_http_requests_total`
  - `app_http_request_duration_seconds`
  - `app_http_requests_in_progress`
  - `app_idempotency_hits_total`
  - `app_kafka_messages_published_total`
  - `app_external_api_requests_total`
  - `app_external_api_duration_seconds`

---

## Utility Helpers

Pure, zero-dependency utilities in `core/helpers.py`:
- `utc_now()`, `utc_now_iso()`: Timezone-aware UTC timestamps.
- `generate_token(nbytes=32)`: Cryptographically secure URL-safe tokens.
- `sha256_hash(value)`, `stable_json_hash(payload)`: Deterministic SHA-256 hashing.
- `mask_sensitive_value(value, visible_chars=4)`, `mask_email(email)`: PII/secret redaction for logs.
- `sanitize_slug(value, max_length=64)`: Clean URL/SKU slugs.
- `chunk_list(items, chunk_size)`: Batch slicing.
- `deep_compact(data)`: Recursively strip `None` keys from dicts.

---

## Testing, Coverage & Linting

```bash
# Run full unit & integration test suite
make test

# Run tests with detailed coverage report
.venv/bin/pytest --cov=core --cov=apps --cov-report=term-missing

# Lint code with Ruff
make lint

# Format code with Ruff
make format
```

Test modules under `tests/`:
- `test_health.py`: Liveness, readiness (healthy & degraded DB/Kafka), Prometheus `/metrics/`.
- `test_auth.py`: Register, login, refresh, logout/blacklist, profile GET/PATCH, change password, RBAC permissions.
- `test_items_crud.py`: Full CRUD, search/price filters, duplicate SKU validation, object-level RBAC, soft delete, external import idempotency, Celery tasks.
- `test_middleware.py`: Correlation ID propagation, standard headers, idempotency replay/conflict/lock/key-length validation, error envelopes.
- `test_exceptions.py`: Exception hierarchy, unified DRF/Django/500 exception handler, `api_response`.
- `test_models.py`: `UserManager` validations, roles, `BaseModel` soft delete & restore.
- `test_api_client.py`: `BaseAPIClient` headers, retries on 503/network errors, 404 fast-fail, `ExternalCatalogClient`.
- `test_kafka_and_redis.py`: `KafkaService` (enabled/disabled/error/health), `consume_kafka` command, `RedisService` (`get_or_set`, locks, error resilience).
- `test_helpers.py`: All pure helper functions.

---

## Production Deployment Checklist

- [ ] Set `DJANGO_SETTINGS_MODULE=config.settings.production` and `DJANGO_DEBUG=False`.
- [ ] Provide a strong random `DJANGO_SECRET_KEY` and strict `DJANGO_ALLOWED_HOSTS`.
- [ ] Configure PostgreSQL (`DATABASE_URL`), Redis (`REDIS_URL`, `CELERY_BROKER_URL`), and Kafka (`KAFKA_ENABLED=True`, `KAFKA_BOOTSTRAP_SERVERS`).
- [ ] Run `python manage.py migrate` and `python manage.py collectstatic --noinput` during release.
- [ ] Configure Kubernetes/load-balancer probes to `/health/live/` and `/health/ready/`.
- [ ] Scrape `/metrics/` with Prometheus and ingest JSON stdout logs into your log aggregator.
