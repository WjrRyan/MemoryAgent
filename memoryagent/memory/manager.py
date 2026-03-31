"""Memory manager - orchestrates all memory layers."""

import asyncio
import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime

from memoryagent.memory.base import BaseMemoryStore
from memoryagent.memory.sensory import SensoryMemory
from memoryagent.memory.working import WorkingMemory
from memoryagent.memory.short_term import ShortTermMemory
from memoryagent.memory.long_term import LongTermMemory
from memoryagent.memory.meta import MetaMemory
from memoryagent.memory.retrieval import RelevanceScorer
from memoryagent.models.memory import (
    MemoryRecord, MemorySearchQuery, MemorySearchResult,
    MemoryLayer, MemoryType
)
from memoryagent.models.events import InteractionEvent
from memoryagent.models.profile import UserProfile
from memoryagent.storage.sqlite import SQLiteStore
from memoryagent.storage.chroma import ChromaStore


class MemoryManager:
    """Orchestrates all 5 memory layers with automatic promotion pipeline.

    Manages the flow of memories through the cognitive architecture:
    Sensory → Working → Short-term → Long-term

    Features:
    - Automatic memory promotion based on importance
    - Unified search across all layers
    - User context aggregation
    - Profile integration
    """

    def __init__(
        self,
        db_path: str = "./memoryagent.db",
        chroma_path: str = "./chroma_db",
        sensory_config: Optional[Dict[str, Any]] = None,
        working_config: Optional[Dict[str, Any]] = None,
        short_term_config: Optional[Dict[str, Any]] = None,
        long_term_config: Optional[Dict[str, Any]] = None,
        meta_config: Optional[Dict[str, Any]] = None
    ):
        """Initialize memory manager with all layers.

        Args:
            db_path: Path to SQLite database
            chroma_path: Path to ChromaDB storage
            sensory_config: Config for sensory memory
            working_config: Config for working memory
            short_term_config: Config for short-term memory
            long_term_config: Config for long-term memory
            meta_config: Config for meta memory
        """
        self.db_path = db_path
        self.chroma_path = chroma_path

        # Initialize all layers
        self.sensory = SensoryMemory(config=sensory_config)
        self.working = WorkingMemory(config=working_config)
        self.short_term = ShortTermMemory(
            db_path=db_path,
            config=short_term_config
        )
        self.long_term = LongTermMemory(
            db_path=db_path,
            chroma_path=chroma_path,
            config=long_term_config
        )
        self.meta = MetaMemory(
            db_path=db_path,
            config=meta_config
        )

        # Relevance scorer for unified search
        self.scorer = RelevanceScorer()

        # Layer references for easy access
        self._layers: Dict[MemoryLayer, BaseMemoryStore] = {
            MemoryLayer.SENSORY: self.sensory,
            MemoryLayer.WORKING: self.working,
            MemoryLayer.SHORT_TERM: self.short_term,
            MemoryLayer.LONG_TERM: self.long_term,
            MemoryLayer.META: self.meta
        }

        self._initialized = False

    async def initialize(self) -> None:
        """Initialize all memory layers and set up promotion callbacks.

        This should be called before any other operations.
        """
        if self._initialized:
            return

        # Initialize all layers
        await self.sensory.initialize()
        await self.working.initialize()
        await self.short_term.initialize()
        await self.long_term.initialize()
        await self.meta.initialize()

        # Set up promotion pipeline callbacks
        self.sensory.set_working_memory_callback(self._promote_sensory_to_working)
        self.working.set_promotion_callback(self._promote_working_to_short_term)
        self.short_term.set_promotion_callback(self._promote_short_term_to_long_term)

        self._initialized = True

    async def record_event(self, event: InteractionEvent) -> str:
        """Record an interaction event into the memory system.

        Creates a memory record and stores it in the appropriate layer(s)
        based on event characteristics.

        Args:
            event: Interaction event to record

        Returns:
            ID of the created memory record
        """
        if not self._initialized:
            await self.initialize()

        # Create memory record from event
        record = MemoryRecord(
            id=str(uuid.uuid4()),
            user_id=event.user_id,
            content=event.content,
            memory_type=self._event_to_memory_type(event),
            importance_score=event.importance_score,
            timestamp=event.timestamp,
            metadata={
                "event_type": event.event_type.value,
                "source": event.source,
                "context": event.context,
                **event.metadata
            }
        )

        # Store in appropriate layer(s)
        # All events go through sensory first
        await self.sensory.store(record)

        # Important events skip to working memory
        if record.importance_score and record.importance_score > 0.7:
            await self.working.store(record)

        return record.id

    async def search(
        self,
        query: MemorySearchQuery,
        layers: Optional[List[MemoryLayer]] = None,
        profile: Optional[UserProfile] = None
    ) -> List[MemorySearchResult]:
        """Search across memory layers with unified ranking.

        Args:
            query: Search parameters
            layers: Specific layers to search (default: all except meta)
            profile: Optional user profile for relevance scoring

        Returns:
            Unified and ranked search results
        """
        if not self._initialized:
            await self.initialize()

        # Default to all layers except meta
        if layers is None:
            layers = [
                MemoryLayer.SENSORY,
                MemoryLayer.WORKING,
                MemoryLayer.SHORT_TERM,
                MemoryLayer.LONG_TERM
            ]

        # Search each layer in parallel
        search_tasks = []
        for layer in layers:
            store = self._layers.get(layer)
            if store:
                search_tasks.append(store.search(query))

        # Gather results from all layers
        all_results = []
        layer_results = await asyncio.gather(*search_tasks, return_exceptions=True)

        for result in layer_results:
            if isinstance(result, list):
                all_results.extend(result)

        # Re-rank using composite scorer
        ranked_results = await self.scorer.rank_results(all_results, query, profile)

        # Apply limit from query
        if query.limit:
            ranked_results = ranked_results[:query.limit]

        return ranked_results

    async def get_user_context(
        self,
        user_id: str,
        hours: int = 1,
        include_key_memories: bool = True
    ) -> Dict[str, Any]:
        """Get comprehensive user context from all memory layers.

        Aggregates recent context and key memories to build a complete
        picture of the user's current state.

        Args:
            user_id: User identifier
            hours: Hours to look back for recent context
            include_key_memories: Whether to include long-term key memories

        Returns:
            Dictionary with context data from all layers
        """
        if not self._initialized:
            await self.initialize()

        context = {
            "user_id": user_id,
            "timestamp": datetime.utcnow().isoformat(),
            "recent_sensory": [],
            "current_working": [],
            "recent_short_term": [],
            "key_memories": []
        }

        # Recent sensory memories
        recent_sensory = await self.sensory.get_recent(seconds=hours * 3600)
        context["recent_sensory"] = [
            {"id": r.id, "content": r.content, "timestamp": r.timestamp.isoformat() if r.timestamp else None}
            for r in recent_sensory[-10:]  # Last 10
        ]

        # Current working memory
        current_working = await self.working.get_current_context()
        context["current_working"] = [
            {"id": r.id, "content": r.content, "importance": r.importance_score}
            for r in current_working
        ]

        # Recent short-term memories
        recent_short_term = await self.short_term.recent(user_id, hours=hours)
        context["recent_short_term"] = [
            {"id": r.id, "content": r.content, "timestamp": r.timestamp.isoformat() if r.timestamp else None}
            for r in recent_short_term[:20]
        ]

        # Key long-term memories
        if include_key_memories:
            key_memories = await self.long_term.get_key_memories(user_id)
            context["key_memories"] = [
                {"id": r.id, "content": r.content, "importance": r.importance_score}
                for r in key_memories
            ]

        return context

    async def get_memory(self, memory_id: str, layer: Optional[MemoryLayer] = None) -> Optional[MemoryRecord]:
        """Get a specific memory by ID.

        Searches through all layers if no specific layer is provided.

        Args:
            memory_id: Memory ID to retrieve
            layer: Specific layer to search (default: all layers)

        Returns:
            Memory record if found, None otherwise
        """
        if not self._initialized:
            await self.initialize()

        if layer:
            store = self._layers.get(layer)
            if store:
                return await store.retrieve(memory_id)
        else:
            # Search all layers
            for store in self._layers.values():
                record = await store.retrieve(memory_id)
                if record:
                    return record

        return None

    async def delete_memory(self, memory_id: str, layer: Optional[MemoryLayer] = None) -> bool:
        """Delete a memory by ID.

        Args:
            memory_id: Memory ID to delete
            layer: Specific layer to delete from (default: all layers)

        Returns:
            True if deletion succeeded
        """
        if not self._initialized:
            await self.initialize()

        if layer:
            store = self._layers.get(layer)
            if store:
                return await store.delete(memory_id)
        else:
            # Try to delete from all layers
            deleted = False
            for store in self._layers.values():
                if await store.delete(memory_id):
                    deleted = True
            return deleted

        return False

    async def _run_promotion_pipeline(self) -> None:
        """Run the memory promotion pipeline.

        This consolidates memories between layers based on importance
        and decay scores. Should be called periodically.

        Promotion rules:
        - Sensory → Working: importance > 0.7
        - Working → Short-term: importance > 0.6 or access_count > 5
        - Short-term → Long-term: importance > 0.7 or decay_score < 0.5
        """
        # Update decay scores in short-term memory
        await self.short_term.decay_scores()

        # Promotions are handled automatically by callbacks during storage
        # This method can be used for batch consolidation if needed

    async def _promote_sensory_to_working(self, record: MemoryRecord) -> bool:
        """Promote a memory from sensory to working memory."""
        # Create a new record for the target layer
        promoted_record = MemoryRecord(
            id=str(uuid.uuid4()),  # New ID for new layer
            user_id=record.user_id,
            content=record.content,
            memory_type=MemoryType.WORKING,
            importance_score=record.importance_score,
            timestamp=record.timestamp,
            metadata={
                **(record.metadata or {}),
                "promoted_from": "sensory",
                "original_id": record.id
            }
        )

        return await self.working.store(promoted_record)

    async def _promote_working_to_short_term(self, record: MemoryRecord) -> bool:
        """Promote a memory from working to short-term memory."""
        promoted_record = MemoryRecord(
            id=str(uuid.uuid4()),
            user_id=record.user_id,
            content=record.content,
            memory_type=MemoryType.SHORT_TERM,
            importance_score=record.importance_score,
            timestamp=record.timestamp,
            access_count=record.access_count,
            metadata={
                **(record.metadata or {}),
                "promoted_from": "working",
                "original_id": record.id
            }
        )

        return await self.short_term.store(promoted_record)

    async def _promote_short_term_to_long_term(self, record: MemoryRecord) -> bool:
        """Promote a memory from short-term to long-term memory."""
        promoted_record = MemoryRecord(
            id=str(uuid.uuid4()),
            user_id=record.user_id,
            content=record.content,
            memory_type=MemoryType.LONG_TERM,
            importance_score=record.importance_score,
            timestamp=record.timestamp,
            access_count=record.access_count,
            metadata={
                **(record.metadata or {}),
                "promoted_from": "short_term",
                "original_id": record.id,
                "consolidation_count": (record.metadata or {}).get("consolidation_count", 0) + 1
            }
        )

        success = await self.long_term.store(promoted_record)

        # Mark as key memory if important
        if success and record.importance_score and record.importance_score > 0.8:
            await self.long_term.mark_as_key_memory(promoted_record.id)

        return success

    def _event_to_memory_type(self, event: InteractionEvent) -> MemoryType:
        """Map event type to memory type."""
        type_mapping = {
            "message": MemoryType.EPISODIC,
            "query": MemoryType.SEMANTIC,
            "action": MemoryType.PROCEDURAL,
            "preference": MemoryType.PREFERENCE,
            "fact": MemoryType.FACTUAL
        }

        return type_mapping.get(
            event.event_type.value,
            MemoryType.EPISODIC
        )

    async def get_stats(self) -> Dict[str, Any]:
        """Get statistics from all memory layers.

        Returns:
            Dictionary with stats from each layer
        """
        if not self._initialized:
            await self.initialize()

        stats = {
            "initialized": self._initialized,
            "layers": {}
        }

        for layer, store in self._layers.items():
            stats["layers"][layer.value] = await store.get_stats()

        return stats

    async def close(self) -> None:
        """Close all memory layers and cleanup resources."""
        await self.sensory.close()
        await self.short_term.close()
        await self.long_term.close()
        await self.meta.close()

        self._initialized = False
