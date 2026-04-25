"""
Counter Service - Write-through caching with Redis + DB persistence
Phase 2: Optimization - CRU-547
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
    user_id: str
    followers_count: int
    following_count: int
    posts_count: int
    updated_at: datetime
    version: int


@dataclass
class PostCounters:
    """Post counter data structure"""
    post_id: str
    likes_count: int
    comments_count: int
    shares_count: int
    updated_at: datetime
    version: int


class CounterService:
    """
    Counter caching service with write-through pattern.
    
    Writes go to Redis first (fast), then async to PostgreSQL (durable).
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
    
    def _get_user_cache_key(self, user_id: str) -> str:
        """Generate Redis key for user counters"""
        return f"user:counters:{user_id}"
    
    def _get_post_cache_key(self, post_id: str) -> str:
        """Generate Redis key for post counters"""
        return f"post:counters:{post_id}"
    
    def get_user_counters(self, user_id: str) -> Optional[UserCounters]:
        """
        Get user counters - Redis first, fallback to DB.
        
        Args:
            user_id: UUID of the user
            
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
                updated_at=datetime.fromisoformat(data['updated_at']),
                version=data['version']
            )
        
        # Fallback to database
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT followers_count, following_count, posts_count, 
                           updated_at, version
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
                        updated_at=row['updated_at'],
                        version=row['version']
                    )
                    
                    # Cache in Redis for next read
                    self._cache_user_counters(counters)
                    return counters
                    
        except Exception as e:
            logger.error(f"Error fetching user counters from DB: {e}")
            
        return None
    
    def get_post_counters(self, post_id: str) -> Optional[PostCounters]:
        """
        Get post counters - Redis first, fallback to DB.
        
        Args:
            post_id: UUID of the post
            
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
                shares_count=data['shares_count'],
                updated_at=datetime.fromisoformat(data['updated_at']),
                version=data['version']
            )
        
        # Fallback to database
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT likes_count, comments_count, shares_count,
                           updated_at, version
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
                        shares_count=row['shares_count'],
                        updated_at=row['updated_at'],
                        version=row['version']
                    )
                    
                    # Cache in Redis
                    self._cache_post_counters(counters)
                    return counters
                    
        except Exception as e:
            logger.error(f"Error fetching post counters from DB: {e}")
            
        return None
    
    def _cache_user_counters(self, counters: UserCounters, ttl: int = 3600):
        """Cache user counters in Redis"""
        cache_key = self._get_user_cache_key(counters.user_id)
        data = {
            'followers_count': counters.followers_count,
            'following_count': counters.following_count,
            'posts_count': counters.posts_count,
            'updated_at': counters.updated_at.isoformat(),
            'version': counters.version
        }
        self.redis_client.setex(cache_key, ttl, json.dumps(data))
    
    def _cache_post_counters(self, counters: PostCounters, ttl: int = 3600):
        """Cache post counters in Redis"""
        cache_key = self._get_post_cache_key(counters.post_id)
        data = {
            'likes_count': counters.likes_count,
            'comments_count': counters.comments_count,
            'shares_count': counters.shares_count,
            'updated_at': counters.updated_at.isoformat(),
            'version': counters.version
        }
        self.redis_client.setex(cache_key, ttl, json.dumps(data))
    
    def increment_user_counter(
        self,
        user_id: str,
        counter_type: str,  # 'followers', 'following', 'posts'
        increment: int = 1
    ) -> bool:
        """
        Increment user counter with write-through pattern.
        
        Args:
            user_id: User UUID
            counter_type: Type of counter ('followers', 'following', 'posts')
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
                data[counter_type + '_count'] = data.get(counter_type + '_count', 0) + increment
                data['updated_at'] = datetime.now().isoformat()
                data['version'] = data.get('version', 0) + 1
                self.redis_client.setex(cache_key, 3600, json.dumps(data))
            
            # Update PostgreSQL (durable)
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO user_counters (user_id, followers_count, following_count, posts_count, version)
                    VALUES (%s, %s, %s, %s, 1)
                    ON CONFLICT (user_id) DO UPDATE SET
                        followers_count = CASE 
                            WHEN %s = 'followers' 
                            THEN user_counters.followers_count + %s 
                            ELSE user_counters.followers_count 
                        END,
                        following_count = CASE 
                            WHEN %s = 'following' 
                            THEN user_counters.following_count + %s 
                            ELSE user_counters.following_count 
                        END,
                        posts_count = CASE 
                            WHEN %s = 'posts' 
                            THEN user_counters.posts_count + %s 
                            ELSE user_counters.posts_count 
                        END,
                        updated_at = now(),
                        version = user_counters.version + 1
                    """,
                    (
                        user_id,
                        increment if counter_type == 'followers' else 0,
                        increment if counter_type == 'following' else 0,
                        increment if counter_type == 'posts' else 0,
                        counter_type, increment,
                        counter_type, increment,
                        counter_type, increment
                    )
                )
                conn.commit()
            
            logger.info(f"Incremented {counter_type} for user {user_id} by {increment}")
            return True
            
        except Exception as e:
            logger.error(f"Error incrementing user counter: {e}")
            return False
    
    def increment_post_counter(
        self,
        post_id: str,
        counter_type: str,  # 'likes', 'comments', 'shares'
        increment: int = 1
    ) -> bool:
        """
        Increment post counter with write-through pattern.
        
        Args:
            post_id: Post UUID
            counter_type: Type of counter ('likes', 'comments', 'shares')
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
                data[counter_type + '_count'] = data.get(counter_type + '_count', 0) + increment
                data['updated_at'] = datetime.now().isoformat()
                data['version'] = data.get('version', 0) + 1
                self.redis_client.setex(cache_key, 3600, json.dumps(data))
            
            # Update PostgreSQL (durable)
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO post_counters (post_id, likes_count, comments_count, shares_count, version)
                    VALUES (%s, %s, %s, %s, 1)
                    ON CONFLICT (post_id) DO UPDATE SET
                        likes_count = CASE 
                            WHEN %s = 'likes' 
                            THEN post_counters.likes_count + %s 
                            ELSE post_counters.likes_count 
                        END,
                        comments_count = CASE 
                            WHEN %s = 'comments' 
                            THEN post_counters.comments_count + %s 
                            ELSE post_counters.comments_count 
                        END,
                        shares_count = CASE 
                            WHEN %s = 'shares' 
                            THEN post_counters.shares_count + %s 
                            ELSE post_counters.shares_count 
                        END,
                        updated_at = now(),
                        version = post_counters.version + 1
                    """,
                    (
                        post_id,
                        increment if counter_type == 'likes' else 0,
                        increment if counter_type == 'comments' else 0,
                        increment if counter_type == 'shares' else 0,
                        counter_type, increment,
                        counter_type, increment,
                        counter_type, increment
                    )
                )
                conn.commit()
            
            logger.info(f"Incremented {counter_type} for post {post_id} by {increment}")
            return True
            
        except Exception as e:
            logger.error(f"Error incrementing post counter: {e}")
            return False
    
    def sync_counters_from_db(self, user_ids: list = None, post_ids: list = None):
        """
        Sync counters from database to Redis (for cache warming or recovery).
        
        Args:
            user_ids: List of user IDs to sync (None for all)
            post_ids: List of post IDs to sync (None for all)
        """
        conn = self._get_pg_conn()
        
        if user_ids:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT user_id, followers_count, following_count, posts_count, 
                           updated_at, version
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
                        updated_at=row['updated_at'],
                        version=row['version']
                    )
                    self._cache_user_counters(counters)
        
        if post_ids:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT post_id, likes_count, comments_count, shares_count,
                           updated_at, version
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
                        shares_count=row['shares_count'],
                        updated_at=row['updated_at'],
                        version=row['version']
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
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None
