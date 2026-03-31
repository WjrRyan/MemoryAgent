"""Profile system - user modeling and preference tracking.

This module implements user profile management with:
- Feature extraction from interaction events
- Pattern recognition across events
- Profile synthesis and validation
- Incremental profile updates
- Persistent storage
"""

from memoryagent.profile.store import ProfileStore
from memoryagent.profile.builder import ProfileBuilder
from memoryagent.profile.pipeline import ProfilePipeline
from memoryagent.profile.dimensions import (
    SignalType,
    DimensionExtractor,
    InterestExtractor,
    PreferenceExtractor,
    BehaviorPatternExtractor,
    CommunicationStyleExtractor,
    UpdateRule,
    get_extractor
)

__all__ = [
    # Core
    "ProfilePipeline",
    "ProfileBuilder",
    "ProfileStore",

    # Dimensions
    "SignalType",
    "DimensionExtractor",
    "InterestExtractor",
    "PreferenceExtractor",
    "BehaviorPatternExtractor",
    "CommunicationStyleExtractor",
    "UpdateRule",
    "get_extractor",
]
