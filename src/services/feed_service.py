"""
Feed Materialization Service - Fan-out on Write Pattern
Phase 2: Optimization - CRU-547

This implements the fan-out on write pattern for social media feeds.
When a user creates a post, it's immediately distributed to all followers' feeds.
Reads are fast (simple SELECT), writes are slower (distributed to N followers).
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
    id: str
    user_id: str  # Feed owner (who sees this in their feed)
    post_id: str
    author_id: str  # Post author
    created_at: datetime
    post_content: Optional[str] = None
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
        user_id: str,
        limit: int = 20,
        before_id: Optional[str] = None
    ) -> List[FeedItem]:
        """
        Get user's feed with cursor-based pagination.
        
        Args:
            user_id: Feed owner's UUID
            limit: Number of items to fetch (default 20)
            before_id: Cursor for pagination (feed item ID)
            
        Returns:
            List of FeedItem objects, ordered by created_at DESC
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Join with posts and users for full content
                if before_id:
                    cur.execute(
                        """
                        SELECT 
                            uf.id,
                            uf.user_id,
                            uf.post_id,
                            uf.author_id,
                            uf.created_at,
                            p.content as post_content,
                            u.username as author_username,
                            u.display_name as author_display_name
                        FROM user_feeds uf
                        JOIN posts p ON uf.post_id = p.id
                        JOIN users u ON uf.author_id = u.id
                        WHERE uf.user_id = %s
                          AND uf.created_at < (
                              SELECT created_at FROM user_feeds WHERE id = %s
                          )
                        ORDER BY uf.created_at DESC
                        LIMIT %s
                        """,
                        (user_id, before_id, limit)
                    )
                else:
                    cur.execute(
                        """
                        SELECT 
                            uf.id,
                            uf.user_id,
                            uf.post_id,
                            uf.author_id,
                            uf.created_at,
                            p.content as post_content,
                            u.username as author_username,
                            u.display_name as author_display_name
                        FROM user_feeds uf
                        JOIN posts p ON uf.post_id = p.id
                        JOIN users u ON uf.author_id = u.id
                        WHERE uf.user_id = %s
                        ORDER BY uf.created_at DESC
                        LIMIT %s
                        """,
                        (user_id, limit)
                    )
                
                rows = cur.fetchall()
                feed_items = []
                for row in rows:
                    feed_items.append(FeedItem(
                        id=row['id'],
                        user_id=row['user_id'],
                        post_id=row['post_id'],
                        author_id=row['author_id'],
                        created_at=row['created_at'],
                        post_content=row['post_content'],
                        author_username=row['author_username'],
                        author_display_name=row['author_display_name']
                    ))
                
                return feed_items
                
        except Exception as e:
            logger.error(f"Error fetching feed for user {user_id}: {e}")
            return []
    
    def add_post_to_feeds(self, post_id: str, author_id: str) -> int:
        """
        Fan-out post to all followers' feeds.
        
        Args:
            post_id: The post to distribute
            author_id: Post author's UUID
            
        Returns:
            Number of feeds updated
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Add to author's own feed first
                cur.execute(
                    """
                    INSERT INTO user_feeds (user_id, post_id, author_id)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (user_id, post_id) DO NOTHING
                    """,
                    (author_id, post_id, author_id)
                )
                
                # Fan-out to all followers
                cur.execute(
                    """
                    INSERT INTO user_feeds (user_id, post_id, author_id)
                    SELECT follower_id, %s, %s
                    FROM follows
                    WHERE followed_id = %s
                    ON CONFLICT (user_id, post_id) DO NOTHING
                    """,
                    (post_id, author_id, author_id)
                )
                
                conn.commit()
                rows_affected = cur.rowcount
                
                logger.info(f"Added post {post_id} to {rows_affected} feeds (author: {author_id})")
                return rows_affected
                
        except Exception as e:
            logger.error(f"Error adding post {post_id} to feeds: {e}")
            return 0
    
    def remove_post_from_feeds(self, post_id: str) -> int:
        """
        Remove post from all feeds (e.g., when deleted or hidden).
        
        Args:
            post_id: Post to remove
            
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
    
    def rebuild_user_feed(self, user_id: str, batch_size: int = 1000) -> int:
        """
        Rebuild a user's feed from scratch (for recovery or initial population).
        
        Args:
            user_id: User whose feed to rebuild
            batch_size: Number of posts to process per batch
            
        Returns:
            Number of feed items created
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Clear existing feed
                cur.execute("DELETE FROM user_feeds WHERE user_id = %s", (user_id,))
                
                # Rebuild from follows
                cur.execute(
                    """
                    INSERT INTO user_feeds (user_id, post_id, author_id)
                    SELECT %s, p.id, p.user_id
                    FROM posts p
                    JOIN follows f ON p.user_id = f.followed_id
                    WHERE f.follower_id = %s
                    ORDER BY p.created_at DESC
                    LIMIT %s
                    ON CONFLICT (user_id, post_id) DO NOTHING
                    """,
                    (user_id, user_id, batch_size)
                )
                
                conn.commit()
                rows_affected = cur.rowcount
                
                logger.info(f"Rebuilt feed for user {user_id}: {rows_affected} items")
                return rows_affected
                
        except Exception as e:
            logger.error(f"Error rebuilding feed for user {user_id}: {e}")
            return 0
    
    def get_feed_stats(self, user_id: str) -> dict:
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
                        MAX(created_at) as newest_item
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
                    "newest_item": row['newest_item'].isoformat() if row['newest_item'] else None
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
                        MAX(created_at) as newest
                    FROM feed_generation_queue
                    GROUP BY status
                    """
                )
                stats = {}
                for row in cur.fetchall():
                    stats[row['status']] = {
                        "count": row['count'],
                        "oldest": row['oldest'].isoformat() if row['oldest'] else None,
                        "newest": row['newest'].isoformat() if row['newest'] else None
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
        
        Args:
            batch_size: Number of items to process
            max_retries: Maximum retry attempts for failed items
            
        Returns:
            Processing statistics
        """
        processed = 0
        failed = 0
        
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Get pending items
                cur.execute(
                    """
                    SELECT id, post_id, author_id, created_at
                    FROM feed_generation_queue
                    WHERE status = 'pending'
                    ORDER BY created_at
                    LIMIT %s
                    FOR UPDATE SKIP LOCKED
                    """,
                    (batch_size,)
                )
                items = cur.fetchall()
                
                for item in items:
                    try:
                        # Add post to feeds
                        self.add_post_to_feeds(item['post_id'], item['author_id'])
                        
                        # Mark as completed
                        cur.execute(
                            """
                            UPDATE feed_generation_queue
                            SET status = 'completed', processed_at = now()
                            WHERE id = %s
                            """,
                            (item['id'],)
                        )
                        processed += 1
                        
                    except Exception as e:
                        logger.error(f"Error processing queue item {item['id']}: {e}")
                        
                        # Check retry count
                        if self._get_retry_count(item['id']) >= max_retries:
                            cur.execute(
                                """
                                UPDATE feed_generation_queue
                                SET status = 'failed', 
                                    error_message = %s,
                                    processed_at = now()
                                WHERE id = %s
                                """,
                                (str(e)[:500], item['id'])
                            )
                            failed += 1
                        else:
                            # Keep as pending for retry
                            cur.execute(
                                """
                                UPDATE feed_generation_queue
                                SET error_message = %s
                                WHERE id = %s
                                """,
                                (str(e)[:500], item['id'])
                            )
                
                conn.commit()
                
        except Exception as e:
            logger.error(f"Error processing feed generation queue: {e}")
        
        return {
            "processed": processed,
            "failed": failed,
            "total": processed + failed
        }
    
    def _get_retry_count(self, queue_item_id: str) -> int:
        """Get retry count for a queue item (simplified implementation)"""
        # In production, this would track actual retry attempts
        # For now, we'll use error_message presence as a proxy
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT error_message
                    FROM feed_generation_queue
                    WHERE id = %s
                    """,
                    (queue_item_id,)
                )
                row = cur.fetchone()
                if row and row[0]:
                    # Count error messages as retry attempts
                    return row[0].count("Retry") + 1
                return 0
        except:
            return 0
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None
