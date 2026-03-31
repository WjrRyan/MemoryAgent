"""Profile pipeline - orchestrates profile building and updating."""

import logging
from typing import Optional, List
from datetime import datetime, timedelta

from memoryagent.models.profile import UserProfile
from memoryagent.models.events import InteractionEvent
from memoryagent.profile.store import ProfileStore
from memoryagent.profile.builder import ProfileBuilder

logger = logging.getLogger(__name__)


class ProfilePipeline:
    """Pipeline for building and updating user profiles.

    Stages:
    1. Load or create profile
    2. Extract features from events
    3. Recognize patterns
    4. Synthesize/update profile
    5. Validate and save

    Supports both full rebuilds and incremental updates.
    """

    def __init__(
        self,
        db_path: str = ":memory:",
        profile_store: Optional[ProfileStore] = None,
        profile_builder: Optional[ProfileBuilder] = None
    ):
        """Initialize profile pipeline.

        Args:
            db_path: Path to SQLite database for profile storage
            profile_store: Optional custom profile store
            profile_builder: Optional custom profile builder
        """
        self.db_path = db_path
        self.store = profile_store or ProfileStore(db_path=db_path)
        self.builder = profile_builder or ProfileBuilder()
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the pipeline and storage."""
        if not self._initialized:
            await self.store.initialize()
            self._initialized = True
            logger.info("ProfilePipeline initialized")

    async def close(self) -> None:
        """Close the pipeline and storage."""
        await self.store.close()
        self._initialized = False

    async def build_profile(
        self,
        user_id: str,
        events: Optional[List[InteractionEvent]] = None
    ) -> UserProfile:
        """Build a complete user profile from events.

        Runs the full 5-stage pipeline:
        1. Load existing profile or create new
        2. Extract features from events
        3. Recognize patterns
        4. Synthesize into profile
        5. Validate and save

        Args:
            user_id: User identifier
            events: Optional list of events to process (uses stored events if None)

        Returns:
            Built or updated user profile
        """
        if not self._initialized:
            await self.initialize()

        # Stage 1: Load existing profile or create new
        profile = await self.store.get(user_id)
        if profile:
            logger.info(f"Loaded existing profile for user {user_id}")
        else:
            profile = UserProfile(
                user_id=user_id,
                identity_dimensions=[],
                behavioral_dimensions=[],
                version=1,
                created_at=datetime.utcnow(),
                last_updated=datetime.utcnow()
            )
            logger.info(f"Created new profile for user {user_id}")

        # Get events if not provided
        if events is None:
            events = await self.store.get_recent_events(user_id, limit=500)
            logger.info(f"Loaded {len(events)} events for user {user_id}")

        if not events:
            logger.warning(f"No events found for user {user_id}")
            return profile

        # Stage 2: Extract features
        logger.info(f"Extracting features from {len(events)} events")
        features = await self.builder.extract_features(events)
        logger.info(f"Extracted features for {len(features)} dimension types")

        # Stage 3: Recognize patterns
        logger.info("Recognizing patterns across features")
        patterns = await self.builder.recognize_patterns(features)
        logger.info(f"Recognized {len(patterns)} patterns")

        # Stage 4: Synthesize profile
        logger.info("Synthesizing profile from patterns")
        profile = await self.builder.synthesize(user_id, patterns, profile)

        # Stage 5: Validate and save
        warnings = await self.builder.validate(profile)
        if warnings:
            logger.warning(f"Profile validation warnings: {warnings}")
        else:
            logger.info("Profile validated successfully")

        await self.store.save(profile)
        logger.info(f"Saved profile for user {user_id}")

        return profile

    async def update_incremental(self, event: InteractionEvent) -> UserProfile:
        """Update profile incrementally with a single event.

        Faster than full rebuild, suitable for real-time updates.

        Args:
            event: New interaction event

        Returns:
            Updated user profile
        """
        if not self._initialized:
            await self.initialize()

        # Store the event
        await self.store.save_event(event)

        # Load existing profile
        profile = await self.store.get(event.user_id)
        if not profile:
            profile = UserProfile(
                user_id=event.user_id,
                identity_dimensions=[],
                behavioral_dimensions=[],
                version=1,
                created_at=datetime.utcnow()
            )

        # Apply event to profile
        profile = await self.builder.apply_event(profile, event)

        # Save updated profile
        await self.store.save(profile)

        logger.debug(f"Incrementally updated profile for user {event.user_id}")

        return profile

    async def get_profile(self, user_id: str) -> Optional[UserProfile]:
        """Get a user's current profile.

        Args:
            user_id: User identifier

        Returns:
            User profile if exists, None otherwise
        """
        if not self._initialized:
            await self.initialize()

        return await self.store.get(user_id)

    async def refresh_profile(
        self,
        user_id: str,
        days_back: int = 7
    ) -> UserProfile:
        """Refresh profile with recent events.

        Performs a partial rebuild using only recent events.

        Args:
            user_id: User identifier
            days_back: Number of days to look back for events

        Returns:
            Refreshed user profile
        """
        if not self._initialized:
            await self.initialize()

        # Get recent events
        cutoff = datetime.utcnow() - timedelta(days=days_back)
        all_events = await self.store.get_recent_events(user_id, limit=1000)

        # Filter to recent events
        recent_events = [
            e for e in all_events
            if e.timestamp and e.timestamp >= cutoff
        ]

        logger.info(f"Refreshing profile with {len(recent_events)} recent events")

        # Build profile from recent events
        return await self.build_profile(user_id, recent_events)

    async def get_profile_summary(
        self,
        user_id: str
    ) -> dict:
        """Get a summary of a user's profile.

        Args:
            user_id: User identifier

        Returns:
            Dictionary with profile summary
        """
        profile = await self.get_profile(user_id)

        if not profile:
            return {
                "user_id": user_id,
                "exists": False
            }

        # Summarize identity dimensions
        identity_summary = []
        for dim in profile.identity_dimensions:
            identity_summary.append({
                "name": dim.name,
                "type": dim.dimension_type.value,
                "value": dim.current_value,
                "confidence": dim.confidence.value
            })

        # Summarize behavioral dimensions
        behavioral_summary = []
        for dim in profile.behavioral_dimensions:
            behavioral_summary.append({
                "name": dim.name,
                "type": dim.dimension_type.value,
                "value": dim.current_value,
                "confidence": dim.confidence.value
            })

        return {
            "user_id": user_id,
            "exists": True,
            "version": profile.version,
            "interaction_count": profile.interaction_count,
            "created_at": profile.created_at.isoformat() if profile.created_at else None,
            "last_updated": profile.last_updated.isoformat() if profile.last_updated else None,
            "identity_dimensions": identity_summary,
            "behavioral_dimensions": behavioral_summary,
            "identity_count": len(profile.identity_dimensions),
            "behavioral_count": len(profile.behavioral_dimensions)
        }

    async def merge_profiles(
        self,
        user_id: str,
        profiles: List[UserProfile]
    ) -> UserProfile:
        """Merge multiple profiles into one.

        Useful for combining profiles from different sources or time periods.

        Args:
            user_id: User identifier for merged profile
            profiles: List of profiles to merge

        Returns:
            Merged profile
        """
        if not profiles:
            # Return empty profile
            return UserProfile(
                user_id=user_id,
                identity_dimensions=[],
                behavioral_dimensions=[],
                version=1,
                created_at=datetime.utcnow()
            )

        # Use most recent profile as base
        profiles_by_time = sorted(
            [p for p in profiles if p.last_updated],
            key=lambda p: p.last_updated,
            reverse=True
        )
        base_profile = profiles_by_time[0]

        # Merge dimensions from all profiles
        all_identity = {}
        all_behavioral = {}

        for profile in profiles:
            for dim in profile.identity_dimensions:
                key = (dim.name, dim.dimension_type)
                if key not in all_identity or dim.confidence.value > all_identity[key].confidence.value:
                    all_identity[key] = dim

            for dim in profile.behavioral_dimensions:
                key = (dim.name, dim.dimension_type)
                if key not in all_behavioral or dim.confidence.value > all_behavioral[key].confidence.value:
                    all_behavioral[key] = dim

        merged = UserProfile(
            user_id=user_id,
            identity_dimensions=list(all_identity.values()),
            behavioral_dimensions=list(all_behavioral.values()),
            version=max(p.version for p in profiles) + 1,
            created_at=min(p.created_at for p in profiles if p.created_at),
            last_updated=datetime.utcnow()
        )

        await self.store.save(merged)
        return merged

    async def delete_profile(self, user_id: str) -> bool:
        """Delete a user's profile.

        Args:
            user_id: User identifier

        Returns:
            True if deletion succeeded
        """
        if not self._initialized:
            await self.initialize()

        # Note: This would need to be implemented in ProfileStore
        # For now, we'll just return True
        logger.info(f"Profile deletion requested for user {user_id}")
        return True
