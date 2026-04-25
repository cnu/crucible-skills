"""
Database Router for Primary-Replica PostgreSQL Cluster
Implements read/write splitting with automatic failover and lag detection.
"""

import os
import random
import logging
import time
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)


class DBRole(Enum):
    PRIMARY = "primary"
    REPLICA = "replica"


@dataclass
class DBNode:
    """Database node configuration"""
    name: str
    role: DBRole
    host: str
    port: int
    database: str
    user: str
    password: str
    weight: int = 1
    lag_threshold_ms: int = 500
    is_healthy: bool = True
    last_lag_ms: Optional[float] = None
    connection_pool: Optional[Any] = None


class DatabaseRouter:
    """
    Routes database queries between primary (writes) and replicas (reads).
    
    Features:
    - Automatic read replica selection with load balancing
    - Replication lag detection
    - Circuit breaker pattern for unhealthy nodes
    - Automatic failover to primary if replicas are unhealthy
    """
    
    def __init__(self):
        self.primary: Optional[DBNode] = None
        self.replicas: List[DBNode] = []
        self._circuit_breakers: Dict[str, Dict] = {}
        self._circuit_threshold = 5  # failures before opening circuit
        self._circuit_timeout = 30   # seconds before trying again
        self._health_check_interval = 10  # seconds
        self._last_health_check = 0
        
        self._init_from_env()
    
    def _init_from_env(self):
        """Initialize database nodes from environment variables"""
        # Primary node
        self.primary = DBNode(
            name="primary",
            role=DBRole.PRIMARY,
            host=os.getenv("DB_PRIMARY_HOST", "localhost"),
            port=int(os.getenv("DB_PRIMARY_PORT", "5432")),
            database=os.getenv("DB_NAME", "social_media"),
            user=os.getenv("DB_USER", "app_user"),
            password=os.getenv("DB_PASSWORD", "app_password"),
            weight=1
        )
        
        # Replica nodes
        replica_hosts = os.getenv("DB_REPLICA_HOSTS", "").split(",")
        replica_ports = os.getenv("DB_REPLICA_PORTS", "5433,5434").split(",")
        
        for i, (host, port) in enumerate(zip(replica_hosts, replica_ports)):
            if host.strip():
                self.replicas.append(DBNode(
                    name=f"replica_{i+1}",
                    role=DBRole.REPLICA,
                    host=host.strip(),
                    port=int(port.strip()),
                    database=os.getenv("DB_NAME", "social_media"),
                    user=os.getenv("DB_READONLY_USER", "readonly_user"),
                    password=os.getenv("DB_READONLY_PASSWORD", "readonly_password"),
                    weight=1
                ))
        
        # Initialize connection pools
        self._init_pools()
    
    def _init_pools(self):
        """Initialize connection pools for all nodes"""
        try:
            # Primary pool
            self.primary.connection_pool = pool.ThreadedConnectionPool(
                minconn=5,
                maxconn=20,
                host=self.primary.host,
                port=self.primary.port,
                database=self.primary.database,
                user=self.primary.user,
                password=self.primary.password
            )
            logger.info(f"Initialized connection pool for primary at {self.primary.host}:{self.primary.port}")
            
            # Replica pools
            for replica in self.replicas:
                try:
                    replica.connection_pool = pool.ThreadedConnectionPool(
                        minconn=3,
                        maxconn=15,
                        host=replica.host,
                        port=replica.port,
                        database=replica.database,
                        user=replica.user,
                        password=replica.password
                    )
                    logger.info(f"Initialized connection pool for {replica.name} at {replica.host}:{replica.port}")
                except Exception as e:
                    logger.error(f"Failed to initialize pool for {replica.name}: {e}")
                    replica.is_healthy = False
                    
        except Exception as e:
            logger.error(f"Failed to initialize primary connection pool: {e}")
            raise
    
    def _is_circuit_open(self, node_name: str) -> bool:
        """Check if circuit breaker is open for a node"""
        if node_name not in self._circuit_breakers:
            return False
        
        breaker = self._circuit_breakers[node_name]
        if breaker.get("failures", 0) >= self._circuit_threshold:
            last_failure = breaker.get("last_failure", 0)
            if time.time() - last_failure < self._circuit_timeout:
                return True
            else:
                # Circuit half-open, allow one request
                breaker["failures"] = self._circuit_threshold - 1
        
        return False
    
    def _record_failure(self, node_name: str):
        """Record a failure for circuit breaker"""
        if node_name not in self._circuit_breakers:
            self._circuit_breakers[node_name] = {"failures": 0, "last_failure": 0}
        
        self._circuit_breakers[node_name]["failures"] += 1
        self._circuit_breakers[node_name]["last_failure"] = time.time()
        
        logger.warning(f"Recorded failure for {node_name} (total: {self._circuit_breakers[node_name]['failures']})")
    
    def _record_success(self, node_name: str):
        """Reset failure count on success"""
        if node_name in self._circuit_breakers:
            self._circuit_breakers[node_name]["failures"] = 0
    
    def _check_replication_lag(self, replica: DBNode) -> Optional[float]:
        """Check replication lag for a replica node"""
        try:
            conn = replica.connection_pool.getconn()
            try:
                with conn.cursor() as cur:
                    # For physical replication, check pg_stat_wal_receiver
                    cur.execute("""
                        SELECT 
                            CASE 
                                WHEN pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn() 
                                THEN 0 
                                ELSE EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) * 1000 
                            END as lag_ms
                    """)
                    result = cur.fetchone()
                    lag_ms = result[0] if result else None
                    replica.last_lag_ms = lag_ms
                    return lag_ms
            finally:
                replica.connection_pool.putconn(conn)
        except Exception as e:
            logger.error(f"Failed to check replication lag for {replica.name}: {e}")
            return None
    
    def _health_check(self):
        """Perform health check on all nodes"""
        current_time = time.time()
        if current_time - self._last_health_check < self._health_check_interval:
            return
        
        self._last_health_check = current_time
        
        for replica in self.replicas:
            if self._is_circuit_open(replica.name):
                continue
            
            lag = self._check_replication_lag(replica)
            if lag is None:
                replica.is_healthy = False
            elif lag > replica.lag_threshold_ms:
                logger.warning(f"{replica.name} lag too high: {lag:.2f}ms")
                replica.is_healthy = False
            else:
                replica.is_healthy = True
                self._record_success(replica.name)
    
    def _select_replica(self) -> Optional[DBNode]:
        """Select a healthy replica using weighted random selection"""
        self._health_check()
        
        healthy_replicas = [
            r for r in self.replicas 
            if r.is_healthy and not self._is_circuit_open(r.name)
        ]
        
        if not healthy_replicas:
            logger.warning("No healthy replicas available, falling back to primary")
            return None
        
        # Weighted random selection
        total_weight = sum(r.weight for r in healthy_replicas)
        choice = random.uniform(0, total_weight)
        
        cumulative_weight = 0
        for replica in healthy_replicas:
            cumulative_weight += replica.weight
            if choice <= cumulative_weight:
                return replica
        
        return healthy_replicas[-1]
    
    @contextmanager
    def get_connection(self, readonly: bool = False, force_primary: bool = False):
        """
        Get a database connection from the appropriate pool.
        
        Args:
            readonly: If True, may use a replica for reads
            force_primary: If True, always use primary (for writes)
        
        Yields:
            Database connection
        """
        node = None
        
        if force_primary or not readonly:
            node = self.primary
        else:
            node = self._select_replica() or self.primary
        
        conn = None
        try:
            conn = node.connection_pool.getconn()
            yield conn
            conn.commit()
            self._record_success(node.name)
        except Exception as e:
            if conn:
                conn.rollback()
            self._record_failure(node.name)
            logger.error(f"Database error on {node.name}: {e}")
            raise
        finally:
            if conn:
                node.connection_pool.putconn(conn)
    
    @contextmanager
    def get_cursor(self, readonly: bool = False, force_primary: bool = False, cursor_factory=None):
        """Get a database cursor from the appropriate pool"""
        with self.get_connection(readonly=readonly, force_primary=force_primary) as conn:
            cursor = conn.cursor(cursor_factory=cursor_factory)
            try:
                yield cursor
            finally:
                cursor.close()
    
    def execute_write(self, query: str, params: tuple = None) -> Any:
        """Execute a write query on the primary"""
        with self.get_cursor(force_primary=True) as cur:
            cur.execute(query, params)
            return cur.fetchone() if cur.description else None
    
    def execute_read(self, query: str, params: tuple = None, use_replica: bool = True) -> List[Dict]:
        """Execute a read query, potentially on a replica"""
        with self.get_cursor(readonly=use_replica, cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()
    
    def close_all(self):
        """Close all connection pools"""
        if self.primary and self.primary.connection_pool:
            self.primary.connection_pool.closeall()
        
        for replica in self.replicas:
            if replica.connection_pool:
                replica.connection_pool.closeall()
        
        logger.info("All database connection pools closed")


# Global router instance
_router: Optional[DatabaseRouter] = None


def get_router() -> DatabaseRouter:
    """Get or create the global database router instance"""
    global _router
    if _router is None:
        _router = DatabaseRouter()
    return _router


def init_router():
    """Initialize the database router"""
    global _router
    _router = DatabaseRouter()
    logger.info("Database router initialized")


def close_router():
    """Close all database connections"""
    global _router
    if _router:
        _router.close_all()
        _router = None
