"""Profile dimension definitions and feature extractors."""

from typing import List, Dict, Any, Optional, Callable
from datetime import datetime
from enum import Enum

from memoryagent.models.profile import (
    UserProfile, IdentityDimension, BehavioralDimension,
    DimensionType, ConfidenceLevel
)
from memoryagent.models.events import InteractionEvent, EventType
from memoryagent.models.memory import MemoryRecord


class SignalType(Enum):
    """Types of signals that can update profile dimensions."""

    # Explicit signals (user-stated)
    EXPLICIT_PREFERENCE = "explicit_preference"  # User directly states preference
    EXPLICIT_IDENTITY = "explicit_identity"      # User states identity info
    FEEDBACK = "feedback"                        # User provides feedback

    # Implicit signals (behavioral)
    QUERY_PATTERN = "query_pattern"              # Pattern in queries
    TOPIC_INTEREST = "topic_interest"            # Repeated topic mentions
    TEMPORAL_PATTERN = "temporal_pattern"        # Time-based patterns
    CHOICE_PATTERN = "choice_pattern"            # Selection choices
    DURATION_PATTERN = "duration_pattern"        # Time spent on activities

    # Contextual signals
    CONTEXT_SWITCH = "context_switch"            # Changes in context
    TASK_COMPLETION = "task_completion"          # Finishing tasks
    ERROR_PATTERN = "error_pattern"              # Mistakes and corrections


class DimensionExtractor:
    """Base class for extracting features from signals for profile dimensions."""

    def __init__(self, dimension_type: DimensionType):
        """Initialize extractor for a specific dimension type.

        Args:
            dimension_type: The dimension this extractor handles
        """
        self.dimension_type = dimension_type

    async def extract(self, event: InteractionEvent, current_profile: Optional[UserProfile]) -> Optional[Dict[str, Any]]:
        """Extract features from an event for this dimension.

        Args:
            event: Interaction event to analyze
            current_profile: Current user profile for context

        Returns:
            Extracted features dictionary or None if no relevant features
        """
        raise NotImplementedError

    async def update_dimension(
        self,
        dimension: IdentityDimension | BehavioralDimension,
        features: Dict[str, Any]
    ) -> IdentityDimension | BehavioralDimension:
        """Update a dimension with extracted features.

        Args:
            dimension: Dimension to update
            features: Extracted features

        Returns:
            Updated dimension
        """
        raise NotImplementedError


class InterestExtractor(DimensionExtractor):
    """Extract user interests from interaction patterns."""

    def __init__(self):
        super().__init__(DimensionType.FACTUAL)

        # Keywords that indicate interest expression
        self.interest_indicators = [
            "interested in", "curious about", "want to learn",
            "tell me more", "how does", "what is", "explain"
        ]

        # Topic keywords for common interests
        self.topic_keywords = {
            "technology": ["code", "programming", "software", "ai", "data"],
            "science": ["research", "experiment", "study", "analysis"],
            "arts": ["design", "creative", "music", "visual", "write"],
            "business": ["startup", "market", "strategy", "revenue"],
            "sports": ["game", "team", "player", "score", "fitness"]
        }

    async def extract(self, event: InteractionEvent, current_profile: Optional[UserProfile]) -> Optional[Dict[str, Any]]:
        """Extract interests from event content."""
        if not event.content:
            return None

        content_lower = event.content.lower()
        interests = []

        # Check for explicit interest indicators
        for indicator in self.interest_indicators:
            if indicator in content_lower:
                # Extract topic after indicator
                for topic, keywords in self.topic_keywords.items():
                    if any(kw in content_lower for kw in keywords):
                        interests.append(topic)
                        break

        # Check for topic mentions
        for topic, keywords in self.topic_keywords.items():
            if any(kw in content_lower for kw in keywords):
                if topic not in interests:
                    interests.append(topic)

        if not interests:
            return None

        return {
            "interests": interests,
            "confidence": self._calculate_confidence(event, interests),
            "source": "extracted"
        }

    def _calculate_confidence(self, event: InteractionEvent, interests: List[str]) -> float:
        """Calculate confidence in extracted interests."""
        base_confidence = 0.5

        # Explicit statements are more confident
        if any(indicator in event.content.lower() for indicator in self.interest_indicators):
            base_confidence += 0.3

        # More interests = higher confidence
        base_confidence += min(len(interests) * 0.1, 0.2)

        return min(base_confidence, 1.0)


class PreferenceExtractor(DimensionExtractor):
    """Extract user preferences from choices and feedback."""

    def __init__(self):
        super().__init__(DimensionType.PREFERENCE)

        # Preference indicators
        self.preference_phrases = [
            "i prefer", "i like", "i love", "i enjoy",
            "i don't like", "i hate", "i dislike",
            "rather", "instead of", "choose"
        ]

    async def extract(self, event: InteractionEvent, current_profile: Optional[UserProfile]) -> Optional[Dict[str, Any]]:
        """Extract preferences from event."""
        if not event.content:
            return None

        content_lower = event.content.lower()
        preferences = []

        # Look for preference statements
        for phrase in self.preference_phrases:
            if phrase in content_lower:
                # Extract preference (simplified - in production use NLP)
                words = content_lower.split()
                try:
                    phrase_idx = words.index(phrase.split()[-1])
                    # Get next few words as preference
                    if phrase_idx + 1 < len(words):
                        preference = " ".join(words[phrase_idx + 1:phrase_idx + 4])
                        preferences.append({
                            "preference": preference,
                            "sentiment": "positive" if "don't" not in phrase and "hate" not in phrase else "negative"
                        })
                except ValueError:
                    continue

        if not preferences:
            return None

        return {
            "preferences": preferences,
            "confidence": 0.7,
            "source": "explicit"
        }


