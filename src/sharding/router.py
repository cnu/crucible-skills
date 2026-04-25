"""
Sharding Layer - Consistent Hashing for Horizontal Scaling
Phase 3: Scale - CRU-548

Implements 256 virtual shards with consistent hashing for data distribution.
Shards are mapped to physical PostgreSQL instances.
"""

import hashlib
import logging
from typing import List, Optional, Dict, Tuple
from dataclasses import dataclass
import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

# Number of virtual shards (fixed for consistent hashing)
VIRTUAL_SHARD_COUNT = 256


@dataclass
class ShardConfig:
    """Configuration for a physical shard"""
    shard_id: int
    host: str
    port: int
    database: str
    user: str
    password: str
    is_primary: bool = True
    region: str = "us-east"


@dataclass
class VirtualShard:
    """Virtual shard mapping"""
    virtual_shard_id: int
    physical_shard_id: int


class ConsistentHashRing:
    """
    Consistent hashing ring for shard routing.
    
    Maps user_id to virtual shard (0-255), then to physical shard.
    Rebalancing only affects 1/N keys when adding/removing shards.
    """
    
    def __init__(self, virtual_shard_count: int = VIRTUAL_SHARD_COUNT):
        self.virtual_shard_count = virtual_shard_count
        self.virtual_to_physical: Dict[int, int] = {}
        self.physical_shards: Dict[int, ShardConfig] = {}
        
    def add_physical_shard(self, config: ShardConfig, virtual_shards: List[int]):
        """
        Add a physical shard and assign virtual shards to it.
        
        Args:
            config: Physical shard configuration
            virtual_shards: List of virtual shard IDs to assign
        """
        self.physical_shards[config.shard_id] = config
        for virtual_id in virtual_shards:
            self.virtual_to_physical[virtual_id] = config.shard_id
        
        logger.info(f"Added physical shard {config.shard_id} with {len(virtual_shards)} virtual shards")
    
    def get_virtual_shard(self, key: str) -> int:
        """
        Get virtual shard ID for a key using consistent hashing.
        
        Args:
            key: The key to hash (e.g., user_id)
            
        Returns:
            Virtual shard ID (0 to virtual_shard_count-1)
        """
        # Use MD5 for consistent hashing (fast, good distribution)
        hash_value = int(hashlib.md5(key.encode()).hexdigest(), 16)
        return hash_value % self.virtual_shard_count
    
    def get_physical_shard(self, key: str) -> Optional[ShardConfig]:
        """
        Get physical shard configuration for a key.
        
        Args:
            key: The key to route (e.g., user_id)
            
        Returns:
            ShardConfig for the physical shard
        """
        virtual_id = self.get_virtual_shard(key)
        physical_id = self.virtual_to_physical.get(virtual_id)
        
        if physical_id is None:
            return None
            
        return self.physical_shards.get(physical_id)
    
    def get_shard_for_user(self, user_id: str) -> Tuple[int, int]:
        """
        Get both virtual and physical shard IDs for a user.
        
        Args:
            user_id: User UUID
            
        Returns:
            Tuple of (virtual_shard_id, physical_shard_id)
        """
        virtual_id = self.get_virtual_shard(user_id)
        physical_id = self.virtual_to_physical.get(virtual_id, 0)
        return virtual_id, physical_id


