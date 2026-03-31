"""
Configuration settings for MemoryAgent using Pydantic Settings.

All configuration values are loaded from environment variables with appropriate prefixes.
"""

from typing import Any, Literal, Optional
from uuid import UUID
from datetime import datetime

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseConfig(BaseSettings):
    """Database configuration for SQLite and ChromaDB."""

    model_config = SettingsConfigDict(
        env_prefix="DB_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    sqlite_path: str = Field(
        default="data/memoryagent.db",
        description="Path to SQLite database file",
    )

    chroma_persist_dir: str = Field(
        default="data/chroma",
        description="Directory for ChromaDB persistence",
    )

    chroma_collection_name: str = Field(
        default="memories",
        description="Default collection name for ChromaDB",
    )


class MemoryConfig(BaseSettings):
    """Memory system configuration including decay rates and retrieval parameters."""

    model_config = SettingsConfigDict(
        env_prefix="MEMORY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    decay_rate: float = Field(
        default=0.95,
        ge=0.0,
        le=1.0,
        description="Global memory decay rate per day",
    )

    retrieval_top_k: int = Field(
        default=5,
        ge=1,
        le=100,
        description="Number of memories to retrieve in searches",
    )

    retrieval_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum relevance threshold for memory retrieval",
    )

    working_memory_capacity: int = Field(
        default=7,
        ge=1,
        le=20,
        description="Capacity of working memory layer",
    )

    short_term_memory_days: int = Field(
        default=30,
        ge=1,
        description="Duration for short-term memory in days",
    )

    consolidation_enabled: bool = Field(
        default=True,
        description="Enable automatic memory consolidation",
    )

    consolidation_interval_hours: int = Field(
        default=24,
        ge=1,
        description="Interval between consolidation runs in hours",
    )


class LLMConfig(BaseSettings):
    """LLM provider configuration."""

    model_config = SettingsConfigDict(
        env_prefix="LLM_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    default_provider: Literal["openai", "anthropic"] = Field(
        default="openai",
        description="Default LLM provider",
    )

    default_model: str = Field(
        default="gpt-4o",
        description="Default model name",
    )

    embedding_model: str = Field(
        default="text-embedding-3-small",
        description="Embedding model for vectorization",
    )

    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Default sampling temperature",
    )

    max_tokens: int = Field(
        default=2048,
        ge=1,
        description="Default maximum tokens per response",
    )

    openai_api_key: str = Field(
        default="",
        description="OpenAI API key",
    )

    anthropic_api_key: str = Field(
        default="",
        description="Anthropic API key",
    )

    @field_validator("openai_api_key", "anthropic_api_key")
    @classmethod
    def validate_api_key(cls, v: str, info) -> str:
        """Validate that at least one API key is set."""
        # We allow empty strings during config loading, but will check at runtime
        return v


class AnalysisConfig(BaseSettings):
    """Analysis workflow configuration."""

    model_config = SettingsConfigDict(
        env_prefix="ANALYSIS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    human_feedback_enabled: bool = Field(
        default=True,
        description="Enable human-in-the-loop feedback",
    )

    max_sql_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum SQL generation retry attempts",
    )

    session_timeout_minutes: int = Field(
        default=60,
        ge=5,
        description="Analysis session timeout in minutes",
    )

    enable_checkpointing: bool = Field(
        default=True,
        description="Enable LangGraph checkpointing",
    )

    checkpoint_store_path: str = Field(
        default="data/checkpoints",
        description="Path for checkpoint storage",
    )

    profile_update_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Confidence threshold for profile updates",
    )

    signal_extraction_enabled: bool = Field(
        default=True,
        description="Enable automatic signal extraction from events",
    )


class MCPServerConfig(BaseSettings):
    """MCP server configuration."""

    model_config = SettingsConfigDict(
        env_prefix="MCP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    transport: Literal["stdio", "streamable-http", "sse"] = Field(
        default="streamable-http",
        description="MCP transport protocol",
    )

    port: int = Field(
        default=8080,
        ge=1024,
        le=65535,
        description="Port for HTTP-based transports",
    )

    host: str = Field(
        default="0.0.0.0",
        description="Host address for HTTP-based transports",
    )

    max_connections: int = Field(
        default=10,
        ge=1,
        description="Maximum concurrent connections",
    )

    request_timeout_seconds: int = Field(
        default=300,
        ge=30,
        description="Request timeout in seconds",
    )


class APIConfig(BaseSettings):
    """REST API configuration."""

    model_config = SettingsConfigDict(
        env_prefix="API_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    port: int = Field(
        default=8000,
        ge=1024,
        le=65535,
        description="API server port",
    )

    host: str = Field(
        default="0.0.0.0",
        description="API server host address",
    )

    debug: bool = Field(
        default=False,
        description="Enable debug mode",
    )

    reload: bool = Field(
        default=False,
        description="Enable auto-reload during development",
    )

    workers: int = Field(
        default=1,
        ge=1,
        description="Number of worker processes",
    )

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Logging level",
    )

    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins",
    )

    max_request_size_mb: int = Field(
        default=10,
        ge=1,
        description="Maximum request size in megabytes",
    )

    rate_limit_enabled: bool = Field(
        default=False,
        description="Enable rate limiting",
    )

    rate_limit_requests_per_minute: int = Field(
        default=60,
        ge=1,
        description="Rate limit: requests per minute",
    )


class Settings(BaseSettings):
    """Root settings class aggregating all configuration sections."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    mcp_server: MCPServerConfig = Field(default_factory=MCPServerConfig)
    api: APIConfig = Field(default_factory=APIConfig)

    def validate_llm_keys(self) -> list[str]:
        """Validate that required API keys are present."""
        errors = []

        if self.llm.default_provider == "openai" and not self.llm.openai_api_key:
            errors.append("LLM_DEFAULT_PROVIDER is 'openai' but OPENAI_API_KEY is not set")

        if self.llm.default_provider == "anthropic" and not self.llm.anthropic_api_key:
            errors.append("LLM_DEFAULT_PROVIDER is 'anthropic' but ANTHROPIC_API_KEY is not set")

        return errors


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings() -> None:
    """Reset global settings instance (primarily for testing)."""
    global _settings
    _settings = None
