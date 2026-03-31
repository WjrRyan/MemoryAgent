"""Decay engine for time-based memory importance calculation."""

import math
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

from memoryagent.models.memory import MemoryRecord, MemoryType
from memoryagent.models.profile import DimensionType


class DecayEngine:
    """Computes time-based decay for memory importance scoring.

    Different types of memories decay at different rates based on
    their dimension type and content characteristics.

    Configurable half-lives per dimension:
    - Factual: Slow decay (long half-life)
    - Emotional: Medium decay
    - Preference: Slow decay
    - Behavioral: Fast decay initially, then slows
    - Contextual: Very fast decay
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize decay engine with configurable half-lives.

        Args:
            config: Optional configuration with custom half-lives
        """
        # Default half-lives in hours for each dimension type
        self.default_half_lives = {
            DimensionType.FACTUAL: 720.0,      # 30 days
            DimensionType.EMOTIONAL: 168.0,    # 7 days
            DimensionType.PREFERENCE: 1440.0,  # 60 days
            DimensionType.BEHAVIORAL: 24.0,    # 1 day
            DimensionType.CONTEXTUAL: 1.0,     # 1 hour
            DimensionType.SEMANTIC: 336.0,     # 14 days
            DimensionType.TEMPORAL: 0.5,       # 30 minutes
        }

        # Override with custom config if provided
        if config and "half_lives" in config:
            self.default_half_lives.update(config["half_lives"])

        # Cache for computed decay values
        self._cache: Dict[str, float] = {}
        self._cache_ttl = 300  # 5 minutes
        self._cache_timestamps: Dict[str, datetime] = {}

    async def compute_decay(
        self,
        record: MemoryRecord,
        dimension_type: Optional[DimensionType] = None,
        current_time: Optional[datetime] = None
    ) -> float:
        """Compute decay factor for a memory record.

        Args:
            record: Memory record to compute decay for
            dimension_type: Optional dimension type (uses metadata if not provided)
            current_time: Current time (defaults to UTC now)

        Returns:
            Decay factor between 0.0 and 1.0 (1.0 = no decay, 0.0 = fully decayed)
        """
        if not record.timestamp:
            return 1.0

        # Check cache
        cache_key = f"{record.id}_{dimension_type}"
        if cache_key in self._cache:
            cache_time = self._cache_timestamps.get(cache_key)
            if cache_time and (datetime.utcnow() - cache_time).total_seconds() < self._cache_ttl:
                return self._cache[cache_key]

        # Determine dimension type
        if dimension_type is None and record.metadata:
            dim_type_str = record.metadata.get("dimension_type")
            if dim_type_str:
                try:
                    dimension_type = DimensionType(dim_type_str)
                except ValueError:
                    pass

        # Default to semantic if no type found
        if dimension_type is None:
            dimension_type = DimensionType.SEMANTIC

        # Calculate age
        if current_time is None:
            current_time = datetime.utcnow()

        age_hours = (current_time - record.timestamp).total_seconds() / 3600

        # Get half-life for this dimension type
        half_life = self.default_half_lives.get(dimension_type, 168.0)

        # Compute exponential decay: e^(-lambda * t)
        decay_factor = self._exponential_decay(age_hours, half_life)

        # Apply importance boost (important memories decay slower)
        if record.importance_score:
            # Reduce effective age by importance score
            effective_age = age_hours * (1.0 - record.importance_score * 0.5)
            decay_factor = self._exponential_decay(effective_age, half_life)

        # Cache result
        self._cache[cache_key] = decay_factor
        self._cache_timestamps[cache_key] = datetime.utcnow()

        return decay_factor

    async def compute_decay_for_search(
        self,
        record: MemoryRecord,
        query_time: Optional[datetime] = None
    ) -> float:
        """Compute decay factor optimized for search relevance.

        Uses a simpler model focused on recency for search ranking.

        Args:
            record: Memory record
            query_time: Time of query (defaults to now)

        Returns:
            Decay factor between 0.0 and 1.0
        """
        if not record.timestamp:
            return 1.0

        if query_time is None:
            query_time = datetime.utcnow()

        age_hours = (query_time - record.timestamp).total_seconds() / 3600

        # Use a standard 24-hour half-life for search
        return self._exponential_decay(age_hours, 24.0)

    async def batch_compute_decay(
        self,
        records: list[MemoryRecord],
        dimension_type: Optional[DimensionType] = None
    ) -> Dict[str, float]:
        """Compute decay factors for multiple records efficiently.

        Args:
            records: List of memory records
            dimension_type: Dimension type to use for all records

        Returns:
            Dictionary mapping record IDs to decay factors
        """
        results = {}
        for record in records:
            decay = await self.compute_decay(record, dimension_type)
            results[record.id] = decay
        return results

    def set_half_life(self, dimension_type: DimensionType, hours: float) -> None:
        """Set custom half-life for a dimension type.

        Args:
            dimension_type: Dimension type to configure
            hours: Half-life in hours
        """
        self.default_half_lives[dimension_type] = hours
        # Clear cache to use new values
        self._cache.clear()
        self._cache_timestamps.clear()

    def get_half_life(self, dimension_type: DimensionType) -> float:
        """Get half-life for a dimension type.

        Args:
            dimension_type: Dimension type

        Returns:
            Half-life in hours
        """
        return self.default_half_lives.get(dimension_type, 168.0)

    def clear_cache(self) -> None:
        """Clear decay computation cache."""
        self._cache.clear()
        self._cache_timestamps.clear()

    def _exponential_decay(self, age_hours: float, half_life: float) -> float:
        """Calculate exponential decay factor.

        Args:
            age_hours: Age in hours
            half_life: Half-life in hours

        Returns:
            Decay factor between 0.0 and 1.0
        """
        if half_life <= 0:
            return 0.0

        # e^(-lambda * t) where lambda = ln(2) / half_life
        lambda_decay = math.log(2) / half_life
        decay = math.exp(-lambda_decay * age_hours)

        return max(min(decay, 1.0), 0.0)


