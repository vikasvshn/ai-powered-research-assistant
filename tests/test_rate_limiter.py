"""Tests for the rate limiter."""

import time

from src.rate_limiter import RateLimiter


class TestRateLimiter:
    """Tests for the rate limiter."""

    def test_allows_within_limit(self) -> None:
        limiter = RateLimiter(requests_per_minute=5)
        for _ in range(5):
            assert limiter.is_allowed("client_1") is True

    def test_blocks_over_limit(self) -> None:
        limiter = RateLimiter(requests_per_minute=3)
        for _ in range(3):
            limiter.is_allowed("client_1")
        assert limiter.is_allowed("client_1") is False

    def test_separate_clients(self) -> None:
        limiter = RateLimiter(requests_per_minute=2)
        limiter.is_allowed("client_1")
        limiter.is_allowed("client_1")
        assert limiter.is_allowed("client_1") is False
        assert limiter.is_allowed("client_2") is True

    def test_remaining_count(self) -> None:
        limiter = RateLimiter(requests_per_minute=5)
        assert limiter.remaining("client_1") == 5
        limiter.is_allowed("client_1")
        assert limiter.remaining("client_1") == 4
