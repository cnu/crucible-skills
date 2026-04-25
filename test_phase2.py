"""
Phase 2 Optimization Tests
Tests for counter caching, feed materialization, search, and query monitoring.
"""

import unittest
import time
from datetime import datetime
from src.cache.counter_service import CounterService, UserCounters, PostCounters
from src.services.feed_service import FeedService, FeedItem
from src.monitoring.query_performance import QueryPerformanceMonitor, PerformanceBenchmark


class TestCounterService(unittest.TestCase):
    """Test counter caching with write-through pattern"""
    
    def setUp(self):
        self.service = CounterService(
            pg_host="localhost",
            pg_port=5432,
            pg_database="social_media",
            pg_user="app_user",
            pg_password="app_password",
            redis_host="localhost",
            redis_port=6379
        )
    
    def tearDown(self):
        self.service.close()
    
    def test_get_user_counters_performance(self):
        """Test that counter reads from cache are fast (< 20ms)"""
        user_id = 1
        
        # Prime the cache
        self.service.get_user_counters(user_id)
        
        # Measure cached read time
        start = time.time()
        counters = self.service.get_user_counters(user_id)
        elapsed_ms = (time.time() - start) * 1000
        
        # Should be very fast from Redis cache
        self.assertLess(elapsed_ms, 20, f"Cached counter read took {elapsed_ms:.2f}ms, expected < 20ms")
        print(f"✓ User counter read from cache: {elapsed_ms:.2f}ms")
    
    def test_get_post_counters_performance(self):
        """Test that post counter reads from cache are fast (< 20ms)"""
        post_id = 1
        
        # Prime the cache
        self.service.get_post_counters(post_id)
        
        # Measure cached read time
        start = time.time()
        counters = self.service.get_post_counters(post_id)
        elapsed_ms = (time.time() - start) * 1000
        
        self.assertLess(elapsed_ms, 20, f"Cached counter read took {elapsed_ms:.2f}ms, expected < 20ms")
        print(f"✓ Post counter read from cache: {elapsed_ms:.2f}ms")
    
    def test_increment_user_counter(self):
        """Test user counter increment with write-through"""
        user_id = 999999  # Test user
        
        # Get initial count
        initial = self.service.get_user_counters(user_id)
        initial_posts = initial.posts_count if initial else 0
        
        # Increment
        result = self.service.increment_user_counter(user_id, 'posts', 1)
        self.assertTrue(result, "Counter increment should succeed")
        
        # Verify in cache
        updated = self.service.get_user_counters(user_id)
        self.assertEqual(updated.posts_count, initial_posts + 1)
        print(f"✓ User counter increment works (write-through)")
    
    def test_increment_post_counter(self):
        """Test post counter increment with write-through"""
        post_id = 999999  # Test post
        
        # Get initial count
        initial = self.service.get_post_counters(post_id)
        initial_likes = initial.likes_count if initial else 0
        
        # Increment
        result = self.service.increment_post_counter(post_id, 'likes', 1)
        self.assertTrue(result, "Counter increment should succeed")
        
        # Verify in cache
        updated = self.service.get_post_counters(post_id)
        self.assertEqual(updated.likes_count, initial_likes + 1)
        print(f"✓ Post counter increment works (write-through)")
    
    def test_batch_counters(self):
        """Test batch counter retrieval"""
        user_ids = [1, 2, 3]
        post_ids = [1, 2, 3]
        
        start = time.time()
        result = self.service.get_counters_batch(user_ids, post_ids)
        elapsed_ms = (time.time() - start) * 1000
        
        self.assertIn('user_counters', result)
        self.assertIn('post_counters', result)
        print(f"✓ Batch counter retrieval: {elapsed_ms:.2f}ms for {len(user_ids)} users, {len(post_ids)} posts")


class TestFeedService(unittest.TestCase):
    """Test feed materialization with fan-out on write"""
    
    def setUp(self):
        self.service = FeedService(
            pg_host="localhost",
            pg_port=5432,
            pg_database="social_media",
            pg_user="app_user",
            pg_password="app_password"
        )
    
    def tearDown(self):
        self.service.close()
    
    def test_get_user_feed_performance(self):
        """Test that feed generation is fast (< 100ms target)"""
        user_id = 1
        
        start = time.time()
        feed = self.service.get_user_feed(user_id, limit=20)
        elapsed_ms = (time.time() - start) * 1000
        
        # Target: < 100ms for feed generation
        self.assertLess(elapsed_ms, 100, f"Feed generation took {elapsed_ms:.2f}ms, expected < 100ms")
        self.assertIsInstance(feed, list)
        print(f"✓ Feed retrieval: {elapsed_ms:.2f}ms, {len(feed)} items")
    
    def test_feed_has_required_fields(self):
        """Test that feed items have all required fields"""
        user_id = 1
        feed = self.service.get_user_feed(user_id, limit=5)
        
        if feed:
            item = feed[0]
            self.assertIsNotNone(item.post_id)
            self.assertIsNotNone(item.author_id)
            self.assertIsNotNone(item.score)
            self.assertIsNotNone(item.created_at)
            print(f"✓ Feed items have all required fields")
    
    def test_feed_stats(self):
        """Test feed statistics retrieval"""
        user_id = 1
        
        stats = self.service.get_feed_stats(user_id)
        
        self.assertIn('total_items', stats)
        self.assertIn('unique_authors', stats)
        print(f"✓ Feed stats: {stats.get('total_items', 0)} total items, {stats.get('unique_authors', 0)} unique authors")
    
    def test_feed_queue_stats(self):
        """Test feed generation queue statistics"""
        stats = self.service.get_feed_generation_queue_stats()
        
        # Should have at least pending/completed/failed keys if queue exists
        self.assertIsInstance(stats, dict)
        print(f"✓ Feed queue stats retrieved")


