from typing import Any, List

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    APP_NAME: str = "CBS Backend"
    DEBUG: Any = False
    SEED_DEMO_ON_STARTUP: bool = True
    BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    PLATFORM_SUPPORT_EMAIL: str = "support@edusphere.cm"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://cbs:cbs@localhost:5432/cbs"
    DATABASE_SYNC_URL: str = "postgresql+psycopg://cbs:cbs@localhost:5432/cbs"

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    # Security
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    BCRYPT_ROUNDS: int = 12

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    ALLOWED_HOSTS: List[str] = ["localhost", "127.0.0.1", "testserver"]
    DOCS_ENABLED: bool = False

    # Rate limiting
    RATE_LIMIT_DEFAULT: str = "100/minute"
    RATE_LIMIT_AUTH: str = "5/minute"

    # External
    MOMO_API_KEY: str = ""
    MOMO_API_USER: str = ""
    ORANGE_API_KEY: str = ""
    SMS_API_KEY: str = ""

    # File storage
    S3_BUCKET: str = "cbs-receipts"
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"

    # Email / SMTP settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = Field(default="", validation_alias=AliasChoices("SMTP_USERNAME", "SMTP_USER"))
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_FROM_EMAIL: str = "noreply@schoolsystem.local"
    SMTP_FROM_NAME: str = "CBS School Management"

    # Database backups (platform administration)
    BACKUP_DIR: str = "backups"  # where pg_dump writes; files are deleted once downloaded
    PG_DUMP_PATH: str = ""  # empty: found on PATH (or the PostgreSQL install folder on Windows)
    BACKUP_TIMEOUT_SECONDS: int = 3600
    RESTORE_MAX_UPLOAD_MB: int = 4096  # largest backup file that can be uploaded for a restore
    BACKUP_MANUAL_TTL_HOURS: int = 24  # an on-demand backup nobody downloaded is removed after this

    # Tenant subscription policy
    SUBSCRIPTION_GRACE_DAYS: int = 7
    SUBSCRIPTION_REMINDER_LEAD_DAYS: str = "7"
    SUBSCRIPTION_REMINDERS_ENABLED: bool = True
    SUBSCRIPTION_REMINDER_CHECK_HOURS: int = 1

    @property
    def API_BASE_URL(self) -> str:
        """Public API root for server-to-server calls (includes /api/v1)."""
        return f"{self.BASE_URL.rstrip('/')}/api/v1"

    @property
    def SUBSCRIPTION_REMINDER_LEAD_DAYS_LIST(self) -> list[int]:
        days: list[int] = []
        for part in str(self.SUBSCRIPTION_REMINDER_LEAD_DAYS or "").split(","):
            value = part.strip()
            if not value:
                continue
            try:
                parsed = int(value)
            except ValueError:
                continue
            if parsed >= 0 and parsed not in days:
                days.append(parsed)
        return sorted(days)

    @field_validator("DEBUG", "DOCS_ENABLED", "SUBSCRIPTION_REMINDERS_ENABLED", mode="before")
    @classmethod
    def parse_debug(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.lower() in ("true", "1", "yes", "on")
        return bool(v)


settings = Settings()
