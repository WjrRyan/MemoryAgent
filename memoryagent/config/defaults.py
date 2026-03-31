"""
Default values and constants for MemoryAgent.

This module contains all default values, constants, and configuration
defaults used throughout the MemoryAgent system.
"""

from enum import Enum
from typing import Final


# =============================================================================
# Memory Decay Rates
# =============================================================================

class DecayRates:
    """
    Decay rates for different memory dimensions.

    Higher values = slower decay (longer retention).
    All values are daily decay multipliers (0-1).
    """

    # Per-dimension decay rates
    IDENTITY: Final[float] = 0.99  # Identity traits decay very slowly
    BEHAVIORAL: Final[float] = 0.97  # Behavioral patterns persist
    COGNITIVE: Final[float] = 0.96  # Cognitive patterns are stable
    EMOTIONAL: Final[float] = 0.94  # Emotions fade faster
    SOCIAL: Final[float] = 0.95  # Social connections persist
    CONTEXTUAL: Final[float] = 0.90  # Context decays fastest

    # Per-layer decay rates
    WORKING_MEMORY: Final[float] = 0.50  # Rapid decay (minutes)
    SHORT_TERM: Final[float] = 0.85  # Hours to days
    LONG_TERM: Final[float] = 0.98  # Very slow decay
    EPISODIC: Final[float] = 0.96  # Event-specific decay
    SEMANTIC: Final[float] = 0.99  # Facts decay very slowly


DECAY_RATES = {
    "identity": DecayRates.IDENTITY,
    "behavioral": DecayRates.BEHAVIORAL,
    "cognitive": DecayRates.COGNITIVE,
    "emotional": DecayRates.EMOTIONAL,
    "social": DecayRates.SOCIAL,
    "contextual": DecayRates.CONTEXTUAL,
}


# =============================================================================
# Relevance Weights for Memory Search
# =============================================================================

class RelevanceWeights:
    """
    Weights for different components in relevance scoring.

    All weights should sum to approximately 1.0 when used together.
    """

    SEMANTIC_SIMILARITY: Final[float] = 0.40  # Vector embedding similarity
    RECENCY: Final[float] = 0.25  # Time-based relevance
    ACCESS_FREQUENCY: Final[float] = 0.20  # How often accessed
    IMPORTANCE: Final[float] = 0.15  # User/assigned importance


RELEVANCE_WEIGHTS = {
    "semantic_similarity": RelevanceWeights.SEMANTIC_SIMILARITY,
    "recency": RelevanceWeights.RECENCY,
    "access_frequency": RelevanceWeights.ACCESS_FREQUENCY,
    "importance": RelevanceWeights.IMPORTANCE,
}


# =============================================================================
# Memory Capacities
# =============================================================================

class MemoryCapacities:
    """Capacity limits for different memory layers."""

    WORKING_MEMORY: Final[int] = 7  # Items in working memory (Miller's number)
    SHORT_TERM_CAPACITY: Final[int] = 100  # Short-term memory items
    LONG_TERM_CAPACITY: Final[int] = 10000  # Soft limit for long-term
    EPISODIC_CAPACITY: Final[int] = 5000  # Episodic memories
    SEMANTIC_CAPACITY: Final[int] = 1000  # Semantic facts/concepts


MEMORY_CAPACITIES = {
    "working_memory": MemoryCapacities.WORKING_MEMORY,
    "short_term": MemoryCapacities.SHORT_TERM_CAPACITY,
    "long_term": MemoryCapacities.LONG_TERM_CAPACITY,
    "episodic": MemoryCapacities.EPISODIC_CAPACITY,
    "semantic": MemoryCapacities.SEMANTIC_CAPACITY,
}


# =============================================================================
# Profile Dimensions
# =============================================================================

class ProfileDimension(str, Enum):
    """
    Six dimensions of user profiles as specified in the system.

    Each dimension captures a different aspect of user characteristics
    and behavior patterns.
    """

    IDENTITY = "identity"
    """Core identity traits: values, beliefs, personality characteristics"""

    BEHAVIORAL = "behavioral"
    """Observable patterns: habits, routines, preferences, actions"""

    COGNITIVE = "cognitive"
    """Thinking patterns: learning style, decision-making, problem-solving"""

    EMOTIONAL = "emotional"
    """Emotional patterns: triggers, responses, regulation strategies"""

    SOCIAL = "social"
    """Social patterns: interactions, communication, relationships"""

    CONTEXTUAL = "contextual"
    """Contextual factors: environment, situation, constraints"""


PROFILE_DIMENSIONS = [dim.value for dim in ProfileDimension]


# =============================================================================
# Memory Types
# =============================================================================

class MemoryType(str, Enum):
    """
    Types of memories stored in the system.

    Each type has different storage, retrieval, and decay characteristics.
    """

    EPISODIC = "episodic"
    """Specific events with temporal/spatial context"""

    SEMANTIC = "semantic"
    """Facts, concepts, general knowledge"""

    PROCEDURAL = "procedural"
    """Skills, habits, how-to knowledge"""

    WORKING = "working"
    """Active, temporary information in consciousness"""


