#!/bin/bash
set -e

# Wait for primary to be ready
until pg_isready -h postgres-primary -p 5432; do
  echo "Waiting for primary..."
  sleep 2
done

# Clean up existing data
rm -rf $PGDATA/*

# Base backup from primary
echo "Creating base backup from primary..."
PGPASSWORD=repl_password pg_basebackup -h postgres-primary -p 5432 -U replicator -D $PGDATA -Fp -Xs -P -R -W

# Configure standby settings
cat >> $PGDATA/postgresql.auto.conf <<EOF
hot_standby = on
primary_conninfo = 'host=postgres-primary port=5432 user=replicator password=repl_password'
primary_slot_name = '${REPLICA_NAME:-replica}'
EOF

# Create replication slot signal file
touch $PGDATA/standby.signal

# Set permissions
chown -R postgres:postgres $PGDATA
chmod 700 $PGDATA

echo "Replica configured successfully"
