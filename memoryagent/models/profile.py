"""User profile models."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class LearningStyle(str, Enum):
    """User learning style preferences."""

    VISUAL = "visual"
    AUDITORY = "auditory"
    KINESTHETIC = "kinesthetic"
    READING = "reading"
    MIXED = "mixed"


class CognitiveStyle(str, Enum):
    """Cognitive processing style."""

    ANALYTICAL = "analytical"
    INTUITIVE = "intuitive"
    SEQUENTIAL = "sequential"
    GLOBAL = "global"
    MIXED = "mixed"


class DomainKnowledge(BaseModel):
    """Knowledge level in specific domains."""

    domain: str
    level: float = Field(default=0.5, ge=0.0, le=1.0, description="Domain expertise 0-1")
    last_updated: datetime = Field(default_factory=datetime.utcnow)
    interaction_count: int = Field(default=0, ge=0)


class BehavioralProfile(BaseModel):
    """User behavioral patterns."""

    frequent_tables: list[str] = Field(default_factory=list)
    sql_complexity_preference: str = Field(default="medium")
    query_patterns: list[str] = Field(default_factory=list)
    preferred_analysis_types: list[str] = Field(default_factory=list)
    typical_session_length: float = Field(default=300.0)  # seconds
    error_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    common_topics: list[str] = Field(default_factory=list)


class CognitiveProfile(BaseModel):
    """User cognitive preferences."""

    explanation_depth: str = Field(default="medium")
    prefers_step_by_step: bool = True
    visual_aids_preference: float = Field(default=0.5, ge=0.0, le=1.0)
    code_examples_preference: float = Field(default=0.7, ge=0.0, le=1.0)
    abstract_tolerance: float = Field(default=0.5, ge=0.0, le=1.0)
    detail_level: str = Field(default="balanced")
    learning_style: LearningStyle = LearningStyle.MIXED
    cognitive_style: CognitiveStyle = CognitiveStyle.MIXED


class UserProfile(BaseModel):
    """Comprehensive user profile."""

    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    interaction_count: int = Field(default=0, ge=0)

    # Demographics (optional)
    name: Optional[str] = None
    timezone: Optional[str] = None
    locale: str = "en_US"

    # Skills and knowledge
    domain_knowledge: list[DomainKnowledge] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)

    # Behavioral patterns
    behavioral: BehavioralProfile = Field(default_factory=BehavioralProfile)

    # Cognitive preferences
    cognitive: CognitiveProfile = Field(default_factory=CognitiveProfile)

    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)

    def get_domain_level(self, domain: str) -> float:
        """Get knowledge level for a domain."""
        for dk in self.domain_knowledge:
            if dk.domain.lower() == domain.lower():
                return dk.level
        return 0.0

    def update_domain_knowledge(self, domain: str, level_delta: float) -> None:
        """Update domain knowledge level."""
        for dk in self.domain_knowledge:
            if dk.domain.lower() == domain.lower():
                dk.level = max(0.0, min(1.0, dk.level + level_delta))
                dk.last_updated = datetime.utcnow()
                dk.interaction_count += 1
                return
        # New domain
        self.domain_knowledge.append(
            DomainKnowledge(
                domain=domain,
                level=max(0.0, min(1.0, abs(level_delta))),
                interaction_count=1
            )
        )

    def increment_interaction(self) -> None:
        """Increment interaction counter and update timestamp."""
        self.interaction_count += 1
        self.updated_at = datetime.utcnow()
