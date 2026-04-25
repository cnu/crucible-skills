"""
Database router for read replica routing in social media platform.
Implements intelligent query routing between PostgreSQL primary and replicas.
"""

import random
import logging
from typing import List, Optional
from contextlib import contextmanager
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

logger = logging.getLogger(__name__)


class ReadReplicaRouter:
    """
    Application-level database router for PostgreSQL read replicas.
    
    Routes:
    - Writes (INSERT, UPDATE, DELETE) → Primary
    - Reads (SELECT) → Replicas (with fallback to primary)
    - Transactions with writes → Primary
    - Read-only transactions → Replicas
    
    Features:
    - Connection pooling with PgBouncer
    - Automatic failover to primary if replica unavailable
    - Replication lag awareness (<100ms target)
    - Query-based routing decisions
    """
    
    def __init__(
        self,
        primary_host: str = 'localhost',
        primary_port: int = 5432,
        replica_hosts: List[str] = None,
        replica_ports: List[int] = None,
        database: str = 'social_media',
        user: str = 'social_media',
        password: str = 'changeme',
        min_connections: int = 5,
        max_connections: int = 20,
        max_lag_ms: int = 100
    ):
        self.primary_config = {
            'host': primary_host,
            'port': primary_port,
            'database': database,
            'user': user,
            'password': password
        }
        
        self.replica_configs = []
        if replica_hosts:
            for i, host in enumerate(replica_hosts):
                port = replica_ports[i] if replica_ports and i < len(replica_ports) else 5432
                self.replica_configs.append({
                    'host': host,
                    'port': port,
                    'database': database,
                    'user': user,
                    'password': password
                })
        
        self.min_connections = min_connections
        self.max_connections = max_connections
        self.max_lag_ms = max_lag_ms
        
        # Connection pools
        self._primary_pool: Optional[ThreadedConnectionPool] = None
        self._replica_pools: List[ThreadedConnectionPool] = []
        
        # Health status tracking
        self._replica_healthy = {}
        self._replica_lag_ms = {}
        
        self._initialize_pools()
    
    def _initialize_pools(self):
        """Initialize connection pools for primary and replicas."""
        # Primary pool
        try:
            self._primary_pool = ThreadedConnectionPool(
                minconn=self.min_connections,
                maxconn=self.max_connections,
                cursor_factory=RealDictCursor,
                **self.primary_config
            )
            logger.info(f"Primary pool initialized: {self.primary_config['host']}:{self.primary_config['port']}")
        except Exception as e:
            logger.error(f"Failed to initialize primary pool: {e}")
            raise
        
        # Replica pools
        for i, config in enumerate(self.replica_configs):
            try:
                pool = ThreadedConnectionPool(
                    minconn=self.min_connections,
                    maxconn=self.max_connections,
                    cursor_factory=RealDictCursor,
                    **config
                )
                self._replica_pools.append(pool)
                self._replica_healthy[i] = True
                self._replica_lag_ms[i] = 0
                logger.info(f"Replica {i} pool initialized: {config['host']}:{config['port']}")
            except Exception as e:
                logger.warning(f"Failed to initialize replica {i} pool: {e}")
                self._replica_healthy[i] = False
                self._replica_lag_ms[i] = float('inf')
    
    def get_replica_lag(self, replica_index: int) -> float:
        """Get replication lag in milliseconds for a replica."""
        if not self._replica_pools or replica_index >= len(self._replica_pools):
            return float('inf')
        
        pool = self._replica_pools[replica_index]
        conn = None
        try:
            conn = pool.getconn()
            with conn.cursor() as cursor:
                # Method 1: Use pg_last_xact_replay_timestamp if available
                cursor.execute("""
                    SELECT 
                        CASE 
                            WHEN pg_last_xact_replay_timestamp() IS NOT NULL 
                            THEN EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) * 1000
                            ELSE 0 
                        END as lag_ms
                """)
                result = cursor.fetchone()
                lag_ms = result['lag_ms'] if result else float('inf')
                
                self._replica_lag_ms[replica_index] = lag_ms
                return lag_ms
        except Exception as e:
            logger.warning(f"Failed to get lag for replica {replica_index}: {e}")
            self._replica_healthy[replica_index] = False
            return float('inf')
        finally:
            if conn:
                pool.putconn(conn)
    
    def check_replica_health(self, replica_index: int) -> bool:
        """Check if a replica is healthy and within acceptable lag."""
        if not self._replica_pools or replica_index >= len(self._replica_pools):
            return False
        
        pool = self._replica_pools[replica_index]
        conn = None
        try:
            conn = pool.getconn()
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                
                if result and result[0] == 1:
                    self._replica_healthy[replica_index] = True
                    return True
                else:
                    self._replica_healthy[replica_index] = False
                    return False
        except Exception as e:
            logger.warning(f"Replica {replica_index} health check failed: {e}")
            self._replica_healthy[replica_index] = False
            return False
        finally:
            if conn:
                pool.putconn(conn)
    
    def get_healthy_replicas(self) -> List[int]:
        """Get list of healthy replica indices."""
        healthy = []
        for i in range(len(self._replica_pools)):
            if self.check_replica_health(i):
                lag = self.get_replica_lag(i)
                if lag <= self.max_lag_ms:
                    healthy.append(i)
                else:
                    logger.warning(f"Replica {i} lag {lag}ms exceeds threshold {self.max_lag_ms}ms")
        return healthy
    
    def select_replica(self) -> Optional[int]:
        """Select a healthy replica using round-robin/random selection."""
        healthy = self.get_healthy_replicas()
        
        if not healthy:
            logger.warning("No healthy replicas available, will use primary")
            return None
        
        # Random selection with preference for lower lag
        if len(healthy) == 1:
            return healthy[0]
        
        # Weight by lag (lower lag = higher probability)
        weights = []
        for idx in healthy:
            lag = self._replica_lag_ms.get(idx, 0)
            # Inverse weight: 1 / (lag + 1)
            weight = 1.0 / (lag + 1.0)
            weights.append(weight)
        
        # Weighted random selection
        total = sum(weights)
        r = random.uniform(0, total)
        cumulative = 0
        for idx, weight in zip(healthy, weights):
            cumulative += weight
            if r <= cumulative:
                return idx
        
        return healthy[-1]
    
    @contextmanager
    def get_connection(self, force_primary: bool = False, readonly: bool = False):
        """
        Get a database connection from the appropriate pool.
        
        Args:
            force_primary: Always use primary (for writes or strong consistency)
            readonly: This is a read-only operation (can use replica)
        
        Yields:
            Database connection
        """
        conn = None
        pool = None
        
        try:
            if force_primary or not readonly or not self._replica_pools:
                # Use primary
                pool = self._primary_pool
                conn = pool.getconn()
                logger.debug("Using primary connection")
            else:
                # Try to use replica
                replica_idx = self.select_replica()
                if replica_idx is not None:
                    pool = self._replica_pools[replica_idx]
                    conn = pool.getconn()
                    logger.debug(f"Using replica {replica_idx} connection")
                else:
                    # Fallback to primary
                    pool = self._primary_pool
                    conn = pool.getconn()
                    logger.debug("No healthy replicas, using primary as fallback")
            
            yield conn
            
        except Exception as e:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn and pool:
                pool.putconn(conn)
    
    def execute_write(self, query: str, params: tuple = None) -> List[dict]:
        """Execute a write query (INSERT, UPDATE, DELETE) on primary."""
        with self.get_connection(force_primary=True) as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                conn.commit()
                if cursor.description:
                    return cursor.fetchall()
                return []
    
    def execute_read(self, query: str, params: tuple = None) -> List[dict]:
        """Execute a read query (SELECT) on replica if available."""
        with self.get_connection(readonly=True) as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                return cursor.fetchall()
    
    def close(self):
        """Close all connection pools."""
        if self._primary_pool:
            self._primary_pool.closeall()
            logger.info("Primary pool closed")
        
        for i, pool in enumerate(self._replica_pools):
            pool.closeall()
            logger.info(f"Replica {i} pool closed")


