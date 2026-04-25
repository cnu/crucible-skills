-- Phase 2: Optimization - Search Indexes, Counter Caching, Feed Materialization
-- Migration: 002_optimization_phase.sql

-- ============================================================================
-- FULL-TEXT SEARCH INDEXES
-- ============================================================================

-- Users search indexes (username, display_name, bio)
CREATE INDEX IF NOT EXISTS idx_users_username_trigram ON users USING gin (username gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_users_display_name_trigram ON users USING gin (display_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_users_bio_search ON users USING gin (to_tsvector('english', coalesce(bio, '')));

-- Composite search index for users (all searchable fields)
CREATE INDEX IF NOT EXISTS idx_users_search_composite ON users USING gin (
    to_tsvector('english', 
        coalesce(username, '') || ' ' || 
        coalesce(display_name, '') || ' ' || 
        coalesce(bio, '')
    )
);

-- Posts search indexes (content + hashtags)
CREATE INDEX IF NOT EXISTS idx_posts_content_search ON posts USING gin (to_tsvector('english', content));
CREATE INDEX IF NOT EXISTS idx_posts_hashtags_trigram ON posts USING gin (hashtags gin_trgm_ops);

-- Composite search index for posts
CREATE INDEX IF NOT EXISTS idx_posts_search_composite ON posts USING gin (
    to_tsvector('english',
        content || ' ' ||
        coalesce(array_to_string(hashtags, ' '), '')
    )
);

-- Enable trigram extension if not already enabled
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- ============================================================================
-- COUNTER CACHING TABLES
-- ============================================================================

-- User counters (follower/following counts)
CREATE TABLE IF NOT EXISTS user_counters (
    user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    followers_count bigint NOT NULL DEFAULT 0,
    following_count bigint NOT NULL DEFAULT 0,
    posts_count bigint NOT NULL DEFAULT 0,
    updated_at timestamp with time zone DEFAULT now(),
    version bigint NOT NULL DEFAULT 1  -- For optimistic locking
);

-- Post counters (likes/comments counts)
CREATE TABLE IF NOT EXISTS post_counters (
    post_id uuid PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    likes_count bigint NOT NULL DEFAULT 0,
    comments_count bigint NOT NULL DEFAULT 0,
    shares_count bigint NOT NULL DEFAULT 0,
    updated_at timestamp with time zone DEFAULT now(),
    version bigint NOT NULL DEFAULT 1
);

-- Indexes for counter tables
CREATE INDEX IF NOT EXISTS idx_user_counters_updated ON user_counters(updated_at);
CREATE INDEX IF NOT EXISTS idx_post_counters_updated ON post_counters(updated_at);

-- ============================================================================
-- FEED MATERIALIZATION
-- ============================================================================

-- User feeds table (fan-out on write pattern)
CREATE TABLE IF NOT EXISTS user_feeds (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    post_id uuid NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at timestamp with time zone DEFAULT now(),
    UNIQUE(user_id, post_id)
);

-- Indexes for efficient feed queries
CREATE INDEX IF NOT EXISTS idx_user_feeds_user_created ON user_feeds(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_feeds_post ON user_feeds(post_id);
CREATE INDEX IF NOT EXISTS idx_user_feeds_author ON user_feeds(author_id);

-- Feed generation queue (for background jobs)
CREATE TABLE IF NOT EXISTS feed_generation_queue (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    post_id uuid NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status varchar(20) NOT NULL DEFAULT 'pending',  -- pending, processing, completed, failed
    created_at timestamp with time zone DEFAULT now(),
    processed_at timestamp with time zone,
    error_message text
);

CREATE INDEX IF NOT EXISTS idx_feed_queue_status_created ON feed_generation_queue(status, created_at);
CREATE INDEX IF NOT EXISTS idx_feed_queue_post ON feed_generation_queue(post_id);

-- ============================================================================
-- QUERY PERFORMANCE MONITORING
-- ============================================================================

-- Enable pg_stat_statements if not already enabled
-- Note: This requires shared_preload_libraries configuration in postgresql.conf

-- Slow query log table (for queries > 100ms)
CREATE TABLE IF NOT EXISTS slow_query_log (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    query_hash varchar(64) NOT NULL,
    query_text text NOT NULL,
    mean_time_ms double precision NOT NULL,
    calls bigint NOT NULL DEFAULT 1,
    total_time_ms double precision NOT NULL,
    first_seen timestamp with time zone DEFAULT now(),
    last_seen timestamp with time zone DEFAULT now(),
    UNIQUE(query_hash)
);

CREATE INDEX IF NOT EXISTS idx_slow_queries_mean_time ON slow_query_log(mean_time_ms DESC);
CREATE INDEX IF NOT EXISTS idx_slow_queries_last_seen ON slow_query_log(last_seen DESC);

-- ============================================================================
-- FUNCTIONS FOR COUNTER MANAGEMENT
-- ============================================================================

-- Function to increment user counter
CREATE OR REPLACE FUNCTION increment_user_counter(
    p_user_id uuid,
    p_counter_type varchar(20),
    p_increment bigint DEFAULT 1
) RETURNS void AS $$
BEGIN
    INSERT INTO user_counters (user_id, followers_count, following_count, posts_count, version)
    VALUES (
        p_user_id,
        CASE WHEN p_counter_type = 'followers' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'following' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'posts' THEN p_increment ELSE 0 END,
        1
    )
    ON CONFLICT (user_id) DO UPDATE SET
        followers_count = CASE 
            WHEN p_counter_type = 'followers' 
            THEN user_counters.followers_count + p_increment 
            ELSE user_counters.followers_count 
        END,
        following_count = CASE 
            WHEN p_counter_type = 'following' 
            THEN user_counters.following_count + p_increment 
            ELSE user_counters.following_count 
        END,
        posts_count = CASE 
            WHEN p_counter_type = 'posts' 
            THEN user_counters.posts_count + p_increment 
            ELSE user_counters.posts_count 
        END,
        updated_at = now(),
        version = user_counters.version + 1;
END;
$$ LANGUAGE plpgsql;

-- Function to increment post counter
CREATE OR REPLACE FUNCTION increment_post_counter(
    p_post_id uuid,
    p_counter_type varchar(20),
    p_increment bigint DEFAULT 1
) RETURNS void AS $$
BEGIN
    INSERT INTO post_counters (post_id, likes_count, comments_count, shares_count, version)
    VALUES (
        p_post_id,
        CASE WHEN p_counter_type = 'likes' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'comments' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'shares' THEN p_increment ELSE 0 END,
        1
    )
    ON CONFLICT (post_id) DO UPDATE SET
        likes_count = CASE 
            WHEN p_counter_type = 'likes' 
            THEN post_counters.likes_count + p_increment 
            ELSE post_counters.likes_count 
        END,
        comments_count = CASE 
            WHEN p_counter_type = 'comments' 
            THEN post_counters.comments_count + p_increment 
            ELSE post_counters.comments_count 
        END,
        shares_count = CASE 
            WHEN p_counter_type = 'shares' 
            THEN post_counters.shares_count + p_increment 
            ELSE post_counters.shares_count 
        END,
        updated_at = now(),
        version = post_counters.version + 1;
END;
$$ LANGUAGE plpgsql;

-- Function to add post to user feeds (fan-out on write)
CREATE OR REPLACE FUNCTION add_post_to_feeds(
    p_post_id uuid,
    p_author_id uuid
) RETURNS void AS $$
DECLARE
    v_follower_id uuid;
BEGIN
    -- Add to author's own feed
    INSERT INTO user_feeds (user_id, post_id, author_id)
    VALUES (p_author_id, p_post_id, p_author_id)
    ON CONFLICT (user_id, post_id) DO NOTHING;
    
    -- Add to all followers' feeds
    FOR v_follower_id IN 
        SELECT follower_id FROM follows WHERE followed_id = p_author_id
    LOOP
        INSERT INTO user_feeds (user_id, post_id, author_id)
        VALUES (v_follower_id, p_post_id, p_author_id)
        ON CONFLICT (user_id, post_id) DO NOTHING;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

-- Function to search users with trigram similarity
CREATE OR REPLACE FUNCTION search_users(
    p_query text,
    p_limit integer DEFAULT 20
) RETURNS TABLE (
    id uuid,
    username varchar(50),
    display_name varchar(100),
    bio text,
    similarity real
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        u.id,
        u.username,
        u.display_name,
        u.bio,
        GREATEST(
            similarity(u.username, p_query),
            similarity(u.display_name, p_query),
            similarity(COALESCE(u.bio, ''), p_query)
        ) as similarity
    FROM users u
    WHERE 
        u.username % p_query
        OR u.display_name % p_query
        OR u.bio % p_query
        OR to_tsvector('english', COALESCE(u.bio, '')) @@ plainto_tsquery('english', p_query)
    ORDER BY similarity DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to search posts
CREATE OR REPLACE FUNCTION search_posts(
    p_query text,
    p_limit integer DEFAULT 20
) RETURNS TABLE (
    id uuid,
    content text,
    hashtags varchar(50)[],
    user_id uuid,
    created_at timestamp with time zone,
    rank real
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        p.id,
        p.content,
        p.hashtags,
        p.user_id,
        p.created_at,
        ts_rank(
            to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')),
            plainto_tsquery('english', p_query)
        ) as rank
    FROM posts p
    WHERE 
        to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')) 
        @@ plainto_tsquery('english', p_query)
    ORDER BY rank DESC, p.created_at DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- TRIGGERS FOR AUTOMATIC FEED GENERATION
-- ============================================================================

-- Trigger to queue post for feed generation
CREATE OR REPLACE FUNCTION queue_feed_generation()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO feed_generation_queue (post_id, author_id, status)
    VALUES (NEW.id, NEW.user_id, 'pending')
    ON CONFLICT (post_id) DO UPDATE SET
        status = 'pending',
        created_at = now(),
        processed_at = NULL,
        error_message = NULL;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_queue_feed_generation ON posts;
CREATE TRIGGER trigger_queue_feed_generation
    AFTER INSERT ON posts
    FOR EACH ROW
    EXECUTE FUNCTION queue_feed_generation();

-- ============================================================================
-- PERFORMANCE BENCHMARK TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS performance_benchmarks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    test_name varchar(100) NOT NULL,
    test_category varchar(50) NOT NULL,  -- search, counter, feed, query
    mean_latency_ms double precision NOT NULL,
    p95_latency_ms double precision NOT NULL,
    p99_latency_ms double precision NOT NULL,
    throughput_qps double precision,
    test_date timestamp with time zone DEFAULT now(),
    notes text
);

CREATE INDEX IF NOT EXISTS idx_benchmarks_category ON performance_benchmarks(test_category, test_date DESC);

-- ============================================================================
-- MIGRATION COMPLETE
-- ============================================================================

COMMENT ON TABLE user_counters IS 'Cached counter values for users (write-through pattern with Redis)';
COMMENT ON TABLE post_counters IS 'Cached counter values for posts (write-through pattern with Redis)';
COMMENT ON TABLE user_feeds IS 'Materialized user feeds (fan-out on write pattern)';
COMMENT ON TABLE feed_generation_queue IS 'Background job queue for feed generation';
