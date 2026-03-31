"""API request/response models."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


# Memory API Models
class MemoryStoreRequest(BaseModel):
    """Request to store a memory."""

    user_id: str
    content: str
    layer: str
    memory_type: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    session_id: Optional[str] = None
    source: Optional[str] = None


class MemoryStoreResponse(BaseModel):
    """Response from memory store operation."""

    success: bool
    memory_id: Optional[UUID] = None
    message: str


class MemorySearchRequest(BaseModel):
    """Request to search memories."""

    user_id: str
    query: str
    top_k: int = Field(default=10, ge=1, le=100)
    layer_filter: Optional[list[str]] = None
    type_filter: Optional[list[str]] = None
    min_importance: float = Field(default=0.0, ge=0.0, le=1.0)
    session_id: Optional[str] = None


class MemorySearchResponse(BaseModel):
    """Response from memory search."""

    records: list[dict[str, Any]]
    total_count: int
    query: str
    search_time: float


# Profile API Models
class ProfileResponse(BaseModel):
    """User profile response."""

    user_id: str
    created_at: datetime
    updated_at: datetime
    interaction_count: int
    name: Optional[str] = None
    timezone: Optional[str] = None
    locale: str
    domain_knowledge: list[dict[str, Any]]
    technical_skills: list[str]
    behavioral: dict[str, Any]
    cognitive: dict[str, Any]
    metadata: dict[str, Any]


class ProfileUpdateRequest(BaseModel):
    """Request to update profile."""

    name: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    technical_skills: Optional[list[str]] = None
    behavioral: Optional[dict[str, Any]] = None
    cognitive: Optional[dict[str, Any]] = None
    metadata: Optional[dict[str, Any]] = None


# Analysis API Models
class AnalyzeRequest(BaseModel):
    """Request for data analysis."""

    user_id: str
    query: str
    session_id: Optional[str] = None
    auto_approve: bool = False
    context: Optional[dict[str, Any]] = None


class AnalyzeResponse(BaseModel):
    """Response from data analysis."""

    success: bool
    analysis_id: str
    status: str
    message: str
    plan: Optional[str] = None
    report: Optional[str] = None
    sql_query: Optional[str] = None
    sql_result: Optional[list[dict[str, Any]]] = None
    python_code: Optional[str] = None
    python_result: Optional[str] = None
    error: Optional[str] = None
    duration_ms: Optional[float] = None


class AnalysisFeedbackRequest(BaseModel):
    """Feedback on analysis result."""

    analysis_id: str
    rating: int = Field(ge=1, le=5)
    comments: Optional[str] = None
    helpful: bool


class AnalysisHistoryResponse(BaseModel):
    """Analysis history for a user."""

    user_id: str
    analyses: list[dict[str, Any]]
    total_count: int


class NL2SQLRequest(BaseModel):
    """Natural language to SQL conversion request."""

    user_id: str
    question: str
    ddl: Optional[str] = None
    documentation: Optional[str] = None
    session_id: Optional[str] = None


class NL2SQLResponse(BaseModel):
    """Response from NL2SQL conversion."""

    success: bool
    sql_query: Optional[str] = None
    explanation: Optional[str] = None
    confidence: Optional[float] = None
    error: Optional[str] = None


# Event Recording
class EventRecordRequest(BaseModel):
    """Request to record an event."""

    user_id: str
    event_type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    query: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None
    duration_ms: Optional[float] = None


class EventRecordResponse(BaseModel):
    """Response from event recording."""

    success: bool
    event_id: Optional[UUID] = None
    message: str


# Health Check
class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    version: str
    timestamp: datetime
    services: dict[str, str]
