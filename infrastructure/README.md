# Social Media Platform - Database Infrastructure

This directory contains the complete database clustering and caching infrastructure for the social media platform, supporting 1M+ users with <100ms response times.

## Architecture Overview

### PostgreSQL Cluster
- **Primary**: Read/write operations, replication source
- **2 Read Replicas**: Handle read-only queries with streaming replication
- **PgBouncer**: Connection pooling (transaction mode)
- **Replication**: Streaming WAL with <100ms lag target

### Redis Cache Layer
- **Master**: Primary cache writes
- **2 Replicas**: Read scaling for cache
- **3 Sentinels**: High availability with automatic failover

### Monitoring Stack
- **Prometheus**: Metrics collection
- **Grafana**: Visualization dashboards
- **AlertManager**: Alert routing
- **Exporters**: PostgreSQL, Redis, Node, cAdvisor

## Quick Start

### Prerequisites
- Docker Engine 20.10+
- Docker Compose 2.0+
- 8GB+ available RAM

### Deploy Everything

```bash
cd infrastructure
./deploy.sh
```

This will:
1. Create Docker networks (db-cluster, redis-cluster, monitoring)
2. Start PostgreSQL primary and wait for initialization
3. Start PostgreSQL replicas and verify replication
4. Start PgBouncer connection pooler
5. Start Redis master and replicas
6. Start Redis Sentinels for HA
7. Start monitoring stack (Prometheus, Grafana, AlertManager)

### Access Points

| Service | URL/Port | Credentials |
|---------|----------|---------------|
| PostgreSQL Primary | localhost:5432 | social_media/changeme |
| PostgreSQL Replica 1 | localhost:5433 | social_media/changeme |
| PostgreSQL Replica 2 | localhost:5434 | social_media/changeme |
| PgBouncer | localhost:6432 | social_media/changeme |
| Redis Master | localhost:6379 | (none) |
| Redis Replicas | localhost:6380-6381 | (none) |
| Grafana | http://localhost:3000 | admin/admin |
| Prometheus | http://localhost:9090 | - |
| AlertManager | http://localhost:9093 | - |

## Database Indexes

Core indexes have been created for optimal query performance:

### Users
- `username`, `email` - Login lookups
- `created_at` - Recent signups, activity

### Posts
- `(user_id, created_at DESC)` - User timelines
- `(visibility, created_at DESC)` - Public feeds
- `hashtags` GIN - Tag discovery
- `to_tsvector(content)` GIN - Full-text search

### Social Graph
- `follows` - Follower/following queries with unique constraint
- `likes` - Post engagement with unique constraint
- `comments` - Thread lookups

## Application Integration

### Python Application Router

```python
from infrastructure.app.db_router import ReadReplicaRouter

# Initialize router
router = ReadReplicaRouter(
    primary_host='localhost',
    primary_port=5432,
    replica_hosts=['localhost', 'localhost'],
    replica_ports=[5433, 5434]
)

# Read query (goes to replica)
users = router.execute_read(
    "SELECT * FROM users WHERE status = %s",
    ('active',)
)

# Write query (goes to primary)
router.execute_write(
    "INSERT INTO users (username, email) VALUES (%s, %s)",
    ('newuser', 'user@example.com')
)
```

### Environment Variables

```bash
# Database
DB_PRIMARY_HOST=localhost
DB_PRIMARY_PORT=5432
DB_REPLICA_HOSTS=localhost,localhost
DB_REPLICA_PORTS=5433,5434
DB_NAME=social_media
DB_USER=social_media
DB_PASSWORD=changeme

# Redis
REDIS_MASTER_HOST=localhost
REDIS_MASTER_PORT=6379
REDIS_SENTINEL_HOSTS=localhost,localhost,localhost
REDIS_SENTINEL_PORTS=26379,26380,26381

# PgBouncer (optional - use for connection pooling)
PGBOUNCER_HOST=localhost
PGBOUNCER_PORT=6432
```

## Monitoring

### Key Metrics

**Replication Health**
- Lag in seconds (target: <100ms)
- Replica connection status
- WAL send/receive rates

**Query Performance**
- Active connections
- Slow queries (>1s)
- pg_stat_statements stats

