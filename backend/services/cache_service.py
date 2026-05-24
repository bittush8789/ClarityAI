import json
import time
import threading
from typing import Any, Optional
import redis
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger("cache_service")

class MemoryCache:
    """
    Thread-safe in-memory cache fallback with TTL support and size limits.
    """
    def __init__(self, max_size: int = 1000):
        self._cache = {}
        self._lock = threading.Lock()
        self.max_size = max_size

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            if key not in self._cache:
                return None
            expiry, value = self._cache[key]
            if expiry is not None and time.time() > expiry:
                del self._cache[key]
                return None
            return value

    def set(self, key: str, value: str, ttl_seconds: Optional[int] = None) -> None:
        with self._lock:
            # Basic eviction policy: if full, clear expired items or the oldest item
            if len(self._cache) >= self.max_size:
                now = time.time()
                expired_keys = [k for k, (exp, _) in self._cache.items() if exp is not None and now > exp]
                for k in expired_keys:
                    del self._cache[k]
                
                # If still too large, evict an arbitrary item (first one in insertion order)
                if len(self._cache) >= self.max_size:
                    oldest_key = next(iter(self._cache))
                    del self._cache[oldest_key]
                    
            expiry = time.time() + ttl_seconds if ttl_seconds is not None else None
            self._cache[key] = (expiry, value)

    def delete(self, key: str) -> bool:
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

class CacheService:
    """
    Unified cache manager. Automatically degrades to an in-memory store
    if the Redis server is not reachable.
    """
    def __init__(self):
        self.use_redis = False
        self.redis_client = None
        self.memory_cache = MemoryCache()
        self._init_redis()

    def _init_redis(self):
        if not settings.REDIS_HOST:
            logger.warning("REDIS_HOST not configured. Utilizing in-memory cache fallback.")
            return

        try:
            self.redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD or None,
                db=settings.REDIS_DB,
                socket_timeout=1.0,  # Fail fast
                socket_connect_timeout=1.0,
                decode_responses=True
            )
            # Ping test to verify connection
            if self.redis_client.ping():
                self.use_redis = True
                logger.info("Connected to Redis cache server successfully.")
            else:
                logger.warning("Redis ping failed. Degrading cache to thread-safe in-memory store.")
        except Exception as e:
            logger.warning(f"Unable to connect to Redis ({e}). Utilizing local in-memory cache fallback.")
            self.redis_client = None
            self.use_redis = False

    def get(self, key: str) -> Optional[Any]:
        """
        Retrieves a value from the cache. Returns None on miss.
        """
        try:
            if self.use_redis and self.redis_client:
                data = self.redis_client.get(key)
                if data:
                    return json.loads(data)
            else:
                data = self.memory_cache.get(key)
                if data:
                    return json.loads(data)
        except Exception as e:
            logger.error(f"Cache GET operation failed for key '{key}': {e}")
        return None

    def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """
        Stores a value in the cache with a specified Time-To-Live.
        """
        try:
            serialized = json.dumps(value)
            if self.use_redis and self.redis_client:
                self.redis_client.setex(key, ttl_seconds, serialized)
            else:
                self.memory_cache.set(key, serialized, ttl_seconds)
            return True
        except Exception as e:
            logger.error(f"Cache SET operation failed for key '{key}': {e}")
            return False

    def delete(self, key: str) -> bool:
        """
        Removes a key from the cache.
        """
        try:
            if self.use_redis and self.redis_client:
                return bool(self.redis_client.delete(key))
            else:
                return self.memory_cache.delete(key)
        except Exception as e:
            logger.error(f"Cache DELETE operation failed for key '{key}': {e}")
            return False

# Initialize a global cache client
cache_client = CacheService()
