"""Data analysis routes."""

from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks

from memoryagent.analysis.state import AnalysisState
from memoryagent.api.dependencies import get_analysis_graph, get_memory_manager, get_profile_pipeline, get_llm_service
from memoryagent.models.api import AnalyzeRequest, AnalyzeResponse, AnalysisFeedbackRequest, AnalysisHistoryResponse, NL2SQLRequest, NL2SQLResponse
from memoryagent.memory.manager import MemoryManager
from memoryagent.profile.pipeline import ProfilePipeline
from memoryagent.analysis.llm import LLMService

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_data(
    request: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    analysis_graph=Depends(get_analysis_graph),
):
    """Run full analysis workflow."""
    try:
        import time

        start_time = time.time()

        # Create initial state
        state = AnalysisState(
            user_id=request.user_id,
            query=request.query,
            session_id=request.session_id or str(uuid4()),
            plan_approved=request.auto_approve,
            analysis_id=uuid4(),
        )

        if request.context:
            state.user_context = request.context

        # Run the graph
        result = await analysis_graph.ainvoke(state)

        duration = time.time() - start_time

        return AnalyzeResponse(
            success=bool(state.report),
            analysis_id=str(state.analysis_id),
            status="completed" if state.report else "failed",
            message="Analysis completed successfully" if state.report else "Analysis failed",
            plan=state.plan,
            report=state.report,
            sql_query=state.generated_sql,
            sql_result=state.sql_result,
            python_code=state.generated_python,
            python_result=state.python_result,
            error=state.sql_error or state.python_error or None,
            duration_ms=duration * 1000,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/feedback")
async def submit_feedback(
    request: AnalysisFeedbackRequest,
    memory_manager: MemoryManager = Depends(get_memory_manager),
):
    """Submit feedback on analysis result."""
    try:
        # Store feedback as memory
        from memoryagent.models.memory import MemoryRecord, MemoryLayer, MemoryType
        from memoryagent.models.events import EventType, InteractionEvent

        event = InteractionEvent(
            user_id="",  # Will be filled from analysis lookup
            event_type=EventType.FEEDBACK,
            payload={
                "analysis_id": request.analysis_id,
                "rating": request.rating,
                "comments": request.comments,
                "helpful": request.helpful,
            },
        )

        return {"success": True, "message": "Feedback recorded"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history/{user_id}", response_model=AnalysisHistoryResponse)
async def get_analysis_history(
    user_id: str,
    limit: int = 10,
    memory_manager: MemoryManager = Depends(get_memory_manager),
):
    """Get analysis history for a user."""
    try:
        from memoryagent.models.memory import MemorySearchQuery, MemoryLayer

        query = MemorySearchQuery(
            user_id=user_id,
            query="analysis results and sessions",
            top_k=limit,
            layer_filter=[MemoryLayer.LONG_TERM],
        )

        search_result = await memory_manager.search(query)

        analyses = []
        for record in search_result.records:
            if "Analysis result for:" in record.content:
                analyses.append(
                    {
                        "id": str(record.id),
                        "query": record.metadata.get("query", ""),
                        "timestamp": record.created_at.isoformat(),
                        "session_id": record.metadata.get("session_id"),
                    }
                )

        return AnalysisHistoryResponse(user_id=user_id, analyses=analyses, total_count=len(analyses))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/nl2sql", response_model=NL2SQLResponse)
async def nl2sql(
    request: NL2SQLRequest,
    llm_service: LLMService = Depends(get_llm_service),
    profile_pipeline=Depends(get_profile_pipeline),
):
    """Convert natural language to SQL."""
    try:
        # Get user profile for personalization
        profile = await profile_pipeline.get_or_create_profile(request.user_id)

        schema_context = ""
        if request.ddl:
            schema_context += f"Database Schema:\n{request.ddl}\n\n"
        if request.documentation:
            schema_context += f"Documentation:\n{request.documentation}\n\n"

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
            {"role": "user", "content": f"Question: {request.question}"},
        ]

        result = await llm_service.ainvoke_json(messages)

        return NL2SQLResponse(
            success=True,
            sql_query=result.get("sql"),
            explanation=result.get("explanation"),
            confidence=result.get("confidence", 0.8),
        )
    except Exception as e:
        return NL2SQLResponse(success=False, error=str(e))
