"""
Database configuration and initialization for social media platform.
Sets up the database router and provides convenience functions.
"""

import os
from typing import Optional
from .db_router import ReadReplicaRouter


# Database configuration from environment variables
DB_CONFIG = {
    'primary_host': os.getenv('DB_PRIMARY_HOST', 'localhost'),
    'primary_port': int(os.getenv('DB_PRIMARY_PORT', '5432')),
    'replica_hosts': os.getenv('DB_REPLICA_HOSTS', 'localhost,localhost').split(','),
    'replica_ports': [int(p) for p in os.getenv('DB_REPLICA_PORTS', '5433,5434').split(',')],
    'database': os.getenv('DB_NAME', 'social_media'),
    'user': os.getenv('DB_USER', 'social_media'),
    'password': os.getenv('DB_PASSWORD', 'changeme'),
    'min_connections': int(os.getenv('DB_MIN_CONNECTIONS', '5')),
    'max_connections': int(os.getenv('DB_MAX_CONNECTIONS', '20')),
    'max_lag_ms': int(os.getenv('DB_MAX_REPLICA_LAG_MS', '100'))
}

# Global router instance (initialized on first use)
_router: Optional[ReadReplicaRouter] = None


def get_router() -> ReadReplicaRouter:
    """Get or initialize the database router singleton."""
    global _router
    if _router is None:
        _router = ReadReplicaRouter(**DB_CONFIG)
    return _router


def close_router():
    """Close the database router and all connections."""
    global _router
    if _router:
        _router.close()
        _router = None


# SQLAlchemy-style connection string builder
def get_primary_connection_string() -> str:
    """Get connection string for primary database."""
    return (
        f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
        f"@{DB_CONFIG['primary_host']}:{DB_CONFIG['primary_port']}"
        f"/{DB_CONFIG['database']}"
    )


def get_pgbouncer_connection_string() -> str:
    """Get connection string for PgBouncer pool."""
    pgbouncer_host = os.getenv('PGBOUNCER_HOST', DB_CONFIG['primary_host'])
    pgbouncer_port = int(os.getenv('PGBOUNCER_PORT', '6432'))
    return (
        f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
        f"@{pgbouncer_host}:{pgbouncer_port}"
        f"/{DB_CONFIG['database']}"
    )


def get_replica_connection_strings() -> list:
    """Get connection strings for all replicas."""
    strings = []
    for i, host in enumerate(DB_CONFIG['replica_hosts']):
        port = DB_CONFIG['replica_ports'][i] if i < len(DB_CONFIG['replica_ports']) else 5432
        strings.append(
            f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
            f"@{host}:{port}/{DB_CONFIG['database']}"
        )
    return strings


# Redis configuration
REDIS_CONFIG = {
    'master_host': os.getenv('REDIS_MASTER_HOST', 'localhost'),
    'master_port': int(os.getenv('REDIS_MASTER_PORT', '6379')),
    'replica_hosts': os.getenv('REDIS_REPLICA_HOSTS', 'localhost,localhost').split(','),
    'replica_ports': [int(p) for p in os.getenv('REDIS_REPLICA_PORTS', '6380,6381').split(',')],
    'sentinel_hosts': os.getenv('REDIS_SENTINEL_HOSTS', 'localhost,localhost,localhost').split(','),
    'sentinel_ports': [int(p) for p in os.getenv('REDIS_SENTINEL_PORTS', '26379,26380,26381').split(',')],
    'password': os.getenv('REDIS_PASSWORD', None),
    'db': int(os.getenv('REDIS_DB', '0')),
}


def get_redis_master_url() -> str:
    """Get Redis master URL."""
    auth = f":{REDIS_CONFIG['password']}@" if REDIS_CONFIG['password'] else ""
    return f"redis://{auth}{REDIS_CONFIG['master_host']}:{REDIS_CONFIG['master_port']}/{REDIS_CONFIG['db']}"


def get_redis_sentinel_config() -> dict:
    """Get Redis Sentinel configuration for high availability."""
    return {
        'sentinels': [
            (host, port)
            for host, port in zip(
                REDIS_CONFIG['sentinel_hosts'],
                REDIS_CONFIG['sentinel_ports']
            )
        ],
        'service_name': 'social-media-master',
        'password': REDIS_CONFIG['password'],
        'db': REDIS_CONFIG['db'],
        'socket_timeout': 0.5,
        'socket_connect_timeout': 0.5,
        'retry_on_timeout': True,
    }
