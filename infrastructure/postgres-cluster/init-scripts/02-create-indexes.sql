-- Migration: Create core indexes for social media platform
-- These indexes optimize the most common query patterns

-- Enable pg_stat_statements for query performance monitoring
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- ============================================
-- USERS TABLE INDEXES
-- ============================================

-- Primary unique identifier lookups (login)
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- Time-based queries (recent signups, user activity reports)
CREATE INDEX IF NOT EXISTS idx_users_created_at ON users(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_users_updated_at ON users(updated_at DESC);

-- Status-based filtering (active vs suspended users)
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status) WHERE status = 'active';

-- ============================================
-- POSTS TABLE INDEXES
-- ============================================

-- User timeline queries: user's posts ordered by creation time
CREATE INDEX IF NOT EXISTS idx_posts_user_id_created_at 
    ON posts(user_id, created_at DESC);

-- Feed queries: public posts by time
CREATE INDEX IF NOT EXISTS idx_posts_visibility_created_at 
    ON posts(visibility, created_at DESC) 
    WHERE visibility IN ('public', 'followers');

-- Tag-based discovery
CREATE INDEX IF NOT EXISTS idx_posts_hashtags ON posts USING GIN(hashtags);

-- Mention queries
CREATE INDEX IF NOT EXISTS idx_posts_mentions ON posts USING GIN(mentions);

-- Search: Full-text search on post content
CREATE INDEX IF NOT EXISTS idx_posts_content_search 
    ON posts USING GIN(to_tsvector('english', content));

-- Popular posts (engagement-based ranking)
CREATE INDEX IF NOT EXISTS idx_posts_engagement_score 
    ON posts(engagement_score DESC, created_at DESC) 
    WHERE visibility = 'public';

-- ============================================
-- FOLLOWS TABLE INDEXES
-- ============================================

-- Get user's followers (who follows me)
CREATE INDEX IF NOT EXISTS idx_follows_followed_id 
    ON follows(followed_id, created_at DESC);

-- Get who user follows (who I follow)
CREATE INDEX IF NOT EXISTS idx_follows_follower_id 
    ON follows(follower_id, created_at DESC);

-- Unique constraint enforcement (composite unique index)
CREATE UNIQUE INDEX IF NOT EXISTS idx_follows_unique 
    ON follows(follower_id, followed_id);

-- Mutual follows check
CREATE INDEX IF NOT EXISTS idx_follows_mutual 
    ON follows(follower_id, followed_id, status);

-- ============================================
-- LIKES TABLE INDEXES
-- ============================================

-- Post engagement: count likes on a post
CREATE INDEX IF NOT EXISTS idx_likes_post_id ON likes(post_id, created_at DESC);

-- User activity: posts liked by user
CREATE INDEX IF NOT EXISTS idx_likes_user_id ON likes(user_id, created_at DESC);

-- Prevent duplicate likes (composite unique)
CREATE UNIQUE INDEX IF NOT EXISTS idx_likes_unique 
    ON likes(user_id, post_id);

-- ============================================
-- COMMENTS TABLE INDEXES
-- ============================================

-- Comments on a specific post
CREATE INDEX IF NOT EXISTS idx_comments_post_id_created_at 
    ON comments(post_id, created_at DESC);

-- Comments by a specific user
CREATE INDEX IF NOT EXISTS idx_comments_user_id_created_at 
    ON comments(user_id, created_at DESC);

-- Reply threads
CREATE INDEX IF NOT EXISTS idx_comments_parent_id 
    ON comments(parent_comment_id, created_at DESC) 
    WHERE parent_comment_id IS NOT NULL;

-- ============================================
-- NOTIFICATIONS TABLE INDEXES
-- ============================================

-- User's notification feed
CREATE INDEX IF NOT EXISTS idx_notifications_user_id_created_at 
    ON notifications(user_id, created_at DESC);

-- Unread notifications count
CREATE INDEX IF NOT EXISTS idx_notifications_unread 
    ON notifications(user_id, is_read) 
    WHERE is_read = false;

-- Notification type filtering
CREATE INDEX IF NOT EXISTS idx_notifications_type 
    ON notifications(user_id, type, created_at DESC);

-- ============================================
-- MESSAGES/DIRECT MESSAGES TABLE INDEXES
-- ============================================

-- Conversation view: messages in a conversation
CREATE INDEX IF NOT EXISTS idx_messages_conversation_id 
    ON messages(conversation_id, created_at DESC);

-- User's inbox (messages sent/received)
CREATE INDEX IF NOT EXISTS idx_messages_sender_id 
    ON messages(sender_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_messages_recipient_id 
    ON messages(recipient_id, created_at DESC);

-- Unread messages
CREATE INDEX IF NOT EXISTS idx_messages_unread 
    ON messages(recipient_id, is_read, created_at DESC) 
    WHERE is_read = false;

-- ============================================
-- ACTIVITY LOG TABLE INDEXES
-- ============================================

-- Time-series queries
CREATE INDEX IF NOT EXISTS idx_activity_log_created_at 
    ON activity_log(created_at DESC);

-- User activity history
CREATE INDEX IF NOT EXISTS idx_activity_log_user_id 
    ON activity_log(user_id, created_at DESC);

-- Activity type analysis
CREATE INDEX IF NOT EXISTS idx_activity_log_type 
    ON activity_log(activity_type, created_at DESC);

-- ============================================
-- UPDATE STATISTICS
-- ============================================

-- Analyze tables after index creation
ANALYZE users;
ANALYZE posts;
ANALYZE follows;
ANALYZE likes;
ANALYZE comments;
ANALYZE notifications;
ANALYZE messages;
ANALYZE activity_log;

-- Log completion
SELECT 'Core indexes created successfully' as status;
