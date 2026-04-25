-- Phase 3: Time-Series Partitioning for Notifications
-- Automatic monthly partitioning with automated management

-- Enable required extension
CREATE EXTENSION IF NOT EXISTS pg_partman;

-- ============================================================================
-- PARTITIONED NOTIFICATIONS TABLE
-- ============================================================================

-- Drop existing if recreating (be careful in production!)
-- DROP TABLE IF EXISTS notifications CASCADE;

-- Create partitioned table
CREATE TABLE IF NOT EXISTS notifications (
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type varchar(50) NOT NULL,  -- 'like', 'comment', 'follow', 'mention', etc.
    actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
    post_id uuid REFERENCES posts(id) ON DELETE SET NULL,
    comment_id uuid REFERENCES comments(id) ON DELETE SET NULL,
    message text,
    is_read boolean NOT NULL DEFAULT false,
    created_at timestamp with time zone NOT NULL DEFAULT now(),
    PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

-- Create initial partitions (last 3 months, current, next 3 months)
DO $$
DECLARE
    start_date date;
    end_date date;
    partition_name text;
BEGIN
    -- Create partitions for last 3 months through next 3 months
    FOR i IN -3..3 LOOP
        start_date := date_trunc('month', current_date + (i || ' months')::interval);
        end_date := start_date + interval '1 month';
        partition_name := 'notifications_' || to_char(start_date, 'YYYY_MM');
        
        -- Create partition if it doesn't exist
        IF NOT EXISTS (
            SELECT 1 FROM pg_tables 
            WHERE tablename = partition_name 
            AND schemaname = 'public'
        ) THEN
            EXECUTE format(
                'CREATE TABLE IF NOT EXISTS %I PARTITION OF notifications 
                 FOR VALUES FROM (%L) TO (%L)',
                partition_name,
                start_date,
                end_date
            );
            
            -- Add indexes to partition
            EXECUTE format(
                'CREATE INDEX IF NOT EXISTS %I ON %I (user_id, created_at DESC)',
                partition_name || '_user_created_idx',
                partition_name
            );
            
            EXECUTE format(
                'CREATE INDEX IF NOT EXISTS %I ON %I (is_read, created_at DESC) 
                 WHERE is_read = false',
                partition_name || '_unread_idx',
                partition_name
            );
            
            RAISE NOTICE 'Created partition: %', partition_name;
        END IF;
    END LOOP;
END $$;

-- ============================================================================
-- PARTITION MANAGEMENT FUNCTIONS
-- ============================================================================

-- Function to create next month's partition
CREATE OR REPLACE FUNCTION create_next_month_partition()
RETURNS void AS $$
DECLARE
    next_month date;
    partition_name text;
BEGIN
    next_month := date_trunc('month', current_date + interval '1 month');
    partition_name := 'notifications_' || to_char(next_month, 'YYYY_MM');
    
    IF NOT EXISTS (
        SELECT 1 FROM pg_tables 
        WHERE tablename = partition_name 
        AND schemaname = 'public'
    ) THEN
        EXECUTE format(
            'CREATE TABLE IF NOT EXISTS %I PARTITION OF notifications 
             FOR VALUES FROM (%L) TO (%L)',
            partition_name,
            next_month,
            next_month + interval '1 month'
        );
        
        -- Add indexes
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON %I (user_id, created_at DESC)',
            partition_name || '_user_created_idx',
            partition_name
        );
        
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON %I (is_read, created_at DESC) 
             WHERE is_read = false',
            partition_name || '_unread_idx',
            partition_name
        );
        
        RAISE NOTICE 'Created partition: %', partition_name;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Function to drop old partitions (archiving)
CREATE OR REPLACE FUNCTION archive_old_partitions(
    months_to_keep integer DEFAULT 6
)
RETURNS TABLE (
    partition_name text,
    rows_archived bigint,
    archived_at timestamp with time zone
) AS $$
DECLARE
    cutoff_date date;
    partition_record record;
    rows_count bigint;
BEGIN
    cutoff_date := date_trunc('month', current_date - (months_to_keep || ' months')::interval);
    
    FOR partition_record IN 
        SELECT tablename 
        FROM pg_tables 
        WHERE schemaname = 'public' 
        AND tablename LIKE 'notifications_%'
        AND tablename < 'notifications_' || to_char(cutoff_date, 'YYYY_MM')
    LOOP
        partition_name := partition_record.tablename;
        
        -- Get row count before archiving
        EXECUTE format('SELECT COUNT(*) FROM %I', partition_name) INTO rows_count;
        
        -- In production, you would:
        -- 1. Export to cold storage (S3, etc.)
        -- 2. Then drop the partition
        -- For now, just detach it
        
        EXECUTE format(
            'ALTER TABLE notifications DETACH PARTITION %I',
            partition_name
        );
        
        -- Archive table could be moved to separate schema
        EXECUTE format(
            'ALTER TABLE %I SET SCHEMA IF EXISTS archive',
            partition_name
        );
        
        RETURN QUERY SELECT partition_name, rows_count, now();
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- NOTIFICATION FUNCTIONS
-- ============================================================================

