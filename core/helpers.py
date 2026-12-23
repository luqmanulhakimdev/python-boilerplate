"""Reusable, pure utility helpers."""

import hashlib
import json
import re
import secrets
from datetime import UTC, datetime
from typing import Any


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(tz=UTC)


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return utc_now().isoformat()


def generate_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe token."""
    return secrets.token_urlsafe(nbytes)


def sha256_hash(value: str | bytes) -> str:
    """Return hex-encoded SHA-256 hash of a string or bytes."""
    raw = value.encode("utf-8") if isinstance(value, str) else value
    return hashlib.sha256(raw).hexdigest()


def stable_json_hash(payload: Any) -> str:
    """Compute a deterministic SHA-256 hash for JSON-serializable structures."""
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return sha256_hash(serialized)


def mask_sensitive_value(value: str, visible_chars: int = 4) -> str:
    """Mask sensitive strings (e.g. API keys, tokens) leaving only trailing chars visible."""
    if not value:
        return ""
    if len(value) <= visible_chars:
        return "*" * len(value)
    return f"{'*' * (len(value) - visible_chars)}{value[-visible_chars:]}"


def mask_email(email: str) -> str:
    """Mask an email address for safe logging (e.g. 'j***@example.com')."""
    if "@" not in email:
        return mask_sensitive_value(email, visible_chars=2)
    local, domain = email.split("@", 1)
    masked_local = f"{local[0]}***" if len(local) > 1 else "***"
    return f"{masked_local}@{domain}"


def sanitize_slug(value: str, max_length: int = 64) -> str:
    """Create a lowercase alphanumeric hyphen-separated slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned[:max_length].rstrip("-")


def chunk_list(items: list[Any], chunk_size: int) -> list[list[Any]]:
    """Split a list into fixed-size chunks."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer.")
    return [items[i : i + chunk_size] for i in range(0, len(items), chunk_size)]


def deep_compact(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively remove keys whose value is None."""
    result: dict[str, Any] = {}
    for key, value in data.items():
        if value is None:
            continue
        if isinstance(value, dict):
            result[key] = deep_compact(value)
        else:
            result[key] = value
    return result
