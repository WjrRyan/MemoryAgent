"""MCP server for MemoryAgent using FastMCP."""

import logging
from datetime import datetime
from typing import Any, Optional
from uuid import uuid4

from fastmcp import FastMCP

from memoryagent.analysis.state import AnalysisState
from memoryagent.analysis.graph import build_analysis_graph
from memoryagent.analysis.llm import LLMService
from memoryagent.analysis.rag import RAGService
from memoryagent.config.settings import Settings, get_settings
from memoryagent.memory.manager import MemoryManager
from memoryagent.models.events import EventType, InteractionEvent
from memoryagent.models.memory import MemoryLayer, MemoryRecord, MemorySearchQuery
from memoryagent.profile.pipeline import ProfilePipeline
from memoryagent.storage.sqlite import SQLiteStore
from memoryagent.storage.chroma import ChromaStore

logger = logging.getLogger(__name__)

# Module-level singletons (initialized on first use)
_settings: Optional[Settings] = None
_memory_manager: Optional[MemoryManager] = None
_profile_pipeline: Optional[ProfilePipeline] = None
_analysis_graph = None
_llm_service: Optional[LLMService] = None
_rag_service: Optional[RAGService] = None


def _initialize_services() -> None:
    """Initialize module-level service singletons."""
    global _settings, _memory_manager, _profile_pipeline, _analysis_graph, _llm_service, _rag_service

    if _settings is None:
        _settings = get_settings()
        logger.info("Settings initialized")

    if _memory_manager is None:
        sqlite_store = SQLiteStore(_settings)
        chroma_store = ChromaStore(_settings)
        _memory_manager = MemoryManager(sqlite_store, chroma_store, _settings)
        import asyncio

        asyncio.create_task(_memory_manager.initialize())
        logger.info("MemoryManager initialized")

    if _profile_pipeline is None:
        _profile_pipeline = ProfilePipeline(settings=_settings)
        import asyncio

        asyncio.create_task(_profile_pipeline.initialize())
        logger.info("ProfilePipeline initialized")

    if _llm_service is None:
        _llm_service = LLMService(_settings)
        logger.info("LLMService initialized")

    if _rag_service is None:
        _rag_service = RAGService(_settings)
        import asyncio

        asyncio.create_task(_rag_service.initialize())
        logger.info("RAGService initialized")


# Create FastMCP server
mcp = FastMCP("MemoryAgent")


@mcp.tool()
def get_user_context(user_id: str) -> dict[str, Any]:
    """
    Get user profile summary and recent memories.

    Args:
        user_id: User identifier

    Returns:
        Dictionary with profile summary and recent memories
    """
    _initialize_services()

    import asyncio

    async def _get_context() -> dict[str, Any]:
        profile = await _profile_pipeline.get_or_create_profile(user_id)

        # Get recent memories
        query = MemorySearchQuery(
            user_id=user_id,
            query="recent activities and context",
            top_k=10,
        )

        search_result = await _memory_manager.search(query)

        return {
            "user_id": user_id,
            "interaction_count": profile.interaction_count,
            "profile": {
                "top_domains": [(dk.domain, dk.level) for dk in profile.domain_knowledge[:5]],
                "technical_skills": profile.technical_skills,
                "frequent_tables": profile.behavioral.frequent_tables[:10],
                "sql_preference": profile.behavioral.sql_complexity_preference,
                "learning_style": profile.cognitive.learning_style,
            },
            "recent_memories": [
                {"content": m.content, "layer": m.layer.value, "type": m.memory_type.value}
                for m in search_result.records[:5]
            ],
        }

    return asyncio.run(_get_context())


