"""
UGCForge Configuration

Environment-based configuration using Pydantic Settings.
"""

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "UGCForge"
    app_version: str = "0.1.0"
    debug: bool = False
    secret_key: str = "change-me-in-production"

    # API
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:3000"]

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ugcforge"

    # Redis (for Celery)
    redis_url: str = "redis://localhost:6379/0"

    # Storage (S3-compatible)
    s3_endpoint: Optional[str] = None
    s3_access_key: Optional[str] = None
    s3_secret_key: Optional[str] = None
    s3_bucket: str = "ugcforge"
    s3_region: str = "auto"

    # AI Services
    elevenlabs_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None

    # GPU Compute (Replicate API)
    gpu_provider: str = "replicate"  # replicate, modal, runpod
    modal_token_id: Optional[str] = None
    modal_token_secret: Optional[str] = None
    replicate_api_token: Optional[str] = None

    # Model paths (local)
    models_dir: Path = Path("./models")
    sadtalker_checkpoint_path: Optional[Path] = None
    wav2lip_checkpoint_path: Optional[Path] = None
    gfpgan_model_path: Optional[Path] = None

    # Plugins
    plugins_dir: Path = Path("./plugins")
    plugins_config_path: Optional[Path] = None

    # Worker settings
    worker_concurrency: int = 2
    job_timeout_seconds: int = 600

    @property
    def async_database_url(self) -> str:
        """Ensure async driver is used"""
        if "asyncpg" not in self.database_url:
            return self.database_url.replace("postgresql://", "postgresql+asyncpg://")
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
