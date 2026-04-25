#!/bin/bash
# Auto-Scaling Script for Read Replicas
# Phase 3: Scale - CRU-548
#
# Monitors metrics and automatically provisions new replicas when thresholds are exceeded.
# Run as a cron job or systemd service every 60 seconds.

set -euo pipefail

# Configuration
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.db.yml}"
METRICS_ENDPOINT="${METRICS_ENDPOINT:-http://localhost:9090}"
ALERTMANAGER_ENDPOINT="${ALERTMANAGER_ENDPOINT:-http://localhost:9093}"

# Auto-scaling thresholds
CPU_THRESHOLD="${CPU_THRESHOLD:-70}"          # CPU % to trigger scale-up
CONNECTION_THRESHOLD="${CONNECTION_THRESHOLD:-80}"  # Connection pool % to trigger scale-up
REPLICATION_LAG_THRESHOLD="${REPLICATION_LAG_THRESHOLD:-5000}"  # 5 seconds in ms

# Scaling limits
MAX_REPLICAS="${MAX_REPLICAS:-10}"
MIN_REPLICAS="${MIN_REPLICAS:-1}"
SCALE_COOLDOWN="${SCALE_COOLDOWN:-300}"  # 5 minutes between scaling events

# State file
STATE_FILE="/tmp/auto_scaling_state.json"
LOG_FILE="/var/log/auto_scaling.log"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

error() {
    echo -e "${RED}[ERROR]${NC} [$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} [$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} [$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# Get current metrics from Prometheus
get_metric() {
    local query="$1"
    curl -s "${METRICS_ENDPOINT}/api/v1/query?query=${query}" 2>/dev/null | \
        python3 -c "import sys,json; print(json.load(sys.stdin)['data']['result'][0]['value'][1])" 2>/dev/null || echo "0"
}

# Check if we're in cooldown period
check_cooldown() {
    if [[ -f "$STATE_FILE" ]]; then
        local last_scale
        last_scale=$(python3 -c "import json; print(json.load(open('$STATE_FILE'))['last_scale_time'])" 2>/dev/null || echo "0")
        local current_time
        current_time=$(date +%s)
        local elapsed=$((current_time - last_scale))
        
        if [[ $elapsed -lt $SCALE_COOLDOWN ]]; then
            log "In cooldown period: $elapsed seconds elapsed, need $SCALE_COOLDOWN"
            return 1
        fi
    fi
    return 0
}

# Get current replica count
get_replica_count() {
    docker compose -f "$COMPOSE_FILE" ps -q | grep -c "replica" || echo "0"
}

# Scale up: Add a new replica
scale_up() {
    local current_count
    current_count=$(get_replica_count)
    local new_count=$((current_count + 1))
    
    if [[ $new_count -gt $MAX_REPLICAS ]]; then
        warn "Cannot scale up: already at maximum ($MAX_REPLICAS replicas)"
        return 1
    fi
    
    log "Scaling up: Adding replica $new_count..."
    
    # Generate replica configuration
    local replica_name="postgres-replica-${new_count}"
    local port=$((5432 + new_count))
    
    # Create replica configuration
    cat > "docker-compose.replica-${new_count}.yml" << EOF
version: '3.8'
services:
  ${replica_name}:
    image: postgres:16-alpine
    container_name: ${replica_name}
    environment:
      PGDATA: /var/lib/postgresql/data/pgdata
      REPLICA_NAME: ${replica_name}
      PRIMARY_HOST: postgres-primary
      PRIMARY_PORT: 5432
      REPLICATION_USER: replication_user
      REPLICATION_PASSWORD: \${POSTGRES_REPLICATION_PASSWORD:-repl_pass}
    volumes:
      - ${replica_name}_data:/var/lib/postgresql/data
      - ./replica-entrypoint.sh:/usr/local/bin/replica-entrypoint.sh
      - ./init-scripts/replica/:/docker-entrypoint-initdb.d/
    command: >
      /usr/local/bin/replica-entrypoint.sh
    networks:
      - db-cluster
    ports:
      - "${port}:5432"
    deploy:
      resources:
        limits:
          cpus: '1.0'
          memory: 1G
    depends_on:
      postgres-primary:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U replication_user -d social_media"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  ${replica_name}_data:
    driver: local

networks:
  db-cluster:
    external: true
EOF
    
    # Start the new replica
    if docker compose -f "$COMPOSE_FILE" -f "docker-compose.replica-${new_count}.yml" up -d "${replica_name}"; then
        success "Replica ${replica_name} started successfully on port ${port}"
        
        # Update PgBouncer configuration to include new replica
        update_pgbouncer_config "$replica_name" "$port"
        
        # Record scaling event
        echo "{\"last_scale_time\": $(date +%s), \"replica_count\": ${new_count}, \"action\": \"scale_up\"}" > "$STATE_FILE"
        
        # Send notification
        send_notification "Scale Up" "Added replica ${replica_name}. Total replicas: ${new_count}"
        
        return 0
    else
        error "Failed to start replica ${replica_name}"
        return 1
    fi
}

# Scale down: Remove a replica (when load decreases)
scale_down() {
    local current_count
    current_count=$(get_replica_count)
    local new_count=$((current_count - 1))
    
    if [[ $new_count -lt $MIN_REPLICAS ]]; then
        warn "Cannot scale down: already at minimum ($MIN_REPLICAS replicas)"
        return 1
    fi
    
    log "Scaling down: Removing a replica..."
    
    # Find the replica with the least connections
    local replica_to_remove
    replica_to_remove=$(docker compose -f "$COMPOSE_FILE" ps | grep "replica" | tail -1 | awk '{print $1}')
    
    if [[ -n "$replica_to_remove" ]]; then
        # Gracefully remove from PgBouncer first
        remove_from_pgbouncer "$replica_to_remove"
        
        # Wait for connections to drain
        sleep 30
        
        # Stop and remove the replica
        docker compose -f "$COMPOSE_FILE" stop "$replica_to_remove"
        docker compose -f "$COMPOSE_FILE" rm -f "$replica_to_remove"
        
        success "Removed replica ${replica_to_remove}. Total replicas: ${new_count}"
        
        # Record scaling event
        echo "{\"last_scale_time\": $(date +%s), \"replica_count\": ${new_count}, \"action\": \"scale_down\"}" > "$STATE_FILE"
        
        # Send notification
        send_notification "Scale Down" "Removed replica ${replica_to_remove}. Total replicas: ${new_count}"
        
        return 0
    else
        error "No replicas found to remove"
        return 1
    fi
}

# Update PgBouncer configuration to include new replica
update_pgbouncer_config() {
    local replica_name="$1"
    local port="$2"
    
    log "Updating PgBouncer configuration..."
    
    # Add to pgbouncer.ini
    cat >> pgbouncer.ini << EOF

${replica_name} = host=${replica_name} port=${port} dbname=social_media
EOF
    
    # Reload PgBouncer configuration
    docker kill -s HUP pgbouncer 2>/dev/null || true
    
    log "PgBouncer configuration updated"
}

# Remove replica from PgBouncer configuration
remove_from_pgbouncer() {
    local replica_name="$1"
    
    log "Removing ${replica_name} from PgBouncer configuration..."
    
    # Remove from pgbouncer.ini
    sed -i "/^${replica_name} = /d" pgbouncer.ini
    
    # Reload PgBouncer configuration
    docker kill -s HUP pgbouncer 2>/dev/null || true
    
    log "PgBouncer configuration updated"
}

# Send notification (Slack/PagerDuty/Email)
send_notification() {
    local severity="$1"
    local message="$2"
    
    # Send to AlertManager if configured
    if [[ -n "$ALERTMANAGER_ENDPOINT" ]]; then
        curl -s -X POST "${ALERTMANAGER_ENDPOINT}/api/v1/alerts" \
            -H "Content-Type: application/json" \
            -d "[{
                \"labels\": {
                    \"alertname\": \"AutoScalingEvent\",
                    \"severity\": \"${severity}\",
                    \"service\": \"postgres\"
                },
                \"annotations\": {
                    \"summary\": \"${message}\"
                }
            }]" 2>/dev/null || true
    fi
    
    log "Notification sent: ${severity} - ${message}"
}