**Resource Usage**
- CPU, memory, disk
- Connection pool utilization
- Cache hit rates

### Alerts

| Alert | Severity | Condition |
|-------|----------|-----------|
| ReplicationLagHigh | critical | Lag > 100MB |
| ReplicationLagSeconds | warning | Lag > 100ms |
| PostgreSQLPrimaryDown | critical | Primary unreachable |
| PostgreSQLHighConnections | warning | >80% connections used |
| PostgreSQLSlowQueries | warning | Queries >1s detected |
| RedisMemoryHigh | warning | Memory >90% |
| RedisReplicationLag | warning | Replica link down |

### Dashboards

- **PostgreSQL Cluster**: Replication lag, connections, query performance
- **Redis Cluster**: Memory usage, hit rate, operations/sec

## Directory Structure

```
infrastructure/
├── deploy.sh                      # One-command deployment
├── postgres-cluster/
│   ├── docker-compose.yml         # PostgreSQL services
│   ├── postgresql.conf            # Primary configuration
│   ├── postgresql-replica.conf    # Replica configuration
│   ├── pg_hba.conf               # Access control
│   ├── init-scripts/
│   │   ├── 01-setup-replication.sh
│   │   └── 02-create-indexes.sql  # Core indexes
│   ├── replica-entrypoint.sh      # Replica init
│   └── monitor-replication.sh     # Lag monitoring
├── redis/
│   ├── docker-compose.yml         # Redis services
│   ├── redis-master.conf          # Master config
│   └── sentinel.conf              # Sentinel config
├── monitoring/
│   ├── docker-compose.yml         # Monitoring services
│   ├── prometheus.yml             # Scraping config
│   ├── alert-rules.yml            # Alert definitions
│   ├── alertmanager.yml           # Alert routing
│   ├── postgres-exporter-queries.yaml
│   └── grafana/
│       ├── provisioning/          # Auto-provisioning
│       └── dashboards/            # Dashboard JSONs
└── app/
    ├── db_router.py               # Read replica router
    └── db_config.py               # Configuration
```

## Maintenance

### Check Replication Status

```bash
# View replication lag
docker exec -it replication-monitor cat /tmp/replication_metrics.prom

# Query primary directly
psql -h localhost -p 5432 -U social_media -c "SELECT * FROM pg_stat_replication;"

# Query replica lag
psql -h localhost -p 5433 -U social_media -c "SELECT pg_last_xact_replay_timestamp();"
```

### Restart Services

```bash
# Restart PostgreSQL cluster
cd infrastructure/postgres-cluster
docker-compose restart

# Restart Redis
cd infrastructure/redis
docker-compose restart

# Restart monitoring
cd infrastructure/monitoring
docker-compose restart
```

### View Logs

```bash
# PostgreSQL primary logs
docker logs -f postgres-primary

# All cluster logs
docker-compose -f postgres-cluster/docker-compose.yml logs -f
```

## Scale Targets

This infrastructure is designed to support:
- **1M+** registered users
- **100K** DAU (Daily Active Users)
- **10M+** posts
- **100M+** engagement events
- **<100ms** feed load times
- **<50ms** write times

## Production Considerations

### Security
- Change default passwords in production
- Use TLS certificates for connections
- Restrict pg_hba.conf to specific networks
- Enable authentication for Redis

### Backup
- Set up pg_dump for logical backups
- Configure WAL archiving for PITR
- Automate backups with cron

### High Availability
- Consider Patroni for automatic failover
- Set up cross-region replication
- Use managed load balancers

## Troubleshooting

### Replica Not Catching Up
1. Check replication lag: `docker logs replication-monitor`
2. Verify network connectivity between containers
3. Check primary's `max_wal_size` and disk space

### High Connection Usage
1. Review PgBouncer stats: `psql -p 6432 pgbouncer -c "SHOW POOLS;"`
2. Check for connection leaks in application
3. Increase `max_connections` if needed

### Slow Queries
1. Check Grafana dashboard for slow query log
2. Review query plans: `EXPLAIN ANALYZE ...`
3. Verify indexes are being used

## Support

For issues or questions:
1. Check service logs: `docker-compose logs <service>`
2. Review monitoring dashboards
3. Verify resource limits (CPU/memory)
