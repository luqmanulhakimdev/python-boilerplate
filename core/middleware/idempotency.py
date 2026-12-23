"""Idempotency-Key middleware backed by Django cache (Redis in production)."""

import json
from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse, JsonResponse

from core.exceptions import build_error_payload
from core.helpers import sha256_hash
from core.logging import get_logger
from core.metrics import IDEMPOTENCY_HITS_TOTAL

logger = get_logger(__name__)

IDEMPOTENCY_HEADER = "Idempotency-Key"
REPLAY_HEADER = "X-Idempotency-Replayed"


class IdempotencyMiddleware:
    """Guarantee safe retries for mutating HTTP requests that provide an `Idempotency-Key` header.

    Behavior:
    - Applies only when the request method is in `settings.IDEMPOTENCY_METHODS` (POST/PUT/PATCH)
      and the `Idempotency-Key` header is present.
    - Scopes cache keys by user (or anonymous), HTTP method, path, and the idempotency key.
    - Stores a SHA-256 fingerprint of the request body: reusing the same key with a different
      payload returns HTTP 409 Conflict.
    - Uses an atomic cache lock (`cache.add`) to reject concurrent in-flight duplicates with 409.
    - Replays stored responses with `X-Idempotency-Replayed: true`.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        allowed_methods: set[str] = getattr(settings, "IDEMPOTENCY_METHODS", {"POST", "PUT", "PATCH"})
        idempotency_key = request.headers.get(IDEMPOTENCY_HEADER, "").strip()

        if request.method not in allowed_methods or not idempotency_key:
            return self.get_response(request)

        if len(idempotency_key) > 128:
            return JsonResponse(
                build_error_payload(
                    code="invalid_idempotency_key",
                    message="Idempotency-Key header must be 128 characters or fewer.",
                    status_code=400,
                ),
                status=400,
            )

        if hasattr(request, "user") and request.user.is_authenticated:
            user_scope = str(request.user.pk)
        elif auth_header := request.headers.get("Authorization", "").strip():
            user_scope = f"auth:{sha256_hash(auth_header)[:16]}"
        else:
            user_scope = "anon"
        body_hash = sha256_hash(request.body or b"")
        cache_key = f"idempotency:{user_scope}:{request.method}:{request.path}:{idempotency_key}"
        lock_key = f"{cache_key}:lock"

        ttl: int = getattr(settings, "IDEMPOTENCY_TTL_SECONDS", 86400)
        lock_timeout: int = getattr(settings, "IDEMPOTENCY_LOCK_TIMEOUT_SECONDS", 30)

        cached: dict[str, Any] | None = cache.get(cache_key)
        if cached is not None:
            if cached.get("body_hash") != body_hash:
                return JsonResponse(
                    build_error_payload(
                        code="idempotency_payload_mismatch",
                        message="Idempotency-Key was already used with a different request payload.",
                        status_code=409,
                    ),
                    status=409,
                )
            IDEMPOTENCY_HITS_TOTAL.labels(endpoint=request.path).inc()
            logger.info("idempotency_cache_hit", key=idempotency_key, path=request.path)
            return self._rebuild_response(cached)

        acquired = cache.add(lock_key, "1", timeout=lock_timeout)
        if not acquired:
            return JsonResponse(
                build_error_payload(
                    code="idempotency_in_progress",
                    message="A request with this Idempotency-Key is currently being processed.",
                    status_code=409,
                ),
                status=409,
            )

        try:
            response = self.get_response(request)
            # Cache only non-5xx responses so transient server failures can be safely retried
            if response.status_code < 500:
                record = {
                    "body_hash": body_hash,
                    "status_code": response.status_code,
                    "content": response.content.decode("utf-8", errors="replace"),
                    "content_type": response.get("Content-Type", "application/json"),
                }
                cache.set(cache_key, record, timeout=ttl)
            response[REPLAY_HEADER] = "false"
            return response
        finally:
            cache.delete(lock_key)

    @staticmethod
    def _rebuild_response(cached: dict[str, Any]) -> HttpResponse:
        content = cached["content"]
        content_type = cached.get("content_type", "application/json")
        if "application/json" in content_type:
            try:
                data = json.loads(content)
                response: HttpResponse = JsonResponse(
                    data, status=cached["status_code"], safe=isinstance(data, dict)
                )
            except json.JSONDecodeError:
                response = HttpResponse(
                    content, status=cached["status_code"], content_type=content_type
                )
        else:
            response = HttpResponse(
                content, status=cached["status_code"], content_type=content_type
            )
        response[REPLAY_HEADER] = "true"
        return response
