from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = Field(
        ..., description="PostgreSQL connection URL (asyncpg)"
    )
    # Redis
    REDIS_URL: str = Field(
        ..., description="Redis connection URL"
    )
    # Qdrant
    QDRANT_URL: str = Field(
        ..., description="Qdrant HTTP URL"
    )
    QDRANT_API_KEY: Optional[str] = Field(
        default=None, description="Qdrant API key (if cluster requires auth)"
    )
    # Temporal
    TEMPORAL_HOST: str = Field(
        ..., description="Temporal frontend host:port"
    )
    TEMPORAL_TASK_QUEUE: str = Field(
        default="ingestion-tasks",
        description="Temporal task queue for ingestion workflows",
    )
    # Security
    JWT_SECRET: str = Field(
        ..., min_length=32,
        description="Secret key for JWT (min 32 characters for HMAC-SHA256)",
    )
    JWT_ALGORITHM: str = Field(default="HS256", description="JWT signing algorithm")
    JWT_EXPIRY_MINUTES: int = Field(default=60, description="Access token expiry in minutes")
    # Admin bootstrap credentials (read once at startup; password is bcrypt hashed)
    ADMIN_USERNAME: str = Field(default="admin", description="Bootstrap admin username")
    ADMIN_PASSWORD_HASH: Optional[str] = Field(
        default=None,
        description="Bcrypt hash of the bootstrap admin password. "
        "Generate with `python backend/tools/create_admin.py`.",
    )
    # CORS — comma-separated list of allowed origins
    CORS_ORIGINS: str = Field(
        default="http://localhost:3000",
        description="Comma-separated list of allowed CORS origins",
    )
    # File upload
    MAX_UPLOAD_SIZE: int = Field(
        default=50 * 1024 * 1024,  # 50 MB
        description="Maximum upload file size in bytes",
    )
    ALLOWED_EXTENSIONS: set = {
        "pdf",
        "docx",
        "txt",
    }
    # Generation/LLM settings
    GENERATION_MODEL: str = Field(
        default="ollama/llama2",
        description="LLM model to use for generation (LiteLLM format)"
    )
    GENERATION_API_BASE: Optional[str] = Field(
        default=None,
        description="Base URL for LLM API (if using custom endpoint)"
    )
    GENERATION_API_KEY: Optional[str] = Field(
        default=None,
        description="API key for LLM service"
    )
    GENERATION_TEMPERATURE: float = Field(
        default=0.1,
        description="Temperature for LLM sampling"
    )
    GENERATION_MAX_TOKENS: int = Field(
        default=1000,
        description="Maximum tokens to generate"
    )
    GROUNDING_THRESHOLD: float = Field(
        default=0.7,
        description="Similarity threshold for grounding verification (0-1)"
    )

    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()