# =============================================================================
# Memory Layers
# =============================================================================

class MemoryLayer(str, Enum):
    """
    Five-layer memory architecture.

    Layers correspond to different retention durations and access patterns.
    """

    WORKING = "working"
    """Immediate consciousness, seconds to minutes"""

    SHORT_TERM = "short_term"
    """Recent memories, hours to days"""

    LONG_TERM = "long_term"
    """Consolidated memories, months to years"""

    EPISODIC = "episodic"
    """Event-specific memories with context"""

    SEMANTIC = "semantic"
    """Factual knowledge without specific event context"""


# =============================================================================
# Event Types
# =============================================================================

class EventType(str, Enum):
    """
    Types of interaction events captured by the system.

    Events are the primary input for memory formation and profile updates.
    """

    QUERY = "query"
    """User question or query"""

    COMMAND = "command"
    """User instruction or command"""

    FEEDBACK = "feedback"
    """User feedback on system output"""

    INTERACTION = "interaction"
    """General user interaction"""

    CONTEXT_CHANGE = "context_change"
    """Detected change in user context"""

    ERROR = "error"
    """Error or exception event"""


# =============================================================================
# Time Constants
# =============================================================================

class TimeConstants:
    """Time-related constants for memory management."""

    SECONDS_PER_MINUTE: Final[int] = 60
    MINUTES_PER_HOUR: Final[int] = 60
    HOURS_PER_DAY: Final[int] = 24
    DAYS_PER_WEEK: Final[int] = 7
    DAYS_PER_MONTH: Final[int] = 30
    DAYS_PER_YEAR: Final[int] = 365

    # Memory time thresholds
    WORKING_MEMORY_SECONDS: Final[int] = 30  # 30 seconds
    SHORT_TERM_HOURS: Final[int] = 24  # 24 hours
    LONG_TERM_DAYS: Final[int] = 30  # 30 days


# =============================================================================
# Default Configuration Values
# =============================================================================

class Defaults:
    """Default values for various system parameters."""

    # Embedding
    EMBEDDING_DIMENSION: Final[int] = 1536  # OpenAI text-embedding-3-small
    EMBEDDING_MODEL: Final[str] = "text-embedding-3-small"

    # Search
    DEFAULT_TOP_K: Final[int] = 5
    MIN_RELEVANCE_SCORE: Final[float] = 0.6

    # Consolidation
    CONSOLIDATION_BATCH_SIZE: Final[int] = 100
    CONSOLIDATION_MIN_AGE_DAYS: Final[int] = 7

    # Profile updates
    PROFILE_UPDATE_BATCH_SIZE: Final[int] = 50
    PROFILE_CONFIDENCE_THRESHOLD: Final[float] = 0.7

    # Checkpointing
    CHECKPOINT_INTERVAL_SECONDS: Final[int] = 30
    MAX_CHECKPOINTS_PER_SESSION: Final[int] = 100

    # Analysis
    MAX_SQL_GENERATION_RETRIES: Final[int] = 3
    SQL_VALIDATION_TIMEOUT_SECONDS: Final[int] = 10

    # API
    DEFAULT_PAGE_SIZE: Final[int] = 20
    MAX_PAGE_SIZE: Final[int] = 100

    # Storage
    MAX_BLOB_SIZE_BYTES: Final[int] = 10 * 1024 * 1024  # 10MB


# =============================================================================
# SQL Schema Constants
# =============================================================================

class SchemaDefaults:
    """Default values for SQL schema definitions."""

    # String lengths
    ID_LENGTH: Final[int] = 36  # UUID length
    USER_ID_LENGTH: Final[int] = 64
    SESSION_ID_LENGTH: Final[int] = 64

    # Text lengths
    SHORT_TEXT_LENGTH: Final[int] = 255
    MEDIUM_TEXT_LENGTH: Final[int] = 1000
    LONG_TEXT_LENGTH: Final[int] = 10000

    # JSON storage
    JSON_STORAGE_TYPE: Final[str] = "TEXT"  # Can be "JSON" for SQLite 3.38+


# =============================================================================
# Validation Constants
# =============================================================================

class Validation:
    """Validation thresholds and limits."""

    # Content validation
    MIN_CONTENT_LENGTH: Final[int] = 1
    MAX_CONTENT_LENGTH: Final[int] = 50000

    # Score ranges
    MIN_SCORE: Final[float] = 0.0
    MAX_SCORE: Final[float] = 1.0

    # Importance/weight ranges
    MIN_IMPORTANCE: Final[float] = 0.0
    MAX_IMPORTANCE: Final[float] = 1.0

    # Date ranges
    MIN_YEAR: Final[int] = 2000
    MAX_YEAR: Final[int] = 2100


# =============================================================================
# Export mappings for easy access
# =============================================================================

ALL_DECAY_RATES = DECAY_RATES
ALL_RELEVANCE_WEIGHTS = RELEVANCE_WEIGHTS
ALL_MEMORY_CAPACITIES = MEMORY_CAPACITIES
ALL_PROFILE_DIMENSIONS = PROFILE_DIMENSIONS
