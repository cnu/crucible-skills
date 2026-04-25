#!/bin/bash
set -e

# Entrypoint script for replica initialization
# This script performs pg_basebackup from primary to initialize the replica

REPLICA_ID=${HOSTNAME:-replica}
PRIMARY_HOST=${PRIMARY_HOST:-postgres-primary}
PRIMARY_PORT=${PRIMARY_PORT:-5432}
REPL_USER=${REPL_USER:-replicator}
REPL_PASS=${REPL_PASS:-replpass}
DATA_DIR=${PGDATA:-/var/lib/postgresql/data}

echo "Initializing replica: $REPLICA_ID"
echo "Primary host: $PRIMARY_HOST"

# Wait for primary to be ready
echo "Waiting for primary to be ready..."
until pg_isready -h "$PRIMARY_HOST" -p "$PRIMARY_PORT" -U "$REPL_USER"; do
    echo "Primary not ready yet, waiting..."
    sleep 2
done

echo "Primary is ready, starting basebackup..."

# Remove any existing data
rm -rf "$DATA_DIR"/*

# Perform base backup from primary
PGPASSWORD=$REPL_PASS pg_basebackup \
    -h "$PRIMARY_HOST" \
    -p "$PRIMARY_PORT" \
    -U "$REPL_USER" \
    -D "$DATA_DIR" \
    -Fp \
    -Xs \
    -P \
    -v \
    -R \
    -l "Initial backup for $REPLICA_ID"

echo "Basebackup complete, setting up replica config..."

# Create standby.signal to indicate this is a replica
touch "$DATA_DIR/standby.signal"

# Update postgresql.auto.conf with replication settings
cat >> "$DATA_DIR/postgresql.auto.conf" <<EOF
# Replication settings added by replica initialization
primary_conninfo = 'host=$PRIMARY_HOST port=$PRIMARY_PORT user=$REPL_USER password=$REPL_PASS'
recovery_target_timeline = 'latest'
hot_standby = on
EOF

# Create log directory
mkdir -p /var/log/postgresql
chown postgres:postgres /var/log/postgresql

echo "Replica $REPLICA_ID initialized successfully"
