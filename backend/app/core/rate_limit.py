"""Redis-backed sliding window rate limiter."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import redis.asyncio as aioredis


@dataclass
class RateLimitResult:
    allowed: bool
    remaining: int
    reset_at: float  # unix timestamp


class RateLimiter:
    """Sliding window rate limiter backed by Redis sorted sets."""

    def __init__(self, redis: "aioredis.Redis") -> None:
        self._redis = redis

    async def check_rate_limit(
        self, key: str, limit: int, window_seconds: int
    ) -> RateLimitResult:
        """Check whether a request is allowed under the sliding window.

        Uses a sorted set per key, scored by timestamp.
        """
        now = time.time()
        window_start = now - window_seconds
        redis_key = f"rl:{key}"

        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(redis_key, 0, window_start)
        pipe.zcard(redis_key)
        pipe.execute()
        results = await pipe.execute()

        current_count: int = results[1]

        if current_count >= limit:
            return RateLimitResult(
                allowed=False,
                remaining=0,
                reset_at=now + window_seconds,
            )

        # Record this request
        pipe2 = self._redis.pipeline()
        pipe2.zadd(redis_key, {str(now): now})
        pipe2.expire(redis_key, window_seconds + 10)
        await pipe2.execute()

        return RateLimitResult(
            allowed=True,
            remaining=limit - current_count - 1,
            reset_at=now + window_seconds,
        )

    async def check_rpm(self, key: str, limit: int) -> RateLimitResult:
        return await self.check_rate_limit(f"{key}:rpm", limit, 60)

    async def check_rpd(self, key: str, limit: int) -> RateLimitResult:
        return await self.check_rate_limit(f"{key}:rpd", limit, 86400)
