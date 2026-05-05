"""
Rate limiter for API calls.
"""

import time
import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional


@dataclass
class RateLimitConfig:
    requests_per_minute: int = 60
    tokens_per_minute: int = 100000
    burst_size: int = 10


class RateLimiter:
    """Token bucket rate limiter for LLM API calls."""

    def __init__(self, config: RateLimitConfig = None):
        self.config = config or RateLimitConfig()
        self._request_times: list[float] = []
        self._token_usage: list[tuple[float, int]] = []
        self._lock = asyncio.Lock()

    async def acquire(self, estimated_tokens: int = 0) -> bool:
        """Acquire rate limit permission."""
        async with self._lock:
            now = time.time()
            self._cleanup(now)

            # Check request rate
            if len(self._request_times) >= self.config.requests_per_minute:
                wait_time = self._request_times[0] + 60 - now
                if wait_time > 0:
                    await asyncio.sleep(wait_time)
                    now = time.time()
                    self._cleanup(now)

            # Check token rate
            current_tokens = sum(t for _, t in self._token_usage)
            if current_tokens + estimated_tokens > self.config.tokens_per_minute:
                # Wait for oldest token usage to expire
                if self._token_usage:
                    wait_time = self._token_usage[0][0] + 60 - now
                    if wait_time > 0:
                        await asyncio.sleep(wait_time)
                        now = time.time()
                        self._cleanup(now)

            self._request_times.append(now)
            if estimated_tokens > 0:
                self._token_usage.append((now, estimated_tokens))

            return True

    def _cleanup(self, now: float):
        """Remove expired entries."""
        cutoff = now - 60
        self._request_times = [t for t in self._request_times if t > cutoff]
        self._token_usage = [(t, v) for t, v in self._token_usage if t > cutoff]

    def get_stats(self) -> dict:
        """Get current rate limit stats."""
        now = time.time()
        self._cleanup(now)
        return {
            "requests_in_window": len(self._request_times),
            "tokens_in_window": sum(t for _, t in self._token_usage),
            "requests_remaining": self.config.requests_per_minute - len(self._request_times),
            "tokens_remaining": self.config.tokens_per_minute - sum(t for _, t in self._token_usage),
        }
