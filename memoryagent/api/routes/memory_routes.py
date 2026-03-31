"""Memory management routes."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from memoryagent.api.dependencies import get_memory_manager, get_profile_pipeline
from memoryagent.models.events import EventType, InteractionEvent
from memoryagent.models.memory import MemorySearchQuery
from memoryagent.models.api import MemoryStoreRequest, MemoryStoreResponse, MemorySearchResponse
from memoryagent.memory.manager import MemoryManager
from memoryagent.profile.pipeline import ProfilePipeline

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.post("/events", response_model=MemoryStoreResponse)
async def record_event(
    request: MemoryStoreRequest,
    memory_manager: MemoryManager = Depends(get_memory_manager),
):
    """Record an interaction event."""
    try:
        event = InteractionEvent(
            user_id=request.user_id,
            event_type=EventType.QUERY,
            query=request.content,
            payload=request.metadata,
            session_id=request.session_id,
        )

        # Store as memory
        from memoryagent.models.memory import MemoryRecord, MemoryLayer, MemoryType
        from uuid import uuid4

        record = MemoryRecord(
            id=uuid4(),
            user_id=request.user_id,
            layer=MemoryLayer(request.layer),
            memory_type=MemoryType(request.memory_type),
            content=request.content,
            metadata=request.metadata,
            importance=request.importance,
            session_id=request.session_id,
            source=request.source,
        )

        success = await memory_manager.store(record)

        return MemoryStoreResponse(
            success=success,
            memory_id=record.id if success else None,
            message="Event recorded successfully" if success else "Failed to record event",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search", response_model=MemorySearchResponse)
async def search_memories(
    user_id: str,
    query: str,
    top_k: int = 10,
    layer_filter: list[str] | None = None,
    memory_manager: MemoryManager = Depends(get_memory_manager),
):
    """Search memories using semantic search."""
    try:
        from memoryagent.models.memory import MemoryLayer

        layers = [MemoryLayer(l) for l in layer_filter] if layer_filter else None

        search_query = MemorySearchQuery(
            user_id=user_id,
            query=query,
            top_k=top_k,
            layer_filter=layers,
        )

        result = await memory_manager.search(search_query)

        return MemorySearchResponse(
            records=[r.model_dump() for r in result.records],
            total_count=result.total_count,
            query=query,
            search_time=result.search_time,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
