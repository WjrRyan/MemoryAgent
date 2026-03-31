"""FastAPI dependency injection."""

from functools import lru_cache

from fastapi import Depends

from memoryagent.analysis.graph import build_analysis_graph
from memoryagent.analysis.llm import LLMService
from memoryagent.analysis.rag import RAGService
from memoryagent.config.settings import Settings, get_settings
from memoryagent.memory.manager import MemoryManager
from memoryagent.profile.pipeline import ProfilePipeline
from memoryagent.storage.chroma import ChromaStore
from memoryagent.storage.sqlite import SQLiteStore


@lru_cache
def get_settings() -> Settings:
    """Get settings instance."""
    from memoryagent.config.settings import get_settings as _get_settings

    return _get_settings()


@lru_cache
def get_sqlite_store(settings: Settings = Depends(get_settings)) -> SQLiteStore:
    """Get SQLite store instance."""
    return SQLiteStore(settings)


@lru_cache
def get_chroma_store(settings: Settings = Depends(get_settings)) -> ChromaStore:
    """Get Chroma store instance."""
    return ChromaStore(settings)


@lru_cache
def get_memory_manager(
    sqlite_store: SQLiteStore = Depends(get_sqlite_store),
    chroma_store: ChromaStore = Depends(get_chroma_store),
    settings: Settings = Depends(get_settings),
) -> MemoryManager:
    """Get memory manager instance."""
    return MemoryManager(sqlite_store, chroma_store, settings)


@lru_cache
def get_profile_pipeline(
    settings: Settings = Depends(get_settings),
) -> ProfilePipeline:
    """Get profile pipeline instance."""
    return ProfilePipeline(settings=settings)


@lru_cache
def get_llm_service(settings: Settings = Depends(get_settings)) -> LLMService:
    """Get LLM service instance."""
    return LLMService(settings)


@lru_cache
def get_rag_service(settings: Settings = Depends(get_settings)) -> RAGService:
    """Get RAG service instance."""
    return RAGService(settings)


@lru_cache
def get_analysis_graph(
    settings: Settings = Depends(get_settings),
    memory_manager: MemoryManager = Depends(get_memory_manager),
    profile_pipeline: ProfilePipeline = Depends(get_profile_pipeline),
    llm_service: LLMService = Depends(get_llm_service),
    rag_service: RAGService = Depends(get_rag_service),
):
    """Get analysis graph instance."""
    return build_analysis_graph(
        settings, memory_manager, profile_pipeline, llm_service, rag_service
    )
