-- Phase 2: Optimization - Search Indexes, Counter Caching, Feed Materialization
-- Migration: 002_optimization_phase.sql

-- ============================================================================
-- FULL-TEXT SEARCH INDEXES (already mostly in 001, adding trigram improvements)
-- ============================================================================

-- Trigram indexes for fuzzy matching (Phase 2 addition)
CREATE INDEX IF NOT EXISTS idx_users_username_trgm ON users USING gin(username gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_users_display_name_trgm ON users USING gin(display_name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_users_bio_trgm ON users USING gin(bio gin_trgm_ops);

-- Posts trigram indexes for content fuzzy search
CREATE INDEX IF NOT EXISTS idx_posts_content_trgm ON posts USING gin(content gin_trgm_ops);

-- ============================================================================
-- COUNTER CACHING IMPLEMENTATION
-- ============================================================================

-- Counter tables already exist in 001_core_schema.sql
-- Ensure proper indexes for counter lookups
CREATE INDEX IF NOT EXISTS idx_user_counters_user_id ON user_counters(user_id);
CREATE INDEX IF NOT EXISTS idx_user_counters_followers_count ON user_counters(followers_count DESC);
CREATE INDEX IF NOT EXISTS idx_user_counters_following_count ON user_counters(following_count DESC);
CREATE INDEX IF NOT EXISTS idx_user_counters_posts_count ON user_counters(posts_count DESC);
CREATE INDEX IF NOT EXISTS idx_user_counters_likes_received ON user_counters(likes_received_count DESC);

CREATE INDEX IF NOT EXISTS idx_post_counters_post_id ON post_counters(post_id);
CREATE INDEX IF NOT EXISTS idx_post_counters_likes ON post_counters(likes_count DESC);
CREATE INDEX IF NOT EXISTS idx_post_counters_comments ON post_counters(comments_count DESC);

-- ============================================================================
-- FUNCTIONS FOR COUNTER MANAGEMENT (Write-Through Pattern)
-- ============================================================================

-- Function to increment user counter (upsert pattern)
CREATE OR REPLACE FUNCTION increment_user_counter(
    p_user_id BIGINT,
    p_counter_type VARCHAR(20),
    p_increment INTEGER DEFAULT 1
) RETURNS void AS $$
BEGIN
    INSERT INTO user_counters (user_id, followers_count, following_count, posts_count, likes_received_count, updated_at)
    VALUES (
        p_user_id,
        CASE WHEN p_counter_type = 'followers' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'following' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'posts' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'likes_received' THEN p_increment ELSE 0 END,
        CURRENT_TIMESTAMP
    )
    ON CONFLICT (user_id) DO UPDATE SET
        followers_count = CASE 
            WHEN p_counter_type = 'followers' THEN user_counters.followers_count + p_increment
            ELSE user_counters.followers_count 
        END,
        following_count = CASE 
            WHEN p_counter_type = 'following' THEN user_counters.following_count + p_increment
            ELSE user_counters.following_count 
        END,
        posts_count = CASE 
            WHEN p_counter_type = 'posts' THEN user_counters.posts_count + p_increment
            ELSE user_counters.posts_count 
        END,
        likes_received_count = CASE 
            WHEN p_counter_type = 'likes_received' THEN user_counters.likes_received_count + p_increment
            ELSE user_counters.likes_received_count 
        END,
        updated_at = CURRENT_TIMESTAMP;
END;
$$ LANGUAGE plpgsql;

-- Function to decrement user counter
CREATE OR REPLACE FUNCTION decrement_user_counter(
    p_user_id BIGINT,
    p_counter_type VARCHAR(20),
    p_decrement INTEGER DEFAULT 1
) RETURNS void AS $$
BEGIN
    PERFORM increment_user_counter(p_user_id, p_counter_type, -p_decrement);
END;
$$ LANGUAGE plpgsql;

-- Function to increment post counter (upsert pattern)
CREATE OR REPLACE FUNCTION increment_post_counter(
    p_post_id BIGINT,
    p_counter_type VARCHAR(20),
    p_increment INTEGER DEFAULT 1
) RETURNS void AS $$
BEGIN
    INSERT INTO post_counters (post_id, likes_count, comments_count, reposts_count, views_count, updated_at)
    VALUES (
        p_post_id,
        CASE WHEN p_counter_type = 'likes' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'comments' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'reposts' THEN p_increment ELSE 0 END,
        CASE WHEN p_counter_type = 'views' THEN p_increment ELSE 0 END,
        CURRENT_TIMESTAMP
    )
    ON CONFLICT (post_id) DO UPDATE SET
        likes_count = CASE 
            WHEN p_counter_type = 'likes' THEN post_counters.likes_count + p_increment
            ELSE post_counters.likes_count 
        END,
        comments_count = CASE 
            WHEN p_counter_type = 'comments' THEN post_counters.comments_count + p_increment
            ELSE post_counters.comments_count 
        END,
        reposts_count = CASE 
            WHEN p_counter_type = 'reposts' THEN post_counters.reposts_count + p_increment
            ELSE post_counters.reposts_count 
        END,
        views_count = CASE 
            WHEN p_counter_type = 'views' THEN post_counters.views_count + p_increment
            ELSE post_counters.views_count 
        END,
        updated_at = CURRENT_TIMESTAMP;
END;
$$ LANGUAGE plpgsql;

-- Function to decrement post counter
CREATE OR REPLACE FUNCTION decrement_post_counter(
    p_post_id BIGINT,
    p_counter_type VARCHAR(20),
    p_decrement INTEGER DEFAULT 1
) RETURNS void AS $$
BEGIN
    PERFORM increment_post_counter(p_post_id, p_counter_type, -p_decrement);
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- TRIGGERS FOR AUTOMATIC COUNTER UPDATES
-- ============================================================================

-- Trigger function to update counters when a follow is created
CREATE OR REPLACE FUNCTION update_counters_on_follow()
RETURNS TRIGGER AS $$
BEGIN
    -- Increment following count for the follower
    PERFORM increment_user_counter(NEW.follower_id, 'following', 1);
    -- Increment followers count for the followed user
    PERFORM increment_user_counter(NEW.followed_id, 'followers', 1);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_follow ON follows;
CREATE TRIGGER trigger_update_counters_on_follow
    AFTER INSERT ON follows
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_follow();

-- Trigger function to update counters when a follow is deleted
CREATE OR REPLACE FUNCTION update_counters_on_unfollow()
RETURNS TRIGGER AS $$
BEGIN
    -- Decrement following count for the follower
    PERFORM decrement_user_counter(OLD.follower_id, 'following', 1);
    -- Decrement followers count for the followed user
    PERFORM decrement_user_counter(OLD.followed_id, 'followers', 1);
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_unfollow ON follows;
CREATE TRIGGER trigger_update_counters_on_unfollow
    AFTER DELETE ON follows
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_unfollow();

-- Trigger function to update counters when a post is created
CREATE OR REPLACE FUNCTION update_counters_on_post_create()
RETURNS TRIGGER AS $$
BEGIN
    -- Increment posts count for the user
    PERFORM increment_user_counter(NEW.user_id, 'posts', 1);
    -- Initialize post counter entry
    INSERT INTO post_counters (post_id, likes_count, comments_count, reposts_count, views_count)
    VALUES (NEW.id, 0, 0, 0, 0)
    ON CONFLICT (post_id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_post_create ON posts;
CREATE TRIGGER trigger_update_counters_on_post_create
    AFTER INSERT ON posts
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_post_create();

-- Trigger function to update counters when a post is deleted
CREATE OR REPLACE FUNCTION update_counters_on_post_delete()
RETURNS TRIGGER AS $$
BEGIN
    -- Decrement posts count for the user
    PERFORM decrement_user_counter(OLD.user_id, 'posts', 1);
    -- Delete post counter entry
    DELETE FROM post_counters WHERE post_id = OLD.id;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_post_delete ON posts;
CREATE TRIGGER trigger_update_counters_on_post_delete
    AFTER DELETE ON posts
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_post_delete();

-- Trigger function to update counters when a like is created
CREATE OR REPLACE FUNCTION update_counters_on_like()
RETURNS TRIGGER AS $$
DECLARE
    v_post_user_id BIGINT;
BEGIN
    -- Get the post author
    SELECT user_id INTO v_post_user_id FROM posts WHERE id = NEW.post_id;
    
    -- Increment likes count on post
    PERFORM increment_post_counter(NEW.post_id, 'likes', 1);
    -- Increment likes_received count on user
    PERFORM increment_user_counter(v_post_user_id, 'likes_received', 1);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_like ON likes;
CREATE TRIGGER trigger_update_counters_on_like
    AFTER INSERT ON likes
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_like();

-- Trigger function to update counters when a like is deleted
CREATE OR REPLACE FUNCTION update_counters_on_unlike()
RETURNS TRIGGER AS $$
DECLARE
    v_post_user_id BIGINT;
BEGIN
    -- Get the post author
    SELECT user_id INTO v_post_user_id FROM posts WHERE id = OLD.post_id;
    
    -- Decrement likes count on post
    PERFORM increment_post_counter(OLD.post_id, 'likes', -1);
    -- Decrement likes_received count on user
    PERFORM increment_user_counter(v_post_user_id, 'likes_received', -1);
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_unlike ON likes;
CREATE TRIGGER trigger_update_counters_on_unlike
    AFTER DELETE ON likes
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_unlike();

-- Trigger function to update counters when a comment is created
CREATE OR REPLACE FUNCTION update_counters_on_comment()
RETURNS TRIGGER AS $$
BEGIN
    -- Increment comments count on post
    PERFORM increment_post_counter(NEW.post_id, 'comments', 1);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_comment ON comments;
CREATE TRIGGER trigger_update_counters_on_comment
    AFTER INSERT ON comments
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_comment();

-- Trigger function to update counters when a comment is deleted
CREATE OR REPLACE FUNCTION update_counters_on_comment_delete()
RETURNS TRIGGER AS $$
BEGIN
    -- Decrement comments count on post
    PERFORM increment_post_counter(OLD.post_id, 'comments', -1);
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_counters_on_comment_delete ON comments;
CREATE TRIGGER trigger_update_counters_on_comment_delete
    AFTER DELETE ON comments
    FOR EACH ROW
    EXECUTE FUNCTION update_counters_on_comment_delete();

-- ============================================================================
-- FEED MATERIALIZATION (Fan-out on Write Pattern)
-- ============================================================================

-- User feeds table already exists in 001_core_schema.sql
-- Add score-based ranking index for optimized feed queries
CREATE INDEX IF NOT EXISTS idx_user_feeds_score_created ON user_feeds(score DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_feeds_type_score ON user_feeds(user_id, feed_type, score DESC);

-- Feed generation queue for background processing
CREATE TABLE IF NOT EXISTS feed_generation_queue (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    author_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',  -- pending, processing, completed, failed
    priority INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    UNIQUE(post_id)
);

CREATE INDEX IF NOT EXISTS idx_feed_queue_status_priority ON feed_generation_queue(status, priority DESC, created_at);
CREATE INDEX IF NOT EXISTS idx_feed_queue_post ON feed_generation_queue(post_id);

-- Function to calculate engagement score for ranking
CREATE OR REPLACE FUNCTION calculate_engagement_score(
    p_likes_count INTEGER,
    p_comments_count INTEGER,
    p_reposts_count INTEGER,
    p_created_at TIMESTAMP WITH TIME ZONE
) RETURNS FLOAT AS $$
DECLARE
    v_age_hours FLOAT;
    v_engagement_score FLOAT;
    v_time_decay FLOAT;
BEGIN
    -- Calculate age in hours
    v_age_hours := EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - p_created_at)) / 3600.0;
    
    -- Calculate raw engagement score
    v_engagement_score := (p_likes_count * 1.0) + (p_comments_count * 2.0) + (p_reposts_count * 3.0);
    
    -- Apply time decay (reddit-style hot ranking)
    -- Score decreases over time but engagement boosts it
    v_time_decay := GREATEST(1.0, v_age_hours / 24.0); -- Normalize by day
    
    -- Final score: engagement divided by time decay factor
    -- Add base score of 1 to prevent division by zero issues
    RETURN (v_engagement_score + 1.0) / POWER(v_time_decay, 0.5);
END;
$$ LANGUAGE plpgsql;

-- Function to add post to user feeds (fan-out on write)
CREATE OR REPLACE FUNCTION add_post_to_feeds(
    p_post_id BIGINT,
    p_author_id BIGINT,
    p_feed_type VARCHAR(20) DEFAULT 'home'
) RETURNS INTEGER AS $$
DECLARE
    v_follower_id BIGINT;
    v_score FLOAT;
    v_count INTEGER := 0;
    v_post_likes INTEGER;
    v_post_comments INTEGER;
    v_post_reposts INTEGER;
    v_post_created_at TIMESTAMP WITH TIME ZONE;
BEGIN
    -- Get post metrics for score calculation
    SELECT like_count, reply_count, repost_count, created_at 
    INTO v_post_likes, v_post_comments, v_post_reposts, v_post_created_at
    FROM posts WHERE id = p_post_id;
    
    -- Calculate initial score
    v_score := calculate_engagement_score(v_post_likes, v_post_comments, v_post_reposts, v_post_created_at);
    
    -- Add to author's own feed
    INSERT INTO user_feeds (user_id, post_id, author_id, score, feed_type)
    VALUES (p_author_id, p_post_id, p_author_id, v_score, p_feed_type)
    ON CONFLICT (user_id, post_id, feed_type) DO UPDATE SET
        score = EXCLUDED.score,
        created_at = CURRENT_TIMESTAMP;
    v_count := v_count + 1;
    
    -- Add to all followers' feeds
    FOR v_follower_id IN 
        SELECT follower_id FROM follows WHERE followed_id = p_author_id
    LOOP
        INSERT INTO user_feeds (user_id, post_id, author_id, score, feed_type)
        VALUES (v_follower_id, p_post_id, p_author_id, v_score, p_feed_type)
        ON CONFLICT (user_id, post_id, feed_type) DO UPDATE SET
            score = EXCLUDED.score,
            created_at = CURRENT_TIMESTAMP;
        v_count := v_count + 1;
    END LOOP;
    
    RETURN v_count;
END;
$$ LANGUAGE plpgsql;

-- Trigger to queue feed generation when a post is created
CREATE OR REPLACE FUNCTION queue_feed_generation()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO feed_generation_queue (post_id, author_id, status, priority)
    VALUES (NEW.id, NEW.user_id, 'pending', 
        CASE WHEN NEW.visibility = 'public' THEN 10 ELSE 5 END)
    ON CONFLICT (post_id) DO UPDATE SET
        status = 'pending',
        priority = GREATEST(feed_generation_queue.priority, 
            CASE WHEN NEW.visibility = 'public' THEN 10 ELSE 5 END),
        created_at = CURRENT_TIMESTAMP,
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

-- Trigger to update feed scores when engagement changes
CREATE OR REPLACE FUNCTION update_feed_scores_on_engagement()
RETURNS TRIGGER AS $$
DECLARE
    v_new_score FLOAT;
BEGIN
    -- Recalculate score based on updated post metrics
    SELECT calculate_engagement_score(
        NEW.like_count, 
        NEW.reply_count, 
        NEW.repost_count, 
        NEW.created_at
    ) INTO v_new_score;
    
    -- Update all feed entries for this post
    UPDATE user_feeds 
    SET score = v_new_score 
    WHERE post_id = NEW.id;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_feed_scores ON posts;
CREATE TRIGGER trigger_update_feed_scores
    AFTER UPDATE OF like_count, reply_count, repost_count ON posts
    FOR EACH ROW
    EXECUTE FUNCTION update_feed_scores_on_engagement();

-- ============================================================================
-- SEARCH FUNCTIONS
-- ============================================================================

-- Function to search users with trigram similarity
CREATE OR REPLACE FUNCTION search_users(
    p_query TEXT,
    p_limit INTEGER DEFAULT 20
) RETURNS TABLE (
    id BIGINT,
    uuid UUID,
    username VARCHAR(50),
    display_name VARCHAR(100),
    bio TEXT,
    similarity_score FLOAT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        u.id,
        u.uuid,
        u.username,
        u.display_name,
        u.bio,
        GREATEST(
            similarity(u.username, p_query),
            similarity(COALESCE(u.display_name, ''), p_query),
            similarity(COALESCE(u.bio, ''), p_query)
        ) as similarity_score
    FROM users u
    WHERE 
        u.username % p_query
        OR u.display_name % p_query
        OR u.bio % p_query
        OR to_tsvector('english', COALESCE(u.bio, '')) @@ plainto_tsquery('english', p_query)
    ORDER BY similarity_score DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to search posts
CREATE OR REPLACE FUNCTION search_posts(
    p_query TEXT,
    p_limit INTEGER DEFAULT 20,
    p_offset INTEGER DEFAULT 0
) RETURNS TABLE (
    id BIGINT,
    uuid UUID,
    content TEXT,
    hashtags VARCHAR(100)[],
    user_id BIGINT,
    created_at TIMESTAMP WITH TIME ZONE,
    search_rank FLOAT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        p.id,
        p.uuid,
        p.content,
        p.hashtags,
        p.user_id,
        p.created_at,
        ts_rank(
            to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')),
            plainto_tsquery('english', p_query)
        ) as search_rank
    FROM posts p
    WHERE 
        to_tsvector('english', p.content || ' ' || COALESCE(array_to_string(p.hashtags, ' '), '')) 
        @@ plainto_tsquery('english', p_query)
        OR p.content % p_query  -- Trigram similarity fallback
    ORDER BY search_rank DESC, p.created_at DESC
    LIMIT p_limit
    OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- Function to get user feed efficiently
CREATE OR REPLACE FUNCTION get_user_feed(
    p_user_id BIGINT,
    p_feed_type VARCHAR(20) DEFAULT 'home',
    p_limit INTEGER DEFAULT 20,
    p_offset INTEGER DEFAULT 0
) RETURNS TABLE (
    post_id BIGINT,
    author_id BIGINT,
    score FLOAT,
    created_at TIMESTAMP WITH TIME ZONE,
    content TEXT,
    hashtags VARCHAR(100)[],
    author_username VARCHAR(50),
    author_display_name VARCHAR(100)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        uf.post_id,
        uf.author_id,
        uf.score,
        uf.created_at,
        p.content,
        p.hashtags,
        u.username as author_username,
        u.display_name as author_display_name
    FROM user_feeds uf
    JOIN posts p ON uf.post_id = p.id AND p.is_deleted = FALSE
    JOIN users u ON uf.author_id = u.id AND u.is_active = TRUE
    WHERE uf.user_id = p_user_id
        AND uf.feed_type = p_feed_type
    ORDER BY uf.score DESC, uf.created_at DESC
    LIMIT p_limit
    OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- QUERY PERFORMANCE MONITORING
-- ============================================================================

-- Slow query log table
CREATE TABLE IF NOT EXISTS slow_query_log (
    id BIGSERIAL PRIMARY KEY,
    query_hash VARCHAR(64) NOT NULL,
    query_text TEXT NOT NULL,
    mean_time_ms DOUBLE PRECISION NOT NULL,
    calls BIGINT NOT NULL DEFAULT 1,
    total_time_ms DOUBLE PRECISION NOT NULL,
    first_seen TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_seen TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(query_hash)
);

CREATE INDEX IF NOT EXISTS idx_slow_queries_mean_time ON slow_query_log(mean_time_ms DESC);
CREATE INDEX IF NOT EXISTS idx_slow_queries_last_seen ON slow_query_log(last_seen DESC);
CREATE INDEX IF NOT EXISTS idx_slow_queries_hash ON slow_query_log(query_hash);

-- Performance benchmarks table
CREATE TABLE IF NOT EXISTS performance_benchmarks (
    id BIGSERIAL PRIMARY KEY,
    test_name VARCHAR(100) NOT NULL,
    test_category VARCHAR(50) NOT NULL,  -- search, counter, feed, query
    mean_latency_ms DOUBLE PRECISION NOT NULL,
    p95_latency_ms DOUBLE PRECISION NOT NULL,
    p99_latency_ms DOUBLE PRECISION NOT NULL,
    throughput_qps DOUBLE PRECISION,
    test_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_benchmarks_category_date ON performance_benchmarks(test_category, test_date DESC);

-- Function to record slow query (to be called by application or pg_stat_statements)
CREATE OR REPLACE FUNCTION record_slow_query(
    p_query_text TEXT,
    p_execution_time_ms DOUBLE PRECISION
) RETURNS void AS $$
DECLARE
    v_query_hash VARCHAR(64);
BEGIN
    -- Create hash of normalized query
    v_query_hash := encode(digest(regexp_replace(p_query_text, '\$\d+', '?', 'g'), 'sha256'), 'hex');
    
    INSERT INTO slow_query_log (query_hash, query_text, mean_time_ms, total_time_ms)
    VALUES (v_query_hash, p_query_text, p_execution_time_ms, p_execution_time_ms)
    ON CONFLICT (query_hash) DO UPDATE SET
        mean_time_ms = (slow_query_log.mean_time_ms * slow_query_log.calls + p_execution_time_ms) / (slow_query_log.calls + 1),
        calls = slow_query_log.calls + 1,
        total_time_ms = slow_query_log.total_time_ms + p_execution_time_ms,
        last_seen = CURRENT_TIMESTAMP;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- BACKGROUND JOB PROCESSING FUNCTIONS
-- ============================================================================

-- Function to process pending feed generation jobs
CREATE OR REPLACE FUNCTION process_feed_generation_jobs(
    p_batch_size INTEGER DEFAULT 100
) RETURNS TABLE (
    processed INTEGER,
    failed INTEGER
) AS $$
DECLARE
    v_processed INTEGER := 0;
    v_failed INTEGER := 0;
    v_job RECORD;
BEGIN
    -- Process pending jobs
    FOR v_job IN 
        SELECT * FROM feed_generation_queue 
        WHERE status = 'pending' 
        ORDER BY priority DESC, created_at 
        LIMIT p_batch_size
        FOR UPDATE SKIP LOCKED
    LOOP
        BEGIN
            -- Add post to feeds
            PERFORM add_post_to_feeds(v_job.post_id, v_job.author_id);
            
            -- Mark as completed
            UPDATE feed_generation_queue 
            SET status = 'completed', processed_at = CURRENT_TIMESTAMP
            WHERE id = v_job.id;
            
            v_processed := v_processed + 1;
        EXCEPTION WHEN OTHERS THEN
            -- Mark as failed
            UPDATE feed_generation_queue 
            SET status = 'failed', error_message = SQLERRM
            WHERE id = v_job.id;
            
            v_failed := v_failed + 1;
        END;
    END LOOP;
    
    RETURN QUERY SELECT v_processed, v_failed;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- GRANT PERMISSIONS
-- ============================================================================

GRANT SELECT, INSERT, UPDATE, DELETE ON feed_generation_queue TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON slow_query_log TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON performance_benchmarks TO app_user;
GRANT USAGE, SELECT ON SEQUENCE feed_generation_queue_id_seq TO app_user;
GRANT USAGE, SELECT ON SEQUENCE slow_query_log_id_seq TO app_user;
GRANT USAGE, SELECT ON SEQUENCE performance_benchmarks_id_seq TO app_user;

-- ============================================================================
-- COMMENTS
-- ============================================================================

COMMENT ON TABLE user_counters IS 'Cached counter values for users (write-through pattern with Redis)';
COMMENT ON TABLE post_counters IS 'Cached counter values for posts (write-through pattern with Redis)';
COMMENT ON TABLE user_feeds IS 'Materialized user feeds (fan-out on write pattern)';
COMMENT ON TABLE feed_generation_queue IS 'Background job queue for feed generation';
COMMENT ON TABLE slow_query_log IS 'Log of slow queries for performance monitoring';
COMMENT ON TABLE performance_benchmarks IS 'Performance benchmark results for tracking optimization progress';

COMMENT ON FUNCTION add_post_to_feeds IS 'Fan-out on write: adds a post to all followers feeds';
COMMENT ON FUNCTION calculate_engagement_score IS 'Calculate ranking score based on engagement and time';
COMMENT ON FUNCTION search_users IS 'Full-text and trigram search for users';
COMMENT ON FUNCTION search_posts IS 'Full-text and trigram search for posts';
COMMENT ON FUNCTION get_user_feed IS 'Optimized feed retrieval using materialized user_feeds table';
