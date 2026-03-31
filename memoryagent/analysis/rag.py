"""RAG service for business metadata retrieval."""

import logging
from typing import Any, Optional

import chromadb
from chromadb.config import Settings as ChromaSettings

from memoryagent.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


class RAGService:
    """Retrieval-Augmented Generation service for business metadata."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize RAG service."""
        self.settings = settings or get_settings()
        self.client: Optional[chromadb.Client] = None
        self.collection = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize ChromaDB client."""
        if self._initialized:
            return

        self.client = chromadb.PersistentClient(
            path=str(self.settings.chroma_persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        # Get or create business metadata collection
        self.collection = self.client.get_or_create_collection(
            name="business_metadata",
            metadata={"description": "Business metadata for SQL generation context"},
        )

        self._initialized = True
        logger.info("RAGService initialized")

    async def close(self) -> None:
        """Close RAG service."""
        self.client = None
        self.collection = None
        self._initialized = False

    async def get_business_metadata(self, query: str, top_k: int = 5) -> str:
        """
        Retrieve relevant business metadata for SQL generation context.

        Returns formatted context string with table schemas, relationships,
        and business rules relevant to the query.
        """
        try:
            if not self._initialized:
                await self.initialize()

            # Generate simple query embedding
            query_embedding = self._generate_simple_embedding(query)

            # Search ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
            )

            if not results["documents"] or not results["documents"][0]:
                return self._get_default_context()

            # Format retrieved metadata
            context_parts = []
            for i, doc in enumerate(results["documents"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                context_parts.append(f"# {metadata.get('type', 'Metadata')}\n{doc}")

            return "\n\n".join(context_parts)

        except Exception as e:
            logger.error(f"Error retrieving business metadata: {e}")
            return self._get_default_context()

    async def store_business_metadata(
        self,
        content: str,
        metadata_type: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> bool:
        """Store business metadata in ChromaDB."""
        try:
            if not self._initialized:
                await self.initialize()

            import uuid

            doc_id = str(uuid.uuid4())
            embedding = self._generate_simple_embedding(content)

            meta = metadata or {}
            meta["type"] = metadata_type

            self.collection.add(
                ids=[doc_id],
                embeddings=[embedding],
                documents=[content],
                metadatas=[meta],
            )
            return True
        except Exception as e:
            logger.error(f"Error storing business metadata: {e}")
            return False

    def _generate_simple_embedding(self, text: str, dim: int = 384) -> list[float]:
        """Generate a simple embedding for text."""
        import hashlib

        text_bytes = text.encode("utf-8")
        hash_obj = hashlib.sha256(text_bytes)

        embedding = []
        for i in range(dim):
            byte_val = hash_obj.digest()[i % 32]
            normalized = (byte_val / 255.0 - 0.5) * 2
            embedding.append(normalized)

        return embedding

    def _get_default_context(self) -> str:
        """Get default business context when no metadata is available."""
        return """
# Available Tables
- users: User information and profiles
- events: Interaction events and analytics
- memories: Stored memory records
- profiles: User profile data

# Common Query Patterns
- JOIN events with users for user activity analysis
- GROUP BY for aggregations and statistics
- Use timestamps for time-series analysis
"""
