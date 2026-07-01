import redis.asyncio as redis
import json
import hashlib
from typing import Optional, Any, Callable
from functools import wraps
from datetime import datetime
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

class RedisCache:
    def __init__(self):
        self._redis = None
        self._connected = False
        self.default_ttl = settings.redis_cache_ttl

    async def connect(self) -> None:
        if not self._connected:
            try:
                self._redis = redis.from_url(
                    settings.redis_url,
                    decode_responses=True,
                    retry_on_timeout=True
                )
                await self._redis.ping()
                self._connected = True
                logger.info("Redis connected successfully")
            except Exception as e:
                logger.error(f"Redis connection failed: {e}")
                self._connected = False

    async def get(self, key: str) -> Optional[Any]:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return None
        try:
            data = await self._redis.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return False
        try:
            ttl = ttl or self.default_ttl
            json_value = json.dumps(value, default=self._json_serializer)
            await self._redis.setex(key, ttl, json_value)
            return True
        except Exception as e:
            logger.error(f"Redis set error: {e}")
            return False

    async def delete(self, key: str) -> bool:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return False
        try:
            await self._redis.delete(key)
            return True
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False

    async def clear_pattern(self, pattern: str) -> int:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return 0
        try:
            keys = await self._redis.keys(pattern)
            if keys:
                return await self._redis.delete(*keys)
            return 0
        except Exception as e:
            logger.error(f"Redis clear_pattern error: {e}")
            return 0

    async def exists(self, key: str) -> bool:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return False
        try:
            return await self._redis.exists(key) > 0
        except Exception:
            return False

    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return None
        try:
            return await self._redis.incrby(key, amount)
        except Exception as e:
            logger.error(f"Redis increment error: {e}")
            return None

    async def expire(self, key: str, ttl: int) -> bool:
        if not self._connected:
            await self.connect()
        if not self._connected:
            return False
        try:
            return await self._redis.expire(key, ttl)
        except Exception:
            return False

    def _json_serializer(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, Path):
            return str(obj)
        raise TypeError(f"Type {type(obj)} not serializable")

    async def close(self) -> None:
        if self._connected and self._redis:
            await self._redis.close()
            self._connected = False

cache = RedisCache()

def cached(ttl: Optional[int] = None, prefix: str = ""):
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            key_data = f"{func.__name__}:{str(args)}:{str(kwargs)}"
            key_hash = hashlib.md5(key_data.encode()).hexdigest()
            cache_key = f"{prefix}:{key_hash}" if prefix else key_hash

            cached_result = await cache.get(cache_key)
            if cached_result is not None:
                return cached_result

            result = await func(*args, **kwargs)

            await cache.set(cache_key, result, ttl)

            return result
        return wrapper
    return decorator

def invalidate_cache(pattern: str = "*"):
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            result = await func(*args, **kwargs)
            await cache.clear_pattern(pattern)
            return result
        return wrapper
    return decorator