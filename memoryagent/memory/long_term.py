"""Long-term memory implementation - SQLite + ChromaDB with semantic search."""

import sqlite3
import json
from typing import List, Optional, Dict, Any
from datetime import datetime

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)
from memoryagent.storage.sqlite import SQLiteStore
from memoryagent.storage.chroma import ChromaStore


class LongTermMemory(BaseMemoryStore):
    """Long-term memory store with semantic search and persistence.

    Characteristics:
    - SQLite + ChromaDB backed (persistent storage)
    - Semantic search via embeddings
    - No TTL - memories persist indefinitely
    - Consolidation from short-term memory
    - Key memory extraction and retrieval
    """

    def __init__(
        self,
        db_path: str = ":memory:",
        chroma_path: str = "./chroma_db",
        collection_name: str = "long_term_memories",
        embedding_model: str = "all-MiniLM-L6-v2",
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize long-term memory.

        Args:
            db_path: Path to SQLite database
            chroma_path: Path to ChromaDB storage
            collection_name: Name of ChromaDB collection
            embedding_model: Name of sentence-transformers model
            config: Additional configuration
        """
        super().__init__(layer=MemoryLayer.LONG_TERM, config=config)
        self.db_path = db_path
        self.chroma_path = chroma_path
        self.collection_name = collection_name
        self.embedding_model = embedding_model

        # Storage backends
        self._sqlite: Optional[SQLiteStore] = None
        self._chroma: Optional[ChromaStore] = None

    async def initialize(self) -> None:
        """Initialize long-term memory and storage backends."""
        await super().initialize()

        # Initialize SQLite
        self._sqlite = SQLiteStore(db_path=self.db_path)
        await self._sqlite.initialize()

        # Create table for long-term memories
        await self._sqlite.execute("""
            CREATE TABLE IF NOT EXISTS long_term_memories (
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
                is_key_memory INTEGER DEFAULT 0,
                consolidation_count INTEGER DEFAULT 0,
                INDEX(user_id, timestamp),
                INDEX(user_id, is_key_memory)
            )
        """)

        # Create indexes
        await self._sqlite.execute("""
            CREATE INDEX IF NOT EXISTS idx_ltm_user
            ON long_term_memories(user_id, timestamp DESC)
        """)

        await self._sqlite.execute("""
            CREATE INDEX IF NOT EXISTS idx_ltm_key
            ON long_term_memories(user_id, is_key_memory, timestamp DESC)
        """)

        # Initialize ChromaDB
        self._chroma = ChromaStore(
            path=self.chroma_path,
            collection_name=self.collection_name,
            embedding_model=self.embedding_model
        )
        await self._chroma.initialize()

    async def store(self, record: MemoryRecord) -> bool:
        """Store a record in long-term memory.

        Args:
            record: Memory record to store

        Returns:
            True if storage succeeded
        """
        try:
            if not self._sqlite or not self._chroma:
                return False

            # Set timestamp if not already set
            if not record.timestamp:
                record.timestamp = datetime.utcnow()

            # Set default type if not specified
            if not record.memory_type:
                record.memory_type = MemoryType.LONG_TERM

            # Generate and store embedding
            embedding_id = await self._chroma.add(
                ids=[record.id],
                documents=[record.content],
                metadatas={
                    "user_id": record.user_id,
                    "memory_type": record.memory_type.value,
                    "timestamp": record.timestamp.isoformat()
                }
            )
            record.embedding_id = embedding_id[0] if embedding_id else None

            # Store in SQLite
            await self._sqlite.execute(
                """INSERT OR REPLACE INTO long_term_memories
                   (id, user_id, content, memory_type, importance_score,
                    access_count, timestamp, last_accessed, embedding_id,
                    metadata, is_key_memory, consolidation_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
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
                    1 if record.metadata and record.metadata.get("is_key_memory") else 0,
                    record.metadata.get("consolidation_count", 0) if record.metadata else 0
                )
            )

            return True
        except Exception as e:
            print(f"Error storing long-term memory: {e}")
            return False

    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a record from long-term memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            Memory record if found, None otherwise
        """
        if not self._sqlite:
            return None

        rows = await self._sqlite.fetch(
            "SELECT * FROM long_term_memories WHERE id = ?",
            (memory_id,)
        )

        if rows:
            # Update access metadata
            await self._sqlite.execute(
                "UPDATE long_term_memories SET access_count = access_count + 1, last_accessed = ? WHERE id = ?",
                (datetime.utcnow().isoformat(), memory_id)
            )

            return self._row_to_record(rows[0])
        return None

    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search long-term memories with semantic and text search.

        Args:
            query: Search parameters

        Returns:
            List of matching search results
        """
        if not self._sqlite or not self._chroma:
            return []

        results = []

        # Semantic search if query text provided
        if query.query_text:
            try:
                chroma_results = await self._chroma.query(
                    query_texts=[query.query_text],
                    n_results=query.limit or 10,
                    where={"user_id": query.user_id} if query.user_id else None
                )

                if chroma_results and chroma_results.get("ids"):
                    for i, memory_id in enumerate(chroma_results["ids"][0]):
                        record = await self.retrieve(memory_id)
                        if record:
                            # Use ChromaDB distance as relevance score (convert to similarity)
                            distance = chroma_results["distances"][0][i] if chroma_results.get("distances") else 0
                            relevance = 1.0 - min(distance, 1.0)

                            results.append(MemorySearchResult(
                                memory=record,
                                relevance_score=relevance,
                                matched_layer=MemoryLayer.LONG_TERM
                            ))
            except Exception as e:
                print(f"Semantic search error: {e}")

        # Fallback or additional text-based search
        if not results or not query.query_text:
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

            if query.query_text:
                conditions.append("content LIKE ?")
                params.append(f"%{query.query_text}%")

            where_clause = " AND ".join(conditions)

            rows = await self._sqlite.fetch(
                f"SELECT * FROM long_term_memories WHERE {where_clause} ORDER BY timestamp DESC",
                tuple(params)
            )

            for row in rows:
                record = self._row_to_record(row)
                relevance = self._calculate_relevance(record, query)

                # Avoid duplicates from semantic search
                if not any(r.memory.id == record.id for r in results):
                    results.append(MemorySearchResult(
                        memory=record,
                        relevance_score=relevance,
                        matched_layer=MemoryLayer.LONG_TERM
                    ))

        # Sort by relevance and limit
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, memory_id: str) -> bool:
        """Delete a record from long-term memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if deletion succeeded
        """
        if not self._sqlite or not self._chroma:
            return False

        # Delete from ChromaDB
        await self._chroma.delete(ids=[memory_id])

        # Delete from SQLite
        await self._sqlite.execute(
            "DELETE FROM long_term_memories WHERE id = ?",
            (memory_id,)
        )
        return True

    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Long-term is the highest layer, no promotion possible.

        Args:
            memory_id: Unique identifier for the memory
            target_layer: Target layer (not applicable)

        Returns:
            False - cannot promote from long-term
        """
        # Long-term is the highest layer
        return False

    async def get_key_memories(self, user_id: str, limit: int = 20) -> List[MemoryRecord]:
        """Get key memories for a user.

        Key memories are marked as important and include significant events,
        preferences, and frequently accessed information.

        Args:
            user_id: User identifier
            limit: Maximum number of key memories to return

        Returns:
            List of key memory records
        """
        if not self._sqlite:
            return []

        rows = await self._sqlite.fetch(
            """SELECT * FROM long_term_memories
               WHERE user_id = ? AND is_key_memory = 1
               ORDER BY importance_score DESC, timestamp DESC
               LIMIT ?""",
            (user_id, limit)
        )

        return [self._row_to_record(row) for row in rows]

    async def mark_as_key_memory(self, memory_id: str) -> bool:
        """Mark a memory as a key memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if marking succeeded
        """
        if not self._sqlite:
            return False

        await self._sqlite.execute(
            "UPDATE long_term_memories SET is_key_memory = 1 WHERE id = ?",
            (memory_id,)
        )
        return True

    async def clear(self) -> bool:
        """Clear all long-term memories."""
        if self._sqlite and self._chroma:
            await self._sqlite.execute("DELETE FROM long_term_memories")
            # Note: ChromaDB doesn't have a clear all, so we delete the collection
            await self._chroma.delete(where={})
            return True
        return False

    async def close(self) -> None:
        """Close storage connections."""
        if self._sqlite:
            await self._sqlite.close()
        if self._chroma:
            await self._chroma.close()

    def _row_to_record(self, row: Dict[str, Any]) -> MemoryRecord:
        """Convert database row to MemoryRecord."""
        metadata = json.loads(row["metadata"]) if row.get("metadata") else {}
        metadata["is_key_memory"] = bool(row.get("is_key_memory"))
        metadata["consolidation_count"] = row.get("consolidation_count", 0)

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
            metadata=metadata
        )

    def _calculate_relevance(self, record: MemoryRecord, query: MemorySearchQuery) -> float:
        """Calculate relevance score for a record."""
        base_score = 0.5

        # Importance boost
        if record.importance_score:
            base_score += record.importance_score * 0.3

        # Frequency boost
        if record.access_count > 0:
            frequency_boost = min(record.access_count / 50.0, 1.0)
            base_score += frequency_boost * 0.2

        return min(base_score, 1.0)

    async def get_stats(self) -> Dict[str, Any]:
        """Get long-term memory statistics."""
        stats = await super().get_stats()

        count = 0
        key_count = 0
        if self._sqlite:
            rows = await self._sqlite.fetch(
                "SELECT COUNT(*) as count, SUM(is_key_memory) as key_count FROM long_term_memories"
            )
            count = rows[0]["count"] if rows else 0
            key_count = rows[0]["key_count"] or 0 if rows else 0

        stats.update({
            "db_path": self.db_path,
            "chroma_path": self.chroma_path,
            "count": count,
            "key_memory_count": key_count,
            "embedding_model": self.embedding_model
        })
        return stats
