# DomainCal Architecture Diagram

## Overview
This document provides a complete system architecture diagram showing how DomainCal handles 10,000+ concurrent users with microservices, caching layers, and database sharding.

## System Architecture

### High-Level Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         CDN (CloudFlare)                         │
│                     Static Assets + DDoS Protection               │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Load Balancer (AWS ALB)                     │
│                     SSL Termination, Health Checks              │
└─────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   API Server 1  │ │   API Server 2  │ │   API Server N  │
│  (Node.js/PM2)  │ │  (Node.js/PM2)  │ │  (Node.js/PM2)  │
└─────────────────┘ └─────────────────┘ └─────────────────┘
          │                   │                   │
          └───────────────────┼───────────────────┘
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Redis Cluster (ElastiCache)                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │ Master Node │  │  Replica 1  │  │  Replica 2  │             │
│  │  (Writes)   │  │  (Reads)    │  │  (Reads)    │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
└─────────────────────────────────────────────────────────────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   Shard 1       │ │   Shard 2       │ │   Shard N       │
│  (Users A-M)    │ │  (Users N-Z)    │ │  (Enterprise)   │
│  ┌───────────┐  │ │  ┌───────────┐  │ │  ┌───────────┐  │
│  │PostgreSQL │  │ │  │PostgreSQL │  │ │  │PostgreSQL │  │
│  │Primary    │  │ │  │Primary    │  │ │  │Primary    │  │
│  │+ Replica  │  │ │  │+ Replica  │  │ │  │+ Replica  │  │
│  └───────────┘  │ │  └───────────┘  │ │  └───────────┘  │
└─────────────────┘ └─────────────────┘ └─────────────────┘
```

## Core Components

### 1. API Layer
- **Technology**: Node.js with Express
- **Process Management**: PM2 cluster mode
- **Instances**: 4-8 servers based on load
- **Health Checks**: /health endpoint every 30s

### 2. Caching Strategy
- **Redis Cluster**: 3-node setup with automatic failover
- **Cache Patterns**:
  - User sessions: 24h TTL
  - Domain lists: 5m TTL
  - Monitoring data: 1m TTL
  - API responses: 30s-5m based on endpoint

### 3. Database Sharding
- **Shard Key**: user_id (consistent hashing)
- **Number of Shards**: 256 virtual → 8 physical
- **Replication**: Primary + 2 read replicas per shard
- **Backup**: Daily snapshots, point-in-time recovery

### 4. Background Workers
- **Queue**: Redis-based job queue (Bull)
- **Workers**: 10-20 concurrent workers
- **Job Types**:
  - Domain monitoring checks
  - Email notifications
  - SSL certificate expiration checks
  - Data exports

## Performance Optimizations

### Database
- Connection pooling (PgBouncer): 100 connections per instance
- Read replica routing for analytics queries
- Query result caching for expensive aggregations
- Materialized views for dashboard metrics

### API Layer
- Response compression (gzip)
- Rate limiting: 100 req/min per API key
- Request/response payload size limits
- Timeout handling (30s max)

### Frontend
- Static asset CDN delivery
- GraphQL query batching
- Optimistic UI updates
- Service worker for offline access

## Monitoring & Alerting

### Metrics Collected
- Request latency (p50, p95, p99)
- Error rates by endpoint
- Database query performance
- Redis hit rates
- Background job processing times

### Alerting Thresholds
- API latency > 500ms (p95)
- Error rate > 1%
- Database connections > 80%
- Redis memory > 90%
- Worker queue depth > 1000 jobs

## Cost Optimization

### Infrastructure Spend (Monthly)
- Application servers: $800
- Database (RDS): $1,200
- Redis (ElastiCache): $200
- CDN (CloudFlare): $50
- Background workers: $400
- Monitoring (Datadog): $300
- **Total**: ~$2,950/month

### Scaling Strategies
1. **Vertical**: Bigger instances during peak
2. **Horizontal**: Auto-scaling groups (min 4, max 12)
3. **Database**: Read replica scaling
4. **Caching**: Redis cluster node addition

## Lessons Learned

### What Worked
1. Sharding by user_id prevented hot spots
2. Redis caching reduced DB load by 70%
3. Background workers kept API responsive
4. Health checks enabled quick failover

### What Didn't
1. Initial monolith was hard to scale
2. N+1 queries caused performance issues
3. Missing indexes on large tables
4. Synchronous email sending blocked requests

### Future Improvements
1. Move to microservices for domain monitoring
2. Implement GraphQL federation
3. Add real-time WebSocket notifications
4. Expand to multi-region deployment

---

*Generated for DomainCal subscribers. For questions, email: cnu@cnu.name*
