#!/bin/bash

# Deploy Social Media Platform Database Infrastructure
# This script sets up PostgreSQL primary-replica cluster, Redis cache layer, and monitoring

set -e

echo "=========================================="
echo "Social Media Platform - Database Cluster Setup"
echo "=========================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Docker and Docker Compose are installed
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker is not installed${NC}"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}Error: Docker Compose is not installed${NC}"
    exit 1
fi

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Function to check if a service is healthy
check_health() {
    local service=$1
    local max_attempts=${2:-30}
    local attempt=1
    
    echo -n "Waiting for $service to be healthy..."
    while [ $attempt -le $max_attempts ]; do
        if docker-compose -f docker-compose.yml ps "$service" 2>/dev/null | grep -q "healthy"; then
            echo -e " ${GREEN}✓${NC}"
            return 0
        fi
        echo -n "."
        sleep 2
        attempt=$((attempt + 1))
    done
    echo -e " ${RED}✗ Timeout${NC}"
    return 1
}

# Create external networks if they don't exist
echo ""
echo "Setting up Docker networks..."
docker network create db-cluster 2>/dev/null || echo "Network db-cluster already exists"
docker network create redis-cluster 2>/dev/null || echo "Network redis-cluster already exists"
docker network create monitoring 2>/dev/null || echo "Network monitoring already exists"

# Deploy PostgreSQL cluster
echo ""
echo -e "${YELLOW}Deploying PostgreSQL Primary-Replica Cluster...${NC}"
cd "$SCRIPT_DIR/postgres-cluster"

# Make scripts executable
chmod +x init-scripts/*.sh 2>/dev/null || true
chmod +x replica-entrypoint.sh 2>/dev/null || true
chmod +x monitor-replication.sh 2>/dev/null || true

# Start PostgreSQL services
docker-compose up -d postgres-primary

# Wait for primary to be ready
echo "Waiting for PostgreSQL primary to initialize..."
sleep 10

# Check if primary is healthy
if ! check_health "postgres-primary" 30; then
    echo -e "${RED}Failed to start PostgreSQL primary${NC}"
    docker-compose logs postgres-primary --tail 50
    exit 1
fi

echo -e "${GREEN}PostgreSQL primary is ready${NC}"

# Start replicas
docker-compose up -d postgres-replica-1 postgres-replica-2

# Wait for replicas to be ready
echo "Waiting for PostgreSQL replicas to initialize..."
sleep 15

# Check replicas
if check_health "postgres-replica-1" 30 && check_health "postgres-replica-2" 30; then
    echo -e "${GREEN}PostgreSQL replicas are ready${NC}"
else
    echo -e "${YELLOW}Warning: Some replicas may not be fully synchronized yet${NC}"
fi

# Start PgBouncer and monitoring
docker-compose up -d pgbouncer replication-monitor

echo -e "${GREEN}PostgreSQL cluster deployed successfully!${NC}"
echo "  - Primary: localhost:5432"
echo "  - Replica 1: localhost:5433"
echo "  - Replica 2: localhost:5434"
echo "  - PgBouncer: localhost:6432"

# Deploy Redis cluster
echo ""
echo -e "${YELLOW}Deploying Redis Cluster...${NC}"
cd "$SCRIPT_DIR/redis"

# Make config files readable
docker-compose up -d redis-master

# Wait for Redis master
if ! check_health "redis-master" 20; then
    echo -e "${RED}Failed to start Redis master${NC}"
    exit 1
fi

# Start replicas and sentinels
docker-compose up -d redis-replica-1 redis-replica-2
docker-compose up -d redis-sentinel-1 redis-sentinel-2 redis-sentinel-3
docker-compose up -d redis-exporter

echo -e "${GREEN}Redis cluster deployed successfully!${NC}"
echo "  - Master: localhost:6379"
echo "  - Replica 1: localhost:6380"
echo "  - Replica 2: localhost:6381"
echo "  - Sentinels: localhost:26379-26381"

# Deploy monitoring stack
echo ""
echo -e "${YELLOW}Deploying Monitoring Stack...${NC}"
cd "$SCRIPT_DIR/monitoring"

docker-compose up -d prometheus grafana alertmanager postgres-exporter node-exporter cadvisor

# Wait for Grafana
if check_health "grafana" 30; then
    echo -e "${GREEN}Monitoring stack deployed successfully!${NC}"
    echo "  - Prometheus: http://localhost:9090"
    echo "  - Grafana: http://localhost:3000 (admin/admin)"
    echo "  - AlertManager: http://localhost:9093"
else
    echo -e "${YELLOW}Warning: Grafana may still be starting${NC}"
fi

# Summary
echo ""
echo "=========================================="
echo -e "${GREEN}Deployment Complete!${NC}"
echo "=========================================="
echo ""
echo "Database Cluster:"
echo "  PostgreSQL Primary: localhost:5432"
echo "  PostgreSQL Replica 1: localhost:5433"
echo "  PostgreSQL Replica 2: localhost:5434"
echo "  PgBouncer Pool: localhost:6432"
echo ""
echo "Cache Layer:"
echo "  Redis Master: localhost:6379"
echo "  Redis Replicas: localhost:6380-6381"
echo "  Redis Sentinels: localhost:26379-26381"
echo ""
echo "Monitoring:"
echo "  Grafana: http://localhost:3000"
echo "  Prometheus: http://localhost:9090"
echo "  AlertManager: http://localhost:9093"
echo ""
echo "To view logs: docker-compose -f infrastructure/postgres-cluster/docker-compose.yml logs -f"
echo "To stop: ./deploy.sh --stop"
echo ""

# Print connection info for application
echo "Application Configuration:"
echo "  DB_PRIMARY_HOST=localhost"
echo "  DB_PRIMARY_PORT=5432"
echo "  DB_REPLICA_HOSTS=localhost,localhost"
echo "  DB_REPLICA_PORTS=5433,5434"
echo "  DB_NAME=social_media"
echo "  DB_USER=social_media"
echo "  DB_PASSWORD=changeme"
echo "  REDIS_MASTER_HOST=localhost"
echo "  REDIS_MASTER_PORT=6379"
echo ""
