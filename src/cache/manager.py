"""
Redis Caching Layer with Counter Caching
Implements write-through caching for counters and read-through for entity caching.
"""

import os
import json
import logging
import time
from typing import Optional, Dict, Any, List, Union
from dataclasses import dataclass
from enum import Enum

import redis
from redis.sentinel import Sentinel
from redis.connection import ConnectionPool

logger = logging.getLogger(__name__)


class CacheKey:
    """Cache key patterns"""
    USER = "user:{user_id}"
    USER_COUNTERS = "user:{user_id}:counters"
    POST = "post:{post_id}"
    POST_COUNTERS = "post:{post_id}:counters"
    FEED = "feed:{user_id}:{cursor}"
    FOLLOWERS = "followers:{user_id}"
    FOLLOWING = "following:{user_id}"
    SESSION = "session:{token}"
    RATE_LIMIT = "ratelimit:{key}"


@dataclass
class CacheConfig:
    """Cache configuration"""
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None
    default_ttl: int = 3600  # 1 hour
    counter_ttl: int = 300     # 5 minutes for counters
    feed_ttl: int = 300        # 5 minutes for feeds
    max_memory: str = "512mb"
    eviction_policy: str = "allkeys-lru"


class CacheManager:
    """
    Manages Redis caching with support for:
    - Read-through entity caching
    - Write-through counter caching
    - Feed caching
    - Circuit breaker for Redis failures
    """
    
    def __init__(self, config: Optional[CacheConfig] = None):
        self.config = config or CacheConfig()
        self._redis: Optional[redis.Redis] = None
        self._circuit_failures = 0
        self._circuit_threshold = 5
        self._circuit_last_failure = 0
        self._circuit_timeout = 30
        
        self._init_redis()
    
    def _init_redis(self):
        """Initialize Redis connection"""
        try:
            self._redis = redis.Redis(
                host=self.config.redis_host,
                port=self.config.redis_port,
                db=self.config.redis_db,
                password=self.config.redis_password,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                max_connections=50
            )
            # Test connection
            self._redis.ping()
            logger.info(f"Connected to Redis at {self.config.redis_host}:{self.config.redis_port}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self._redis = None
    
    def _is_circuit_open(self) -> bool:
        """Check if circuit breaker is open"""
        if self._circuit_failures >= self._circuit_threshold:
            if time.time() - self._circuit_last_failure < self._circuit_timeout:
                return True
            # Half-open, allow one request
            self._circuit_failures = self._circuit_threshold - 1
        return False
    
    def _record_failure(self):
        """Record a cache failure"""
        self._circuit_failures += 1
        self._circuit_last_failure = time.time()
    
    def _record_success(self):
        """Reset failure count on success"""
        self._circuit_failures = 0
    
    def _safe_execute(self, operation, *args, **kwargs):
        """Execute a Redis operation with circuit breaker"""
        if self._is_circuit_open() or not self._redis:
            return None
        
        try:
            result = operation(*args, **kwargs)
            self._record_success()
            return result
        except Exception as e:
            self._record_failure()
            logger.error(f"Redis operation failed: {e}")
            return None
    
    # ==================== Entity Caching ====================
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        """Get user from cache"""
        key = CacheKey.USER.format(user_id=user_id)
        data = self._safe_execute(self._redis.get, key)
        if data:
            return json.loads(data)
        return None
    
    def set_user(self, user_id: int, user_data: Dict, ttl: Optional[int] = None):
        """Cache user data"""
        key = CacheKey.USER.format(user_id=user_id)
        data = json.dumps(user_data, default=str)
        self._safe_execute(
            self._redis.setex,
            key,
            ttl or self.config.default_ttl,
            data
        )
    
    def invalidate_user(self, user_id: int):
        """Invalidate user cache"""
        key = CacheKey.USER.format(user_id=user_id)
        self._safe_execute(self._redis.delete, key)
    
    def get_post(self, post_id: int) -> Optional[Dict]:
        """Get post from cache"""
        key = CacheKey.POST.format(post_id=post_id)
        data = self._safe_execute(self._redis.get, key)
        if data:
            return json.loads(data)
        return None
    
    def set_post(self, post_id: int, post_data: Dict, ttl: Optional[int] = None):
        """Cache post data"""
        key = CacheKey.POST.format(post_id=post_id)
        data = json.dumps(post_data, default=str)
        self._safe_execute(
            self._redis.setex,
            key,
            ttl or self.config.default_ttl,
            data
        )
    
    def invalidate_post(self, post_id: int):
        """Invalidate post cache"""
        key = CacheKey.POST.format(post_id=post_id)
        self._safe_execute(self._redis.delete, key)
    
    # ==================== Counter Caching ====================
    
    def get_user_counters(self, user_id: int) -> Optional[Dict[str, int]]:
        """Get cached user counters"""
        key = CacheKey.USER_COUNTERS.format(user_id=user_id)
        data = self._safe_execute(self._redis.hgetall, key)
        if data:
            return {k: int(v) for k, v in data.items()}
        return None
    
    def set_user_counters(self, user_id: int, counters: Dict[str, int]):
        """Cache user counters"""
        key = CacheKey.USER_COUNTERS.format(user_id=user_id)
        pipe = self._redis.pipeline()
        pipe.hset(key, mapping=counters)
        pipe.expire(key, self.config.counter_ttl)
        self._safe_execute(pipe.execute)
    
    def increment_user_counter(self, user_id: int, counter_name: str, amount: int = 1) -> int:
        """Increment a user counter in cache"""
        key = CacheKey.USER_COUNTERS.format(user_id=user_id)
        result = self._safe_execute(self._redis.hincrby, key, counter_name, amount)
        self._safe_execute(self._redis.expire, key, self.config.counter_ttl)
        return result or 0
    
    def get_post_counters(self, post_id: int) -> Optional[Dict[str, int]]:
        """Get cached post counters"""
        key = CacheKey.POST_COUNTERS.format(post_id=post_id)
        data = self._safe_execute(self._redis.hgetall, key)
        if data:
            return {k: int(v) for k, v in data.items()}
        return None
    
    def set_post_counters(self, post_id: int, counters: Dict[str, int]):
        """Cache post counters"""
        key = CacheKey.POST_COUNTERS.format(post_id=post_id)
        pipe = self._redis.pipeline()
        pipe.hset(key, mapping=counters)
        pipe.expire(key, self.config.counter_ttl)
        self._safe_execute(pipe.execute)
    
    def increment_post_counter(self, post_id: int, counter_name: str, amount: int = 1) -> int:
        """Increment a post counter in cache"""
        key = CacheKey.POST_COUNTERS.format(post_id=post_id)
        result = self._safe_execute(self._redis.hincrby, key, counter_name, amount)
        self._safe_execute(self._redis.expire, key, self.config.counter_ttl)
        return result or 0
    
    # ==================== Feed Caching ====================
    
    def get_feed(self, user_id: int, cursor: str = "initial", limit: int = 20) -> Optional[List[Dict]]:
        """Get cached feed"""
        key = CacheKey.FEED.format(user_id=user_id, cursor=cursor)
        data = self._safe_execute(self._redis.get, key)
        if data:
            feed_data = json.loads(data)
            return feed_data.get("posts", [])
        return None
    
    def set_feed(self, user_id: int, posts: List[Dict], cursor: str = "initial", next_cursor: Optional[str] = None):
        """Cache feed data"""
        key = CacheKey.FEED.format(user_id=user_id, cursor=cursor)
        feed_data = {
            "posts": posts,
            "next_cursor": next_cursor,
            "cached_at": time.time()
        }
        data = json.dumps(feed_data, default=str)
        self._safe_execute(
            self._redis.setex,
            key,
            self.config.feed_ttl,
            data
        )
    
    def invalidate_feed(self, user_id: int, cursor: str = "initial"):
        """Invalidate feed cache"""
        key = CacheKey.FEED.format(user_id=user_id, cursor=cursor)
        self._safe_execute(self._redis.delete, key)
        # Also invalidate wildcards by scanning
        pattern = CacheKey.FEED.format(user_id=user_id, cursor="*")
        keys = self._safe_execute(self._redis.keys, pattern)
        if keys:
            self._safe_execute(self._redis.delete, *keys)
    
    # ==================== Session Caching ====================
    
    def get_session(self, token: str) -> Optional[Dict]:
        """Get cached session"""
        key = CacheKey.SESSION.format(token=token)
        data = self._safe_execute(self._redis.get, key)
        if data:
            return json.loads(data)
        return None
    
    def set_session(self, token: str, session_data: Dict, ttl: int = 86400):
        """Cache session"""
        key = CacheKey.SESSION.format(token=token)
        data = json.dumps(session_data, default=str)
        self._safe_execute(self._redis.setex, key, ttl, data)
    
    def delete_session(self, token: str):
        """Delete cached session"""
        key = CacheKey.SESSION.format(token=token)
        self._safe_execute(self._redis.delete, key)
    
    # ==================== Rate Limiting ====================
    
    def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """
        Check if rate limit is exceeded
        Returns (allowed, remaining_requests)
        """
        cache_key = CacheKey.RATE_LIMIT.format(key=key)
        
        pipe = self._redis.pipeline()
        now = time.time()
        window_start = now - window_seconds
        
        # Remove old entries
        pipe.zremrangebyscore(cache_key, 0, window_start)
        # Count current requests
        pipe.zcard(cache_key)
        # Add current request
        pipe.zadd(cache_key, {str(now): now})
        # Set expiry on the key
        pipe.expire(cache_key, window_seconds)
        
        results = self._safe_execute(pipe.execute)
        if results is None:
            return True, max_requests  # Allow on cache failure
        
        current_count = results[1]
        allowed = current_count <= max_requests
        remaining = max(0, max_requests - current_count)
        
        return allowed, remaining
    
    # ==================== Utility Methods ====================
    
    def delete_pattern(self, pattern: str):
        """Delete all keys matching pattern"""
        keys = self._safe_execute(self._redis.keys, pattern)
        if keys:
            self._safe_execute(self._redis.delete, *keys)
    
    def flush_all(self):
        """Clear all cache (use with caution!)"""
        self._safe_execute(self._redis.flushdb)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        if not self._redis:
            return {"status": "disconnected"}
        
        try:
            info = self._redis.info()
            return {
                "status": "connected",
                "used_memory": info.get("used_memory_human", "N/A"),
                "total_keys": self._redis.dbsize(),
                "hit_rate": info.get("keyspace_hits", 0) / max(1, info.get("keyspace_hits", 0) + info.get("keyspace_misses", 0)),
                "circuit_failures": self._circuit_failures,
                "circuit_open": self._is_circuit_open()
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}


# Global cache manager instance
_cache_manager: Optional[CacheManager] = None


def get_cache() -> CacheManager:
    """Get or create the global cache manager instance"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager()
    return _cache_manager


def init_cache(config: Optional[CacheConfig] = None):
    """Initialize the cache manager"""
    global _cache_manager
    _cache_manager = CacheManager(config)


def init_cache_from_env():
    """Initialize cache manager from environment variables"""
    config = CacheConfig(
        redis_host=os.getenv("REDIS_HOST", "localhost"),
        redis_port=int(os.getenv("REDIS_PORT", "6379")),
        redis_db=int(os.getenv("REDIS_DB", "0")),
        redis_password=os.getenv("REDIS_PASSWORD"),
        default_ttl=int(os.getenv("CACHE_DEFAULT_TTL", "3600")),
        counter_ttl=int(os.getenv("CACHE_COUNTER_TTL", "300")),
        feed_ttl=int(os.getenv("CACHE_FEED_TTL", "300"))
    )
    init_cache(config)
