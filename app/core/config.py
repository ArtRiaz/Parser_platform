from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    PROJECT_NAME: str = "Proforma Parser"
    ENVIRONMENT: str = Field(
        default="development",
        pattern="^(development|staging|production)$",
    )
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8080"]

    # Database
    DATABASE_URL: str = Field(..., description="PostgreSQL connection string")
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40
    DB_ECHO: bool = False

    # Redis
    REDIS_URL: str = Field(..., description="Redis connection string")
    REDIS_MAX_CONNECTIONS: int = 50

    # Celery
    CELERY_BROKER_URL: str = Field(..., description="Celery broker URL")
    CELERY_RESULT_BACKEND: str = Field(..., description="Celery result backend")
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # External APIs
    TEUS_SPACE_API_URL: str = Field(..., description="Teus Space API URL")
    TEUS_SPACE_API_KEY: str = Field(..., description="Teus Space API Key")
    TEUS_SPACE_TIMEOUT: int = 30

    YOUCONTROL_API_URL: str = Field(..., description="YouControl API URL")
    YOUCONTROL_API_KEY: str = Field(..., description="YouControl API Key")
    YOUCONTROL_TIMEOUT: int = 30

    # Anthropic Claude
    ANTHROPIC_API_KEY: str = Field(..., description="Anthropic API Key")
    CLAUDE_MODEL: str = "claude-sonnet-4-20250514"
    CLAUDE_MAX_TOKENS: int = 4000
    CLAUDE_TEMPERATURE: float = 0.0
    CLAUDE_TIMEOUT: int = 60
    CLAUDE_MAX_RETRIES: int = 3

    # File Upload
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: List[str] = [".xlsx", ".xls"]
    UPLOAD_DIR: str = "./uploads"

    # File Storage (S3/MinIO)
    S3_ENABLED: bool = False
    S3_ENDPOINT: Optional[str] = None
    S3_ACCESS_KEY: Optional[str] = None
    S3_SECRET_KEY: Optional[str] = None
    S3_BUCKET: str = "proforma-files"
    S3_REGION: str = "us-east-1"

    # Parsing
    FUZZY_MATCH_THRESHOLD: int = 80
    AI_CONFIDENCE_THRESHOLD: float = 70.0
    PARSER_TIMEOUT: int = 300  # 5 minutes

    # Validation
    MAX_TRIP_DURATION_DAYS: int = 30
    MIN_CARGO_WEIGHT: float = 0.1
    MAX_CARGO_WEIGHT: float = 100.0

    # Security
    SECRET_KEY: str = Field(..., description="Secret key for JWT")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_CALLS: int = 100
    RATE_LIMIT_PERIOD: int = 60

    # Monitoring
    SENTRY_DSN: Optional[str] = None
    PROMETHEUS_ENABLED: bool = True

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    LOG_FILE: Optional[str] = None

    # Webhooks
    WEBHOOK_ENABLED: bool = True
    WEBHOOK_RETRY_ATTEMPTS: int = 3
    WEBHOOK_RETRY_DELAY: int = 5

    # Notifications
    NOTIFICATION_EMAIL_ENABLED: bool = False
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    NOTIFICATION_FROM_EMAIL: str = "noreply@example.com"

    NOTIFICATION_SLACK_ENABLED: bool = False
    SLACK_WEBHOOK_URL: Optional[str] = None

    # Caching
    CACHE_TTL: int = 3600  # 1 hour
    CACHE_ENABLED: bool = True

    # ------ Validators ------

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not v.startswith(("postgresql://", "postgresql+asyncpg://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection string")
        return v

    # ------ Convenience properties ------

    @property
    def database_url_sync(self) -> str:
        """Sync database URL for Alembic."""
        return self.DATABASE_URL.replace("+asyncpg", "")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"

    @property
    def database_url_sync(self) -> str:
        """
        Get synchronous database URL for Alembic migrations.
        
        Converts asyncpg driver to psycopg2 for sync operations.
        """
        if self.DATABASE_URL.startswith("postgresql+asyncpg://"):
            return self.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        return self.DATABASE_URL


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
