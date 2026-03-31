"""Memory update node for analysis workflow."""

import logging
import time
from datetime import datetime
from typing import Any, Dict
from uuid import uuid4

from memoryagent.analysis.state import AnalysisState
from memoryagent.memory.manager import MemoryManager
from memoryagent.models.events import EventType, InteractionEvent
from memoryagent.models.memory import MemoryLayer, MemoryRecord, MemoryType
from memoryagent.profile.pipeline import ProfilePipeline

logger = logging.getLogger(__name__)


async def memory_update_node(
    state: AnalysisState,
    memory_manager: MemoryManager,
    profile_pipeline: ProfilePipeline,
) -> Dict[str, Any]:
    """
    Record analysis event to memory and store result as long-term memory.

    Triggers incremental profile update based on interaction.
    """
    start_time = time.time()

    try:
        # Record analysis event
        event = InteractionEvent(
            user_id=state.user_id,
            event_type=EventType.ANALYSIS,
            session_id=state.session_id,
            query=state.query,
            payload={
                "plan": state.plan,
                "sql_query": state.generated_sql,
                "sql_result_count": len(state.sql_result) if state.sql_result else 0,
                "python_result": state.python_result,
                "has_report": bool(state.report),
            },
            success=not (state.sql_error or state.python_error),
            result_summary=state.report[:200] if state.report else None,
            duration_ms=sum(state.step_timings.values()) * 1000,
        )

        # Process event through profile pipeline
        await profile_pipeline.process_event(event)

        # Store result as long-term memory if successful
        if state.report and not (state.sql_error or state.python_error):
            memory_record = MemoryRecord(
                id=uuid4(),
                user_id=state.user_id,
                layer=MemoryLayer.LONG_TERM,
                memory_type=MemoryType.SEMANTIC,
                content=f"Analysis result for: {state.query}\n\n{state.report}",
                metadata={
                    "query": state.query,
                    "session_id": state.session_id,
                    "plan": state.plan,
                    "sql_query": state.generated_sql,
                    "timestamp": datetime.utcnow().isoformat(),
                },
                importance=0.7,
                session_id=state.session_id,
                source="analysis_workflow",
            )
            await memory_manager.store(memory_record)
            logger.info(f"Stored analysis result as long-term memory")

        # Store query pattern as working memory
        if state.query:
            query_memory = MemoryRecord(
                id=uuid4(),
                user_id=state.user_id,
                layer=MemoryLayer.WORKING,
                memory_type=MemoryType.EPISODIC,
                content=f"Query: {state.query}",
                metadata={
                    "session_id": state.session_id,
                    "timestamp": datetime.utcnow().isoformat(),
                    "plan": state.plan,
                },
                importance=0.5,
                session_id=state.session_id,
            )
            await memory_manager.store(query_memory)

        duration = time.time() - start_time
        state.update_timing("memory_update", duration)

        logger.info(f"Memory update completed in {duration:.2f}s")

        return {}

    except Exception as e:
        logger.error(f"Error in memory_update_node: {e}")
        state.add_message("system", f"Memory update failed: {str(e)}")
        return {}
