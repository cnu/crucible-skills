#!/bin/bash
set -e

# Script to set up replication user on primary
# This runs after PostgreSQL is initialized

echo "Setting up replication on primary..."

# Create replication user
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-'EOSQL'
    -- Create replication user
    CREATE USER replicator WITH REPLICATION LOGIN ENCRYPTED PASSWORD 'replpass';
    
    -- Grant necessary permissions
    GRANT CONNECT ON DATABASE social_media TO replicator;
    
    -- Create monitoring user
    CREATE USER monitoring WITH LOGIN ENCRYPTED PASSWORD 'monpass';
    GRANT CONNECT ON DATABASE social_media TO monitoring;
    GRANT pg_monitor TO monitoring;
    
    -- Create pg_stat_statements extension for query monitoring
    CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
    
    -- Create replication slot for each replica
    SELECT pg_create_physical_replication_slot('replica_1_slot', true);
    SELECT pg_create_physical_replication_slot('replica_2_slot', true);
    
    -- Verify replication setup
    SELECT slot_name, slot_type, active FROM pg_replication_slots;
EOSQL

echo "Replication user and slots created successfully"

# Create directories for logs
mkdir -p /var/log/postgresql
chown postgres:postgres /var/log/postgresql

echo "Primary setup complete"
