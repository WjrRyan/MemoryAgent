"""ChromaDB storage backend for semantic memory search."""

import logging
from typing import Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from memoryagent.config.settings import Settings, get_settings
from memoryagent.models.memory import MemoryLayer, MemoryRecord, MemorySearchQuery, MemoryType

logger = logging.getLogger(__name__)


class ChromaStore:
    """ChromaDB storage for semantic memory search."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize Chroma store."""
        self.settings = settings or get_settings()
        self.client: Optional[chromadb.Client] = None
        self.collection = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize ChromaDB client and collection."""
        if self._initialized:
            return

        self.client = chromadb.PersistentClient(
            path=str(self.settings.chroma_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name="memory_records",
            metadata={"description": "Memory records for semantic search"},
        )

        self._initialized = True
        logger.info(f"ChromaStore initialized: {self.settings.chroma_path}")

    async def close(self) -> None:
        """Close ChromaDB connection."""
        self.client = None
        self.collection = None
        self._initialized = False
        logger.info("ChromaStore closed")

    async def store_memory(self, record: MemoryRecord) -> bool:
        """Store a memory record in ChromaDB."""
        try:
            # Generate embedding if not present
            if not record.embedding:
                # Use a simple hash-based embedding for now
                # In production, use OpenAI embeddings
                record.embedding = self._generate_simple_embedding(record.content)

            # Store in ChromaDB
            self.collection.add(
                ids=[str(record.id)],
                embeddings=[record.embedding],
                documents=[record.content],
                metadatas=[
                    {
                        "user_id": record.user_id,
                        "layer": record.layer.value,
                        "memory_type": record.memory_type.value,
                        "importance": record.importance,
                        "created_at": record.created_at.isoformat(),
                        "session_id": record.session_id or "",
                        "source": record.source or "",
                    }
                ],
            )
            return True
        except Exception as e:
            logger.error(f"Error storing in Chroma: {e}")
            return False

    async def search_memories(
        self, query: MemorySearchQuery, top_k: Optional[int] = None
    ) -> list[MemoryRecord]:
        """Search memories using semantic similarity."""
        try:
            k = top_k or query.top_k * 2  # Get more for filtering

            # Generate query embedding
            query_embedding = self._generate_simple_embedding(query.query)

            # Build where clause
            where_clause = {"user_id": query.user_id}

            # Search in ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=where_clause,
            )

            # Convert results to MemoryRecord
            records = []
            if results["ids"] and results["ids"][0]:
                for i, memory_id in enumerate(results["ids"][0]):
                    metadata = results["metadatas"][0][i]
                    document = results["documents"][0][i]

                    record = MemoryRecord(
                        id=memory_id,
                        user_id=metadata["user_id"],
                        layer=MemoryLayer(metadata["layer"]),
                        memory_type=MemoryType(metadata["memory_type"]),
                        content=document,
                        importance=metadata.get("importance", 0.5),
                        created_at=datetime.fromisoformat(metadata["created_at"]),
                        session_id=metadata.get("session_id") or None,
                        source=metadata.get("source") or None,
                    )
                    records.append(record)

            return records
        except Exception as e:
            logger.error(f"Error searching Chroma: {e}")
            return []

    async def delete_memory(self, memory_id: str, user_id: str) -> bool:
        """Delete a memory from ChromaDB."""
        try:
            self.collection.delete(ids=[memory_id])
            return True
        except Exception as e:
            logger.error(f"Error deleting from Chroma: {e}")
            return False

    def _generate_simple_embedding(self, text: str, dim: int = 384) -> list[float]:
        """Generate a simple embedding for text."""
        # This is a placeholder. In production, use OpenAI embeddings:
        # from openai import OpenAI
        # client = OpenAI(api_key=self.settings.openai_api_key)
        # response = client.embeddings.create(
        #     model=self.settings.memory_embedding_model,
        #     input=text
        # )
        # return response.data[0].embedding

        # Simple hash-based embedding for demonstration
        import hashlib

        text_bytes = text.encode("utf-8")
        hash_obj = hashlib.sha256(text_bytes)

        # Convert hash to vector
        embedding = []
        for i in range(dim):
            byte_val = hash_obj.digest()[i % 32]
            normalized = (byte_val / 255.0 - 0.5) * 2
            embedding.append(normalized)

        return embedding
