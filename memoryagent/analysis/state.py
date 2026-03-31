"""Analysis state for LangGraph workflow."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AnalysisState(BaseModel):
    """State for the analysis workflow graph."""

    # Input
    user_id: str = Field(..., description="User identifier")
    query: str = Field(..., description="Analysis query")
    session_id: Optional[str] = Field(None, description="Session identifier")

    # Context
    user_context: dict[str, Any] = Field(
        default_factory=dict, description="User profile context"
    )
    user_profile: Optional[dict[str, Any]] = Field(
        None, description="Full user profile"
    )
    relevant_memories: list[dict[str, Any]] = Field(
        default_factory=list, description="Relevant memories"
    )

    # Planning
    plan: Optional[str] = Field(None, description="Generated analysis plan")
    needs_sql: bool = Field(False, description="Whether SQL is needed")
    needs_python: bool = Field(False, description="Whether Python is needed")
    plan_feedback: Optional[str] = Field(None, description="Feedback on plan")
    plan_approved: bool = Field(False, description="Whether plan is approved")

    # SQL execution
    generated_sql: Optional[str] = Field(None, description="Generated SQL query")
    sql_error: Optional[str] = Field(None, description="SQL execution error")
    sql_result: Optional[list[dict[str, Any]]] = Field(
        None, description="SQL query results"
    )
    sql_columns: Optional[list[str]] = Field(None, description="SQL result columns")

    # Python execution
    generated_python: Optional[str] = Field(None, description="Generated Python code")
    python_error: Optional[str] = Field(None, description="Python execution error")
    python_result: Optional[str] = Field(None, description="Python execution result")

    # Output
    report: Optional[str] = Field(None, description="Final analysis report")

    # Internal
    messages: list[dict[str, Any]] = Field(
        default_factory=list, description="Conversation messages"
    )
    retry_count: int = Field(0, description="Number of retries")
    step_timings: dict[str, float] = Field(
        default_factory=dict, description="Step execution timings"
    )

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    analysis_id: Optional[UUID] = Field(None, description="Analysis identifier")

    class Config:
        arbitrary_types_allowed = True

    def add_message(self, role: str, content: str, metadata: Optional[dict] = None) -> None:
        """Add a message to the conversation."""
        self.messages.append(
            {
                "role": role,
                "content": content,
                "timestamp": datetime.utcnow().isoformat(),
                "metadata": metadata or {},
            }
        )

    def update_timing(self, step: str, duration: float) -> None:
        """Update timing for a step."""
        self.step_timings[step] = duration
        self.updated_at = datetime.utcnow()
