"""Unit tests for core helper utilities."""

import pytest

from core.helpers import (
    chunk_list,
    deep_compact,
    generate_token,
    mask_email,
    mask_sensitive_value,
    sanitize_slug,
    sha256_hash,
    stable_json_hash,
)


def test_masking_helpers():
    assert mask_sensitive_value("") == ""
    assert mask_sensitive_value("secret-token-1234", visible_chars=4) == "*************1234"
    assert mask_sensitive_value("abc", visible_chars=4) == "***"
    assert mask_email("john.doe@example.com") == "j***@example.com"
    assert mask_email("a@example.com") == "***@example.com"
    assert mask_email("invalid-email") == "***********il"


def test_hashing_and_token_helpers():
    assert len(sha256_hash("hello")) == 64
    assert len(sha256_hash(b"hello")) == 64
    assert stable_json_hash({"b": 2, "a": 1}) == stable_json_hash({"a": 1, "b": 2})
    assert len(generate_token(16)) >= 16


def test_slug_chunk_and_compact_helpers():
    assert sanitize_slug("  Hello, World!! 2026 ") == "hello-world-2026"
    assert chunk_list([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert deep_compact({"a": 1, "b": None, "c": {"d": None, "e": "ok"}}) == {
        "a": 1,
        "c": {"e": "ok"},
    }
    with pytest.raises(ValueError):
        chunk_list([1, 2], 0)
