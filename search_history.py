"""
Search History and Saved Searches
Database models and operations for user search history and saved searches.
"""

import os
import uuid
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./api_keys.db")
IS_POSTGRES = DATABASE_URL.startswith("postgresql://") or DATABASE_URL.startswith("postgres://")


class RateLimitExceeded(Exception):
    """Raised when rate limit is exceeded."""
    pass


@dataclass
class SearchHistoryItem:
    """Represents a search history entry."""
    id: str
    user_id: str
    tenant_id: str
    query: str
    filters: Optional[Dict[str, Any]]
    result_count: int
    created_at: datetime
    clicked_result: Optional[str] = None  # Document ID that was clicked


@dataclass
class SavedSearch:
    """Represents a saved search."""
    id: str
    user_id: str
    tenant_id: str
    name: str
    query: str
    filters: Optional[Dict[str, Any]]
    is_quick_access: bool  # Show in quick access bar
    created_at: datetime
    updated_at: datetime
    last_run_at: Optional[datetime] = None
    run_count: int = 0


@dataclass
class SearchAnalytics:
    """Represents search analytics data."""
    id: str
    tenant_id: str
    user_id: str
    query: str
    filters: Optional[Dict[str, Any]]
    result_count: int
    has_results: bool
    response_time_ms: float
    created_at: datetime
    zero_result: bool  # True if no results found


