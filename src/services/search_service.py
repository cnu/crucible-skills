"""
Search API Endpoints
Phase 2: Optimization - CRU-547

Fast full-text search with PostgreSQL tsvector and trigram indexes.
"""

import logging
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)


@dataclass
class UserSearchResult:
    """User search result"""
    id: str
    username: str
    display_name: str
    bio: Optional[str]
    similarity: float
    avatar_url: Optional[str] = None


@dataclass
class PostSearchResult:
    """Post search result"""
    id: str
    content: str
    hashtags: List[str]
    user_id: str
    username: str
    created_at: datetime
    rank: float


class SearchService:
    """
    Full-text search service using PostgreSQL.
    
    Features:
    - Fast full-text search with tsvector indexes
    - Fuzzy matching with trigram similarity
    - Combined ranking (text relevance + recency)
    """
    
    def __init__(
        self,
        pg_host: str = "localhost",
        pg_port: int = 6432,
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
    
    def search_users(
        self,
        query: str,
        limit: int = 20,
        min_similarity: float = 0.3
    ) -> List[UserSearchResult]:
        """
        Search users by username, display name, or bio.
        
        Uses trigram similarity for fuzzy matching and tsvector for full-text search.
        
        Args:
            query: Search query string
            limit: Maximum results to return
            min_similarity: Minimum similarity threshold (0.0 to 1.0)
            
        Returns:
            List of UserSearchResult ordered by relevance
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        u.id,
                        u.username,
                        u.display_name,
                        u.bio,
                        u.avatar_url,
                        GREATEST(
                            similarity(u.username, %s),
                            similarity(u.display_name, %s),
                            similarity(COALESCE(u.bio, ''), %s)
                        ) as similarity,
                        ts_rank(
                            to_tsvector('english', COALESCE(u.bio, '')),
                            plainto_tsquery('english', %s)
                        ) as text_rank
                    FROM users u
                    WHERE 
                        (u.username %% %s OR similarity(u.username, %s) > %s)
                        OR (u.display_name %% %s OR similarity(u.display_name, %s) > %s)
                        OR (COALESCE(u.bio, '') %% %s OR similarity(COALESCE(u.bio, ''), %s) > %s)
                        OR to_tsvector('english', COALESCE(u.bio, '')) @@ plainto_tsquery('english', %s)
                    ORDER BY similarity DESC, text_rank DESC
                    LIMIT %s
                    """,
                    (
                        query, query, query, query,  # For SELECT
                        query, query, min_similarity,  # username
                        query, query, min_similarity,  # display_name
                        query, query, min_similarity,  # bio
                        query,  # tsvector
                        limit
                    )
                )
                
                results = []
                for row in cur.fetchall():
                    results.append(UserSearchResult(
                        id=row['id'],
                        username=row['username'],
                        display_name=row['display_name'],
                        bio=row['bio'],
                        similarity=row['similarity'],
                        avatar_url=row['avatar_url']
                    ))
                
                return results
                
        except Exception as e:
            logger.error(f"Error searching users: {e}")
            return []
    
    def search_posts(
        self,
        query: str,
        limit: int = 20,
        hashtags: Optional[List[str]] = None,
        user_id: Optional[str] = None
    ) -> List[PostSearchResult]:
        """
        Search posts by content and hashtags.
        
        Args:
            query: Search query string
            limit: Maximum results to return
            hashtags: Filter by specific hashtags
            user_id: Filter by specific user
            
        Returns:
            List of PostSearchResult ordered by relevance
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Build query dynamically
                sql = """
                    SELECT 
                        p.id,
                        p.content,
                        p.hashtags,
                        p.user_id,
                        u.username,
                        p.created_at,
                        ts_rank(
                            to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')),
                            plainto_tsquery('english', %s)
                        ) as rank
                    FROM posts p
                    JOIN users u ON p.user_id = u.id
                    WHERE 
                        to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')) 
                        @@ plainto_tsquery('english', %s)
                """
                params = [query, query]
                
                # Add hashtag filter
                if hashtags:
                    sql += " AND p.hashtags && %s::varchar[]"
                    params.append(hashtags)
                
                # Add user filter
                if user_id:
                    sql += " AND p.user_id = %s"
                    params.append(user_id)
                
                sql += " ORDER BY rank DESC, p.created_at DESC LIMIT %s"
                params.append(limit)
                
                cur.execute(sql, params)
                
                results = []
                for row in cur.fetchall():
                    results.append(PostSearchResult(
                        id=row['id'],
                        content=row['content'],
                        hashtags=row['hashtags'] or [],
                        user_id=row['user_id'],
                        username=row['username'],
                        created_at=row['created_at'],
                        rank=row['rank']
                    ))
                
                return results
                
        except Exception as e:
            logger.error(f"Error searching posts: {e}")
            return []
    
    def get_search_suggestions(
        self,
        query: str,
        limit: int = 10
    ) -> dict:
        """
        Get search suggestions (users and hashtags).
        
        Args:
            query: Partial search query
            limit: Maximum suggestions per category
            
        Returns:
            Dict with 'users' and 'hashtags' lists
        """
        try:
            conn = self._get_pg_conn()
            
            # Get user suggestions
            users = []
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        u.id,
                        u.username,
                        u.display_name,
                        u.avatar_url,
                        similarity(u.username, %s) as sim
                    FROM users u
                    WHERE u.username %% %s
                    ORDER BY similarity(u.username, %s) DESC
                    LIMIT %s
                    """,
                    (query, query, query, limit)
                )
                for row in cur.fetchall():
                    users.append({
                        "id": row['id'],
                        "username": row['username'],
                        "display_name": row['display_name'],
                        "avatar_url": row['avatar_url'],
                        "similarity": row['sim']
                    })
            
            # Get hashtag suggestions
            hashtags = []
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT DISTINCT unnest(hashtags) as hashtag
                    FROM posts
                    WHERE EXISTS (
                        SELECT 1 FROM unnest(hashtags) h
                        WHERE h %% %s
                    )
                    LIMIT %s
                    """,
                    (query, limit)
                )
                hashtags = [row['hashtag'] for row in cur.fetchall()]
            
            return {
                "users": users,
                "hashtags": hashtags
            }
            
        except Exception as e:
            logger.error(f"Error getting search suggestions: {e}")
            return {"users": [], "hashtags": []}
    
    def get_trending_hashtags(
        self,
        limit: int = 10,
        hours: int = 24
    ) -> List[dict]:
        """
        Get trending hashtags from recent posts.
        
        Args:
            limit: Number of hashtags to return
            hours: Time window in hours
            
        Returns:
            List of dicts with 'hashtag' and 'count'
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        hashtag,
                        COUNT(*) as count
                    FROM (
                        SELECT unnest(hashtags) as hashtag
                        FROM posts
                        WHERE created_at > now() - interval '%s hours'
                    ) recent_hashtags
                    GROUP BY hashtag
                    ORDER BY count DESC
                    LIMIT %s
                    """,
                    (hours, limit)
                )
                
                return [
                    {"hashtag": row['hashtag'], "count": row['count']}
                    for row in cur.fetchall()
                ]
                
        except Exception as e:
            logger.error(f"Error getting trending hashtags: {e}")
            return []
    
    def record_search_query(
        self,
        query: str,
        user_id: Optional[str] = None,
        results_count: int = 0,
        search_type: str = "users"
    ):
        """
        Record search query for analytics.
        
        Args:
            query: The search query
            user_id: User who performed the search
            results_count: Number of results returned
            search_type: Type of search ('users', 'posts', 'hashtags')
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO search_analytics (query, user_id, results_count, search_type, created_at)
                    VALUES (%s, %s, %s, %s, now())
                    """,
                    (query, user_id, results_count, search_type)
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Error recording search query: {e}")
    
    def get_search_analytics(
        self,
        hours: int = 24,
        limit: int = 100
    ) -> dict:
        """
        Get search analytics for recent queries.
        
        Args:
            hours: Time window in hours
            limit: Maximum queries to analyze
            
        Returns:
            Analytics data including top queries and zero-result queries
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Top queries
                cur.execute(
                    """
                    SELECT 
                        query,
                        COUNT(*) as count,
                        AVG(results_count) as avg_results
                    FROM search_analytics
                    WHERE created_at > now() - interval '%s hours'
                    GROUP BY query
                    ORDER BY count DESC
                    LIMIT %s
                    """,
                    (hours, limit)
                )
                top_queries = [
                    {"query": row['query'], "count": row['count'], "avg_results": row['avg_results']}
                    for row in cur.fetchall()
                ]
                
                # Zero-result queries
                cur.execute(
                    """
                    SELECT 
                        query,
                        COUNT(*) as count
                    FROM search_analytics
                    WHERE created_at > now() - interval '%s hours'
                        AND results_count = 0
                    GROUP BY query
                    ORDER BY count DESC
                    LIMIT 20
                    """,
                    (hours,)
                )
                zero_result_queries = [
                    {"query": row['query'], "count": row['count']}
                    for row in cur.fetchall()
                ]
                
                return {
                    "top_queries": top_queries,
                    "zero_result_queries": zero_result_queries,
                    "time_window_hours": hours
                }
                
        except Exception as e:
            logger.error(f"Error getting search analytics: {e}")
            return {}
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None


# SQL to create search analytics table (run as part of migration)
SEARCH_ANALYTICS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS search_analytics (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    query text NOT NULL,
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    results_count integer NOT NULL DEFAULT 0,
    search_type varchar(20) NOT NULL DEFAULT 'users',
    created_at timestamp with time zone DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_search_analytics_query ON search_analytics(query);
CREATE INDEX IF NOT EXISTS idx_search_analytics_created ON search_analytics(created_at);
CREATE INDEX IF NOT EXISTS idx_search_analytics_user ON search_analytics(user_id);
"""
