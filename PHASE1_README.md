# Phase 1: Database Foundation - Implementation

This directory contains the Phase 1 implementation of the Database Clustering and Indexing Strategy for the Social Media Platform.

## Overview

Phase 1 establishes the foundational database infrastructure:
- PostgreSQL primary-replica cluster with streaming replication
- Application-level read replica routing
- Core database schema with optimized indexes
- Redis caching layer
- Monitoring and alerting with Prometheus/Grafana

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Application Layer                       │
│              (Python FastAPI with DB Router)               │
└──────────────────────┬─────────────────────────────────────┘
                       │
          ┌────────────┴────────────┐
          │     DB Router           │
          │  (Read/Write Splitting) │
          └────────────┬────────────┘
                       │
        ┌──────────────┼──────────────┐
        │              │              │
   ┌────▼────┐   ┌────▼────┐   ┌────▼────┐
   │ Replica │   │ Replica │   │ Primary │
   │   1     │   │   2     │   │ (Write) │
   │  Read   │   │  Read   │   │  Read   │
   └────┬────┘   └────┬────┘   └────┬────┘
        │              │              │
        └──────────────┼──────────────┘
                       │
              ┌────────▼────────┐
              │   PgBouncer     │
              │ (Connection     │
              │    Pooling)     │
              └─────────────────┘
                       │
              ┌────────▼────────┐
              │  Redis Cluster  │
              │   (Caching)     │
              └─────────────────┘
```

## Components

### 1. Database Cluster (`docker-compose.db.yml`)

**PostgreSQL Primary**
- Port: 5432
- Handles all writes and critical reads
- WAL streaming to replicas
- PgBouncer connection pooling (port 6432)

**PostgreSQL Replicas (2 nodes)**
- Ports: 5433, 5434
- Hot standby mode
- Async streaming replication
- Read-only queries

**Redis Cluster**
- Primary: 6379 (caching)
- Replica: 6380 (read scaling)
- Counter caching and entity caching

**Monitoring Stack**
- Prometheus: 9090 (metrics collection)
- Grafana: 3000 (visualization)
- Postgres Exporter: 9187 (DB metrics)
- Redis Exporter: 9121 (cache metrics)

### 2. Database Router (`src/db/router.py`)

Features:
- Automatic read/write splitting
- Weighted random replica selection
- Circuit breaker pattern for failover
- Replication lag detection
- Health checking and automatic recovery

Usage:
```python
from src.db.router import get_router

router = get_router()

# Write operation (always goes to primary)
with router.get_cursor(force_primary=True) as cur:
    cur.execute("INSERT INTO users ...")

# Read operation (may use replica)
results = router.execute_read("SELECT * FROM users WHERE ...")
```

### 3. Cache Manager (`src/cache/manager.py`)

Features:
- Entity caching (users, posts)
- Counter caching (followers, likes, comments)
- Feed caching
- Session caching
- Rate limiting
- Circuit breaker pattern

Usage:
```python
from src.cache.manager import get_cache

cache = get_cache()

# Cache user
cache.set_user(user_id, user_data)

# Get cached user
user = cache.get_user(user_id)

# Increment counter
cache.increment_user_counter(user_id, "followers_count")
```

### 4. Core Schema (`migrations/001_core_schema.sql`)

Tables:
- `users` - User profiles with full-text search
- `posts` - Content with hashtags and engagement
- `follows` - Social graph relationships
- `likes` - Engagement tracking
- `comments` - Nested comments
- `user_counters` - Cached counters
- `post_counters` - Post engagement counters
- `user_feeds` - Materialized feeds (Phase 2)
- `notifications` - Time-series partitioned
- `user_sessions` - Authentication sessions

Indexes:
- B-tree indexes for primary lookups
- GIN indexes for full-text search
- GIN trigram indexes for fuzzy matching
- Partial indexes for filtered queries
- Composite indexes for common query patterns

### 5. Monitoring (`src/monitoring/health.py`)

Health checks for:
- Database connectivity and replication lag
- Cache availability and hit rates
- Connection pool utilization
- Circuit breaker status

## Quick Start

### 1. Start the Infrastructure

```bash
# Start all services
docker-compose -f docker-compose.db.yml up -d

