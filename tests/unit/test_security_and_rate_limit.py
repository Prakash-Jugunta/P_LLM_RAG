"""Unit tests for password hashing, JWT tokens, and sliding-window rate limiting."""

import pytest

from rag_platform.api.middleware import SlidingWindowRateLimiter
from rag_platform.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from rag_platform.core.exceptions import AuthenticationError, RateLimitError


def test_password_hash_and_verify() -> None:
    hashed = hash_password("MySecurePass123!")
    assert hashed != "MySecurePass123!"
    assert verify_password("MySecurePass123!", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_roundtrip_and_invalid_signature() -> None:
    secret = "super-secret-jwt-key-32-chars-min"
    token = create_access_token(user_id="u1", tenant_id="t1", role="admin", secret_key=secret)
    decoded = decode_access_token(token, secret_key=secret)
    assert decoded["sub"] == "u1"
    assert decoded["tenant_id"] == "t1"

    with pytest.raises(AuthenticationError):
        decode_access_token(token, secret_key="wrong-secret-key-32-chars-minimum")


def test_sliding_window_rate_limiter_blocks_over_limit() -> None:
    limiter = SlidingWindowRateLimiter(window_seconds=60)
    limiter.check("query:u1", limit=2)
    limiter.check("query:u1", limit=2)
    with pytest.raises(RateLimitError):
        limiter.check("query:u1", limit=2)