@mcp.tool()
def search_memories(
    user_id: str,
    query: str,
    top_k: int = 10,
    layer_filter: Optional[list[str]] = None,
) -> dict[str, Any]:
    """
    Semantic search across user's memories.

    Args:
        user_id: User identifier
        query: Search query
        top_k: Number of results to return (1-100)
        layer_filter: Optional list of memory layers to filter

    Returns:
        Search results with relevance scores
    """
    _initialize_services()

    import asyncio

    async def _search() -> dict[str, Any]:
        # Convert layer filter strings to enums
        layers = None
        if layer_filter:
            from memoryagent.models.memory import MemoryLayer

            layers = [MemoryLayer(l) for l in layer_filter]

        search_query = MemorySearchQuery(
            user_id=user_id,
            query=query,
            top_k=max(1, min(100, top_k)),
            layer_filter=layers,
        )

        result = await _memory_manager.search(search_query)

        return {
            "query": query,
            "total_count": result.total_count,
            "search_time": result.search_time,
            "results": [
                {
                    "id": str(r.id),
                    "content": r.content,
                    "layer": r.layer.value,
                    "type": r.memory_type.value,
                    "importance": r.importance,
                    "created_at": r.created_at.isoformat(),
                }
                for r in result.records
            ],
        }

    return asyncio.run(_search())


