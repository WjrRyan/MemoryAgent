"""Working memory implementation - session-scoped with LRU eviction."""

import asyncio
from collections import OrderedDict
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)


class WorkingMemory(BaseMemoryStore):
    """Working memory store with limited capacity and LRU eviction.

    Characteristics:
    - Session-scoped (cleared on session end)
    - Limited capacity (default 7 items, based on Miller's magical number)
    - LRU (Least Recently Used) eviction policy
    - In-memory storage only
    - Fast access for current context items
    - Promotes important items to short-term memory
    """

    def __init__(
        self,
        capacity: int = 7,
        promotion_threshold: float = 0.6,
        config: Optional[Dict[str, Any]] = None
    ):
        """Initialize working memory.

        Args:
            capacity: Maximum number of items (default: 7, based on cognitive research)
            promotion_threshold: Importance score above which to promote to short-term
            config: Additional configuration
        """
        super().__init__(layer=MemoryLayer.WORKING, config=config)
        self.capacity = capacity
        self.promotion_threshold = promotion_threshold

        # OrderedDict for LRU tracking (most recently accessed at end)
        self._cache: OrderedDict[str, MemoryRecord] = OrderedDict()

        # Callback for promoting to short-term memory
        self._promotion_callback = None

    def set_promotion_callback(self, callback):
        """Set callback for promoting memories to short-term memory."""
        self._promotion_callback = callback

    async def initialize(self) -> None:
        """Initialize working memory."""
        await super().initialize()

    async def store(self, record: MemoryRecord) -> bool:
        """Store a record in working memory.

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
                record.memory_type = MemoryType.WORKING

            # Check if we need to evict
            if len(self._cache) >= self.capacity and record.id not in self._cache:
                # Evict least recently used (first item)
                lru_id, lru_record = self._cache.popitem(last=False)

                # Try to promote evicted item to short-term if important enough
                if (lru_record.importance_score and
                    lru_record.importance_score >= self.promotion_threshold and
                    self._promotion_callback):
                    await self._promotion_callback(lru_record)

            # Add/Update record (moves to end as most recently used)
            if record.id in self._cache:
                del self._cache[record.id]
            self._cache[record.id] = record

            return True
        except Exception as e:
            print(f"Error storing working memory: {e}")
            return False

    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a record from working memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            Memory record if found, None otherwise
        """
        if memory_id in self._cache:
            # Move to end as most recently used
            record = self._cache.pop(memory_id)
            self._cache[memory_id] = record

            # Update access metadata
            record.last_accessed = datetime.utcnow()
            record.access_count += 1

            return record
        return None

    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search working memories.

        Args:
            query: Search parameters

        Returns:
            List of matching search results
        """
        results = []

        for record in self._cache.values():
            # Text search (if query provided)
            if query.query_text:
                text_lower = query.query_text.lower()
                if (text_lower in (record.content or "").lower() or
                    any(text_lower in str(v).lower() for v in (record.metadata or {}).values())):
                    relevance = self._calculate_relevance(record, query)
                    results.append(MemorySearchResult(
                        memory=record,
                        relevance_score=relevance,
                        matched_layer=MemoryLayer.WORKING
                    ))
            else:
                # No text filter, return all
                relevance = self._calculate_relevance(record, query)
                results.append(MemorySearchResult(
                    memory=record,
                    relevance_score=relevance,
                    matched_layer=MemoryLayer.WORKING
                ))

        # Sort by relevance (most recently accessed first for ties)
        results.sort(key=lambda r: (r.relevance_score, r.memory.last_accessed or datetime.min), reverse=True)

        if query.limit:
            results = results[:query.limit]

        return results

    async def delete(self, memory_id: str) -> bool:
        """Delete a record from working memory.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            True if deletion succeeded
        """
        if memory_id in self._cache:
            del self._cache[memory_id]
            return True
        return False

    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Promote a memory to short-term memory.

        Args:
            memory_id: Unique identifier for the memory
            target_layer: Target layer (must be SHORT_TERM)

        Returns:
            True if promotion succeeded
        """
        if target_layer != MemoryLayer.SHORT_TERM:
            return False

        record = await self.retrieve(memory_id)
        if record and self._promotion_callback:
            await self._promotion_callback(record)
            # Remove from working memory after successful promotion
            await self.delete(memory_id)
            return True
        return False

    async def get_current_context(self) -> List[MemoryRecord]:
        """Get all items currently in working memory.

        Returns:
            List of all memory records in working memory, ordered by recency
        """
        return list(reversed(self._cache.values()))

    async def clear(self) -> bool:
        """Clear all working memories."""
        self._cache.clear()
        return True

    def _calculate_relevance(self, record: MemoryRecord, query: MemorySearchQuery) -> float:
        """Calculate relevance score for a record."""
        score = 0.5  # Base score

        # Boost based on importance
        if record.importance_score:
            score += record.importance_score * 0.3

        # Boost based on access frequency
        if record.access_count > 0:
            frequency_boost = min(record.access_count / 10.0, 1.0)
            score += frequency_boost * 0.2

        return min(score, 1.0)

    async def get_stats(self) -> Dict[str, Any]:
        """Get working memory statistics."""
        stats = await super().get_stats()
        stats.update({
            "capacity": self.capacity,
            "current_size": len(self._cache),
            "promotion_threshold": self.promotion_threshold,
            "utilization": len(self._cache) / self.capacity if self.capacity > 0 else 0
        })
        return stats
