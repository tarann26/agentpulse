import json
from typing import Any, Optional

import redis


class CacheLayer:
    def __init__(self, redis_url: str) -> None:
        """Initialize Redis client from URL."""
        self._client = redis.from_url(redis_url)

    def get(self, key: str) -> Optional[dict]:
        """Retrieve cached value by key. Returns deserialized JSON dict or None."""
        raw = self._client.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set(self, key: str, value: dict, ttl_seconds: int = 60) -> None:
        """Store value in cache with TTL. Value is JSON-serialized before storage."""
        self._client.setex(key, ttl_seconds, json.dumps(value))

    def invalidate(self, key: str) -> None:
        """Delete a specific cache key."""
        self._client.delete(key)

    def invalidate_pattern(self, pattern: str) -> None:
        """Delete all keys matching a glob pattern (e.g., 'metrics:*')."""
        keys = self._client.keys(pattern)
        if keys:
            self._client.delete(*keys)

    def health_check(self) -> bool:
        """Return True if Redis is reachable, False otherwise."""
        try:
            self._client.ping()
            return True
        except Exception:
            return False


cache: Optional["CacheLayer"] = None  # initialized by create_app