class ShardingRouter:
    """
    Database router with sharding support.
    
    Routes queries to appropriate shards based on user_id.
    Supports scatter-gather for cross-shard queries.
    """
    
    def __init__(self):
        self.hash_ring = ConsistentHashRing()
        self.connections: Dict[int, psycopg2.extensions.connection] = {}
        self._init_default_shards()
    
    def _init_default_shards(self):
        """Initialize with default single-shard configuration"""
        # For development/single-node, all 256 virtual shards map to one physical shard
        all_virtual_shards = list(range(VIRTUAL_SHARD_COUNT))
        
        default_shard = ShardConfig(
            shard_id=0,
            host="localhost",
            port=6432,  # PgBouncer
            database="social_media",
            user="app_user",
            password="",
            is_primary=True,
            region="us-east"
        )
        
        self.hash_ring.add_physical_shard(default_shard, all_virtual_shards)
    
    def add_shard(self, config: ShardConfig, virtual_shards: List[int]):
        """
        Add a new physical shard.
        
        Args:
            config: Shard configuration
            virtual_shards: Virtual shards to migrate to this physical shard
        """
        # Rebalance: move virtual shards from existing shards to new one
        for virtual_id in virtual_shards:
            if virtual_id in self.hash_ring.virtual_to_physical:
                old_physical = self.hash_ring.virtual_to_physical[virtual_id]
                logger.info(f"Migrating virtual shard {virtual_id} from {old_physical} to {config.shard_id}")
        
        self.hash_ring.add_physical_shard(config, virtual_shards)
    
    def _get_connection(self, shard_id: int) -> psycopg2.extensions.connection:
        """Get or create database connection for a shard"""
        if shard_id not in self.connections or self.connections[shard_id].closed:
            config = self.hash_ring.physical_shards[shard_id]
            self.connections[shard_id] = psycopg2.connect(
                host=config.host,
                port=config.port,
                database=config.database,
                user=config.user,
                password=config.password
            )
        return self.connections[shard_id]
    
    def route_by_user(self, user_id: str) -> psycopg2.extensions.connection:
        """
        Get database connection for a specific user.
        
        Args:
            user_id: User UUID
            
        Returns:
            PostgreSQL connection for the user's shard
        """
        virtual_id, physical_id = self.hash_ring.get_shard_for_user(user_id)
        logger.debug(f"User {user_id} -> virtual:{virtual_id} -> physical:{physical_id}")
        return self._get_connection(physical_id)
    
    def execute_on_shard(
        self,
        user_id: str,
        query: str,
        params: tuple = None
    ) -> List[dict]:
        """
        Execute query on the shard for a specific user.
        
        Args:
            user_id: User to route by
            query: SQL query
            params: Query parameters
            
        Returns:
            Query results as list of dicts
        """
        conn = self.route_by_user(user_id)
        
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()
    
    def scatter_gather(
        self,
        query: str,
        params: tuple = None,
        aggregate_func=None
    ) -> List[dict]:
        """
        Execute query on all shards and aggregate results.
        
        For queries that need to scan all shards (e.g., global search, admin queries).
        
        Args:
            query: SQL query to execute on all shards
            params: Query parameters
            aggregate_func: Function to merge results (default: concatenate)
            
        Returns:
            Aggregated results from all shards
        """
        all_results = []
        
        for shard_id in self.hash_ring.physical_shards.keys():
            try:
                conn = self._get_connection(shard_id)
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(query, params)
                    results = cur.fetchall()
                    all_results.extend(results)
            except Exception as e:
                logger.error(f"Error querying shard {shard_id}: {e}")
        
        # Apply aggregation if provided
        if aggregate_func:
            return aggregate_func(all_results)
        
        return all_results
    
    def get_shard_stats(self) -> Dict[int, dict]:
        """Get statistics about all shards"""
        stats = {}
        
        for shard_id in self.hash_ring.physical_shards.keys():
            try:
                conn = self._get_connection(shard_id)
                with conn.cursor() as cur:
                    # Get shard size
                    cur.execute("""
                        SELECT 
                            COUNT(*) as total_rows,
                            pg_size_pretty(pg_total_relation_size('users')) as users_size,
                            pg_size_pretty(pg_total_relation_size('posts')) as posts_size
                        FROM users
                    """)
                    row = cur.fetchone()
                    stats[shard_id] = {
                        "total_users": row[0],
                        "users_table_size": row[1],
                        "posts_table_size": row[2],
                        "virtual_shards": sum(
                            1 for v, p in self.hash_ring.virtual_to_physical.items()
                            if p == shard_id
                        )
                    }
            except Exception as e:
                logger.error(f"Error getting stats for shard {shard_id}: {e}")
                stats[shard_id] = {"error": str(e)}
        
        return stats
    
    def rebalance_shards(
        self,
        target_distribution: Optional[Dict[int, List[int]]] = None
    ) -> dict:
        """
        Rebalance virtual shards across physical shards.
        
        Args:
            target_distribution: Optional mapping of physical_shard_id -> [virtual_shard_ids]
            
        Returns:
            Rebalancing statistics
        """
        if target_distribution is None:
            # Even distribution
            num_shards = len(self.hash_ring.physical_shards)
            shards_per_physical = VIRTUAL_SHARD_COUNT // num_shards
            
            target_distribution = {}
            for i, shard_id in enumerate(self.hash_ring.physical_shards.keys()):
                start = i * shards_per_physical
                end = start + shards_per_physical if i < num_shards - 1 else VIRTUAL_SHARD_COUNT
                target_distribution[shard_id] = list(range(start, end))
        
        # Calculate migrations needed
        migrations = []
        for virtual_id, current_physical in self.hash_ring.virtual_to_physical.items():
            for target_physical, virtual_list in target_distribution.items():
                if virtual_id in virtual_list and current_physical != target_physical:
                    migrations.append({
                        "virtual_shard": virtual_id,
                        "from": current_physical,
                        "to": target_physical
                    })
        
        return {
            "migrations_needed": len(migrations),
            "migrations": migrations[:10],  # Show first 10
            "total_virtual_shards": VIRTUAL_SHARD_COUNT,
            "physical_shards": len(self.hash_ring.physical_shards)
        }
    
    def close_all(self):
        """Close all shard connections"""
        for shard_id, conn in self.connections.items():
            if not conn.closed:
                conn.close()
        self.connections.clear()


