"""Base memory store abstract interface."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from datetime import datetime

from memoryagent.models.memory import MemoryRecord, MemorySearchQuery, MemorySearchResult, MemoryLayer


class BaseMemoryStore(ABC):
    """Abstract base class for all memory layer implementations.

    Each memory layer (sensory, working, short-term, long-term, meta) must
    implement these core operations for storing, retrieving, and managing memories.
    """

    def __init__(self, layer: MemoryLayer, config: Optional[Dict[str, Any]] = None):
        """Initialize the memory store.

        Args:
            layer: The memory layer this store implements
            config: Optional configuration dictionary for this layer
        """
        self.layer = layer
        self.config = config or {}
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the memory store and its backing storage.

        This method should be called before any other operations.
        Subclasses should override this to set up databases, connections, etc.
        """
        self._initialized = True

    @abstractmethod
    async def store(self, record: MemoryRecord) -> bool:
        """Store a memory record in this layer.

        Args:
            record: The memory record to store

        Returns:
            True if storage succeeded, False otherwise
        """
        pass

    @abstractmethod
    async def retrieve(self, memory_id: str) -> Optional[MemoryRecord]:
        """Retrieve a specific memory record by ID.

        Args:
            memory_id: Unique identifier for the memory

        Returns:
            The memory record if found, None otherwise
        """
        pass

    @abstractmethod
    async def search(self, query: MemorySearchQuery) -> List[MemorySearchResult]:
        """Search for memories matching the query criteria.

        Args:
            query: Search parameters including text, filters, and limits

        Returns:
            List of search results ranked by relevance
        """
        pass

    @abstractmethod
    async def delete(self, memory_id: str) -> bool:
        """Delete a memory record from this layer.

        Args:
            memory_id: Unique identifier for the memory to delete

        Returns:
            True if deletion succeeded, False if memory not found or deletion failed
        """
        pass

    @abstractmethod
    async def promote(self, memory_id: str, target_layer: MemoryLayer) -> bool:
        """Promote a memory from this layer to a higher layer.

        This is called during the memory consolidation pipeline when memories
        move between layers (e.g., sensory → working → short-term → long-term).

        Args:
            memory_id: Unique identifier for the memory to promote
            target_layer: The destination layer for promotion

        Returns:
            True if promotion succeeded, False otherwise
        """
        pass

    async def get_stats(self) -> Dict[str, Any]:
        """Get statistics about this memory layer.

        Returns:
            Dictionary with stats like count, size, last_access, etc.
        """
        return {
            "layer": self.layer.value,
            "initialized": self._initialized,
            "config": self.config
        }

    async def clear(self) -> bool:
        """Clear all memories from this layer.

        Returns:
            True if clearing succeeded, False otherwise
        """
        # Default implementation - subclasses should override for actual clearing
        return True

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(layer={self.layer.value}, initialized={self._initialized})"
