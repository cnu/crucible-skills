"""
Query Performance Monitoring Module
Phase 2: Optimization - CRU-592

Monitors slow queries and tracks performance benchmarks.
Target: No queries > 100ms in slow log
"""

import json
import logging
import time
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from functools import wraps
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)


@dataclass
class QueryMetrics:
    """Query execution metrics"""
    query_text: str
    execution_time_ms: float
    query_hash: Optional[str] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class PerformanceBenchmark:
    """Performance benchmark result"""
    test_name: str
    test_category: str
    mean_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    throughput_qps: Optional[float] = None
    test_date: datetime = None
    notes: Optional[str] = None
    
    def __post_init__(self):
        if self.test_date is None:
            self.test_date = datetime.now()


class QueryPerformanceMonitor:
    """
    Monitors query performance and logs slow queries.
    
    Features:
    - Tracks queries > 100ms
    - Records performance benchmarks
    - Provides query analysis
    """
    
    SLOW_QUERY_THRESHOLD_MS = 100  # Success criteria: No queries > 100ms
    SEARCH_QUERY_THRESHOLD_MS = 200  # Search queries target: < 200ms
    FEED_QUERY_THRESHOLD_MS = 100  # Feed queries target: < 100ms
    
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
    
    def record_slow_query(self, query_text: str, execution_time_ms: float):
        """
        Record a slow query to the database.
        
        Args:
            query_text: The SQL query that was slow
            execution_time_ms: Execution time in milliseconds
        """
        if execution_time_ms < self.SLOW_QUERY_THRESHOLD_MS:
            return  # Not slow enough to record
        
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                # Create hash of normalized query
                cur.execute(
                    """
                    INSERT INTO slow_query_log (query_hash, query_text, mean_time_ms, total_time_ms)
                    VALUES (
                        encode(digest(regexp_replace(%s, '\$\d+', '?', 'g'), 'sha256'), 'hex'),
                        %s,
                        %s,
                        %s
                    )
                    ON CONFLICT (query_hash) DO UPDATE SET
                        mean_time_ms = (slow_query_log.mean_time_ms * slow_query_log.calls + %s) / (slow_query_log.calls + 1),
                        calls = slow_query_log.calls + 1,
                        total_time_ms = slow_query_log.total_time_ms + %s,
                        last_seen = CURRENT_TIMESTAMP
                    """,
                    (query_text, query_text, execution_time_ms, execution_time_ms,
                     execution_time_ms, execution_time_ms)
                )
                conn.commit()
                
                logger.warning(f"Slow query recorded ({execution_time_ms:.2f}ms): {query_text[:100]}...")
                
        except Exception as e:
            logger.error(f"Error recording slow query: {e}")
    
    def get_slow_queries(
        self,
        min_time_ms: Optional[float] = None,
        limit: int = 50,
        since: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Get list of slow queries.
        
        Args:
            min_time_ms: Minimum mean execution time to include
            limit: Maximum number of results
            since: Only return queries seen since this datetime
            
        Returns:
            List of slow query records
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                sql = """
                    SELECT 
                        query_hash,
                        query_text,
                        mean_time_ms,
                        calls,
                        total_time_ms,
                        first_seen,
                        last_seen
                    FROM slow_query_log
                    WHERE 1=1
                """
                params = []
                
                if min_time_ms:
                    sql += " AND mean_time_ms >= %s"
                    params.append(min_time_ms)
                
                if since:
                    sql += " AND last_seen >= %s"
                    params.append(since)
                
                sql += " ORDER BY mean_time_ms DESC LIMIT %s"
                params.append(limit)
                
                cur.execute(sql, params)
                
                results = []
                for row in cur.fetchall():
                    results.append({
                        'query_hash': row['query_hash'],
                        'query_text': row['query_text'][:200] + '...' if len(row['query_text']) > 200 else row['query_text'],
                        'mean_time_ms': float(row['mean_time_ms']),
                        'calls': row['calls'],
                        'total_time_ms': float(row['total_time_ms']),
                        'first_seen': row['first_seen'].isoformat() if row['first_seen'] else None,
                        'last_seen': row['last_seen'].isoformat() if row['last_seen'] else None
                    })
                
                return results
                
        except Exception as e:
            logger.error(f"Error fetching slow queries: {e}")
            return []
    
    def record_benchmark(self, benchmark: PerformanceBenchmark) -> bool:
        """
        Record a performance benchmark result.
        
        Args:
            benchmark: PerformanceBenchmark instance
            
        Returns:
            True if recorded successfully
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO performance_benchmarks 
                        (test_name, test_category, mean_latency_ms, p95_latency_ms, 
                         p99_latency_ms, throughput_qps, test_date, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        benchmark.test_name,
                        benchmark.test_category,
                        benchmark.mean_latency_ms,
                        benchmark.p95_latency_ms,
                        benchmark.p99_latency_ms,
                        benchmark.throughput_qps,
                        benchmark.test_date,
                        benchmark.notes
                    )
                )
                conn.commit()
                
                logger.info(
                    f"Benchmark recorded: {benchmark.test_name} - "
                    f"mean={benchmark.mean_latency_ms:.2f}ms, "
                    f"p95={benchmark.p95_latency_ms:.2f}ms"
                )
                return True
                
        except Exception as e:
            logger.error(f"Error recording benchmark: {e}")
            return False
    
    def get_benchmarks(
        self,
        category: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get performance benchmarks.
        
        Args:
            category: Filter by test category
            limit: Maximum number of results
            
        Returns:
            List of benchmark records
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                sql = """
                    SELECT 
                        test_name,
                        test_category,
                        mean_latency_ms,
                        p95_latency_ms,
                        p99_latency_ms,
                        throughput_qps,
                        test_date,
                        notes
                    FROM performance_benchmarks
                    WHERE 1=1
                """
                params = []
                
                if category:
                    sql += " AND test_category = %s"
                    params.append(category)
                
                sql += " ORDER BY test_date DESC LIMIT %s"
                params.append(limit)
                
                cur.execute(sql, params)
                
                results = []
                for row in cur.fetchall():
                    results.append({
                        'test_name': row['test_name'],
                        'test_category': row['test_category'],
                        'mean_latency_ms': float(row['mean_latency_ms']),
                        'p95_latency_ms': float(row['p95_latency_ms']),
                        'p99_latency_ms': float(row['p99_latency_ms']),
                        'throughput_qps': float(row['throughput_qps']) if row['throughput_qps'] else None,
                        'test_date': row['test_date'].isoformat() if row['test_date'] else None,
                        'notes': row['notes']
                    })
                
                return results
                
        except Exception as e:
            logger.error(f"Error fetching benchmarks: {e}")
            return []
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """
        Get a summary of current performance metrics.
        
        Returns:
            Performance summary dictionary
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Count slow queries by category
                cur.execute(
                    """
                    SELECT 
                        COUNT(*) as total_slow_queries,
                        AVG(mean_time_ms) as avg_slow_time,
                        MAX(mean_time_ms) as max_slow_time
                    FROM slow_query_log
                    WHERE last_seen >= CURRENT_TIMESTAMP - INTERVAL '24 hours'
                    """
                )
                slow_stats = cur.fetchone()
                
                # Get latest benchmarks by category
                cur.execute(
                    """
                    SELECT DISTINCT ON (test_category)
                        test_category,
                        mean_latency_ms,
                        p95_latency_ms,
                        p99_latency_ms,
                        test_date
                    FROM performance_benchmarks
                    ORDER BY test_category, test_date DESC
                    """
                )
                latest_benchmarks = {}
                for row in cur.fetchall():
                    latest_benchmarks[row['test_category']] = {
                        'mean_latency_ms': float(row['mean_latency_ms']),
                        'p95_latency_ms': float(row['p95_latency_ms']),
                        'p99_latency_ms': float(row['p99_latency_ms']),
                        'test_date': row['test_date'].isoformat() if row['test_date'] else None
                    }
                
                return {
                    'slow_queries_24h': slow_stats['total_slow_queries'] or 0,
                    'avg_slow_time_ms': float(slow_stats['avg_slow_time']) if slow_stats['avg_slow_time'] else 0,
                    'max_slow_time_ms': float(slow_stats['max_slow_time']) if slow_stats['max_slow_time'] else 0,
                    'targets': {
                        'search_queries_ms': self.SEARCH_QUERY_THRESHOLD_MS,
                        'feed_queries_ms': self.FEED_QUERY_THRESHOLD_MS,
                        'general_queries_ms': self.SLOW_QUERY_THRESHOLD_MS
                    },
                    'latest_benchmarks': latest_benchmarks,
                    'success_criteria_met': (
                        (slow_stats['max_slow_time'] or 0) < self.SLOW_QUERY_THRESHOLD_MS
                    )
                }
                
        except Exception as e:
            logger.error(f"Error getting performance summary: {e}")
            return {}
    
    def clear_old_slow_queries(self, days: int = 7) -> int:
        """
        Clear slow query records older than specified days.
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of records deleted
        """
        try:
            conn = self._get_pg_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM slow_query_log
                    WHERE last_seen < CURRENT_TIMESTAMP - INTERVAL '%s days'
                    """,
                    (days,)
                )
                conn.commit()
                deleted = cur.rowcount
                
                logger.info(f"Cleared {deleted} old slow query records")
                return deleted
                
        except Exception as e:
            logger.error(f"Error clearing old slow queries: {e}")
            return 0
    
    def timed_query(self, category: str = "general"):
        """
        Decorator to automatically time and log queries.
        
        Usage:
            @monitor.timed_query("search")
            def search_users(query):
                # ... database query ...
                return results
        """
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    return result
                finally:
                    execution_time_ms = (time.time() - start_time) * 1000
                    
                    # Check against appropriate threshold
                    threshold = self.SLOW_QUERY_THRESHOLD_MS
                    if category == "search":
                        threshold = self.SEARCH_QUERY_THRESHOLD_MS
                    elif category == "feed":
                        threshold = self.FEED_QUERY_THRESHOLD_MS
                    
                    if execution_time_ms > threshold:
                        query_text = f"{func.__name__}({', '.join(map(str, args))})"
                        self.record_slow_query(query_text, execution_time_ms)
            
            return wrapper
        return decorator
    
    def close(self):
        """Close database connection"""
        if self._pg_conn and not self._pg_conn.closed:
            self._pg_conn.close()
            self._pg_conn = None


# Convenience function for quick monitoring
def timed_query(func=None, *, category: str = "general", threshold_ms: float = None):
    """
    Standalone decorator for timing queries without class instantiation.
    
    Usage:
        @timed_query(category="search")
        def search_users(query):
            # ... database query ...
            return results
    """
    actual_threshold = threshold_ms or 100
    
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                return f(*args, **kwargs)
            finally:
                execution_time_ms = (time.time() - start_time) * 1000
                if execution_time_ms > actual_threshold:
                    logger.warning(
                        f"Slow {category} query: {f.__name__} took {execution_time_ms:.2f}ms "
                        f"(threshold: {actual_threshold}ms)"
                    )
        return wrapper
    
    if func is None:
        return decorator
    return decorator(func)
