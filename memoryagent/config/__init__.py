"""Configuration module for MemoryAgent."""

from memoryagent.config.settings import Settings, get_settings
from memoryagent.config.defaults import (
    ProfileDimension,
    EventType,
    MemoryType,
    MemoryLayer,
    DecayRates,
    RelevanceWeights,
    MemoryCapacities,
    TimeConstants,
    Defaults,
)

__all__ = [
    "Settings",
    "get_settings",
    "ProfileDimension",
    "EventType",
    "MemoryType",
    "MemoryLayer",
    "DecayRates",
    "RelevanceWeights",
    "MemoryCapacities",
    "TimeConstants",
    "Defaults",
]

# Export for backwards compatibility
MemoryLayerEnum = MemoryLayer
MemoryTypeEnum = MemoryType