class DecayCurve:
    """Pre-computed decay curve for efficient lookups."""

    def __init__(self, half_life: float, max_hours: float = 720.0, resolution: int = 1000):
        """Initialize decay curve.

        Args:
            half_life: Half-life in hours
            max_hours: Maximum age to pre-compute (default: 720 hours = 30 days)
            resolution: Number of points in the curve
        """
        self.half_life = half_life
        self.max_hours = max_hours
        self.resolution = resolution
        self._curve = self._precompute_curve()

    def _precompute_curve(self) -> list[float]:
        """Pre-compute decay values."""
        curve = []
        lambda_decay = math.log(2) / self.half_life

        for i in range(self.resolution + 1):
            age = (i / self.resolution) * self.max_hours
            decay = math.exp(-lambda_decay * age)
            curve.append(decay)

        return curve

    def get_decay(self, age_hours: float) -> float:
        """Get decay factor for a given age using linear interpolation.

        Args:
            age_hours: Age in hours

        Returns:
            Decay factor
        """
        if age_hours >= self.max_hours:
            return self._curve[-1]
        if age_hours <= 0:
            return 1.0

        # Linear interpolation
        index = (age_hours / self.max_hours) * self.resolution
        lower = int(index)
        upper = min(lower + 1, self.resolution)

        if lower == upper:
            return self._curve[lower]

        # Interpolate
        fraction = index - lower
        return self._curve[lower] * (1 - fraction) + self._curve[upper] * fraction

    def get_time_for_decay(self, target_decay: float) -> float:
        """Get age in hours for a target decay factor (inverse function).

        Args:
            target_decay: Desired decay factor (0-1)

        Returns:
            Age in hours that achieves this decay
        """
        if target_decay >= 1.0:
            return 0.0
        if target_decay <= 0.0:
            return self.max_hours

        # Binary search for the age
        low, high = 0.0, self.max_hours

        for _ in range(20):  # 20 iterations is plenty for precision
            mid = (low + high) / 2
            decay = self.get_decay(mid)

            if decay > target_decay:
                low = mid
            else:
                high = mid

        return (low + high) / 2