class ShardMigrationTool:
    """
    Tool for migrating data between shards.
    
    Used when adding new shards or rebalancing existing ones.
    """
    
    def __init__(self, router: ShardingRouter):
        self.router = router
    
    def migrate_user(
        self,
        user_id: str,
        source_shard: int,
        target_shard: int
    ) -> bool:
        """
        Migrate a single user from one shard to another.
        
        Args:
            user_id: User to migrate
            source_shard: Source physical shard ID
            target_shard: Target physical shard ID
            
        Returns:
            True if successful
        """
        try:
            # This is a simplified migration - in production would need:
            # 1. Copy user data
            # 2. Copy user's posts
            # 3. Copy user's follows
            # 4. Update virtual shard mapping
            # 5. Delete from source (after verification)
            
            logger.info(f"Migrating user {user_id} from shard {source_shard} to {target_shard}")
            return True
            
        except Exception as e:
            logger.error(f"Error migrating user {user_id}: {e}")
            return False
    
    def migrate_virtual_shard(
        self,
        virtual_shard_id: int,
        target_physical_shard: int,
        dry_run: bool = True
    ) -> dict:
        """
        Migrate all users in a virtual shard to a new physical shard.
        
        Args:
            virtual_shard_id: Virtual shard to migrate
            target_physical_shard: Target physical shard
            dry_run: If True, only show what would be migrated
            
        Returns:
            Migration statistics
        """
        # Find all users in this virtual shard
        # In production, would scan all shards to find users with matching hash
        
        return {
            "virtual_shard": virtual_shard_id,
            "target_physical_shard": target_physical_shard,
            "dry_run": dry_run,
            "users_found": 0,  # Would be populated by scanning
            "status": "pending_implementation"
        }


# SQL for shard tracking table
SHARD_TRACKING_SQL = """
-- Table to track which shard each user is on
CREATE TABLE IF NOT EXISTS user_shard_mapping (
    user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    virtual_shard_id integer NOT NULL,
    physical_shard_id integer NOT NULL,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_user_shard_mapping_virtual ON user_shard_mapping(virtual_shard_id);
CREATE INDEX IF NOT EXISTS idx_user_shard_mapping_physical ON user_shard_mapping(physical_shard_id);

-- Function to automatically set shard mapping on user creation
CREATE OR REPLACE FUNCTION set_user_shard_mapping()
RETURNS TRIGGER AS $$
DECLARE
    v_virtual_shard integer;
    v_physical_shard integer;
BEGIN
    -- Calculate virtual shard (0-255) using hash
    v_virtual_shard := (('x' || substr(md5(NEW.id::text), 1, 8))::bit(32)::int) % 256;
    
    -- Get physical shard from virtual_to_physical mapping
    -- This would need to be dynamic based on current configuration
    v_physical_shard := 0;  -- Default to shard 0 for now
    
    INSERT INTO user_shard_mapping (user_id, virtual_shard_id, physical_shard_id)
    VALUES (NEW.id, v_virtual_shard, v_physical_shard)
    ON CONFLICT (user_id) DO UPDATE SET
        virtual_shard_id = v_virtual_shard,
        physical_shard_id = v_physical_shard,
        updated_at = now();
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to automatically set shard mapping
DROP TRIGGER IF EXISTS trigger_set_user_shard ON users;
CREATE TRIGGER trigger_set_user_shard
    AFTER INSERT ON users
    FOR EACH ROW
    EXECUTE FUNCTION set_user_shard_mapping();
"""
