#!/bin/bash

# Monitor replication lag across all nodes

PRIMARY_HOST=${PRIMARY_HOST:-postgres-primary}
REPLICA1_HOST=${REPLICA1_HOST:-postgres-replica-1}
REPLICA2_HOST=${REPLICA2_HOST:-postgres-replica-2}
POSTGRES_USER=${POSTGRES_USER:-social_media}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-changeme}
POSTGRES_DB=${POSTGRES_DB:-social_media}

# Function to get replication lag from a replica
get_replica_lag() {
    local host=$1
    local lag=$(PGPASSWORD=$POSTGRES_PASSWORD psql -h "$host" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "
        SELECT EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp()))::INTEGER 
        FROM pg_stat_activity WHERE datname = '$POSTGRES_DB';
    " 2>/dev/null || echo "NULL")
    echo "$lag"
}

# Get replication slot status from primary
get_slot_status() {
    PGPASSWORD=$POSTGRES_PASSWORD psql -h "$PRIMARY_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "
        SELECT slot_name, active, restart_lsn, confirmed_flush_lsn 
        FROM pg_replication_slots;
    " 2>/dev/null || echo "Unable to query primary"
}

# Get replication stats
get_replication_stats() {
    PGPASSWORD=$POSTGRES_PASSWORD psql -h "$PRIMARY_HOST" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "
        SELECT 
            client_addr,
            state,
            sent_lsn,
            write_lsn,
            flush_lsn,
            replay_lsn,
            write_lag,
            flush_lag,
            replay_lag
        FROM pg_stat_replication;
    " 2>/dev/null || echo "Unable to query replication stats"
}

# Log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

# Main monitoring loop
log "=== Replication Status Check ==="
log "Primary: $PRIMARY_HOST"

# Check replica 1 lag
lag1=$(get_replica_lag "$REPLICA1_HOST")
if [ "$lag1" = "NULL" ] || [ -z "$lag1" ]; then
    log "Replica 1 ($REPLICA1_HOST): Not replicating or connection failed"
else
    if [ "$lag1" -lt 1 ]; then
        log "Replica 1 ($REPLICA1_HOST): Lag < 1 second ✓"
    elif [ "$lag1" -lt 10 ]; then
        log "Replica 1 ($REPLICA1_HOST): Lag ${lag1}s (acceptable)"
    else
        log "⚠️ Replica 1 ($REPLICA1_HOST): Lag ${lag1}s (high lag detected!)"
    fi
fi

# Check replica 2 lag
lag2=$(get_replica_lag "$REPLICA2_HOST")
if [ "$lag2" = "NULL" ] || [ -z "$lag2" ]; then
    log "Replica 2 ($REPLICA2_HOST): Not replicating or connection failed"
else
    if [ "$lag2" -lt 1 ]; then
        log "Replica 2 ($REPLICA2_HOST): Lag < 1 second ✓"
    elif [ "$lag2" -lt 10 ]; then
        log "Replica 2 ($REPLICA2_HOST): Lag ${lag2}s (acceptable)"
    else
        log "⚠️ Replica 2 ($REPLICA2_HOST): Lag ${lag2}s (high lag detected!)"
    fi
fi

# Export metrics in Prometheus format for scraping
echo "# HELP postgres_replication_lag_seconds Replication lag in seconds" > /tmp/replication_metrics.prom
echo "# TYPE postgres_replication_lag_seconds gauge" >> /tmp/replication_metrics.prom
if [ "$lag1" != "NULL" ] && [ -n "$lag1" ]; then
    echo "postgres_replication_lag_seconds{replica=\"replica-1\"} $lag1" >> /tmp/replication_metrics.prom
fi
if [ "$lag2" != "NULL" ] && [ -n "$lag2" ]; then
    echo "postgres_replication_lag_seconds{replica=\"replica-2\"} $lag2" >> /tmp/replication_metrics.prom
fi

log "Replication monitoring check complete"
