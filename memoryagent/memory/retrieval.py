"""Relevance scoring and memory retrieval utilities."""

import math
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from memoryagent.models.memory import MemoryRecord, MemorySearchQuery, MemorySearchResult, MemoryLayer
from memoryagent.models.profile import UserProfile


class RelevanceScorer:
    """Composite relevance scorer for memory search results.

    Combines multiple signals:
    - Semantic similarity (0.4 weight): Text/vector similarity
    - Recency (0.2 weight): Time-based decay
    - Profile match (0.2 weight): User profile alignment
    - Frequency (0.2 weight): Access frequency

    Uses exponential time decay for recency scoring.
    """

    def __init__(
        self,
        semantic_weight: float = 0.4,
        recency_weight: float = 0.2,
        profile_weight: float = 0.2,
        frequency_weight: float = 0.2,
        decay_half_life: float = 24.0  # hours
    ):
        """Initialize relevance scorer.

        Args:
            semantic_weight: Weight for semantic similarity (default: 0.4)
            recency_weight: Weight for recency score (default: 0.2)
            profile_weight: Weight for profile matching (default: 0.2)
            frequency_weight: Weight for access frequency (default: 0.2)
            decay_half_life: Half-life for exponential decay in hours (default: 24)
        """
        # Normalize weights to sum to 1.0
        total = semantic_weight + recency_weight + profile_weight + frequency_weight
        self.semantic_weight = semantic_weight / total
        self.recency_weight = recency_weight / total
        self.profile_weight = profile_weight / total
        self.frequency_weight = frequency_weight / total

        self.decay_half_life = decay_half_life
        self.decay_lambda = math.log(2) / decay_half_life

    async def score(
        self,
        record: MemoryRecord,
        query: MemorySearchQuery,
        profile: Optional[UserProfile] = None,
        semantic_similarity: Optional[float] = None
    ) -> float:
        """Calculate composite relevance score for a memory record.

        Args:
            record: Memory record to score
            query: Search query context
            profile: Optional user profile for profile matching
            semantic_similarity: Pre-computed semantic similarity (0-1)

        Returns:
            Relevance score between 0.0 and 1.0
        """
        scores = {
            "semantic": await self._semantic_score(record, query, semantic_similarity),
            "recency": await self._recency_score(record),
            "profile": await self._profile_score(record, query, profile),
            "frequency": await self._frequency_score(record)
        }

        # Weighted composite score
        composite = (
            scores["semantic"] * self.semantic_weight +
            scores["recency"] * self.recency_weight +
            scores["profile"] * self.profile_weight +
            scores["frequency"] * self.frequency_weight
        )

        # Apply importance boost if available
        if record.importance_score:
            composite = composite * (0.7 + record.importance_score * 0.3)

        return max(min(composite, 1.0), 0.0)

    async def _semantic_score(
        self,
        record: MemoryRecord,
        query: MemorySearchQuery,
        similarity: Optional[float] = None
    ) -> float:
        """Calculate semantic similarity score.

        Args:
            record: Memory record
            query: Search query
            similarity: Pre-computed similarity score

        Returns:
            Semantic score between 0.0 and 1.0
        """
        # Use pre-computed similarity if available
        if similarity is not None:
            return similarity

        # Simple text overlap if no vector similarity
        if not query.query_text or not record.content:
            return 0.5

        query_lower = query.query_text.lower()
        content_lower = record.content.lower()

        # Exact match
        if query_lower in content_lower:
            return 1.0

        # Word overlap
        query_words = set(query_lower.split())
        content_words = set(content_lower.split())

        if not query_words:
            return 0.5

        overlap = len(query_words & content_words)
        return min(overlap / len(query_words), 1.0)

    async def _recency_score(self, record: MemoryRecord) -> float:
        """Calculate recency score using exponential decay.

        Score = e^(-lambda * t) where t is age in hours

        Args:
            record: Memory record

        Returns:
            Recency score between 0.0 and 1.0
        """
        if not record.timestamp:
            return 0.5

        age_hours = (datetime.utcnow() - record.timestamp).total_seconds() / 3600

        # Exponential decay
        decay = math.exp(-self.decay_lambda * age_hours)

        return max(decay, 0.0)

    async def _profile_score(
        self,
        record: MemoryRecord,
        query: MemorySearchQuery,
        profile: Optional[UserProfile]
    ) -> float:
        """Calculate profile matching score.

        Checks if memory content aligns with user's known preferences,
        interests, and behavioral patterns.

        Args:
            record: Memory record
            query: Search query
            profile: User profile

        Returns:
            Profile score between 0.0 and 1.0
        """
        if not profile or not record.content:
            return 0.5

        score = 0.5
        content_lower = record.content.lower()

        # Check interests
        if profile.identity_dimensions:
            for dim in profile.identity_dimensions:
                if dim.dimension_type == "interests":
                    for value in dim.current_value:
                        if value.lower() in content_lower:
                            score += 0.1

        # Check preferences
        if profile.behavioral_dimensions:
            for dim in profile.behavioral_dimensions:
                if dim.dimension_type == "preferences":
                    for value in dim.current_value:
                        if value.lower() in content_lower:
                            score += 0.1

        return min(score, 1.0)

    async def _frequency_score(self, record: MemoryRecord) -> float:
        """Calculate access frequency score.

        More frequently accessed memories are considered more relevant.

        Args:
            record: Memory record

        Returns:
            Frequency score between 0.0 and 1.0
        """
        if record.access_count == 0:
            return 0.3

        # Logarithmic scaling: log(count + 1) / log(max_expected + 1)
        # This gives diminishing returns for high counts
        max_expected = 50
        score = math.log(record.access_count + 1) / math.log(max_expected + 1)

        return min(score, 1.0)

    async def rank_results(
        self,
        results: List[MemorySearchResult],
        query: MemorySearchQuery,
        profile: Optional[UserProfile] = None
    ) -> List[MemorySearchResult]:
        """Re-rank search results using composite scoring.

        Args:
            results: Initial search results
            query: Search query context
            profile: Optional user profile

        Returns:
            Re-ranked results sorted by composite score
        """
        for result in results:
            result.relevance_score = await self.score(
                result.memory,
                query,
                profile,
                result.relevance_score  # Use existing score as semantic similarity
            )

        # Sort by relevance score
        results.sort(key=lambda r: r.relevance_score, reverse=True)

        return results

    async def update_weights(
        self,
        semantic_weight: Optional[float] = None,
        recency_weight: Optional[float] = None,
        profile_weight: Optional[float] = None,
        frequency_weight: Optional[float] = None
    ) -> None:
        """Update scoring weights.

        Args:
            semantic_weight: New semantic weight
            recency_weight: New recency weight
            profile_weight: New profile weight
            frequency_weight: New frequency weight
        """
        weights = {
            "semantic": semantic_weight if semantic_weight is not None else self.semantic_weight,
            "recency": recency_weight if recency_weight is not None else self.recency_weight,
            "profile": profile_weight if profile_weight is not None else self.profile_weight,
            "frequency": frequency_weight if frequency_weight is not None else self.frequency_weight
        }

        # Normalize to sum to 1.0
        total = sum(weights.values())
        if total > 0:
            self.semantic_weight = weights["semantic"] / total
            self.recency_weight = weights["recency"] / total
            self.profile_weight = weights["profile"] / total
            self.frequency_weight = weights["frequency"] / total

    async def set_decay_half_life(self, hours: float) -> None:
        """Update decay half-life parameter.

        Args:
            hours: New half-life in hours
        """
        self.decay_half_life = hours
        self.decay_lambda = math.log(2) / hours


class TimeDecay:
    """Utility class for time-based decay calculations."""

    @staticmethod
    def exponential_decay(age_hours: float, half_life: float) -> float:
        """Calculate exponential decay factor.

        Args:
            age_hours: Age of memory in hours
            half_life: Half-life in hours

        Returns:
            Decay factor between 0.0 and 1.0
        """
        lambda_decay = math.log(2) / half_life
        return math.exp(-lambda_decay * age_hours)

    @staticmethod
    def linear_decay(age_hours: float, max_age: float) -> float:
        """Calculate linear decay factor.

        Args:
            age_hours: Age of memory in hours
            max_age: Maximum age before zero relevance

        Returns:
            Decay factor between 0.0 and 1.0
        """
        if age_hours >= max_age:
            return 0.0
        return 1.0 - (age_hours / max_age)

    @staticmethod
    def step_decay(age_hours: float, thresholds: List[float]) -> float:
        """Calculate step decay factor.

        Relevance drops at specific time thresholds.

        Args:
            age_hours: Age of memory in hours
            thresholds: List of (hours, score) tuples, sorted by hours

        Returns:
            Decay score
        """
        for hours, score in thresholds:
            if age_hours < hours:
                return score
        return thresholds[-1][1] if thresholds else 0.0
