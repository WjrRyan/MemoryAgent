"""Profile storage backend."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from memoryagent.config.settings import Settings, get_settings
from memoryagent.models.profile import UserProfile

logger = logging.getLogger(__name__)


class ProfileStore:
    """Storage backend for user profiles."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize profile store."""
        self.settings = settings or get_settings()
        self.profile_dir = self.settings.data_dir / "profiles"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the store."""
        self._initialized = True
        logger.info("ProfileStore initialized")

    async def close(self) -> None:
        """Close the store."""
        self._initialized = False

    def _get_profile_path(self, user_id: str) -> Path:
        """Get file path for user profile."""
        return self.profile_dir / f"{user_id}.json"

    async def load(self, user_id: str) -> Optional[UserProfile]:
        """Load user profile from disk."""
        try:
            path = self._get_profile_path(user_id)
            if not path.exists():
                return None

            with open(path, "r") as f:
                data = json.load(f)

            profile = UserProfile(**data)
            logger.debug(f"Loaded profile for user {user_id}")
            return profile
        except Exception as e:
            logger.error(f"Error loading profile for {user_id}: {e}")
            return None

    async def save(self, profile: UserProfile) -> bool:
        """Save user profile to disk."""
        try:
            path = self._get_profile_path(profile.user_id)
            profile.updated_at = datetime.utcnow()

            with open(path, "w") as f:
                json.dump(profile.model_dump(mode="json"), f, indent=2, default=str)

            logger.debug(f"Saved profile for user {profile.user_id}")
            return True
        except Exception as e:
            logger.error(f"Error saving profile: {e}")
            return False

    async def delete(self, user_id: str) -> bool:
        """Delete user profile."""
        try:
            path = self._get_profile_path(user_id)
            if path.exists():
                path.unlink()
                logger.info(f"Deleted profile for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting profile: {e}")
            return False

    async def list_users(self) -> list[str]:
        """List all user IDs with profiles."""
        try:
            paths = list(self.profile_dir.glob("*.json"))
            return [p.stem for p in paths]
        except Exception as e:
            logger.error(f"Error listing users: {e}")
            return []
