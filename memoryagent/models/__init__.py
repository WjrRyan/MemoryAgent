"""Models module for MemoryAgent."""

# Re-export existing models from the actual files
from memoryagent.models.memory import (
    MemoryLayer,
    MemoryType,
    MemoryRecord,
    MemorySearchQuery,
    MemorySearchResult,
    MemoryStats,
)
from memoryagent.models.profile import (
    LearningStyle,
    CognitiveStyle,
    DomainKnowledge,
    BehavioralProfile,
    CognitiveProfile,
    UserProfile,
)
from memoryagent.models.events import (
    EventType,
    InteractionEvent,
    AnalysisEvent,
    EventMetrics,
)
from memoryagent.models.api import (
    MemoryStoreRequest,
    MemoryStoreResponse,
    MemorySearchRequest,
    MemorySearchResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    AnalyzeRequest as ApiAnalyzeRequest,
    AnalyzeResponse,
    AnalysisFeedbackRequest,
    AnalysisHistoryResponse,
    NL2SQLRequest,
    NL2SQLResponse,
    EventRecordRequest,
    EventRecordResponse,
    HealthResponse,
)

__all__ = [
    # Memory models
    "MemoryLayer",
    "MemoryType",
    "MemoryRecord",
    "MemorySearchQuery",
    "MemorySearchResult",
    "MemoryStats",
    # Profile models
    "LearningStyle",
    "CognitiveStyle",
    "DomainKnowledge",
    "BehavioralProfile",
    "CognitiveProfile",
    "UserProfile",
    # Event models
    "EventType",
    "InteractionEvent",
    "AnalysisEvent",
    "EventMetrics",
    # API models
    "MemoryStoreRequest",
    "MemoryStoreResponse",
    "MemorySearchRequest",
    "MemorySearchResponse",
    "ProfileResponse",
    "ProfileUpdateRequest",
    "ApiAnalyzeRequest",
    "AnalyzeResponse",
    "AnalysisFeedbackRequest",
    "AnalysisHistoryResponse",
    "NL2SQLRequest",
    "NL2SQLResponse",
    "EventRecordRequest",
    "EventRecordResponse",
    "HealthResponse",
]

# Aliases for backwards compatibility with the task spec
RecordEventRequest = EventRecordRequest
SearchMemoriesRequest = MemorySearchRequest
SearchMemoriesResponse = MemorySearchResponse
AnalyzeRequest = ApiAnalyzeRequest
FeedbackRequest = AnalysisFeedbackRequest