class SearchHistoryManager:
    """Manages search history, saved searches, and analytics."""
    
    # Rate limit: 30 requests per minute per user
    RATE_LIMIT_REQUESTS = 30
    RATE_LIMIT_WINDOW_MINUTES = 1
    
    def __init__(self, db_url: str = None):
        self.db_url = db_url or DATABASE_URL
        self.is_postgres = self.db_url.startswith(("postgresql://", "postgres://"))
        self.connection = None
        
    def _get_connection(self):
        """Get or create database connection."""
        if self.connection is None:
            if self.is_postgres:
                import psycopg2
                self.connection = psycopg2.connect(self.db_url)
            else:
                import sqlite3
                db_path = self.db_url.replace("sqlite://", "").lstrip("/")
                self.connection = sqlite3.connect(db_path, check_same_thread=False)
                self.connection.row_factory = sqlite3.Row
        return self.connection
    
    def init_tables(self):
        """Initialize database tables for search history and saved searches."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if self.is_postgres:
            # PostgreSQL version
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    user_id VARCHAR(255) NOT NULL,
                    tenant_id VARCHAR(255) NOT NULL,
                    query TEXT NOT NULL,
                    filters JSONB,
                    result_count INTEGER NOT NULL DEFAULT 0,
                    clicked_result VARCHAR(255),
                    created_at TIMESTAMP NOT NULL DEFAULT NOW()
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_search_history_user 
                ON search_history(user_id, tenant_id, created_at DESC)
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS saved_searches (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    user_id VARCHAR(255) NOT NULL,
                    tenant_id VARCHAR(255) NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    query TEXT NOT NULL,
                    filters JSONB,
                    is_quick_access BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    last_run_at TIMESTAMP,
                    run_count INTEGER NOT NULL DEFAULT 0
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_saved_searches_user 
                ON saved_searches(user_id, tenant_id)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_saved_searches_quick 
                ON saved_searches(user_id, tenant_id, is_quick_access) 
                WHERE is_quick_access = TRUE
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS search_analytics (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    tenant_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    query TEXT NOT NULL,
                    filters JSONB,
                    result_count INTEGER NOT NULL DEFAULT 0,
                    has_results BOOLEAN NOT NULL DEFAULT TRUE,
                    response_time_ms FLOAT NOT NULL DEFAULT 0,
                    zero_result BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL DEFAULT NOW()
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_search_analytics_tenant 
                ON search_analytics(tenant_id, created_at DESC)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_search_analytics_zero 
                ON search_analytics(tenant_id, zero_result, created_at DESC) 
                WHERE zero_result = TRUE
            """)
            
            # Rate limiting table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rate_limits (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    user_id VARCHAR(255) NOT NULL UNIQUE,
                    request_count INTEGER NOT NULL DEFAULT 0,
                    window_start TIMESTAMP NOT NULL DEFAULT NOW()
                )
            """)
        else:
            # SQLite version
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS search_history (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    query TEXT NOT NULL,
                    filters TEXT,
                    result_count INTEGER NOT NULL DEFAULT 0,
                    clicked_result TEXT,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_search_history_user 
                ON search_history(user_id, tenant_id, created_at DESC)
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS saved_searches (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    query TEXT NOT NULL,
                    filters TEXT,
                    is_quick_access BOOLEAN NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    last_run_at TIMESTAMP,
                    run_count INTEGER NOT NULL DEFAULT 0
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_saved_searches_user 
                ON saved_searches(user_id, tenant_id)
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS search_analytics (
                    id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    query TEXT NOT NULL,
                    filters TEXT,
                    result_count INTEGER NOT NULL DEFAULT 0,
                    has_results BOOLEAN NOT NULL DEFAULT 1,
                    response_time_ms FLOAT NOT NULL DEFAULT 0,
                    zero_result BOOLEAN NOT NULL DEFAULT 0,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_search_analytics_tenant 
                ON search_analytics(tenant_id, created_at DESC)
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rate_limits (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL UNIQUE,
                    request_count INTEGER NOT NULL DEFAULT 0,
                    window_start TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        conn.commit()
        logger.info("Search history tables initialized")
    
    def check_rate_limit(self, user_id: str) -> Dict[str, Any]:
        """
        Check and update rate limit for a user.
        
        Returns:
            Dict with allowed (bool), remaining (int), reset_time (datetime)
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        window_start = datetime.now() - timedelta(minutes=self.RATE_LIMIT_WINDOW_MINUTES)
        
        if self.is_postgres:
            # Check existing rate limit record
            cursor.execute("""
                SELECT request_count, window_start 
                FROM rate_limits 
                WHERE user_id = %s
            """, (user_id,))
        else:
            cursor.execute("""
                SELECT request_count, window_start 
                FROM rate_limits 
                WHERE user_id = ?
            """, (user_id,))
        
        row = cursor.fetchone()
        
        if row:
            request_count, window_start_db = row
            
            # Check if window has reset
            if window_start_db and window_start_db < window_start:
                # Reset the window
                request_count = 0
                if self.is_postgres:
                    cursor.execute("""
                        UPDATE rate_limits 
                        SET request_count = 1, window_start = NOW()
                        WHERE user_id = %s
                    """, (user_id,))
                else:
                    cursor.execute("""
                        UPDATE rate_limits 
                        SET request_count = 1, window_start = CURRENT_TIMESTAMP
                        WHERE user_id = ?
                    """, (user_id,))
                conn.commit()
                
                return {
                    "allowed": True,
                    "remaining": self.RATE_LIMIT_REQUESTS - 1,
                    "limit": self.RATE_LIMIT_REQUESTS,
                    "reset_time": datetime.now() + timedelta(minutes=self.RATE_LIMIT_WINDOW_MINUTES)
                }
            
            # Check if limit exceeded
            if request_count >= self.RATE_LIMIT_REQUESTS:
                reset_time = window_start_db + timedelta(minutes=self.RATE_LIMIT_WINDOW_MINUTES)
                return {
                    "allowed": False,
                    "remaining": 0,
                    "limit": self.RATE_LIMIT_REQUESTS,
                    "reset_time": reset_time,
                    "retry_after_seconds": int((reset_time - datetime.now()).total_seconds())
                }
            
            # Increment counter
            if self.is_postgres:
                cursor.execute("""
                    UPDATE rate_limits 
                    SET request_count = request_count + 1
                    WHERE user_id = %s
                """, (user_id,))
            else:
                cursor.execute("""
                    UPDATE rate_limits 
                    SET request_count = request_count + 1
                    WHERE user_id = ?
                """, (user_id,))
            conn.commit()
            
            return {
                "allowed": True,
                "remaining": self.RATE_LIMIT_REQUESTS - request_count - 1,
                "limit": self.RATE_LIMIT_REQUESTS,
                "reset_time": window_start_db + timedelta(minutes=self.RATE_LIMIT_WINDOW_MINUTES)
            }
        else:
            # Create new rate limit record
            if self.is_postgres:
                cursor.execute("""
                    INSERT INTO rate_limits (id, user_id, request_count, window_start)
                    VALUES (gen_random_uuid(), %s, 1, NOW())
                """, (user_id,))
            else:
                cursor.execute("""
                    INSERT INTO rate_limits (id, user_id, request_count, window_start)
                    VALUES (?, ?, 1, CURRENT_TIMESTAMP)
                """, (str(uuid.uuid4()), user_id))
            conn.commit()
            
            return {
                "allowed": True,
                "remaining": self.RATE_LIMIT_REQUESTS - 1,
                "limit": self.RATE_LIMIT_REQUESTS,
                "reset_time": datetime.now() + timedelta(minutes=self.RATE_LIMIT_WINDOW_MINUTES)
            }
    
    def add_search_history(self, user_id: str, tenant_id: str, query: str,
                        filters: Optional[Dict] = None, result_count: int = 0,
                        clicked_result: Optional[str] = None) -> str:
        """Add a search to user's history."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        history_id = str(uuid.uuid4())
        
        if self.is_postgres:
            cursor.execute("""
                INSERT INTO search_history (id, user_id, tenant_id, query, filters, 
                                          result_count, clicked_result, created_at)
                VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, NOW())
            """, (user_id, tenant_id, query, 
                  json.dumps(filters) if filters else None,
                  result_count, clicked_result))
        else:
            cursor.execute("""
                INSERT INTO search_history (id, user_id, tenant_id, query, filters, 
                                          result_count, clicked_result, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (history_id, user_id, tenant_id, query,
                  json.dumps(filters) if filters else None,
                  result_count, clicked_result))
        
        conn.commit()
        return history_id
    
    def get_search_history(self, user_id: str, tenant_id: str, 
                          limit: int = 20) -> List[SearchHistoryItem]:
        """Get user's recent search history."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if self.is_postgres:
            cursor.execute("""
                SELECT id, user_id, tenant_id, query, filters, result_count, 
                       clicked_result, created_at
                FROM search_history
                WHERE user_id = %s AND tenant_id = %s
                ORDER BY created_at DESC
                LIMIT %s
            """, (user_id, tenant_id, limit))
        else:
            cursor.execute("""
                SELECT id, user_id, tenant_id, query, filters, result_count, 
                       clicked_result, created_at
                FROM search_history
                WHERE user_id = ? AND tenant_id = ?
                ORDER BY created_at DESC
                LIMIT ?
            """, (user_id, tenant_id, limit))
        
        results = []
        for row in cursor.fetchall():
            results.append(SearchHistoryItem(
                id=row[0],
                user_id=row[1],
                tenant_id=row[2],
                query=row[3],
                filters=json.loads(row[4]) if row[4] else None,
                result_count=row[5],
                clicked_result=row[6],
                created_at=row[7]
            ))
        
        return results
    
    def clear_search_history(self, user_id: str, tenant_id: str) -> int:
        """Clear user's search history. Returns number of deleted items."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if self.is_postgres:
            cursor.execute("""
                DELETE FROM search_history
                WHERE user_id = %s AND tenant_id = %s
            """, (user_id, tenant_id))
        else:
            cursor.execute("""
                DELETE FROM search_history
                WHERE user_id = ? AND tenant_id = ?
            """, (user_id, tenant_id))
        
        conn.commit()
        return cursor.rowcount
    
    def save_search(self, user_id: str, tenant_id: str, name: str, 
                   query: str, filters: Optional[Dict] = None,
                   is_quick_access: bool = False) -> str:
        """Save a search for quick re-run."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        saved_id = str(uuid.uuid4())
        
        if self.is_postgres:
            cursor.execute("""
                INSERT INTO saved_searches (id, user_id, tenant_id, name, query, 
                                          filters, is_quick_access, created_at, updated_at)
                VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, NOW(), NOW())
            """, (user_id, tenant_id, name, query,
                  json.dumps(filters) if filters else None,
                  is_quick_access))
        else:
            cursor.execute("""
                INSERT INTO saved_searches (id, user_id, tenant_id, name, query, 
                                          filters, is_quick_access, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (saved_id, user_id, tenant_id, name, query,
                  json.dumps(filters) if filters else None,
                  is_quick_access))
        
        conn.commit()
        return saved_id
    
    def update_saved_search(self, saved_id: str, name: Optional[str] = None,
                           is_quick_access: Optional[bool] = None) -> bool:
        """Update a saved search."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        updates = []
        params = []
        
        if name is not None:
            updates.append("name = ?")
            params.append(name)
        if is_quick_access is not None:
            updates.append("is_quick_access = ?")
            params.append(is_quick_access)
        
        if not updates:
            return False
        
        if self.is_postgres:
            updates_str = ", ".join(u.replace("?", "%s") for u in updates)
            cursor.execute(f"""
                UPDATE saved_searches 
                SET {updates_str}, updated_at = NOW()
                WHERE id = %s
            """, params + [saved_id])
        else:
            updates_str = ", ".join(updates)
            cursor.execute(f"""
                UPDATE saved_searches 
                SET {updates_str}, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, params + [saved_id])
        
        conn.commit()
        return cursor.rowcount > 0
    
    def run_saved_search(self, saved_id: str) -> bool:
        """Mark a saved search as run (updates last_run_at and run_count)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if self.is_postgres:
            cursor.execute("""
                UPDATE saved_searches 
                SET last_run_at = NOW(), run_count = run_count + 1
                WHERE id = %s
            """, (saved_id,))
        else:
            cursor.execute("""
                UPDATE saved_searches 
                SET last_run_at = CURRENT_TIMESTAMP, run_count = run_count + 1
                WHERE id = ?
            """, (saved_id,))
        
        conn.commit()
        return cursor.rowcount > 0
    
    def get_saved_searches(self, user_id: str, tenant_id: str,
                          quick_access_only: bool = False) -> List[SavedSearch]:
        """Get user's saved searches."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if quick_access_only:
            if self.is_postgres:
                cursor.execute("""
                    SELECT id, user_id, tenant_id, name, query, filters, 
                           is_quick_access, created_at, updated_at, last_run_at, run_count
                    FROM saved_searches
                    WHERE user_id = %s AND tenant_id = %s AND is_quick_access = TRUE
                    ORDER BY run_count DESC, updated_at DESC
                """, (user_id, tenant_id))
            else:
                cursor.execute("""
                    SELECT id, user_id, tenant_id, name, query, filters, 
                           is_quick_access, created_at, updated_at, last_run_at, run_count
                    FROM saved_searches
                    WHERE user_id = ? AND tenant_id = ? AND is_quick_access = 1
                    ORDER BY run_count DESC, updated_at DESC
                """, (user_id, tenant_id))
        else:
            if self.is_postgres:
                cursor.execute("""
                    SELECT id, user_id, tenant_id, name, query, filters, 
                           is_quick_access, created_at, updated_at, last_run_at, run_count
                    FROM saved_searches
                    WHERE user_id = %s AND tenant_id = %s
                    ORDER BY updated_at DESC
                """, (user_id, tenant_id))
            else:
                cursor.execute("""
                    SELECT id, user_id, tenant_id, name, query, filters, 
                           is_quick_access, created_at, updated_at, last_run_at, run_count
                    FROM saved_searches
                    WHERE user_id = ? AND tenant_id = ?
                    ORDER BY updated_at DESC
                """, (user_id, tenant_id))
        
        results = []
        for row in cursor.fetchall():
            results.append(SavedSearch(
                id=row[0],
                user_id=row[1],
                tenant_id=row[2],
                name=row[3],
                query=row[4],
                filters=json.loads(row[5]) if row[5] else None,
                is_quick_access=row[6],
                created_at=row[7],
                updated_at=row[8],
                last_run_at=row[9],
                run_count=row[10]
            ))
        
        return results
    
    def delete_saved_search(self, saved_id: str, user_id: str) -> bool:
        """Delete a saved search (verifies ownership)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if self.is_postgres:
            cursor.execute("""
                DELETE FROM saved_searches
                WHERE id = %s AND user_id = %s
            """, (saved_id, user_id))
        else:
            cursor.execute("""
                DELETE FROM saved_searches
                WHERE id = ? AND user_id = ?
            """, (saved_id, user_id))
        
        conn.commit()
        return cursor.rowcount > 0
    
    def add_analytics(self, user_id: str, tenant_id: str, query: str,
                     filters: Optional[Dict] = None, result_count: int = 0,
                     response_time_ms: float = 0) -> str:
        """Add search analytics entry."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        analytics_id = str(uuid.uuid4())
        has_results = result_count > 0
        zero_result = result_count == 0
        
        if self.is_postgres:
            cursor.execute("""
                INSERT INTO search_analytics 
                (id, tenant_id, user_id, query, filters, result_count, has_results,
                 response_time_ms, zero_result, created_at)
                VALUES (gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            """, (tenant_id, user_id, query,
                  json.dumps(filters) if filters else None,
                  result_count, has_results, response_time_ms, zero_result))
        else:
            cursor.execute("""
                INSERT INTO search_analytics 
                (id, tenant_id, user_id, query, filters, result_count, has_results,
                 response_time_ms, zero_result, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (analytics_id, tenant_id, user_id, query,
                  json.dumps(filters) if filters else None,
                  result_count, has_results, response_time_ms, zero_result))
        
        conn.commit()
        return analytics_id
    
    def get_zero_result_queries(self, tenant_id: str, limit: int = 100,
                                since_days: int = 30) -> List[Dict[str, Any]]:
        """Get queries that returned no results (for analytics)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        since = datetime.now() - timedelta(days=since_days)
        
        if self.is_postgres:
            cursor.execute("""
                SELECT query, COUNT(*) as count, MAX(created_at) as last_occurrence
                FROM search_analytics
                WHERE tenant_id = %s AND zero_result = TRUE AND created_at > %s
                GROUP BY query
                ORDER BY count DESC
                LIMIT %s
            """, (tenant_id, since, limit))
        else:
            cursor.execute("""
                SELECT query, COUNT(*) as count, MAX(created_at) as last_occurrence
                FROM search_analytics
                WHERE tenant_id = ? AND zero_result = 1 AND created_at > ?
                GROUP BY query
                ORDER BY count DESC
                LIMIT ?
            """, (tenant_id, since, limit))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "query": row[0],
                "count": row[1],
                "last_occurrence": row[2]
            })
        
        return results
    
    def get_search_analytics_summary(self, tenant_id: str, 
                                     since_days: int = 30) -> Dict[str, Any]:
        """Get search analytics summary for a tenant."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        since = datetime.now() - timedelta(days=since_days)
        
        if self.is_postgres:
            # Total searches
            cursor.execute("""
                SELECT COUNT(*) FROM search_analytics
                WHERE tenant_id = %s AND created_at > %s
            """, (tenant_id, since))
            total_searches = cursor.fetchone()[0]
            
            # Zero result searches
            cursor.execute("""
                SELECT COUNT(*) FROM search_analytics
                WHERE tenant_id = %s AND zero_result = TRUE AND created_at > %s
            """, (tenant_id, since))
            zero_result_searches = cursor.fetchone()[0]
            
            # Average response time
            cursor.execute("""
                SELECT AVG(response_time_ms) FROM search_analytics
                WHERE tenant_id = %s AND created_at > %s
            """, (tenant_id, since))
            avg_response_time = cursor.fetchone()[0] or 0
            
            # Popular queries
            cursor.execute("""
                SELECT query, COUNT(*) as count
                FROM search_analytics
                WHERE tenant_id = %s AND created_at > %s
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            """, (tenant_id, since))
            popular_queries = [{"query": row[0], "count": row[1]} 
                           for row in cursor.fetchall()]
        else:
            cursor.execute("""
                SELECT COUNT(*) FROM search_analytics
                WHERE tenant_id = ? AND created_at > ?
            """, (tenant_id, since))
            total_searches = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT COUNT(*) FROM search_analytics
                WHERE tenant_id = ? AND zero_result = 1 AND created_at > ?
            """, (tenant_id, since))
            zero_result_searches = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT AVG(response_time_ms) FROM search_analytics
                WHERE tenant_id = ? AND created_at > ?
            """, (tenant_id, since))
            avg_response_time = cursor.fetchone()[0] or 0
            
            cursor.execute("""
                SELECT query, COUNT(*) as count
                FROM search_analytics
                WHERE tenant_id = ? AND created_at > ?
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            """, (tenant_id, since))
            popular_queries = [{"query": row[0], "count": row[1]} 
                           for row in cursor.fetchall()]
        
        return {
            "total_searches": total_searches,
            "zero_result_searches": zero_result_searches,
            "zero_result_rate": (zero_result_searches / total_searches * 100) 
                              if total_searches > 0 else 0,
            "avg_response_time_ms": round(avg_response_time, 2),
            "popular_queries": popular_queries
        }


# Global instance for convenience
_search_history_manager: Optional[SearchHistoryManager] = None


def get_search_history_manager(db_url: str = None) -> SearchHistoryManager:
    """Get or create global search history manager instance."""
    global _search_history_manager
    if _search_history_manager is None:
        _search_history_manager = SearchHistoryManager(db_url)
    return _search_history_manager


def init_search_history_tables(db_url: str = None):
    """Initialize search history database tables."""
    manager = get_search_history_manager(db_url)
    manager.init_tables()
