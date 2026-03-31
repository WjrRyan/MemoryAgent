"""Short-term memory implementation - SQLite-backed with time decay."""

import sqlite3
import json
import math
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)
from memoryagent.storage.sqlite import SQLiteStore


class ShortTermMemory(BaseMemoryStore):
    """Short-term memory store with time-decay scoring.

    Characteristics:
    - SQLite-backed persistence
    - 24-hour TTL by default
    - Time-decay scoring for relevance
    - Supports recent() method for temporal queries
    - Promotes consolidated memories to long-term storage
    """

    def __init__(
        self,
        db_path: str = ":memory:",
        ttl_hours: int = 24,
        decay_half_life: float = 12.0,
        promotion_threshold: float = 0.7,
        consolidation_interval: int = 3600,
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize short-term memory.

        Args:
            db_path: Path to SQLite database (default: in-memory)
            ttl_hours: Time-to-live in hours (default: 24)
            decay_half_life: Half-life for decay calculation in hours (default: 12)
            promotion_threshold: Importance score for promotion to long-term
            consolidation_interval: Seconds between consolidation runs (default: 3600)
            config: Additional configuration
        """
        super().__init__(layer=MemoryLayer.SHORT_TERM, config=config)
        self.db_path = db_path
        self.ttl_hours = ttl_hours
        self.decay_half_life = decay_half_life
        self.promotion_threshold = promotion_threshold
        self.consolidation_interval = consolidation_interval

        # SQLite store for persistence
        self._store: Optional[SQLiteStore] = None

        # Callback for promoting to long-term memory
        self._promotion_callback = None

    def set_promotion_callback(self, callback):
        """Set callback for promoting memories to long-term memory."""
        self._promotion_callback = callback

    async def initialize(self) -> None:
        """Initialize short-term memory and database."""
        await super().initialize()

        self._store = SQLiteStore(db_path=self.db_path)
        await self._store.initialize()

        # Create table for short-term memories
        await self._store.execute("""
            CREATE TABLE IF NOT EXISTS short_term_memories (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                content TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                importance_score REAL,
                access_count INTEGER DEFAULT 0,
                timestamp TEXT NOT NULL,
                last_accessed TEXT,
                embedding_id TEXT,
                metadata TEXT,
                decay_score REAL DEFAULT 1.0,
                INDEX(user_id, timestamp)
            )
        """)

        # Create index for user_id lookups
        await self._store.execute("""
            CREATE INDEX IF NOT EXISTS idx_stm_user
            ON short_term_memories(user_id, timestamp DESC)
        """)

    async def store(self, record: MemoryRecord) -> bool:
        """Store a record in short-term memory.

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

            # Set default type if not specified
            if not record.memory_type:
                record.memory_type = MemoryType.SHORT_TERM

            # Calculate initial decay score
            decay_score = 1.0

            await self._store.execute(
                """INSERT OR REPLACE INTO short_term_memories
                   (id, user_id, content, memory_type, importance_score,
                    access_count, timestamp, last_accessed, embedding_id,
                    metadata, decay_score)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record.id,
                    record.user_id,
                    record.content,
                    record.memory_type.value,
                    record.importance_score,
                    record.access_count,
                    record.timestamp.isoformat(),
                    record.last_accessed.isoformat() if record.last_accessed else None,
                    record.embedding_id,
                    json.dumps(record.metadata) if record.metadata else None,
                    decay_score
                )
            )

            return True
        except Exception as e:
            print(f"Error storing short-term memory: {e}")
            return False

    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a record from short-term memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            Memory record if found, None otherwise
        """
        if not self._store:
            return None

        rows = await self._store.fetch(
            "SELECT * FROM short_term_memories WHERE id = ?",
            (memory_id,)
        )

        if rows:
            # Update access metadata
            await self._store.execute(
                "UPDATE short_term_memories SET access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                (datetime.utcnow().isoformat(), memory_id)
            )

            return self._row_to_record(rows[0])
        return None

    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search short-term memories.

        Args:
            query: Search parameters

        Returns:
            List of matching search results
        """
        if not self._store:
            return []

        # Build SQL query with filters
        conditions = ["1=1"]
        params = []

        if query.user_id:
            conditions.append("user_id = ?")
            params.append(query.user_id)

        if query.memory_type:
            conditions.append("memory_type = ?")
            params.append(query.memory_type.value)

        if query.start_time:
            conditions.append("timestamp >= ?")
            params.append(query.start_time.isoformat())

        if query.end_time:
            conditions.append("timestamp <= ?")
            params.append(query.end_time.isoformat())

        where_clause = " AND ".join(conditions)

        # Fetch candidates
        rows = await self._store.fetch(
            f"SELECT * FROM short_term_memories WHERE {where_clause} ORDER BY timestamp DESC",
            tuple(params)
        )

        # Filter and score results
        results = []
        for row in rows:
            record = self._row_to_record(row)

            # Check TTL
            if record.timestamp:
                age = (datetime.utcnow() - record.timestamp).total_seconds() / 3600
                if age > self.ttl_hours:
                    continue

            # Text search
            if query.query_text:
                text_lower = query.query_text.lower()
                if not (text_lower in (record.content or "").lower() or
                        any(text_lower in str(v).lower() for v in (record.metadata or {}).values())):
                    continue

            # Calculate relevance with time decay
            relevance = self._calculate_relevance(record, query)
            results.append(MemorySearchResult(
                memory=record,
                relevance_score=relevance,
                matched_layer=MemoryLayer.SHORT_TERM
            ))

        # Sort by relevance and limit
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, memory_id: str) -> bool:
        """Delete a record from short-term memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if deletion succeeded
        """
        if not self._store:
            return False

        await self._store.execute(
            "DELETE FROM short_term_memories WHERE id = ?",
            (memory_id,)
        )
        return True

    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Promote a memory to long-term memory.

        Args:
            memory_id: Unique identifier for the memory
            target_layer: Target layer (must be LONG_TERM)

        Returns:
            True if promotion succeeded
        """
        if target_layer != MemoryLayer.LONG_TERM:
            return False

        record = await self.retrieve(memory_id)
        if record and self._promotion_callback:
            await self._promotion_callback(record)
            # Remove from short-term after successful promotion
            await self.delete(memory_id)
            return True
        return False

    async def recent(self, user_id: str, hours: int = 1, limit: int = 50) -> List[MemoryRecord]:
        """Get recent memories for a user within the last N hours.

        Args:
            user_id: User identifier
            hours: Number of hours to look back (default: 1)
            limit: Maximum number of records to return

        Returns:
            List of recent memory records
        """
        if not self._store:
            return []

        cutoff = datetime.utcnow() - timedelta(hours=hours)

        rows = await self._store.fetch(
            """SELECT * FROM short_term_memories
               WHERE user_id = ? AND timestamp >= ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (user_id, cutoff.isoformat(), limit)
        )

        return [self._row_to_record(row) for row in rows]

    async def decay_scores(self) -> int:
        """Update decay scores for all memories based on age.

        Returns:
            Number of memories updated
        """
        if not self._store:
            return 0

        rows = await self._store.fetch("SELECT id, timestamp FROM short_term_memories")

        updated = 0
        for row in rows:
            memory_id = row["id"]
            timestamp_str = row["timestamp"]

            try:
                timestamp = datetime.fromisoformat(timestamp_str)
                age_hours = (datetime.utcnow() - timestamp).total_seconds() / 3600

                # Calculate decay: e^(-lambda * t) where lambda = ln(2) / half_life
                decay = math.exp(- (math.log(2) / self.decay_half_life) * age_hours)

                await self._store.execute(
                    "UPDATE short_term_memories SET decay_score = ? WHERE id = ?",
                    (decay, memory_id)
                )
                updated += 1

            except Exception as e:
                print(f"Error calculating decay for {memory_id}: {e}")

        return updated

    async def clear(self) -> bool:
        """Clear all short-term memories."""
        if self._store:
            await self._store.execute("DELETE FROM short_term_memories")
            return True
        return False

    async def close(self) -> None:
        """Close database connection."""
        if self._store:
            await self._store.close()

    def _row_to_record(self, row: Dict[str, Any]) -> MemoryRecord:
        """Convert database row to MemoryRecord."""
        return MemoryRecord(
            id=row["id"],
            user_id=row["user_id"],
            content=row["content"],
            memory_type=MemoryType(row["memory_type"]),
            importance_score=row["importance_score"],
            access_count=row["access_count"],
            timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else None,
            last_accessed=datetime.fromisoformat(row["last_accessed"]) if row["last_accessed"] else None,
            embedding_id=row.get("embedding_id"),
            metadata=json.loads(row["metadata"]) if row.get("metadata") else None
        )

    def _calculate_relevance(self, record: MemoryRecord, query: MemorySearchQuery) -> float:
        """Calculate relevance score with time decay."""
        base_score = 0.5

        # Importance boost
        if record.importance_score:
            base_score += record.importance_score * 0.3

        # Frequency boost
        if record.access_count > 0:
            frequency_boost = min(record.access_count / 20.0, 1.0)
            base_score += frequency_boost * 0.1

        # Time decay (from database if available, otherwise calculate)
        if record.timestamp:
            age_hours = (datetime.utcnow() - record.timestamp).total_seconds() / 3600
            decay = math.exp(- (math.log(2) / self.decay_half_life) * age_hours)
            base_score *= decay

        return max(min(base_score, 1.0), 0.0)

    async def get_stats(self) -> Dict[str, Any]:
        """Get short-term memory statistics."""
        stats = await super().get_stats()

        count = 0
        if self._store:
            rows = await self._store.fetch("SELECT COUNT(*) as count FROM short_term_memories")
            count = rows[0]["count"] if rows else 0

        stats.update({
            "db_path": self.db_path,
            "count": count,
            "ttl_hours": self.ttl_hours,
            "decay_half_life": self.decay_half_life,
            "promotion_threshold": self.promotion_threshold
        })
        return stats