-- Function to create notification (ensures partition exists)
CREATE OR REPLACE FUNCTION create_notification(
    p_user_id uuid,
    p_type varchar(50),
    p_actor_id uuid DEFAULT NULL,
    p_post_id uuid DEFAULT NULL,
    p_comment_id uuid DEFAULT NULL,
    p_message text DEFAULT NULL
)
RETURNS uuid AS $$
DECLARE
    v_notification_id uuid;
BEGIN
    -- Ensure partition exists for current month
    PERFORM create_next_month_partition();
    
    INSERT INTO notifications (user_id, type, actor_id, post_id, comment_id, message)
    VALUES (p_user_id, p_type, p_actor_id, p_post_id, p_comment_id, p_message)
    RETURNING id INTO v_notification_id;
    
    RETURN v_notification_id;
END;
$$ LANGUAGE plpgsql;

-- Function to get unread notifications for user
CREATE OR REPLACE FUNCTION get_unread_notifications(
    p_user_id uuid,
    p_limit integer DEFAULT 20
)
RETURNS TABLE (
    id uuid,
    type varchar(50),
    actor_id uuid,
    actor_username varchar(50),
    post_id uuid,
    comment_id uuid,
    message text,
    created_at timestamp with time zone
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        n.id,
        n.type,
        n.actor_id,
        u.username as actor_username,
        n.post_id,
        n.comment_id,
        n.message,
        n.created_at
    FROM notifications n
    LEFT JOIN users u ON n.actor_id = u.id
    WHERE n.user_id = p_user_id
    AND n.is_read = false
    ORDER BY n.created_at DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to mark notifications as read
CREATE OR REPLACE FUNCTION mark_notifications_read(
    p_user_id uuid,
    p_notification_ids uuid[] DEFAULT NULL
)
RETURNS integer AS $$
DECLARE
    rows_updated integer;
BEGIN
    IF p_notification_ids IS NOT NULL THEN
        UPDATE notifications 
        SET is_read = true 
        WHERE user_id = p_user_id 
        AND id = ANY(p_notification_ids);
    ELSE
        -- Mark all as read
        UPDATE notifications 
        SET is_read = true 
        WHERE user_id = p_user_id 
        AND is_read = false;
    END IF;
    
    GET DIAGNOSTICS rows_updated = ROW_COUNT;
    RETURN rows_updated;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- PARTITION METRICS
-- ============================================================================

-- View for partition statistics
CREATE OR REPLACE VIEW notification_partition_stats AS
SELECT 
    child.relname as partition_name,
    pg_total_relation_size(child.oid) as total_size,
    pg_size_pretty(pg_total_relation_size(child.oid)) as total_size_pretty,
    pg_stat_user_tables.n_live_tup as row_count,
    pg_stat_user_tables.last_vacuum,
    pg_stat_user_tables.last_analyze
FROM pg_inherits
JOIN pg_class parent ON pg_inherits.inhparent = parent.oid
JOIN pg_class child ON pg_inherits.inhrelid = child.oid
LEFT JOIN pg_stat_user_tables ON pg_stat_user_tables.relid = child.oid
WHERE parent.relname = 'notifications'
ORDER BY child.relname;

-- Function to get partition statistics
CREATE OR REPLACE FUNCTION get_partition_stats()
RETURNS TABLE (
    total_partitions bigint,
    total_rows bigint,
    total_size text,
    oldest_partition text,
    newest_partition text
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(*)::bigint as total_partitions,
        COALESCE(SUM(row_count), 0)::bigint as total_rows,
        pg_size_pretty(SUM(total_size)) as total_size,
        MIN(partition_name) as oldest_partition,
        MAX(partition_name) as newest_partition
    FROM notification_partition_stats;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- AUTOMATED MAINTENANCE SCHEDULER (optional pg_partman setup)
-- ============================================================================

-- If using pg_partman for automated partition management:
/*
SELECT partman.create_parent(
    p_parent_table := 'public.notifications',
    p_control := 'created_at',
    p_type := 'native',
    p_interval := 'monthly',
    p_premake := 3,
    p_start_partition := date_trunc('month', current_date - interval '3 months')::text
);

-- Configure retention (archive partitions older than 6 months)
UPDATE partman.part_config 
SET retention = '6 months',
    retention_keep_table = false,
    retention_keep_index = false
WHERE parent_table = 'public.notifications';
*/

-- ============================================================================
-- COMMENTS
-- ============================================================================

COMMENT ON TABLE notifications IS 'Partitioned notifications table with monthly partitions';
COMMENT ON FUNCTION create_next_month_partition IS 'Creates partition for next month if it does not exist';
COMMENT ON FUNCTION archive_old_partitions IS 'Archives partitions older than specified months';
COMMENT ON VIEW notification_partition_stats IS 'Statistics for all notification partitions';
