#!/usr/bin/env python3
"""
Load Testing and Capacity Validation for Phase 3
CRU-593 - Phase 3: Scale

Tests the system's ability to handle 10x traffic spikes and validates:
- Shard rebalancing performance
- Cross-region replication lag
- Auto-scaling triggers
- Overall system capacity under load
"""

import asyncio
import aiohttp
import asyncpg
import time
import json
import random
import statistics
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import argparse
import sys


@dataclass
class LoadTestResult:
    """Results from a load test scenario"""
    scenario_name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    avg_response_time_ms: float
    p50_response_time_ms: float
    p95_response_time_ms: float
    p99_response_time_ms: float
    requests_per_second: float
    errors: List[str]
    start_time: str
    end_time: str
    duration_seconds: float
    shard_stats: Optional[Dict] = None
    replication_lag_ms: Optional[float] = None


class DatabaseLoadTester:
    """Load tester for database cluster"""
    
    def __init__(self, primary_dsn: str, replica_dsn: Optional[str] = None):
        self.primary_dsn = primary_dsn
        self.replica_dsn = replica_dsn or primary_dsn
        self.results: List[LoadTestResult] = []
        
    async def init_connection_pool(self):
        """Initialize database connection pools"""
        self.primary_pool = await asyncpg.create_pool(
            self.primary_dsn,
            min_size=5,
            max_size=50
        )
        self.replica_pool = await asyncpg.create_pool(
            self.replica_dsn,
            min_size=5,
            max_size=50
        )
        
    async def cleanup(self):
        """Close connection pools"""
        if hasattr(self, 'primary_pool'):
            await self.primary_pool.close()
        if hasattr(self, 'replica_pool'):
            await self.replica_pool.close()
    
    async def test_write_throughput(self, duration_seconds: int = 60, 
                                    target_rps: int = 1000) -> LoadTestResult:
        """
        Test write throughput to primary database.
        Simulates post creation, likes, and comments.
        """
        print(f"\n{'='*60}")
        print(f"Testing Write Throughput: {target_rps} RPS for {duration_seconds}s")
        print(f"{'='*60}")
        
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        latencies = []
        errors = []
        successful = 0
        failed = 0
        
        async def write_operation():
            try:
                async with self.primary_pool.acquire() as conn:
                    # Simulate creating a post
                    user_id = random.randint(1, 1000000)
                    content = f"Test post at {datetime.now().isoformat()}"
                    
                    start = time.time()
                    await conn.execute(
                        "INSERT INTO posts (user_id, content, visibility) VALUES ($1, $2, 'public')",
                        user_id, content
                    )
                    latency = (time.time() - start) * 1000
                    latencies.append(latency)
                    return True
            except Exception as e:
                errors.append(str(e))
                return False
        
        # Run at target RPS
        tasks = []
        while time.time() < end_time:
            task = asyncio.create_task(write_operation())
            tasks.append(task)
            await asyncio.sleep(1.0 / target_rps)
            
            # Clean up completed tasks periodically
            if len(tasks) > 100:
                completed = [t for t in tasks if t.done()]
                for t in completed:
                    if await t:
                        successful += 1
                    else:
                        failed += 1
                tasks = [t for t in tasks if not t.done()]
        
        # Wait for remaining tasks
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if r is True:
                successful += 1
            elif r is False:
                failed += 1
            elif isinstance(r, Exception):
                errors.append(str(r))
                failed += 1
        
        actual_duration = time.time() - start_time
        total_requests = successful + failed
        
        return LoadTestResult(
            scenario_name="Write Throughput (Posts)",
            total_requests=total_requests,
            successful_requests=successful,
            failed_requests=failed,
            avg_response_time_ms=statistics.mean(latencies) if latencies else 0,
            p50_response_time_ms=statistics.median(latencies) if latencies else 0,
            p95_response_time_ms=self._percentile(latencies, 95) if latencies else 0,
            p99_response_time_ms=self._percentile(latencies, 99) if latencies else 0,
            requests_per_second=total_requests / actual_duration,
            errors=list(set(errors))[:10],  # Deduplicate and limit
            start_time=datetime.fromtimestamp(start_time).isoformat(),
            end_time=datetime.now().isoformat(),
            duration_seconds=actual_duration
        )
    
    async def test_read_scaling(self, duration_seconds: int = 60,
                                target_rps: int = 5000,
                                read_replica_count: int = 3) -> LoadTestResult:
        """
        Test read scaling across multiple replicas.
        Simulates feed generation and profile reads.
        """
        print(f"\n{'='*60}")
        print(f"Testing Read Scaling: {target_rps} RPS across {read_replica_count} replicas")
        print(f"{'='*60}")
        
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        latencies = []
        errors = []
        successful = 0
        failed = 0
        
        async def read_operation():
            try:
                # Round-robin between primary and replicas
                pool = self.replica_pool if random.random() < 0.8 else self.primary_pool
                
                async with pool.acquire() as conn:
                    user_id = random.randint(1, 1000000)
                    
                    start = time.time()
                    # Simulate feed load
                    await conn.fetch(
                        """
                        SELECT p.* FROM posts p
                        WHERE p.user_id = $1
                        ORDER BY p.created_at DESC
                        LIMIT 20
                        """,
                        user_id
                    )
                    latency = (time.time() - start) * 1000
                    latencies.append(latency)
                    return True
            except Exception as e:
                errors.append(str(e))
                return False
        
        # Run at target RPS
        tasks = []
        while time.time() < end_time:
            task = asyncio.create_task(read_operation())
            tasks.append(task)
            await asyncio.sleep(1.0 / target_rps)
            
            if len(tasks) > 200:
                completed = [t for t in tasks if t.done()]
                for t in completed:
                    if await t:
                        successful += 1
                    else:
                        failed += 1
                tasks = [t for t in tasks if not t.done()]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if r is True:
                successful += 1
            elif r is False:
                failed += 1
            elif isinstance(r, Exception):
                errors.append(str(r))
                failed += 1
        
        actual_duration = time.time() - start_time
        total_requests = successful + failed
        
        return LoadTestResult(
            scenario_name="Read Scaling (Feed Load)",
            total_requests=total_requests,
            successful_requests=successful,
            failed_requests=failed,
            avg_response_time_ms=statistics.mean(latencies) if latencies else 0,
            p50_response_time_ms=statistics.median(latencies) if latencies else 0,
            p95_response_time_ms=self._percentile(latencies, 95) if latencies else 0,
            p99_response_time_ms=self._percentile(latencies, 99) if latencies else 0,
            requests_per_second=total_requests / actual_duration,
            errors=list(set(errors))[:10],
            start_time=datetime.fromtimestamp(start_time).isoformat(),
            end_time=datetime.now().isoformat(),
            duration_seconds=actual_duration
        )
    
    async def test_shard_routing(self, duration_seconds: int = 30,
                               concurrent_users: int = 100) -> LoadTestResult:
        """
        Test shard routing performance and cross-shard scatter-gather.
        """
        print(f"\n{'='*60}")
        print(f"Testing Shard Routing: {concurrent_users} concurrent users")
        print(f"{'='*60}")
        
        start_time = time.time()
        latencies = []
        errors = []
        successful = 0
        failed = 0
        
        async def shard_operation():
            try:
                async with self.primary_pool.acquire() as conn:
                    user_id = random.randint(1, 1000000)
                    
                    start = time.time()
                    
                    # Test single-shard query
                    await conn.fetch(
                        "SELECT * FROM users WHERE id = $1",
                        user_id
                    )
                    
                    latency = (time.time() - start) * 1000
                    latencies.append(latency)
                    return True
            except Exception as e:
                errors.append(str(e))
                return False
        
        # Run concurrent operations
        tasks = [shard_operation() for _ in range(concurrent_users)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for r in results:
            if r is True:
                successful += 1
            elif r is False:
                failed += 1
            elif isinstance(r, Exception):
                errors.append(str(r))
                failed += 1
        
        # Now test scatter-gather
        print("  Testing scatter-gather (cross-shard aggregation)...")
        scatter_start = time.time()
        try:
            async with self.primary_pool.acquire() as conn:
                # Count total users (would scatter across all shards)
                result = await conn.fetchval("SELECT COUNT(*) FROM users")
                scatter_latency = (time.time() - scatter_start) * 1000
                print(f"  Scatter-gather query: {scatter_latency:.2f}ms (count: {result})")
        except Exception as e:
            errors.append(f"Scatter-gather failed: {e}")
        
        actual_duration = time.time() - start_time
        total_requests = successful + failed
        
        # Get shard stats if available
        shard_stats = await self._get_shard_stats()
        
        return LoadTestResult(
            scenario_name="Shard Routing",
            total_requests=total_requests,
            successful_requests=successful,
            failed_requests=failed,
            avg_response_time_ms=statistics.mean(latencies) if latencies else 0,
            p50_response_time_ms=statistics.median(latencies) if latencies else 0,
            p95_response_time_ms=self._percentile(latencies, 95) if latencies else 0,
            p99_response_time_ms=self._percentile(latencies, 99) if latencies else 0,
            requests_per_second=total_requests / actual_duration,
            errors=list(set(errors))[:10],
            start_time=datetime.fromtimestamp(start_time).isoformat(),
            end_time=datetime.now().isoformat(),
            duration_seconds=actual_duration,
            shard_stats=shard_stats
        )
    
    async def test_replication_lag(self) -> LoadTestResult:
        """
        Test cross-region replication lag.
        """
        print(f"\n{'='*60}")
        print("Testing Cross-Region Replication Lag")
        print(f"{'='*60}")
        
        start_time = time.time()
        latencies = []
        errors = []
        successful = 0
        failed = 0
        replication_lags = []
        
        async with self.primary_pool.acquire() as primary_conn:
            async with self.replica_pool.acquire() as replica_conn:
                for i in range(10):
                    try:
                        # Write to primary
                        write_start = time.time()
                        user_id = random.randint(1, 1000000)
                        await primary_conn.execute(
                            "UPDATE users SET updated_at = now() WHERE id = $1",
                            user_id
                        )
                        write_time = time.time()
                        
                        # Poll replica until we see the change
                        max_wait = 5.0  # Max 5 seconds
                        poll_interval = 0.01
                        elapsed = 0
                        
                        while elapsed < max_wait:
                            result = await replica_conn.fetchval(
                                "SELECT updated_at FROM users WHERE id = $1",
                                user_id
                            )
                            if result:
                                lag = (time.time() - write_time) * 1000
                                replication_lags.append(lag)
                                successful += 1
                                break
                            await asyncio.sleep(poll_interval)
                            elapsed += poll_interval
                        else:
                            failed += 1
                            errors.append(f"Replication timeout for iteration {i}")
                        
                        latencies.append((time.time() - write_start) * 1000)
                        
                    except Exception as e:
                        errors.append(str(e))
                        failed += 1
        
        actual_duration = time.time() - start_time
        total_requests = successful + failed
        avg_lag = statistics.mean(replication_lags) if replication_lags else 0
        
        print(f"  Average replication lag: {avg_lag:.2f}ms")
        print(f"  Max replication lag: {max(replication_lags):.2f}ms" if replication_lags else "  No successful measurements")
        
        return LoadTestResult(
            scenario_name="Cross-Region Replication Lag",
            total_requests=total_requests,
            successful_requests=successful,
            failed_requests=failed,
            avg_response_time_ms=statistics.mean(latencies) if latencies else 0,
            p50_response_time_ms=statistics.median(latencies) if latencies else 0,
            p95_response_time_ms=self._percentile(latencies, 95) if latencies else 0,
            p99_response_time_ms=self._percentile(latencies, 99) if latencies else 0,
            requests_per_second=total_requests / actual_duration,
            errors=list(set(errors))[:10],
            start_time=datetime.fromtimestamp(start_time).isoformat(),
            end_time=datetime.now().isoformat(),
            duration_seconds=actual_duration,
            replication_lag_ms=avg_lag
        )
    
    async def test_10x_traffic_spike(self, base_rps: int = 1000, 
                                     spike_duration: int = 30) -> LoadTestResult:
        """
        Test system's ability to handle 10x traffic spike.
        """
        print(f"\n{'='*60}")
        print(f"Testing 10x Traffic Spike: {base_rps} -> {base_rps * 10} RPS")
        print(f"{'='*60}")
        
        start_time = time.time()
        latencies = []
        errors = []
        successful = 0
        failed = 0
        
        spike_rps = base_rps * 10
        end_time = start_time + spike_duration
        
        async def spike_operation():
            try:
                pool = self.replica_pool if random.random() < 0.9 else self.primary_pool
                
                async with pool.acquire() as conn:
                    user_id = random.randint(1, 1000000)
                    
                    start = time.time()
                    # Mix of reads and writes
                    if random.random() < 0.1:  # 10% writes
                        await conn.execute(
                            "INSERT INTO posts (user_id, content, visibility) VALUES ($1, $2, 'public')",
                            user_id, f"Spike test {datetime.now().isoformat()}"
                        )
                    else:
                        await conn.fetch(
                            "SELECT * FROM posts WHERE user_id = $1 ORDER BY created_at DESC LIMIT 10",
                            user_id
                        )
                    
                    latency = (time.time() - start) * 1000
                    latencies.append(latency)
                    return True
            except Exception as e:
                errors.append(str(e))
                return False
        
        tasks = []
        while time.time() < end_time:
            task = asyncio.create_task(spike_operation())
            tasks.append(task)
            await asyncio.sleep(1.0 / spike_rps)
            
            if len(tasks) > 500:
                completed = [t for t in tasks if t.done()]
                for t in completed:
                    if await t:
                        successful += 1
                    else:
                        failed += 1
                tasks = [t for t in tasks if not t.done()]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if r is True:
                successful += 1
            elif r is False:
                failed += 1
            elif isinstance(r, Exception):
                errors.append(str(r))
                failed += 1
        
        actual_duration = time.time() - start_time
        total_requests = successful + failed
        
        return LoadTestResult(
            scenario_name="10x Traffic Spike",
            total_requests=total_requests,
            successful_requests=successful,
            failed_requests=failed,
            avg_response_time_ms=statistics.mean(latencies) if latencies else 0,
            p50_response_time_ms=statistics.median(latencies) if latencies else 0,
            p95_response_time_ms=self._percentile(latencies, 95) if latencies else 0,
            p99_response_time_ms=self._percentile(latencies, 99) if latencies else 0,
            requests_per_second=total_requests / actual_duration,
            errors=list(set(errors))[:10],
            start_time=datetime.fromtimestamp(start_time).isoformat(),
            end_time=datetime.now().isoformat(),
            duration_seconds=actual_duration
        )
    
    async def _get_shard_stats(self) -> Optional[Dict]:
        """Get current shard statistics if sharding is enabled"""
        try:
            async with self.primary_pool.acquire() as conn:
                # Check if user_shard_mapping table exists
                exists = await conn.fetchval(
                    "SELECT EXISTS (SELECT 1 FROM pg_tables WHERE tablename = 'user_shard_mapping')"
                )
                
                if not exists:
                    return None
                
                # Get distribution of users across shards
                rows = await conn.fetch(
                    "SELECT physical_shard_id, COUNT(*) as user_count "
                    "FROM user_shard_mapping GROUP BY physical_shard_id ORDER BY physical_shard_id"
                )
                
                return {
                    "shard_distribution": [
                        {"shard_id": r["physical_shard_id"], "users": r["user_count"]} 
                        for r in rows
                    ]
                }
        except Exception:
            return None
    
    @staticmethod
    def _percentile(data: List[float], percentile: int) -> float:
        """Calculate percentile from a list of values"""
        if not data:
            return 0
        sorted_data = sorted(data)
        index = (percentile / 100) * (len(sorted_data) - 1)
        lower = int(index)
        upper = lower + 1
        if upper >= len(sorted_data):
            return sorted_data[-1]
        weight = index - lower
        return sorted_data[lower] * (1 - weight) + sorted_data[upper] * weight
    
    def print_results(self, result: LoadTestResult):
        """Print formatted test results"""
        print(f"\n{'-'*60}")
        print(f"Results: {result.scenario_name}")
        print(f"{'-'*60}")
        print(f"Total Requests:     {result.total_requests:,}")
        print(f"Successful:         {result.successful_requests:,} ({result.successful_requests/result.total_requests*100:.1f}%)")
        print(f"Failed:             {result.failed_requests:,} ({result.failed_requests/result.total_requests*100:.1f}%)")
        print(f"Requests/Second:    {result.requests_per_second:.2f}")
        print(f"Avg Response Time:  {result.avg_response_time_ms:.2f}ms")
        print(f"P50 Response Time:  {result.p50_response_time_ms:.2f}ms")
        print(f"P95 Response Time:  {result.p95_response_time_ms:.2f}ms")
        print(f"P99 Response Time:  {result.p99_response_time_ms:.2f}ms")
        
        if result.shard_stats:
            print(f"\nShard Distribution:")
            for shard in result.shard_stats.get("shard_distribution", []):
                print(f"  Shard {shard['shard_id']}: {shard['users']:,} users")
        
        if result.replication_lag_ms:
            print(f"\nAvg Replication Lag: {result.replication_lag_ms:.2f}ms")
        
        if result.errors:
            print(f"\nErrors ({len(result.errors)} unique):")
            for error in result.errors[:5]:
                print(f"  - {error[:100]}")
        print(f"{'-'*60}\n")
    
    def generate_report(self, output_file: str = "load_test_report.json"):
        """Generate JSON report of all test results"""
        report = {
            "generated_at": datetime.now().isoformat(),
            "test_count": len(self.results),
            "results": [asdict(r) for r in self.results],
            "summary": {
                "total_requests": sum(r.total_requests for r in self.results),
                "total_successful": sum(r.successful_requests for r in self.results),
                "total_failed": sum(r.failed_requests for r in self.results),
                "overall_success_rate": sum(r.successful_requests for r in self.results) / 
                                       max(sum(r.total_requests for r in self.results), 1) * 100,
                "avg_response_time_ms": statistics.mean([r.avg_response_time_ms for r in self.results]) if self.results else 0
            }
        }
        
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\nReport saved to: {output_file}")
        return report


async def main():
    parser = argparse.ArgumentParser(
        description='Load Testing for Phase 3 Database Scaling',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run all tests with default settings
  python load_test_phase3.py
  
  # Run specific test
  python load_test_phase3.py --test spike --duration 60
  
  # Custom database connection
  python load_test_phase3.py --primary-dsn "postgresql://user:pass@localhost:5432/db"
        """
    )
    parser.add_argument('--primary-dsn', default='postgresql://postgres:postgres@localhost:5432/social_media',
                       help='Primary database DSN (default: localhost)')
    parser.add_argument('--replica-dsn', default=None,
                       help='Replica database DSN (defaults to primary)')
    parser.add_argument('--test', choices=['write', 'read', 'shard', 'replication', 'spike', 'all'],
                       default='all', help='Which test to run (default: all)')
    parser.add_argument('--duration', type=int, default=30,
                       help='Test duration in seconds (default: 30)')
    parser.add_argument('--rps', type=int, default=1000,
                       help='Target requests per second (default: 1000)')
    parser.add_argument('--output', default='load_test_report.json',
                       help='Output file for results (default: load_test_report.json)')
    parser.add_argument('--skip-setup', action='store_true',
                       help='Skip database setup (assume schema exists)')
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("PHASE 3: LOAD TESTING & CAPACITY VALIDATION")
    print("Database Clustering and Scaling for Social Media Platform")
    print("="*60 + "\n")
    
    # Initialize tester
    tester = DatabaseLoadTester(args.primary_dsn, args.replica_dsn)
    
    try:
        await tester.init_connection_pool()
        
        # Run requested tests
        if args.test in ['write', 'all']:
            result = await tester.test_write_throughput(
                duration_seconds=args.duration,
                target_rps=args.rps
            )
            tester.results.append(result)
            tester.print_results(result)
        
        if args.test in ['read', 'all']:
            result = await tester.test_read_scaling(
                duration_seconds=args.duration,
                target_rps=args.rps * 5,  # Higher RPS for reads
                read_replica_count=3
            )
            tester.results.append(result)
            tester.print_results(result)
        
        if args.test in ['shard', 'all']:
            result = await tester.test_shard_routing(
                duration_seconds=args.duration // 2,
                concurrent_users=100
            )
            tester.results.append(result)
            tester.print_results(result)
        
        if args.test in ['replication', 'all']:
            result = await tester.test_replication_lag()
            tester.results.append(result)
            tester.print_results(result)
        
        if args.test in ['spike', 'all']:
            result = await tester.test_10x_traffic_spike(
                base_rps=args.rps,
                spike_duration=args.duration
            )
            tester.results.append(result)
            tester.print_results(result)
        
        # Generate report
        report = tester.generate_report(args.output)
        
        # Print summary
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print(f"Tests Completed:    {report['summary']['test_count']}")
        print(f"Total Requests:     {report['summary']['total_requests']:,}")
        print(f"Successful:         {report['summary']['total_successful']:,}")
        print(f"Failed:             {report['summary']['total_failed']:,}")
        print(f"Success Rate:       {report['summary']['overall_success_rate']:.2f}%")
        print(f"Avg Response Time:  {report['summary']['avg_response_time_ms']:.2f}ms")
        print("="*60)
        
        # Validate success criteria
        print("\n" + "="*60)
        print("SUCCESS CRITERIA VALIDATION")
        print("="*60)
        
        all_pass = True
        
        # Check 10x spike handling
        spike_result = next((r for r in tester.results if r.scenario_name == "10x Traffic Spike"), None)
        if spike_result:
            if spike_result.failed_requests / max(spike_result.total_requests, 1) < 0.05:  # < 5% failure
                print("✅ 10x Traffic Spike: PASSED (handles spike with <5% failure)")
            else:
                print("❌ 10x Traffic Spike: FAILED (>5% failure rate)")
                all_pass = False
        
        # Check replication lag
        repl_result = next((r for r in tester.results if r.scenario_name == "Cross-Region Replication Lag"), None)
        if repl_result and repl_result.replication_lag_ms:
            if repl_result.replication_lag_ms < 1000:  # < 1 second
                print("✅ Cross-Region Replication: PASSED (<1s lag)")
            else:
                print("❌ Cross-Region Replication: FAILED (>1s lag)")
                all_pass = False
        
        # Check read scaling
        read_result = next((r for r in tester.results if r.scenario_name == "Read Scaling (Feed Load)"), None)
        if read_result:
            if read_result.p95_response_time_ms < 100:  # < 100ms p95
                print("✅ Read Scaling: PASSED (P95 < 100ms)")
            else:
                print("⚠️  Read Scaling: WARNING (P95 > 100ms)")
                # Don't fail on this, it's a soft target
        
        if all_pass:
            print("\n🎉 All critical success criteria passed!")
        else:
            print("\n⚠️ Some success criteria not met - review recommended")
        
        print("="*60)
        
        return 0 if all_pass else 1
        
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        await tester.cleanup()


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
