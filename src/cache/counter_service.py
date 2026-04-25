"""
Counter Service - Write-through caching with Redis + DB persistence
Phase 2: Optimization - Uses BIGINT IDs matching 001_core_schema.sql
"""

import json
import logging
from typing import Optional
from dataclasses import dataclass
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
import redis

logger = logging.getLogger(__name__)


@dataclass
class UserCounters:
    """User counter data structure"""
    user_id: int  # BIGINT in database
    followers_count: int
    following_count: int
    posts_count: int
    likes_received_count: int
    updated_at: datetime


@dataclass
class PostCounters:
    """Post counter data structure"""
    post_id: int  # BIGINT in database
    likes_count: int
    comments_count: int
    reposts_count: int
    views_count: int
    updated_at: datetime


class CounterService:
    """
    Counter caching service with write-through pattern.
    
    Writes go to Redis first (fast), then to PostgreSQL (durable).
    Reads prefer Redis, fallback to PostgreSQL.
    """
    
    def __init__(
        self,
        pg_host: str = "localhost",
        pg_port: int = 6432,  # PgBouncer port
        pg_database: str = "social_media",
        pg_user: str = "app_user",
        pg_password: str = "",
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0
    ):
        self.pg_config = {
            "host": pg_host,
            "port": pg_port,
            "database": pg_database,
            "user": pg_user,
            "password": pg_password
        }
        
        # Initialize Redis connection
        self.redis_client = redis.Redis(
            host=redis_host,
            port=redis_port,
            db=redis_db,
            decode_responses=True
        )
        
        self._pg_conn = None
        
    def _get_pg_conn(self):
        """Get PostgreSQL connection (lazily initialized)"""
        if self._pg_conn is None or self._pg_conn.closed:
            self._pg_conn = psycopg2.connect(**self.pg_config)
        return self._pg_conn
    
    def _get_user_cache_key(self, user_id: int) -> str:
        """Generate Redis key for user counters"""
        return f"user:counters:{user_id}"
    
    def _get_post_cache_key(self, post_id: int) -> str:
        """Generate Redis key for post counters"""
        return f"post:counters:{post_id}"
    
    def get_user_counters(self, user_id: int) -> Optional[UserCounters]:
        """
        Get user counters - Redis first, fallback to DB.
        Target: < 20ms for cached reads
        
        Args:
            user_id: BIGINT ID of the user
            
        Returns:
            UserCounters object or None if not found
        """
        cache_key = self._get_user_cache_key(user_id)
        
        # Try Redis first
        cached = self.redis_client.get(cache_key)
        if cached:
            data = json.loads(cached)
            return UserCounters(
                user_id=user_id,
                followers_count=data['followers_count'],
                following_count=data['following_count'],
                posts_count=data['posts_count'],
                likes_received_count=data.get('likes_received_count', 0),
                updated_at=datetime.fromisoformat(data['updated_at'])
            )
        
        # Fallback to database
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT followers_count, following_count, posts_count, 
                           likes_received_count, updated_at
                    FROM user_counters
                    WHERE user_id = %s
                    """,
                    (user_id,)
                )
                row = cur.fetchone()
                
                if row:
                    counters = UserCounters(
                        user_id=user_id,
                        followers_count=row['followers_count'],
                        following_count=row['following_count'],
                        posts_count=row['posts_count'],
                        likes_received_count=row['likes_received_count'],
                        updated_at=row['updated_at']
                    )
                    
                    # Cache in Redis for next read (300 second TTL for counters)
                    self._cache_user_counters(counters)
                    return counters
                    
        except Exception as e:
            logger.error(f"Error fetching user counters from DB: {e}")
            
        return None
    
    def get_post_counters(self, post_id: int) -> Optional[PostCounters]:
        """
        Get post counters - Redis first, fallback to DB.
        Target: < 20ms for cached reads
        
        Args:
            post_id: BIGINT ID of the post
            
        Returns:
            PostCounters object or None if not found
        """
        cache_key = self._get_post_cache_key(post_id)
        
        # Try Redis first
        cached = self.redis_client.get(cache_key)
        if cached:
            data = json.loads(cached)
            return PostCounters(
                post_id=post_id,
                likes_count=data['likes_count'],
                comments_count=data['comments_count'],
                reposts_count=data.get('reposts_count', 0),
                views_count=data.get('views_count', 0),
                updated_at=datetime.fromisoformat(data['updated_at'])
            )
        
        # Fallback to database
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT likes_count, comments_count, reposts_count, views_count,
                           updated_at
                    FROM post_counters
                    WHERE post_id = %s
                    """,
                    (post_id,)
                )
                row = cur.fetchone()
                
                if row:
                    counters = PostCounters(
                        post_id=post_id,
                        likes_count=row['likes_count'],
                        comments_count=row['comments_count'],
                        reposts_count=row['reposts_count'],
                        views_count=row['views_count'],
                        updated_at=row['updated_at']
                    )
                    
                    # Cache in Redis
                    self._cache_post_counters(counters)
                    return counters
                    
        except Exception as e:
            logger.error(f"Error fetching post counters from DB: {e}")
            
        return None
    
    def _cache_user_counters(self, counters: UserCounters, ttl: int = 300):
        """Cache user counters in Redis"""
        cache_key = self._get_user_cache_key(counters.user_id)
        data = {
            'followers_count': counters.followers_count,
            'following_count': counters.following_count,
            'posts_count': counters.posts_count,
            'likes_received_count': counters.likes_received_count,
            'updated_at': counters.updated_at.isoformat()
        }
        self.redis_client.setex(cache_key, ttl, json.dumps(data))
    
    def _cache_post_counters(self, counters: PostCounters, ttl: int = 300):
        """Cache post counters in Redis"""
        cache_key = self._get_post_cache_key(counters.post_id)
        data = {
            'likes_count': counters.likes_count,
            'comments_count': counters.comments_count,
            'reposts_count': counters.reposts_count,
            'views_count': counters.views_count,
            'updated_at': counters.updated_at.isoformat()
        }
        self.redis_client.setex(cache_key, ttl, json.dumps(data))
    
    def increment_user_counter(
        self,
        user_id: int,
        counter_type: str,  # 'followers', 'following', 'posts', 'likes_received'
        increment: int = 1
    ) -> bool:
        """
        Increment user counter with write-through pattern.
        Updates Redis first (fast), then PostgreSQL (durable).
        
        Args:
            user_id: User BIGINT ID
            counter_type: Type of counter
            increment: Amount to increment (default 1, negative for decrement)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Update Redis first (fast)
            cache_key = self._get_user_cache_key(user_id)
            cached = self.redis_client.get(cache_key)
            
            if cached:
                data = json.loads(cached)
                counter_key = counter_type + '_count'
                data[counter_key] = data.get(counter_key, 0) + increment
                data['updated_at'] = datetime.now().isoformat()
                self.redis_client.setex(cache_key, 300, json.dumps(data))
            
            # Update PostgreSQL using the database function (durable)
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT increment_user_counter(%s, %s, %s)",
                    (user_id, counter_type, increment)
                )
                conn.commit()
            
            logger.debug(f"Incremented {counter_type} for user {user_id} by {increment}")
            return True
            
        except Exception as e:
            logger.error(f"Error incrementing user counter: {e}")
            return False
    
    def increment_post_counter(
        self,
        post_id: int,
        counter_type: str,  # 'likes', 'comments', 'reposts', 'views'
        increment: int = 1
    ) -> bool:
        """
        Increment post counter with write-through pattern.
        Updates Redis first (fast), then PostgreSQL (durable).
        
        Args:
            post_id: Post BIGINT ID
            counter_type: Type of counter
            increment: Amount to increment (default 1, negative for decrement)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Update Redis first (fast)
            cache_key = self._get_post_cache_key(post_id)
            cached = self.redis_client.get(cache_key)
            
            if cached:
                data = json.loads(cached)
                counter_key = counter_type + '_count'
                data[counter_key] = data.get(counter_key, 0) + increment
                data['updated_at'] = datetime.now().isoformat()
                self.redis_client.setex(cache_key, 300, json.dumps(data))
            
            # Update PostgreSQL using the database function (durable)
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT increment_post_counter(%s, %s, %s)",
                    (post_id, counter_type, increment)
                )
                conn.commit()
            
            logger.debug(f"Incremented {counter_type} for post {post_id} by {increment}")
            return True
            
        except Exception as e:
            logger.error(f"Error incrementing post counter: {e}")
            return False
    
    def get_counters_batch(self, user_ids: list = None, post_ids: list = None) -> dict:
        """
        Get multiple counters in batch (more efficient for feed generation).
        
        Args:
            user_ids: List of user BIGINT IDs
            post_ids: List of post BIGINT IDs
            
        Returns:
            Dictionary with user_counters and post_counters
        """
        result = {
            'user_counters': {},
            'post_counters': {}
        }
        
        # Try Redis first for all requested IDs
        if user_ids:
            for user_id in user_ids:
                counters = self.get_user_counters(user_id)
                if counters:
                    result['user_counters'][user_id] = {
                        'followers_count': counters.followers_count,
                        'following_count': counters.following_count,
                        'posts_count': counters.posts_count,
                        'likes_received_count': counters.likes_received_count
                    }
        
        if post_ids:
            for post_id in post_ids:
                counters = self.get_post_counters(post_id)
                if counters:
                    result['post_counters'][post_id] = {
                        'likes_count': counters.likes_count,
                        'comments_count': counters.comments_count,
                        'reposts_count': counters.reposts_count,
                        'views_count': counters.views_count
                    }
        
        return result
    
    def sync_counters_from_db(self, user_ids: list = None, post_ids: list = None):
        """
        Sync counters from database to Redis (for cache warming or recovery).
        
        Args:
            user_ids: List of user BIGINT IDs to sync (None for all)
            post_ids: List of post BIGINT IDs to sync (None for all)
        """
        conn = self._get_pg_conn()
        
        if user_ids:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT user_id, followers_count, following_count, posts_count,
                           likes_received_count, updated_at
                    FROM user_counters
                    WHERE user_id = ANY(%s)
                    """,
                    (user_ids,)
                )
                for row in cur.fetchall():
                    counters = UserCounters(
                        user_id=row['user_id'],
                        followers_count=row['followers_count'],
                        following_count=row['following_count'],
                        posts_count=row['posts_count'],
                        likes_received_count=row['likes_received_count'],
                        updated_at=row['updated_at']
                    )
                    self._cache_user_counters(counters)
        
        if post_ids:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT post_id, likes_count, comments_count, reposts_count,
                           views_count, updated_at
                    FROM post_counters
                    WHERE post_id = ANY(%s)
                    """,
                    (post_ids,)
                )
                for row in cur.fetchall():
                    counters = PostCounters(
                        post_id=row['post_id'],
                        likes_count=row['likes_count'],
                        comments_count=row['comments_count'],
                        reposts_count=row['reposts_count'],
                        views_count=row['views_count'],
                        updated_at=row['updated_at']
                    )
                    self._cache_post_counters(counters)
        
        logger.info(f"Synced counters to Redis: {len(user_ids or [])} users, {len(post_ids or [])} posts")
    
    def get_counter_stats(self) -> dict:
        """Get statistics about cached counters"""
        user_keys = self.redis_client.keys("user:counters:*")
        post_keys = self.redis_client.keys("post:counters:*")
        
        return {
            "cached_user_counters": len(user_keys),
            "cached_post_counters": len(post_keys),
            "total_cached": len(user_keys) + len(post_keys)
        }
    
    def invalidate_user_cache(self, user_id: int):
        """Invalidate user counter cache (useful after bulk operations)"""
        cache_key = self._get_user_cache_key(user_id)
        self.redis_client.delete(cache_key)
    
    def invalidate_post_cache(self, post_id: int):
        """Invalidate post counter cache"""
        cache_key = self._get_post_cache_key(post_id)
        self.redis_client.delete(cache_key)
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None
