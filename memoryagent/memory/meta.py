"""Meta memory implementation - strategy config and decay parameters."""

import json
from typing import List, Optional, Dict, Any
from datetime import datetime

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)
from memoryagent.storage.sqlite import SQLiteStore


class MetaMemory(BaseMemoryStore):
    """Meta memory store for strategy configuration and decay parameters.

    Meta memory stores "memories about memories" - metadata about how the
    memory system is configured, what strategies work best, attention
    weights, and decay parameters.

    Characteristics:
    - Stores system-level configuration
    - Attention weights for memory retrieval
    - Decay parameters per memory type
    - Performance metrics and optimization data
    - Strategy effectiveness tracking
    """

    def __init__(
        self,
        db_path: str = ":memory:",
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize meta memory.

        Args:
            db_path: Path to SQLite database (default: in-memory)
            config: Additional configuration
        """
        super().__init__(layer=MemoryLayer.META, config=config)
        self.db_path = db_path

        # SQLite store for persistence
        self._store: Optional[SQLiteStore] = None

        # Cached configuration (loaded on initialize)
        self._attention_weights: Dict[str, float] = {
            "semantic": 0.4,
            "recency": 0.2,
            "profile_match": 0.2,
            "frequency": 0.2
        }

        self._decay_parameters: Dict[str, Dict[str, float]] = {
            "sensory": {"half_life": 0.083, "lambda": 8.3},  # 5 minutes
            "working": {"half_life": 0.5, "lambda": 1.39},    # 30 minutes
            "short_term": {"half_life": 12.0, "lambda": 0.058},  # 12 hours
            "long_term": {"half_life": 720.0, "lambda": 0.001}  # 30 days
        }

        self._strategy_config: Dict[str, Any] = {
            "promotion_threshold": 0.7,
            "consolidation_interval": 3600,
            "max_working_capacity": 7,
            "sensory_ttl": 300,
            "short_term_ttl": 86400
        }

    async def initialize(self) -> None:
        """Initialize meta memory and load configuration."""
        await super().initialize()

        self._store = SQLiteStore(db_path=self.db_path)
        await self._store.initialize()

        # Create tables
        await self._store.execute("""
            CREATE TABLE IF NOT EXISTS meta_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        await self._store.execute("""
            CREATE TABLE IF NOT EXISTS meta_memories (
                id TEXT PRIMARY KEY,
                category TEXT NOT NULL,
                content TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                metadata TEXT
            )
        """)

        # Load existing configuration
        await self._load_config()

    async def store(self, record: MemoryRecord) -> bool:
        """Store a meta memory record.

        Args:
            record: Memory record to store

        Returns:
            True if storage succeeded
        """
        try:
            if not self._store:
                return False

            # Set timestamp if not already set
            if not record.timestamp:
                record.timestamp = datetime.utcnow()

            # Set default type
            if not record.memory_type:
                record.memory_type = MemoryType.META

            # Store in meta_memories table
            category = record.metadata.get("category", "general") if record.metadata else "general"

            await self._store.execute(
                """INSERT OR REPLACE INTO meta_memories
                   (id, category, content, timestamp, metadata)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    record.id,
                    category,
                    record.content,
                    record.timestamp.isoformat(),
                    json.dumps(record.metadata) if record.metadata else None
                )
            )

            return True
        except Exception as e:
            print(f"Error storing meta memory: {e}")
            return False

    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a meta memory record.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            Memory record if found, None otherwise
        """
        if not self._store:
            return None

        rows = await self._store.fetch(
            "SELECT * FROM meta_memories WHERE id = ?",
            (memory_id,)
        )

        if rows:
            return self._row_to_record(rows[0])
        return None

    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search meta memories.

        Args:
            query: Search parameters

        Returns:
            List of matching search results
        """
        if not self._store:
            return []

        conditions = ["1=1"]
        params = []

        if query.query_text:
            conditions.append("content LIKE ?")
            params.append(f"%{query.query_text}%")

        # Filter by category if in metadata
        if query.metadata and "category" in query.metadata:
            conditions.append("category = ?")
            params.append(query.metadata["category"])

        where_clause = " AND ".join(conditions)

        rows = await self._store.fetch(
            f"SELECT * FROM meta_memories WHERE {where_clause} ORDER BY timestamp DESC",
            tuple(params)
        )

        results = []
        for row in rows:
            record = self._row_to_record(row)
            results.append(MemorySearchResult(
                memory=record,
                relevance_score=0.8,  # Meta memories are always relevant
                matched_layer=MemoryLayer.META
            ))

        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, memory_id: str) -> bool:
        """Delete a meta memory record.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if deletion succeeded
        """
        if not self._store:
            return False

        await self._store.execute(
            "DELETE FROM meta_memories WHERE id = ?",
            (memory_id,)
        )
        return True

    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Meta memory doesn't promote to other layers.

        Args:
            memory_id: Unique identifier for the memory
            target_layer: Target layer

        Returns:
            False - meta memory doesn't promote
        """
        return False

    async def get_attention_weights(self) -> Dict[str, float]:
        """Get current attention weights for relevance scoring.

        Returns:
            Dictionary of attention weights (semantic, recency, profile_match, frequency)
        """
        return self._attention_weights.copy()

    async def set_attention_weights(self, weights: Dict[str, float]) -> bool:
        """Update attention weights for relevance scoring.

        Args:
            weights: Dictionary of attention weights

        Returns:
            True if update succeeded
        """
        if not self._store:
            return False

        # Normalize weights to sum to 1.0
        total = sum(weights.values())
        if total > 0:
            weights = {k: v / total for k, v in weights.items()}

        self._attention_weights = weights

        # Persist to database
        await self._store.execute(
            """INSERT OR REPLACE INTO meta_config (key, value, updated_at)
               VALUES (?, ?, ?)""",
            ("attention_weights", json.dumps(weights), datetime.utcnow().isoformat())
        )

        return True

    async def get_decay_parameters(self, layer: str) -> Optional[Dict[str, float]]:
        """Get decay parameters for a specific layer.

        Args:
            layer: Memory layer name (sensory, working, short_term, long_term)

        Returns:
            Dictionary with half_life and lambda values, or None if not found
        """
        return self._decay_parameters.get(layer)

    async def set_decay_parameters(self, layer: str, params: Dict[str, float]) -> bool:
        """Update decay parameters for a specific layer.

        Args:
            layer: Memory layer name
            params: Dictionary with half_life and lambda values

        Returns:
            True if update succeeded
        """
        if not self._store:
            return False

        self._decay_parameters[layer] = params

        # Persist to database
        await self._store.execute(
            """INSERT OR REPLACE INTO meta_config (key, value, updated_at)
               VALUES (?, ?, ?)""",
            (f"decay_{layer}", json.dumps(params), datetime.utcnow().isoformat())
        )

        return True

    async def get_strategy_config(self) -> Dict[str, Any]:
        """Get current strategy configuration.

        Returns:
            Dictionary of strategy parameters
        """
        return self._strategy_config.copy()

    async def update_strategy_config(self, config: Dict[str, Any]) -> bool:
        """Update strategy configuration.

        Args:
            config: Dictionary of strategy parameters to update

        Returns:
            True if update succeeded
        """
        if not self._store:
            return False

        self._strategy_config.update(config)

        # Persist to database
        await self._store.execute(
            """INSERT OR REPLACE INTO meta_config (key, value, updated_at)
               VALUES (?, ?, ?)""",
            ("strategy_config", json.dumps(self._strategy_config), datetime.utcnow().isoformat())
        )

        return True

    async def clear(self) -> bool:
        """Clear all meta memories (preserves config)."""
        if self._store:
            await self._store.execute("DELETE FROM meta_memories")
            return True
        return False

    async def close(self) -> None:
        """Close database connection."""
        if self._store:
            await self._store.close()

    async def _load_config(self) -> None:
        """Load configuration from database."""
        if not self._store:
            return

        # Load attention weights
        rows = await self._store.fetch(
            "SELECT value FROM meta_config WHERE key = ?",
            ("attention_weights",)
        )
        if rows:
            try:
                self._attention_weights = json.loads(rows[0]["value"])
            except json.JSONDecodeError:
                pass

        # Load decay parameters
        rows = await self._store.fetch(
            "SELECT key, value FROM meta_config WHERE key LIKE 'decay_%'"
        )
        for row in rows:
            try:
                layer = row["key"].replace("decay_", "")
                self._decay_parameters[layer] = json.loads(row["value"])
            except json.JSONDecodeError:
                pass

        # Load strategy config
        rows = await self._store.fetch(
            "SELECT value FROM meta_config WHERE key = ?",
            ("strategy_config",)
        )
        if rows:
            try:
                self._strategy_config = json.loads(rows[0]["value"])
            except json.JSONDecodeError:
                pass

    def _row_to_record(self, row: Dict[str, Any]) -> MemoryRecord:
        """Convert database row to MemoryRecord."""
        return MemoryRecord(
            id=row["id"],
            user_id="system",  # Meta memories are system-owned
            content=row["content"],
            memory_type=MemoryType.META,
            timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else None,
            metadata=json.loads(row["metadata"]) if row.get("metadata") else None
        )

    async def get_stats(self) -> Dict[str, Any]:
        """Get meta memory statistics."""
        stats = await super().get_stats()

        count = 0
        if self._store:
            rows = await self._store.fetch("SELECT COUNT(*) as count FROM meta_memories")
            count = rows[0]["count"] if rows else 0

        stats.update({
            "db_path": self.db_path,
            "count": count,
            "attention_weights": self._attention_weights,
            "strategy_config": self._strategy_config
        })
        return stats