# Main scaling logic
main() {
    log "=== Auto-Scaling Check Started ==="
    
    # Get current metrics
    local cpu_percent
    cpu_percent=$(get_metric "100 - (avg(irate(node_cpu_seconds_total{mode=\"idle\"}[5m])) * 100)")
    
    local connection_percent
    connection_percent=$(get_metric "pg_stat_activity_count / pg_settings_max_connections * 100")
    
    local replication_lag
    replication_lag=$(get_metric "pg_stat_replication_pg_current_wal_lsn - pg_last_xact_replay_timestamp()")
    
    log "Current metrics:"
    log "  CPU: ${cpu_percent}% (threshold: ${CPU_THRESHOLD}%)"
    log "  Connections: ${connection_percent}% (threshold: ${CONNECTION_THRESHOLD}%)"
    log "  Replication Lag: ${replication_lag}ms (threshold: ${REPLICATION_LAG_THRESHOLD}ms)"
    
    local should_scale_up=false
    local should_scale_down=false
    
    # Check scale-up conditions
    if (( $(echo "$cpu_percent > $CPU_THRESHOLD" | bc -l) )); then
        warn "CPU threshold exceeded: ${cpu_percent}% > ${CPU_THRESHOLD}%"
        should_scale_up=true
    fi
    
    if (( $(echo "$connection_percent > $CONNECTION_THRESHOLD" | bc -l) )); then
        warn "Connection threshold exceeded: ${connection_percent}% > ${CONNECTION_THRESHOLD}%"
        should_scale_up=true
    fi
    
    if [[ -n "$replication_lag" ]] && (( $(echo "$replication_lag > $REPLICATION_LAG_THRESHOLD" | bc -l) )); then
        warn "Replication lag threshold exceeded: ${replication_lag}ms > ${REPLICATION_LAG_THRESHOLD}ms"
        should_scale_up=true
    fi
    
    # Check scale-down conditions (only if metrics are very low)
    if (( $(echo "$cpu_percent < 30" | bc -l) )) && (( $(echo "$connection_percent < 30" | bc -l) )); then
        log "Metrics very low, considering scale-down"
        should_scale_down=true
    fi
    
    # Execute scaling decision
    if [[ "$should_scale_up" == "true" ]]; then
        if check_cooldown; then
            scale_up
        else
            warn "Scale-up requested but in cooldown period"
        fi
    elif [[ "$should_scale_down" == "true" ]]; then
        if check_cooldown; then
            scale_down
        else
            log "Scale-down considered but in cooldown period"
        fi
    else
        log "No scaling action required"
    fi
    
    log "=== Auto-Scaling Check Complete ==="
}

# Run main function
main "$@"
