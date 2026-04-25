"""
Feed Materialization Service - Fan-out on Write Pattern
Phase 2: Optimization - CRU-592

This implements the fan-out on write pattern for social media feeds.
When a user creates a post, it's immediately distributed to all followers' feeds.
Reads are fast (simple SELECT), writes are slower (distributed to N followers).

Target Performance:
- Feed generation: < 100ms
- Feed read: < 50ms for first page
"""

import json
import logging
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)


@dataclass
class FeedItem:
    """Feed item data structure"""
    feed_id: int  # BIGINT
    user_id: int  # Feed owner (who sees this in their feed)
    post_id: int
    author_id: int  # Post author
    score: float
    feed_type: str
    created_at: datetime
    post_content: Optional[str] = None
    post_hashtags: Optional[list] = None
    author_username: Optional[str] = None
    author_display_name: Optional[str] = None


class FeedService:
    """
    Feed materialization service using fan-out on write pattern.
    
    Key characteristics:
    - Fast reads: Simple SELECT with LIMIT (O(1) for first page)
    - Slow writes: Distributed to N followers (where N = follower count)
    - Best for: Read-heavy workloads with moderate follower counts (< 10K)
    """
    
    def __init__(
        self,
        pg_host: str = "localhost",
        pg_port: int = 6432,  # PgBouncer port
        pg_database: str = "social_media",
        pg_user: str = "app_user",
        pg_password: str = ""
    ):
        self.pg_config = {
            "host": pg_host,
            "port": pg_port,
            "database": pg_database,
            "user": pg_user,
            "password": pg_password
        }
        self._pg_conn = None
        
    def _get_pg_conn(self):
        """Get PostgreSQL connection (lazily initialized)"""
        if self._pg_conn is None or self._pg_conn.closed:
            self._pg_conn = psycopg2.connect(**self.pg_config)
        return self._pg_conn
    
    def get_user_feed(
        self,
        user_id: int,  # BIGINT
        limit: int = 20,
        offset: int = 0,
        feed_type: str = 'home'
    ) -> List[FeedItem]:
        """
        Get user's feed with offset-based pagination.
        Target: < 50ms for first page
        
        Args:
            user_id: Feed owner's BIGINT ID
            limit: Number of items to fetch (default 20)
            offset: Offset for pagination
            feed_type: Type of feed ('home', 'profile', 'trending')
            
        Returns:
            List of FeedItem objects, ordered by score DESC, created_at DESC
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Use the optimized database function
                cur.execute(
                    """
                    SELECT * FROM get_user_feed(%s, %s, %s, %s)
                    """,
                    (user_id, feed_type, limit, offset)
                )
                
                rows = cur.fetchall()
                feed_items = []
                for row in rows:
                    feed_items.append(FeedItem(
                        feed_id=0,  # Not exposed in function result
                        user_id=user_id,
                        post_id=row['post_id'],
                        author_id=row['author_id'],
                        score=row['score'],
                        feed_type=feed_type,
                        created_at=row['created_at'],
                        post_content=row['content'],
                        post_hashtags=row['hashtags'],
                        author_username=row['author_username'],
                        author_display_name=row['author_display_name']
                    ))
                
                return feed_items
                
        except Exception as e:
            logger.error(f"Error fetching feed for user {user_id}: {e}")
            return []
    
    def add_post_to_feeds(self, post_id: int, author_id: int, feed_type: str = 'home') -> int:
        """
        Fan-out post to all followers' feeds using database function.
        Target: < 100ms for typical user with < 1000 followers
        
        Args:
            post_id: BIGINT - The post to distribute
            author_id: BIGINT - Post author's ID
            feed_type: Type of feed
            
        Returns:
            Number of feeds updated
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Use the database function for fan-out
                cur.execute(
                    "SELECT add_post_to_feeds(%s, %s, %s)",
                    (post_id, author_id, feed_type)
                )
                result = cur.fetchone()
                count = result[0] if result else 0
                conn.commit()
                
                logger.info(f"Added post {post_id} to {count} feeds (author: {author_id})")
                return count
                
        except Exception as e:
            logger.error(f"Error adding post {post_id} to feeds: {e}")
            return 0
    
    def remove_post_from_feeds(self, post_id: int) -> int:
        """
        Remove post from all feeds (e.g., when deleted or hidden).
        
        Args:
            post_id: BIGINT - Post to remove
            
        Returns:
            Number of feeds affected
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM user_feeds WHERE post_id = %s",
                    (post_id,)
                )
                conn.commit()
                rows_affected = cur.rowcount
                
                logger.info(f"Removed post {post_id} from {rows_affected} feeds")
                return rows_affected
                
        except Exception as e:
            logger.error(f"Error removing post {post_id} from feeds: {e}")
            return 0
    
    def rebuild_user_feed(self, user_id: int, batch_size: int = 1000) -> int:
        """
        Rebuild a user's feed from scratch (for recovery or initial population).
        Uses the optimized query from all followed users.
        
        Args:
            user_id: BIGINT - User whose feed to rebuild
            batch_size: Number of posts to process per batch
            
        Returns:
            Number of feed items created
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Clear existing feed
                cur.execute("DELETE FROM user_feeds WHERE user_id = %s", (user_id,))
                
                # Rebuild from follows with engagement score calculation
                cur.execute(
                    """
                    INSERT INTO user_feeds (user_id, post_id, author_id, score, feed_type)
                    SELECT 
                        %s, 
                        p.id, 
                        p.user_id,
                        calculate_engagement_score(
                            COALESCE(pc.likes_count, p.like_count),
                            COALESCE(pc.comments_count, p.reply_count),
                            COALESCE(pc.reposts_count, p.repost_count),
                            p.created_at
                        ),
                        'home'
                    FROM posts p
                    LEFT JOIN post_counters pc ON p.id = pc.post_id
                    JOIN follows f ON p.user_id = f.followed_id
                    WHERE f.follower_id = %s
                      AND p.is_deleted = FALSE
                    ORDER BY p.created_at DESC
                    LIMIT %s
                    ON CONFLICT (user_id, post_id, feed_type) DO UPDATE SET
                        score = EXCLUDED.score,
                        created_at = EXCLUDED.created_at
                    """,
                    (user_id, user_id, batch_size)
                )
                
                # Add user's own posts
                cur.execute(
                    """
                    INSERT INTO user_feeds (user_id, post_id, author_id, score, feed_type)
                    SELECT 
                        %s, 
                        p.id, 
                        p.user_id,
                        calculate_engagement_score(
                            COALESCE(pc.likes_count, p.like_count),
                            COALESCE(pc.comments_count, p.reply_count),
                            COALESCE(pc.reposts_count, p.repost_count),
                            p.created_at
                        ),
                        'home'
                    FROM posts p
                    LEFT JOIN post_counters pc ON p.id = pc.post_id
                    WHERE p.user_id = %s
                      AND p.is_deleted = FALSE
                    ON CONFLICT (user_id, post_id, feed_type) DO UPDATE SET
                        score = EXCLUDED.score,
                        created_at = EXCLUDED.created_at
                    """,
                    (user_id, user_id)
                )
                
                conn.commit()
                rows_affected = cur.rowcount
                
                logger.info(f"Rebuilt feed for user {user_id}: {rows_affected} items")
                return rows_affected
                
        except Exception as e:
            logger.error(f"Error rebuilding feed for user {user_id}: {e}")
            return 0
    
    def get_feed_stats(self, user_id: int) -> dict:
        """Get statistics about a user's feed"""
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        COUNT(*) as total_items,
                        COUNT(DISTINCT author_id) as unique_authors,
                        MIN(created_at) as oldest_item,
                        MAX(created_at) as newest_item,
                        AVG(score) as avg_score
                    FROM user_feeds
                    WHERE user_id = %s
                    """,
                    (user_id,)
                )
                row = cur.fetchone()
                return {
                    "total_items": row['total_items'],
                    "unique_authors": row['unique_authors'],
                    "oldest_item": row['oldest_item'].isoformat() if row['oldest_item'] else None,
                    "newest_item": row['newest_item'].isoformat() if row['newest_item'] else None,
                    "avg_score": float(row['avg_score']) if row['avg_score'] else 0
                }
        except Exception as e:
            logger.error(f"Error getting feed stats for user {user_id}: {e}")
            return {}
    
    def get_feed_generation_queue_stats(self) -> dict:
        """Get statistics about feed generation queue"""
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        status,
                        COUNT(*) as count,
                        MIN(created_at) as oldest,
                        MAX(created_at) as newest,
                        AVG(EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - created_at))/60) as avg_age_minutes
                    FROM feed_generation_queue
                    GROUP BY status
                    """
                )
                stats = {}
                for row in cur.fetchall():
                    stats[row['status']] = {
                        "count": row['count'],
                        "oldest": row['oldest'].isoformat() if row['oldest'] else None,
                        "newest": row['newest'].isoformat() if row['newest'] else None,
                        "avg_age_minutes": float(row['avg_age_minutes']) if row['avg_age_minutes'] else 0
                    }
                return stats
        except Exception as e:
            logger.error(f"Error getting queue stats: {e}")
            return {}
    
    def process_feed_generation_queue(
        self,
        batch_size: int = 100,
        max_retries: int = 3
    ) -> dict:
        """
        Process pending items in feed generation queue.
        Uses database function for efficient batch processing.
        
        Args:
            batch_size: Number of items to process
            max_retries: Maximum retry attempts for failed items
            
        Returns:
            Processing statistics
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Use the database function for batch processing
                cur.execute(
                    "SELECT * FROM process_feed_generation_jobs(%s)",
                    (batch_size,)
                )
                result = cur.fetchone()
                processed, failed = result if result else (0, 0)
                conn.commit()
                
                logger.info(f"Processed feed queue: {processed} completed, {failed} failed")
                return {
                    "processed": processed,
                    "failed": failed,
                    "total": processed + failed
                }
                
        except Exception as e:
            logger.error(f"Error processing feed generation queue: {e}")
            return {"processed": 0, "failed": 0, "total": 0, "error": str(e)}
    
    def update_feed_scores(self, post_id: int) -> int:
        """
        Update scores for a post across all feeds when engagement changes.
        Called by trigger on posts table.
        
        Args:
            post_id: BIGINT - Post to update
            
        Returns:
            Number of feed entries updated
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Recalculate and update scores
                cur.execute(
                    """
                    UPDATE user_feeds uf
                    SET score = calculate_engagement_score(
                        COALESCE(pc.likes_count, p.like_count),
                        COALESCE(pc.comments_count, p.reply_count),
                        COALESCE(pc.reposts_count, p.repost_count),
                        p.created_at
                    )
                    FROM posts p
                    LEFT JOIN post_counters pc ON p.id = pc.post_id
                    WHERE uf.post_id = %s AND p.id = uf.post_id
                    """,
                    (post_id,)
                )
                conn.commit()
                rows_affected = cur.rowcount
                
                logger.debug(f"Updated scores for post {post_id} in {rows_affected} feeds")
                return rows_affected
                
        except Exception as e:
            logger.error(f"Error updating feed scores for post {post_id}: {e}")
            return 0
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None