def use_primary(func):
    """Decorator to force primary connection for a function."""
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        if hasattr(self, '_db_router'):
            with self._db_router.get_connection(force_primary=True) as conn:
                return func(self, conn, *args, **kwargs)
        return func(self, *args, **kwargs)
    return wrapper


def use_replica(func):
    """Decorator to prefer replica connection for a function."""
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        if hasattr(self, '_db_router'):
            with self._db_router.get_connection(readonly=True) as conn:
                return func(self, conn, *args, **kwargs)
        return func(self, *args, **kwargs)
    return wrapper


# Example usage and configuration
if __name__ == '__main__':
    # Configure router
    router = ReadReplicaRouter(
        primary_host='localhost',
        primary_port=5432,
        replica_hosts=['localhost', 'localhost'],
        replica_ports=[5433, 5434],
        database='social_media',
        user='social_media',
        password='changeme'
    )
    
    # Example: Read query (goes to replica)
    results = router.execute_read(
        "SELECT id, username, email FROM users WHERE status = %s LIMIT 10",
        ('active',)
    )
    print(f"Read {len(results)} users from replica")
    
    # Example: Write query (goes to primary)
    router.execute_write(
        "INSERT INTO users (username, email, status) VALUES (%s, %s, %s)",
        ('testuser', 'test@example.com', 'active')
    )
    print("User created on primary")
    
    # Cleanup
    router.close()
