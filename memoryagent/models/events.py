"""Event models for tracking interactions."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Types of interaction events."""

    QUERY = "query"
    ANALYSIS = "analysis"
    MEMORY_SEARCH = "memory_search"
    MEMORY_STORE = "memory_store"
    PROFILE_UPDATE = "profile_update"
    SQL_GENERATED = "sql_generated"
    SQL_EXECUTED = "sql_executed"
    PYTHON_GENERATED = "python_generated"
    PYTHON_EXECUTED = "python_executed"
    REPORT_GENERATED = "report_generated"
    ERROR = "error"
    FEEDBACK = "feedback"


class InteractionEvent(BaseModel):
    """Record of a user interaction."""

    id: UUID = Field(default_factory=uuid4)
    user_id: str
    event_type: EventType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    session_id: Optional[str] = None

    # Event details
    query: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)

    # Context
    user_context: Optional[dict[str, Any]] = None
    memory_context: Optional[dict[str, Any]] = None

    # Results
    success: bool = True
    error_message: Optional[str] = None
    result_summary: Optional[str] = None
    duration_ms: Optional[float] = None

    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalysisEvent(InteractionEvent):
    """Specialized event for analysis operations."""

    plan: Optional[str] = None
    sql_query: Optional[str] = None
    python_code: Optional[str] = None
    report: Optional[str] = None
    steps_taken: list[str] = Field(default_factory=list)


@dataclass
class EventMetrics:
    """Aggregated metrics for events."""

    total_events: int = 0
    events_by_type: dict[EventType, int] = None
    success_rate: float = 0.0
    avg_duration: float = 0.0
    unique_sessions: int = 0
    most_common_queries: list[tuple[str, int]] = None

    def __post_init__(self):
        if self.events_by_type is None:
            self.events_by_type = {}
        if self.most_common_queries is None:
            self.most_common_queries = []
