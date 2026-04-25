"""
Database Health Check and Monitoring
Provides health check endpoints and monitoring utilities.
"""

import time
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
from enum import Enum

import psycopg2
from psycopg2.extras import RealDictCursor

from src.db.router import get_router
from src.cache.manager import get_cache

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class DBHealth:
    """Database health metrics"""
    node_name: str
    role: str
    status: HealthStatus
    response_time_ms: float
    connections_active: int
    connections_idle: int
    replication_lag_ms: Optional[float] = None
    last_error: Optional[str] = None


@dataclass
class CacheHealth:
    """Cache health metrics"""
    status: HealthStatus
    used_memory: str
    total_keys: int
    hit_rate: float
    circuit_failures: int
    response_time_ms: float


@dataclass
class SystemHealth:
    """Overall system health"""
    status: HealthStatus
    timestamp: str
    database: Dict[str, Any]
    cache: Dict[str, Any]
    version: str = "1.0.0"


class HealthChecker:
    """Performs health checks on all system components"""
    
    def __init__(self):
        self.router = get_router()
        self.cache = get_cache()
    
    def check_database(self) -> Dict[str, DBHealth]:
        """Check health of all database nodes"""
        results = {}
        
        # Check primary
        start = time.time()
        try:
            with self.router.get_connection(force_primary=True) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
                    
                    # Get connection stats
                    cur.execute("""
                        SELECT 
                            count(*) FILTER (WHERE state = 'active') as active,
                            count(*) FILTER (WHERE state = 'idle') as idle
                        FROM pg_stat_activity
                    """)
                    row = cur.fetchone()
                    active, idle = row
                    
                    results["primary"] = DBHealth(
                        node_name="primary",
                        role="primary",
                        status=HealthStatus.HEALTHY,
                        response_time_ms=(time.time() - start) * 1000,
                        connections_active=active,
                        connections_idle=idle
                    )
        except Exception as e:
            results["primary"] = DBHealth(
                node_name="primary",
                role="primary",
                status=HealthStatus.UNHEALTHY,
                response_time_ms=(time.time() - start) * 1000,
                connections_active=0,
                connections_idle=0,
                last_error=str(e)
            )
        
        # Check replicas
        for replica in self.router.replicas:
            start = time.time()
            try:
                conn = replica.connection_pool.getconn()
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1")
                        cur.fetchone()
                        
                        # Check replication lag
                        cur.execute("""
                            SELECT 
                                CASE 
                                    WHEN pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn() 
                                    THEN 0 
                                    ELSE EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) * 1000 
                                END as lag_ms
                        """)
                        lag = cur.fetchone()[0]
                        
                        # Get connection stats
                        cur.execute("""
                            SELECT 
                                count(*) FILTER (WHERE state = 'active') as active,
                                count(*) FILTER (WHERE state = 'idle') as idle
                            FROM pg_stat_activity
                        """)
                        row = cur.fetchone()
                        active, idle = row
                        
                        # Determine status based on lag
                        status = HealthStatus.HEALTHY
                        if lag and lag > 1000:  # > 1 second lag
                            status = HealthStatus.DEGRADED
                        
                        results[replica.name] = DBHealth(
                            node_name=replica.name,
                            role="replica",
                            status=status,
                            response_time_ms=(time.time() - start) * 1000,
                            connections_active=active,
                            connections_idle=idle,
                            replication_lag_ms=lag
                        )
                finally:
                    replica.connection_pool.putconn(conn)
            except Exception as e:
                results[replica.name] = DBHealth(
                    node_name=replica.name,
                    role="replica",
                    status=HealthStatus.UNHEALTHY,
                    response_time_ms=(time.time() - start) * 1000,
                    connections_active=0,
                    connections_idle=0,
                    last_error=str(e)
                )
        
        return results
    
    def check_cache(self) -> CacheHealth:
        """Check cache health"""
        start = time.time()
        
        try:
            stats = self.cache.get_stats()
            
            status = HealthStatus.HEALTHY
            if stats.get("circuit_open"):
                status = HealthStatus.UNHEALTHY
            elif stats.get("circuit_failures", 0) > 0:
                status = HealthStatus.DEGRADED
            
            return CacheHealth(
                status=status,
                used_memory=stats.get("used_memory", "N/A"),
                total_keys=stats.get("total_keys", 0),
                hit_rate=stats.get("hit_rate", 0.0),
                circuit_failures=stats.get("circuit_failures", 0),
                response_time_ms=(time.time() - start) * 1000
            )
        except Exception as e:
            return CacheHealth(
                status=HealthStatus.UNHEALTHY,
                used_memory="N/A",
                total_keys=0,
                hit_rate=0.0,
                circuit_failures=0,
                response_time_ms=(time.time() - start) * 1000
            )
    
    def get_full_health(self) -> SystemHealth:
        """Get complete system health status"""
        db_health = self.check_database()
        cache_health = self.check_cache()
        
        # Determine overall status
        all_db_healthy = all(h.status == HealthStatus.HEALTHY for h in db_health.values())
        any_unhealthy = any(h.status == HealthStatus.UNHEALTHY for h in db_health.values())
        
        overall_status = HealthStatus.HEALTHY
        if cache_health.status == HealthStatus.UNHEALTHY or any_unhealthy:
            overall_status = HealthStatus.UNHEALTHY
        elif not all_db_healthy or cache_health.status == HealthStatus.DEGRADED:
            overall_status = HealthStatus.DEGRADED
        
        return SystemHealth(
            status=overall_status,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            database={name: asdict(health) for name, health in db_health.items()},
            cache=asdict(cache_health),
            version="1.0.0"
        )
    
    def get_simple_health(self) -> Dict[str, Any]:
        """Get simplified health status for load balancers"""
        health = self.get_full_health()
        
        return {
            "status": health.status.value,
            "timestamp": health.timestamp,
            "checks": {
                "database": health.database["primary"]["status"],
                "cache": health.cache["status"]
            }
        }


def get_health_checker() -> HealthChecker:
    """Get health checker instance"""
    return HealthChecker()