@mcp.tool()
def record_event(
    user_id: str,
    event_type: str,
    payload: dict[str, Any],
    session_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Record an interaction event for memory and profile updates.

    Args:
        user_id: User identifier
        event_type: Type of event (query, analysis, memory_search, etc.)
        payload: Event payload data
        session_id: Optional session identifier

    Returns:
        Recorded event details
    """
    _initialize_services()

    import asyncio

    async def _record() -> dict[str, Any]:
        # Convert string to EventType
        try:
            from memoryagent.models.events import EventType as ET

            evt_type = ET(event_type)
        except ValueError:
            evt_type = EventType.QUERY

        event = InteractionEvent(
            user_id=user_id,
            event_type=evt_type,
            session_id=session_id,
            payload=payload,
        )

        await _profile_pipeline.process_event(event)

        return {
            "event_id": str(event.id),
            "user_id": user_id,
            "event_type": event_type,
            "timestamp": event.timestamp.isoformat(),
            "recorded": True,
        }

    return asyncio.run(_record())


@mcp.tool()
def analyze_data(
    user_id: str,
    query: str,
    session_id: Optional[str] = None,
    auto_approve: bool = False,
) -> dict[str, Any]:
    """
    Run full analysis workflow with memory and profile integration.

    Args:
        user_id: User identifier
        query: Analysis query
        session_id: Optional session identifier
        auto_approve: Skip human-in-the-loop approval

    Returns:
        Analysis results with plan, SQL, and report
    """
    _initialize_services()

    import asyncio

    async def _analyze() -> dict[str, Any]:
        global _analysis_graph

        if _analysis_graph is None:
            _analysis_graph = build_analysis_graph(
                _settings, _memory_manager, _profile_pipeline, _llm_service, _rag_service
            )

        # Create initial state
        state = AnalysisState(
            user_id=user_id,
            query=query,
            session_id=session_id or str(uuid4()),
            plan_approved=auto_approve,
            analysis_id=uuid4(),
        )

        # Run the graph
        result = await _analysis_graph.ainvoke(state)

        return {
            "analysis_id": str(state.analysis_id),
            "user_id": user_id,
            "query": query,
            "plan": state.plan,
            "report": state.report,
            "sql_query": state.generated_sql,
            "sql_result_count": len(state.sql_result) if state.sql_result else 0,
            "python_result": state.python_result,
            "errors": [e for e in [state.sql_error, state.python_error] if e],
            "timings": state.step_timings,
            "status": "completed" if state.report else "failed",
        }

    return asyncio.run(_analyze())


@mcp.tool()
def nl2sql(
    user_id: str,
    question: str,
    ddl: Optional[str] = None,
    documentation: Optional[str] = None,
) -> dict[str, Any]:
    """
    Convert natural language question to SQL query.

    Args:
        user_id: User identifier
        question: Natural language question
        ddl: Optional database schema DDL
        documentation: Optional database documentation

    Returns:
        Generated SQL query with explanation
    """
    _initialize_services()

    import asyncio

    async def _convert() -> dict[str, Any]:
        # Build context from DDL and documentation
        schema_context = ""
        if ddl:
            schema_context += f"Database Schema:\n{ddl}\n\n"
        if documentation:
            schema_context += f"Documentation:\n{documentation}\n\n"

        # Get user context for personalization
        profile = await _profile_pipeline.get_or_create_profile(user_id)
        frequent_tables = ", ".join(profile.behavioral.frequent_tables[:5])
        sql_preference = profile.behavioral.sql_complexity_preference

        system_prompt = f"""You are an expert SQL query generator. Convert natural language questions to SQL.

{schema_context}
User preferences:
- Frequent tables: {frequent_tables or 'None'}
- Complexity preference: {sql_preference}

Respond with JSON:
{{
    "sql": "SELECT query",
    "explanation": "What this query does",
    "confidence": 0.95
}}
"""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Question: {question}"},
        ]

        try:
            result = await _llm_service.ainvoke_json(messages)
            return {
                "question": question,
                "sql_query": result.get("sql"),
                "explanation": result.get("explanation"),
                "confidence": result.get("confidence", 0.8),
                "success": True,
            }
        except Exception as e:
            return {
                "question": question,
                "error": str(e),
                "success": False,
            }

    return asyncio.run(_convert())


@mcp.tool()
def get_analysis_history(user_id: str, limit: int = 10) -> dict[str, Any]:
    """
    Get past analysis sessions for a user.

    Args:
        user_id: User identifier
        limit: Maximum number of sessions to return

    Returns:
        List of past analysis sessions
    """
    _initialize_services()

    import asyncio

    async def _history() -> dict[str, Any]:
        # Search for analysis memories
        query = MemorySearchQuery(
            user_id=user_id,
            query="analysis results and sessions",
            top_k=limit,
            layer_filter=[MemoryLayer.LONG_TERM],
        )

        search_result = await _memory_manager.search(query)

        # Filter for analysis-related memories
        analyses = []
        for record in search_result.records:
            if "Analysis result for:" in record.content:
                analyses.append(
                    {
                        "id": str(record.id),
                        "query": record.metadata.get("query", ""),
                        "timestamp": record.created_at.isoformat(),
                        "session_id": record.metadata.get("session_id"),
                        "importance": record.importance,
                    }
                )

        return {
            "user_id": user_id,
            "total_count": len(analyses),
            "analyses": analyses[:limit],
        }

    return asyncio.run(_history())


# Add prompts
@mcp.prompt()
def analysis_prompt(user_id: str, query: str) -> str:
    """
    Generate a prompt for data analysis with user context.

    Args:
        user_id: User identifier
        query: Analysis query

    Returns:
        Formatted prompt with context
    """
    context = get_user_context(user_id)

    return f"""You are analyzing data for user {user_id}.

User Context:
- Interaction Count: {context['interaction_count']}
- Learning Style: {context['profile']['learning_style']}
- SQL Preference: {context['profile']['sql_preference']}
- Frequent Tables: {', '.join(context['profile']['frequent_tables']) or 'None'}

Recent Memories:
{chr(10).join(f"- {m['content'][:100]}" for m in context['recent_memories'])}

Analysis Request:
{query}

Provide a comprehensive analysis considering the user's background and preferences.
"""


@mcp.prompt()
def memory_search_prompt(user_id: str, query: str) -> str:
    """
    Generate a prompt for semantic memory search.

    Args:
        user_id: User identifier
        query: Search query

    Returns:
        Formatted search prompt
    """
    return f"""Search through {user_id}'s memory store for information related to:

{query}

Find relevant memories from all layers (sensory, working, short-term, long-term) and provide:
1. Most relevant content
2. Source and context
3. Importance scores
4. Related memories
"""


def run_mcp_server(host: str = "0.0.0.0", port: int = 8080) -> None:
    """
    Run the MCP server.

    Args:
        host: Server host address
        port: Server port
    """
    logger.info(f"Starting MCP server on {host}:{port}")
    mcp.run(host=host, port=port)


if __name__ == "__main__":
    import sys

    host = sys.argv[1] if len(sys.argv) > 1 else "0.0.0.0"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
    run_mcp_server(host, port)
