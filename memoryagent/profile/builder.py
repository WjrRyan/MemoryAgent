"""Profile builder - constructs user profiles from event streams."""

import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from collections import defaultdict

from memoryagent.models.profile import (
    UserProfile, IdentityDimension, BehavioralDimension,
    DimensionType, ConfidenceLevel
)
from memoryagent.models.events import InteractionEvent
from memoryagent.profile.dimensions import (
    get_extractor, EXTRACTOR_REGISTRY, UpdateRule
)


class ProfileBuilder:
    """Builds and updates user profiles from interaction events.

    Pipeline:
    1. Extract features from events
    2. Recognize patterns across features
    3. Synthesize into profile dimensions
    4. Validate profile consistency
    5. Apply incremental updates
    """

    def __init__(self):
        """Initialize profile builder."""
        self.extractors = EXTRACTOR_REGISTRY
        self.update_rules = UpdateRule()

    async def extract_features(
        self,
        events: List[InteractionEvent]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Extract features from a batch of events.

        Args:
            events: List of interaction events to analyze

        Returns:
            Dictionary mapping dimension types to extracted features
        """
        features_by_dimension = defaultdict(list)

        for event in events:
            # Try each extractor
            for dimension_type, extractor in self.extractors.items():
                try:
                    features = await extractor.extract(event, None)
                    if features:
                        features_by_dimension[dimension_type.value].append({
                            **features,
                            "event_id": event.id,
                            "timestamp": event.timestamp.isoformat() if event.timestamp else None
                        })
                except Exception as e:
                    print(f"Error extracting features for {dimension_type}: {e}")

        return dict(features_by_dimension)

    async def recognize_patterns(
        self,
        features: Dict[str, List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """Recognize patterns across extracted features.

        Args:
            features: Extracted features by dimension type

        Returns:
            List of recognized patterns
        """
        patterns = []

        # Pattern: Repeated interests
        if "factual" in features:
            interest_features = [f for f in features["factual"] if "interests" in f]
            interest_counts = defaultdict(int)

            for feature in interest_features:
                for interest in feature.get("interests", []):
                    interest_counts[interest] += 1

            # Strong pattern: interest mentioned 3+ times
            for interest, count in interest_counts.items():
                if count >= 3:
                    patterns.append({
                        "type": "repeated_interest",
                        "value": interest,
                        "confidence": min(count / 5.0, 1.0),
                        "evidence_count": count
                    })

        # Pattern: Consistent communication style
        if "contextual" in features:
            style_features = [f.get("style") for f in features["contextual"] if "style" in f]
            if style_features:
                most_common = max(set(style_features), key=style_features.count)
                if style_features.count(most_common) >= len(style_features) * 0.7:
                    patterns.append({
                        "type": "communication_style",
                        "value": most_common,
                        "confidence": style_features.count(most_common) / len(style_features)
                    })

        # Pattern: Temporal patterns (time of day preferences)
        for dimension_type, feature_list in features.items():
            time_features = [f for f in feature_list if "time_of_day" in f]
            if len(time_features) >= 5:
                hours = [f["time_of_day"] for f in time_features if f["time_of_day"] is not None]
                if hours:
                    avg_hour = sum(hours) / len(hours)
                    if 6 <= avg_hour < 12:
                        period = "morning"
                    elif 12 <= avg_hour < 18:
                        period = "afternoon"
                    elif 18 <= avg_hour < 24:
                        period = "evening"
                    else:
                        period = "night"

                    patterns.append({
                        "type": "temporal_pattern",
                        "value": period,
                        "confidence": min(len(hours) / 20.0, 1.0),
                        "avg_hour": avg_hour
                    })

        # Pattern: Task-oriented vs exploratory
        if "behavioral" in features:
            task_count = sum(1 for f in features["behavioral"] if f.get("is_task_oriented"))
            question_count = sum(1 for f in features["behavioral"] if f.get("is_question"))

            if task_count + question_count > 0:
                if task_count / (task_count + question_count) > 0.7:
                    patterns.append({
                        "type": "interaction_style",
                        "value": "task_oriented",
                        "confidence": task_count / (task_count + question_count)
                    })
                elif question_count / (task_count + question_count) > 0.7:
                    patterns.append({
                        "type": "interaction_style",
                        "value": "exploratory",
                        "confidence": question_count / (task_count + question_count)
                    })

        return patterns

    async def synthesize(
        self,
        user_id: str,
        patterns: List[Dict[str, Any]],
        existing_profile: Optional[UserProfile] = None
    ) -> UserProfile:
        """Synthesize patterns into a user profile.

        Args:
            user_id: User identifier
            patterns: Recognized patterns
            existing_profile: Optional existing profile to update

        Returns:
            Synthesized user profile
        """
        if existing_profile:
            profile = existing_profile
        else:
            profile = UserProfile(
                user_id=user_id,
                identity_dimensions=[],
                behavioral_dimensions=[],
                version=1,
                created_at=datetime.utcnow()
            )

        # Process each pattern into dimensions
        for pattern in patterns:
            dimension = await self._pattern_to_dimension(pattern, user_id)

            if dimension:
                # Check if dimension already exists
                existing = self._find_dimension(profile, dimension.name, dimension.dimension_type)

                if existing:
                    # Update existing dimension
                    await self._update_dimension(existing, dimension)
                else:
                    # Add new dimension
                    if isinstance(dimension, IdentityDimension):
                        profile.identity_dimensions.append(dimension)
                    else:
                        profile.behavioral_dimensions.append(dimension)

        profile.last_updated = datetime.utcnow()

        return profile

    async def validate(self, profile: UserProfile) -> List[str]:
        """Validate profile for consistency and completeness.

        Args:
            profile: Profile to validate

        Returns:
            List of validation warnings (empty if valid)
        """
        warnings = []

        # Check for conflicting dimensions
        dimension_names = {}
        for dim in profile.identity_dimensions + profile.behavioral_dimensions:
            if dim.name in dimension_names:
                if dimension_names[dim.name] != dim.dimension_type:
                    warnings.append(f"Conflicting dimension types for '{dim.name}'")
            else:
                dimension_names[dim.name] = dim.dimension_type

        # Check confidence levels
        for dim in profile.identity_dimensions + profile.behavioral_dimensions:
            if dim.confidence == ConfidenceLevel.UNKNOWN:
                warnings.append(f"Dimension '{dim.name}' has unknown confidence")

        # Check for stale data (no updates in 30 days)
        if profile.last_updated:
            age_days = (datetime.utcnow() - profile.last_updated).days
            if age_days > 30:
                warnings.append(f"Profile is {age_days} days old, consider refresh")

        # Check for minimum dimension coverage
        if len(profile.identity_dimensions) < 2:
            warnings.append("Profile has limited identity dimensions")

        return warnings

    async def apply_event(
        self,
        profile: UserProfile,
        event: InteractionEvent
    ) -> UserProfile:
        """Apply a single event to update profile incrementally.

        Args:
            profile: Current user profile
            event: Event to apply

        Returns:
            Updated profile
        """
        # Extract features from this event
        for dimension_type, extractor in self.extractors.items():
            try:
                features = await extractor.extract(event, profile)
                if features:
                    # Update or create dimension
                    dimension = await self._features_to_dimension(
                        features,
                        dimension_type,
                        event.user_id
                    )

                    if dimension:
                        existing = self._find_dimension(profile, dimension.name, dimension.dimension_type)

                        if existing:
                            await self._update_dimension(existing, dimension, boost=True)
                        else:
                            if isinstance(dimension, IdentityDimension):
                                profile.identity_dimensions.append(dimension)
                            else:
                                profile.behavioral_dimensions.append(dimension)

            except Exception as e:
                print(f"Error applying event to profile: {e}")

        profile.last_updated = datetime.utcnow()
        profile.interaction_count += 1

        return profile

    async def _pattern_to_dimension(
        self,
        pattern: Dict[str, Any],
        user_id: str
    ) -> Optional[IdentityDimension | BehavioralDimension]:
        """Convert a pattern to a profile dimension."""
        pattern_type = pattern.get("type")
        value = pattern.get("value")
        confidence = pattern.get("confidence", 0.5)

        if pattern_type == "repeated_interest":
            return IdentityDimension(
                name=f"interest_{value}",
                dimension_type=DimensionType.FACTUAL,
                current_value=[value],
                confidence=ConfidenceLevel.HIGH if confidence > 0.7 else ConfidenceLevel.MEDIUM,
                source="pattern_recognition",
                last_updated=datetime.utcnow()
            )

        elif pattern_type == "communication_style":
            return BehavioralDimension(
                name="communication_style",
                dimension_type=DimensionType.CONTEXTUAL,
                current_value=value,
                confidence=ConfidenceLevel.HIGH if confidence > 0.7 else ConfidenceLevel.MEDIUM,
                source="pattern_recognition",
                last_updated=datetime.utcnow()
            )

        elif pattern_type == "temporal_pattern":
            return BehavioralDimension(
                name="active_period",
                dimension_type=DimensionType.TEMPORAL,
                current_value=value,
                confidence=ConfidenceLevel.MEDIUM,
                source="pattern_recognition",
                last_updated=datetime.utcnow()
            )

        elif pattern_type == "interaction_style":
            return BehavioralDimension(
                name="interaction_style",
                dimension_type=DimensionType.BEHAVIORAL,
                current_value=value,
                confidence=ConfidenceLevel.MEDIUM,
                source="pattern_recognition",
                last_updated=datetime.utcnow()
            )

        return None

    async def _features_to_dimension(
        self,
        features: Dict[str, Any],
        dimension_type: DimensionType,
        user_id: str
    ) -> Optional[IdentityDimension | BehavioralDimension]:
        """Convert extracted features to a dimension."""
        if "interests" in features:
            return IdentityDimension(
                name="interests",
                dimension_type=DimensionType.FACTUAL,
                current_value=features["interests"],
                confidence=ConfidenceLevel.MEDIUM,
                source=features.get("source", "extracted"),
                last_updated=datetime.utcnow()
            )

        if "preferences" in features:
            return IdentityDimension(
                name="preferences",
                dimension_type=DimensionType.PREFERENCE,
                current_value=features["preferences"],
                confidence=ConfidenceLevel.MEDIUM,
                source=features.get("source", "extracted"),
                last_updated=datetime.utcnow()
            )

        if "style" in features:
            return BehavioralDimension(
                name="communication_style",
                dimension_type=DimensionType.CONTEXTUAL,
                current_value=features["style"],
                confidence=ConfidenceLevel.LOW,
                source="extracted",
                last_updated=datetime.utcnow()
            )

        return None

    def _find_dimension(
        self,
        profile: UserProfile,
        name: str,
        dimension_type: DimensionType
    ) -> Optional[IdentityDimension | BehavioralDimension]:
        """Find an existing dimension by name and type."""
        for dim in profile.identity_dimensions + profile.behavioral_dimensions:
            if dim.name == name and dim.dimension_type == dimension_type:
                return dim
        return None

    async def _update_dimension(
        self,
        existing: IdentityDimension | BehavioralDimension,
        new_data: IdentityDimension | BehavioralDimension,
        boost: bool = False
    ) -> None:
        """Update an existing dimension with new data."""
        # Update value using EMA
        existing.current_value = self.update_rules.exponential_moving_average(
            existing.current_value,
            new_data.current_value,
            alpha=0.3
        )

        # Update confidence
        if boost:
            existing.confidence = ConfidenceLevel(
                min(existing.confidence.value * 1.1, 1.0)
            )
        else:
            # Decay old confidence, blend with new
            existing.confidence = ConfidenceLevel(
                (existing.confidence.value + new_data.confidence.value) / 2
            )

        existing.last_updated = datetime.utcnow()
        existing.source = new_data.source or existing.source
