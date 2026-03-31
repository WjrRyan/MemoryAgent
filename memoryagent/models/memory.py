"""Memory models for MemoryAgent."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MemoryType(str, Enum):
    """Types of memory records."""

    FACTUAL = "factual"
    SEMANTIC = "semantic"
    EPISODIC = "episodic"
    PROCEDURAL = "procedural"
    WORKING = "working"
    SENSORY = "sensory"


class MemoryLayer(str, Enum):
    """Memory layers in the hierarchy."""

    SENSORY = "sensory"
    WORKING = "working"
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    META = "meta"


class MemoryRecord(BaseModel):
    """A single memory record."""

    id: UUID = Field(default_factory=uuid4)
    user_id: str
    layer: MemoryLayer
    memory_type: MemoryType
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[list[float]] = None
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    access_count: int = Field(default=0, ge=0)
    last_accessed: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
    session_id: Optional[str] = None
    source: Optional[str] = None

    class Config:
        use_enum_values = True


class MemorySearchQuery(BaseModel):
    """Query for searching memories."""

    user_id: str
    query: str
    layer_filter: Optional[list[MemoryLayer]] = None
    type_filter: Optional[list[MemoryType]] = None
    top_k: int = Field(default=10, ge=1, le=100)
    min_importance: float = Field(default=0.0, ge=0.0, le=1.0)
    session_id: Optional[str] = None
    include_expired: bool = False
    date_range: Optional[tuple[datetime, datetime]] = None


class MemorySearchResult(BaseModel):
    """Result from memory search."""

    records: list[MemoryRecord]
    total_count: int
    query: str
    search_time: float


@dataclass
class MemoryStats:
    """Statistics for memory usage."""

    total_records: int = 0
    records_by_layer: dict[MemoryLayer, int] = field(default_factory=dict)
    records_by_type: dict[MemoryType, int] = field(default_factory=dict)
    avg_importance: float = 0.0
    total_accesses: int = 0
