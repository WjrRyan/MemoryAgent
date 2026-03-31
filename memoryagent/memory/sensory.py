"""Sensory memory implementation - ring buffer with TTL-based expiry."""

import asyncio
import time
from collections import deque
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)


class SensoryMemory(BaseMemoryStore):
    """Sensory memory store with ring buffer and TTL-based expiry.

    Characteristics:
    - Very short duration (default 300s / 5 minutes)
    - High capacity ring buffer (default 100 items)
    - In-memory storage only
    - Auto-flush to working memory for important items
    - FIFO eviction when buffer is full
    """

    def __init__(
        self,
        capacity: int = 100,
        ttl_seconds: int = 300,
        auto_flush_threshold: float = 0.7,
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize sensory memory.

        Args:
            capacity: Maximum number of items in ring buffer
            ttl_seconds: Time-to-live for memories before expiry
            auto_flush_threshold: Importance score above which to auto-flush to working
            config: Additional configuration
        """
        super().__init__(layer=MemoryLayer.SENSORY, config=config)
        self.capacity = capacity
        self.ttl_seconds = ttl_seconds
        self.auto_flush_threshold = auto_flush_threshold

        # Ring buffer for storing sensory memories
        self._buffer: deque[MemoryRecord] = deque(maxlen=capacity)

        # Index for fast lookup by ID
        self._index: Dict[str, MemoryRecord] = {}

        # Background task for expiry and flush
        self._cleanup_task: Optional[asyncio.Task] = None
        self._working_memory_callback = None

    def set_working_memory_callback(self, callback):
        """Set callback for auto-flushing important memories to working memory."""
        self._working_memory_callback = callback

    async def initialize(self) -> None:
        """Initialize sensory memory and start cleanup task."""
        await super().initialize()
        # Start background cleanup task
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def store(self, record: MemoryRecord) -> bool:
        """Store a sensory memory record.

        Args:
            record: Memory record to store

        Returns:
            True if storage succeeded
        """
        try:
            # Set timestamp if not already set
            if not record.timestamp:
                record.timestamp = datetime.utcnow()

            # Set default type if not specified
            if not record.memory_type:
                record.memory_type = MemoryType.SENSORY

            # Add to buffer (automatically evicts oldest if full)
            self._buffer.append(record)

            # Update index
            self._index[record.id] = record

            # Auto-flush to working memory if important
            if (record.importance_score and
                record.importance_score >= self.auto_flush_threshold and
                self._working_memory_callback):
                await self._working_memory_callback(record)

            return True
        except Exception as e:
            print(f"Error storing sensory memory: {e}")
            return False

    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a sensory memory by ID.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            Memory record if found and not expired, None otherwise
        """
        record = self._index.get(memory_id)
        if record and not self._is_expired(record):
            # Update access metadata
            record.last_accessed = datetime.utcnow()
            record.access_count += 1
            return record
        return None

    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search sensory memories.

        Args:
            query: Search parameters

        Returns:
            List of matching search results
        """
        results = []
        current_time = datetime.utcnow()

        for record in self._buffer:
            # Skip expired records
            if self._is_expired(record):
                continue

            # Text search (if query provided)
            if query.query_text:
                text_lower = query.query_text.lower()
                if (text_lower in (record.content or "").lower() or
                    text_lower in (record.metadata.get("source", "") if record.metadata else "").lower()):
                    relevance = self._calculate_relevance(record, query)
                    results.append(MemorySearchResult(
                        memory=record,
                        relevance_score=relevance,
                        matched_layer=MemoryLayer.SENSORY
                    ))
            else:
                # No text filter, return all non-expired
                relevance = self._calculate_relevance(record, query)
                results.append(MemorySearchResult(
                    memory=record,
                    relevance_score=relevance,
                    matched_layer=MemoryLayer.SENSORY
                ))

        # Sort by relevance and limit
        results.sort(key=lambda r: r.relevance_score, reverse=True)
        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, memory_id: str) -> bool:
        """Delete a sensory memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if deletion succeeded
        """
        if memory_id in self._index:
            del self._index[memory_id]
            # Note: we can't efficiently remove from deque, so it stays until overwritten
            return True
        return False

    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Promote a memory to working memory.

        Args:
            memory_id: Unique identifier for the memory
            target_layer: Target layer (must be WORKING)

        Returns:
            True if promotion succeeded
        """
        if target_layer != MemoryLayer.WORKING:
            return False

        record = await self.retrieve(memory_id)
        if record and self._working_memory_callback:
            await self._working_memory_callback(record)
            return True
        return False

    async def get_recent(self, seconds: int = 60) -> List[MemoryRecord]:
        """Get recent sensory memories from the last N seconds.

        Args:
            seconds: Number of seconds to look back

        Returns:
            List of recent memory records
        """
        cutoff = datetime.utcnow() - timedelta(seconds=seconds)
        recent = []

        for record in self._buffer:
            if record.timestamp and record.timestamp >= cutoff:
                recent.append(record)

        return recent

    async def clear(self) -> bool:
        """Clear all sensory memories."""
        self._buffer.clear()
        self._index.clear()
        return True

    async def close(self) -> None:
        """Cleanup and stop background tasks."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

    def _is_expired(self, record: MemoryRecord) -> bool:
        """Check if a record has expired based on TTL."""
        if not record.timestamp:
            return True

        age = (datetime.utcnow() - record.timestamp).total_seconds()
        return age > self.ttl_seconds

    def _calculate_relevance(self, record: MemoryRecord, query: MemorySearchQuery) -> float:
        """Calculate relevance score for a record."""
        score = 0.5  # Base score

        # Boost based on importance
        if record.importance_score:
            score += record.importance_score * 0.3

        # Boost based on recency
        if record.timestamp:
            age_seconds = (datetime.utcnow() - record.timestamp).total_seconds()
            recency_boost = max(0, 1 - (age_seconds / self.ttl_seconds))
            score += recency_boost * 0.2

        return min(score, 1.0)

    async def _cleanup_loop(self):
        """Background task to expire old memories."""
        while True:
            try:
                await asyncio.sleep(30)  # Run every 30 seconds

                # Remove expired records from index
                current_time = datetime.utcnow()
                expired_ids = [
                    mid for mid, rec in self._index.items()
                    if self._is_expired(rec)
                ]

                for mid in expired_ids:
                    del self._index[mid]

            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error in sensory cleanup loop: {e}")

    async def get_stats(self) -> Dict[str, Any]:
        """Get sensory memory statistics."""
        stats = await super().get_stats()
        stats.update({
            "capacity": self.capacity,
            "current_size": len(self._buffer),
            "index_size": len(self._index),
            "ttl_seconds": self.ttl_seconds,
            "auto_flush_threshold": self.auto_flush_threshold
        })
        return stats