class TestQueryPerformanceMonitor(unittest.TestCase):
    """Test query performance monitoring"""
    
    def setUp(self):
        self.monitor = QueryPerformanceMonitor(
            pg_host="localhost",
            pg_port=5432,
            pg_database="social_media",
            pg_user="app_user",
            pg_password="app_password"
        )
    
    def tearDown(self):
        self.monitor.close()
    
    def test_record_benchmark(self):
        """Test benchmark recording"""
        benchmark = PerformanceBenchmark(
            test_name="search_users_test",
            test_category="search",
            mean_latency_ms=45.5,
            p95_latency_ms=89.2,
            p99_latency_ms=120.3,
            throughput_qps=150.0,
            notes="Test benchmark"
        )
        
        result = self.monitor.record_benchmark(benchmark)
        self.assertTrue(result, "Should successfully record benchmark")
        print(f"✓ Benchmark recorded: {benchmark.test_name}")
    
    def test_get_performance_summary(self):
        """Test performance summary retrieval"""
        summary = self.monitor.get_performance_summary()
        
        self.assertIn('slow_queries_24h', summary)
        self.assertIn('targets', summary)
        self.assertIn('latest_benchmarks', summary)
        
        targets = summary['targets']
        self.assertEqual(targets['search_queries_ms'], 200)
        self.assertEqual(targets['feed_queries_ms'], 100)
        self.assertEqual(targets['general_queries_ms'], 100)
        
        print(f"✓ Performance summary retrieved")
        print(f"  - Slow queries (24h): {summary.get('slow_queries_24h', 'N/A')}")
        print(f"  - Targets: search={targets.get('search_queries_ms')}ms, feed={targets.get('feed_queries_ms')}ms")
    
    def test_slow_query_threshold(self):
        """Test that slow query threshold is 100ms"""
        self.assertEqual(self.monitor.SLOW_QUERY_THRESHOLD_MS, 100)
        self.assertEqual(self.monitor.SEARCH_QUERY_THRESHOLD_MS, 200)
        self.assertEqual(self.monitor.FEED_QUERY_THRESHOLD_MS, 100)
        print(f"✓ Performance thresholds configured correctly")


class TestSearchFunctions(unittest.TestCase):
    """Test search functionality"""
    
    def setUp(self):
        import psycopg2
        self.conn = psycopg2.connect(
            host="localhost",
            port=5432,
            database="social_media",
            user="app_user",
            password="app_password"
        )
    
    def tearDown(self):
        self.conn.close()
    
    def test_search_users_function_exists(self):
        """Test that search_users function exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_proc 
                    WHERE proname = 'search_users'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "search_users function should exist")
        print(f"✓ search_users function exists")
    
    def test_search_posts_function_exists(self):
        """Test that search_posts function exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_proc 
                    WHERE proname = 'search_posts'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "search_posts function should exist")
        print(f"✓ search_posts function exists")
    
    def test_get_user_feed_function_exists(self):
        """Test that get_user_feed function exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_proc 
                    WHERE proname = 'get_user_feed'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "get_user_feed function should exist")
        print(f"✓ get_user_feed function exists")
    
    def test_trigram_indexes_exist(self):
        """Test that trigram indexes exist"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT indexname 
                FROM pg_indexes 
                WHERE schemaname = 'public' 
                AND indexname LIKE '%trgm%'
            """)
            indexes = [row[0] for row in cur.fetchall()]
            
            self.assertTrue(len(indexes) > 0, "Should have trigram indexes")
            print(f"✓ Trigram indexes exist: {len(indexes)} found")


class TestCounterTriggers(unittest.TestCase):
    """Test automatic counter update triggers"""
    
    def setUp(self):
        import psycopg2
        self.conn = psycopg2.connect(
            host="localhost",
            port=5432,
            database="social_media",
            user="app_user",
            password="app_password"
        )
    
    def tearDown(self):
        self.conn.close()
    
    def test_follow_trigger_exists(self):
        """Test that follow counter trigger exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_trigger 
                    WHERE tgname = 'trigger_update_counters_on_follow'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "Follow trigger should exist")
        print(f"✓ Follow counter trigger exists")
    
    def test_post_trigger_exists(self):
        """Test that post counter trigger exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_trigger 
                    WHERE tgname = 'trigger_update_counters_on_post_create'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "Post trigger should exist")
        print(f"✓ Post counter trigger exists")
    
    def test_like_trigger_exists(self):
        """Test that like counter trigger exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_trigger 
                    WHERE tgname = 'trigger_update_counters_on_like'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "Like trigger should exist")
        print(f"✓ Like counter trigger exists")
    
    def test_comment_trigger_exists(self):
        """Test that comment counter trigger exists"""
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_trigger 
                    WHERE tgname = 'trigger_update_counters_on_comment'
                )
            """)
            result = cur.fetchone()
            self.assertTrue(result[0], "Comment trigger should exist")
        print(f"✓ Comment counter trigger exists")


def run_all_tests():
    """Run all Phase 2 tests"""
    print("\n" + "="*60)
    print("PHASE 2 OPTIMIZATION TESTS")
    print("="*60 + "\n")
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestCounterService))
    suite.addTests(loader.loadTestsFromTestCase(TestFeedService))
    suite.addTests(loader.loadTestsFromTestCase(TestQueryPerformanceMonitor))
    suite.addTests(loader.loadTestsFromTestCase(TestSearchFunctions))
    suite.addTests(loader.loadTestsFromTestCase(TestCounterTriggers))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success: {result.wasSuccessful()}")
    print("="*60 + "\n")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    run_all_tests()
