"""Memory injection node for analysis workflow."""

import logging
import time
from typing import Any, Dict

from memoryagent.analysis.state import AnalysisState
from memoryagent.memory.manager import MemoryManager
from memoryagent.models.memory import MemorySearchQuery
from memoryagent.profile.pipeline import ProfilePipeline

logger = logging.getLogger(__name__)


async def memory_injection_node(
    state: AnalysisState,
    memory_manager: MemoryManager,
    profile_pipeline: ProfilePipeline,
) -> Dict[str, Any]:
    """
    Load user profile and retrieve relevant memories for context.

    Injects user context and relevant memories into the analysis state.
    """
    start_time = time.time()

    try:
        # Load user profile
        profile = await profile_pipeline.get_or_create_profile(state.user_id)
        state.user_profile = profile.model_dump()

        # Build user context summary
        state.user_context = {
            "user_id": profile.user_id,
            "interaction_count": profile.interaction_count,
            "top_domains": sorted(
                [(dk.domain, dk.level) for dk in profile.domain_knowledge],
                key=lambda x: x[1],
                reverse=True,
            )[:3],
            "technical_skills": profile.technical_skills[:5],
            "frequent_tables": profile.behavioral.frequent_tables[:5],
            "sql_preference": profile.behavioral.sql_complexity_preference,
            "learning_style": profile.cognitive.learning_style,
        }

        # Search for relevant memories
        search_query = MemorySearchQuery(
            user_id=state.user_id,
            query=state.query,
            top_k=5,
            layer_filter=None,  # Search all layers
        )

        search_result = await memory_manager.search(search_query)
        state.relevant_memories = [
            {
                "id": str(record.id),
                "content": record.content,
                "layer": record.layer.value,
                "type": record.memory_type.value,
                "importance": record.importance,
            }
            for record in search_result.records
        ]

        duration = time.time() - start_time
        state.update_timing("memory_injection", duration)

        logger.info(
            f"Memory injection completed: {len(state.relevant_memories)} memories in {duration:.2f}s"
        )

        return {
            "user_context": state.user_context,
            "user_profile": state.user_profile,
            "relevant_memories": state.relevant_memories,
        }

    except Exception as e:
        logger.error(f"Error in memory_injection_node: {e}")
        state.add_message("system", f"Memory injection failed: {str(e)}")
        return {}