class BehaviorPatternExtractor(DimensionExtractor):
    """Extract behavioral patterns from interaction sequences."""

    def __init__(self):
        super().__init__(DimensionType.BEHAVIORAL)

    async def extract(self, event: InteractionEvent, current_profile: Optional[UserProfile]) -> Optional[Dict[str, Any]]:
        """Extract behavioral patterns."""
        patterns = {
            "time_of_day": event.timestamp.hour if event.timestamp else None,
            "event_type": event.event_type.value,
            "source": event.source,
            "interaction_length": len(event.content) if event.content else 0
        }

        # Check for question-asking behavior
        if event.content and "?" in event.content:
            patterns["is_question"] = True
        else:
            patterns["is_question"] = False

        # Check for task-oriented behavior
        task_keywords = ["help", "how to", "need to", "want to", "can you"]
        if event.content and any(kw in event.content.lower() for kw in task_keywords):
            patterns["is_task_oriented"] = True
        else:
            patterns["is_task_oriented"] = False

        return patterns


class CommunicationStyleExtractor(DimensionExtractor):
    """Extract communication style patterns."""

    def __init__(self):
        super().__init__(DimensionType.CONTEXTUAL)

    async def extract(self, event: InteractionEvent, current_profile: Optional[UserProfile]) -> Optional[Dict[str, Any]]:
        """Extract communication style features."""
        if not event.content:
            return None

        content = event.content
        features = {}

        # Formal vs casual
        formal_indicators = ["please", "would you", "could you", "thank you"]
        casual_indicators = ["hey", "yo", "sup", "lol", "haha"]

        formal_count = sum(1 for indicator in formal_indicators if indicator in content.lower())
        casual_count = sum(1 for indicator in casual_indicators if indicator in content.lower())

        if formal_count > casual_count:
            features["style"] = "formal"
        elif casual_count > formal_count:
            features["style"] = "casual"
        else:
            features["style"] = "neutral"

        # Conciseness
        word_count = len(content.split())
        if word_count < 10:
            features["brevity"] = "very_concise"
        elif word_count < 20:
            features["brevity"] = "concise"
        elif word_count < 50:
            features["brevity"] = "moderate"
        else:
            features["brevity"] = "verbose"

        return features


# Registry of extractors
EXTRACTOR_REGISTRY: Dict[DimensionType, DimensionExtractor] = {
    DimensionType.FACTUAL: InterestExtractor(),
    DimensionType.PREFERENCE: PreferenceExtractor(),
    DimensionType.BEHAVIORAL: BehaviorPatternExtractor(),
    DimensionType.CONTEXTUAL: CommunicationStyleExtractor(),
}


def get_extractor(dimension_type: DimensionType) -> Optional[DimensionExtractor]:
    """Get extractor for a dimension type.

    Args:
        dimension_type: Type of dimension

    Returns:
        Extractor instance or None if not found
    """
    return EXTRACTOR_REGISTRY.get(dimension_type)


class UpdateRule:
    """Rules for updating dimension values."""

    @staticmethod
    def exponential_moving_average(
        current_value: Any,
        new_value: Any,
        alpha: float = 0.3
    ) -> Any:
        """Apply exponential moving average for smooth updates.

        Args:
            current_value: Current dimension value
            new_value: New value to incorporate
            alpha: Smoothing factor (0-1, lower = more smoothing)

        Returns:
            Updated value
        """
        if isinstance(current_value, list) and isinstance(new_value, list):
            # For lists, merge with deduplication
            merged = list(set(current_value + new_value))
            return merged

        if isinstance(current_value, dict) and isinstance(new_value, dict):
            # For dicts, merge with new values taking precedence
            return {**current_value, **new_value}

        if isinstance(current_value, (int, float)) and isinstance(new_value, (int, float)):
            # For numbers, apply EMA
            return alpha * new_value + (1 - alpha) * current_value

        # For other types, replace if new value exists
        return new_value if new_value else current_value

    @staticmethod
    def confidence_decay(
        current_confidence: float,
        age_hours: float,
        half_life: float = 168.0  # 7 days
    ) -> float:
        """Decay confidence based on age.

        Args:
            current_confidence: Current confidence level
            age_hours: Age of the value in hours
            half_life: Half-life for decay

        Returns:
            Decayed confidence
        """
        import math
        decay = math.exp(- (math.log(2) / half_life) * age_hours)
        return current_confidence * decay

    @staticmethod
    def boost_confidence(
        current_confidence: float,
        boost_factor: float = 1.2,
        max_confidence: float = 1.0
    ) -> float:
        """Boost confidence for repeated observations.

        Args:
            current_confidence: Current confidence
            boost_factor: Multiplier for boost
            max_confidence: Maximum confidence cap

        Returns:
            Boosted confidence
        """
        return min(current_confidence * boost_factor, max_confidence)
