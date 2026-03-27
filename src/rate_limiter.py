"""Simple in-memory rate limiter."""

import logging
import time
from collections import defaultdict

logger = logging.getLogger(__name__)


class RateLimiter:
    """Token-bucket rate limiter per session/IP."""

    def __init__(self, requests_per_minute: int = 30) -> None:
        self.rpm = requests_per_minute
        self.window_seconds = 60
        self._requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, client_id: str) -> bool:
        """Check if a request from this client is allowed."""
        now = time.time()
        cutoff = now - self.window_seconds

        # Clean old entries
        self._requests[client_id] = [
            t for t in self._requests[client_id] if t > cutoff
        ]

        if len(self._requests[client_id]) >= self.rpm:
            logger.warning("Rate limit exceeded for %s", client_id)
            return False

        self._requests[client_id].append(now)
        return True

    def remaining(self, client_id: str) -> int:
        """Return remaining requests in the current window."""
        now = time.time()
        cutoff = now - self.window_seconds
        recent = [t for t in self._requests[client_id] if t > cutoff]
        return max(0, self.rpm - len(recent))