# Verify services are running
docker-compose -f docker-compose.db.yml ps
```

### 2. Initialize Database

```bash
# Run migrations
docker exec -i social-media-db-primary psql -U postgres -d social_media < migrations/001_core_schema.sql
```

### 3. Configure Application

```bash
# Set environment variables
export DB_PRIMARY_HOST=localhost
export DB_PRIMARY_PORT=5432
export DB_REPLICA_HOSTS=localhost,localhost
export DB_REPLICA_PORTS=5433,5434
export DB_USER=app_user
export DB_PASSWORD=app_password
export DB_READONLY_USER=readonly_user
export DB_READONLY_PASSWORD=readonly_password
export REDIS_HOST=localhost
export REDIS_PORT=6379
```

### 4. Run Health Check

```python
from src.monitoring.health import get_health_checker

checker = get_health_checker()
health = checker.get_full_health()
print(health)
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DB_PRIMARY_HOST` | localhost | Primary PostgreSQL host |
| `DB_PRIMARY_PORT` | 5432 | Primary PostgreSQL port |
| `DB_REPLICA_HOSTS` | localhost,localhost | Comma-separated replica hosts |
| `DB_REPLICA_PORTS` | 5433,5434 | Comma-separated replica ports |
| `DB_USER` | app_user | Application database user |
| `DB_PASSWORD` | app_password | Application database password |
| `DB_READONLY_USER` | readonly_user | Read-only user for replicas |
| `DB_READONLY_PASSWORD` | readonly_password | Read-only user password |
| `REDIS_HOST` | localhost | Redis host |
| `REDIS_PORT` | 6379 | Redis port |
| `REDIS_PASSWORD` | None | Redis password (if required) |
| `CACHE_DEFAULT_TTL` | 3600 | Default cache TTL (seconds) |
| `CACHE_COUNTER_TTL` | 300 | Counter cache TTL (seconds) |
| `CACHE_FEED_TTL` | 300 | Feed cache TTL (seconds) |

## Performance Targets

| Metric | Target | Status |
|--------|--------|--------|
| Primary write latency | < 50ms | 🎯 Target |
| Replica read latency | < 20ms | 🎯 Target |
| Cache hit rate | > 90% | 🎯 Target |
| Replication lag | < 100ms | 🎯 Target |

## Monitoring

Access Grafana dashboard:
- URL: http://localhost:3000
- Default credentials: admin/admin

Pre-configured dashboards:
- PostgreSQL Overview
- Query Performance
- Replication Status
- Cache Performance
- System Health

## Testing

### Load Testing

```bash
# Install pgbench
apt-get install postgresql-contrib

# Initialize test data
pgbench -h localhost -p 5432 -U postgres -i social_media

# Run read-only test (should use replicas)
pgbench -h localhost -p 5433 -U readonly_user -S -c 10 -j 2 -T 60 social_media

# Run write test (primary only)
pgbench -h localhost -p 5432 -U app_user -c 10 -j 2 -T 60 social_media
```

### Health Check

```bash
# Check all components
curl http://localhost:8000/health

# Expected response
{
  "status": "healthy",
  "database": {
    "primary": {"status": "healthy", "response_time_ms": 5.2},
    "replica_1": {"status": "healthy", "response_time_ms": 8.1, "replication_lag_ms": 12},
    "replica_2": {"status": "healthy", "response_time_ms": 7.8, "replication_lag_ms": 15}
  },
  "cache": {
    "status": "healthy",
    "hit_rate": 0.94,
    "total_keys": 1523
  }
}
```

## Troubleshooting

### High Replication Lag

```sql
-- Check replication status on primary
SELECT 
    client_addr,
    state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    pg_size_pretty(pg_wal_lsn_diff(sent_lsn, replay_lsn)) as lag
FROM pg_stat_replication;
```

### Circuit Breaker Opened

```python
# Check circuit breaker status
from src.db.router import get_router

router = get_router()
for replica in router.replicas:
    print(f"{replica.name}: healthy={replica.is_healthy}")
```

### Cache Issues

```python
# Check cache stats
from src.cache.manager import get_cache

cache = get_cache()
print(cache.get_stats())
```

## Next Steps

Phase 2 (Optimization) will add:
- Full-text search implementation
- Counter service with write-through caching
- Feed materialization with fan-out on write
- Query performance monitoring
- Slow query optimization

## References

- [PostgreSQL Streaming Replication](https://www.postgresql.org/docs/current/streaming-replication.html)
- [PgBouncer Documentation](https://www.pgbouncer.org/)
- [Redis Persistence](https://redis.io/docs/manual/persistence/)
- [Prometheus PostgreSQL Exporter](https://github.com/prometheus-community/postgres_exporter)
