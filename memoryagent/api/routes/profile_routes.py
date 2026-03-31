"""User profile routes."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from memoryagent.api.dependencies import get_profile_pipeline
from memoryagent.models.api import ProfileResponse, ProfileUpdateRequest
from memoryagent.profile.pipeline import ProfilePipeline

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("/{user_id}", response_model=ProfileResponse)
async def get_profile(
    user_id: str,
    profile_pipeline: ProfilePipeline = Depends(get_profile_pipeline),
):
    """Get user profile."""
    try:
        profile = await profile_pipeline.get_or_create_profile(user_id)
        return ProfileResponse(**profile.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{user_id}", response_model=ProfileResponse)
async def update_profile(
    user_id: str,
    request: ProfileUpdateRequest,
    profile_pipeline: ProfilePipeline = Depends(get_profile_pipeline),
):
    """Update user profile."""
    try:
        profile = await profile_pipeline.get_or_create_profile(user_id)

        # Update fields
        if request.name is not None:
            profile.name = request.name
        if request.timezone is not None:
            profile.timezone = request.timezone
        if request.locale is not None:
            profile.locale = request.locale
        if request.technical_skills is not None:
            profile.technical_skills = request.technical_skills
        if request.behavioral is not None:
            from memoryagent.models.profile import BehavioralProfile

            profile.behavioral = BehavioralProfile(**request.behavioral)
        if request.cognitive is not None:
            from memoryagent.models.profile import CognitiveProfile

            profile.cognitive = CognitiveProfile(**request.cognitive)
        if request.metadata is not None:
            profile.metadata = {**profile.metadata, **request.metadata}

        # Save updated profile
        await profile_pipeline.store.save(profile)

        return ProfileResponse(**profile.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
