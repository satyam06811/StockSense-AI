"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import List, Optional
from urllib.parse import quote_plus

from pydantic import computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_DEFAULT_JWT_SECRET = "dev-only-insecure-secret-change-in-env"


class Settings(BaseSettings):
    """Central configuration for StockSense AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "StockSense AI"
    APP_DESCRIPTION: str = "Smart Retail Demand & Inventory Intelligence API"
    APP_VERSION: str = "0.2.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # CORS (comma-separated string in .env)
    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # MySQL Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "stocksense_user"
    DB_PASSWORD: str = ""
    DB_NAME: str = "stocksense_ai"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_ECHO: bool = False
    AUTO_CREATE_TABLES: bool = True
    DATABASE_URL: Optional[str] = None

    # JWT Authentication
    JWT_SECRET_KEY: str = _DEV_DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REMEMBER_ME_EXPIRE_MINUTES: int = 10080  # 7 days

    # File Upload Settings
    UPLOAD_STORAGE_DIR: str = "storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = 100

    # SMTP Email & OTP Verification Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "StockSense AI"
    OTP_EXPIRE_MINUTES: int = 5
    OTP_MAX_ATTEMPTS: int = 5
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_RATE_LIMIT_MAX_SENDS: int = 5
    OTP_RATE_LIMIT_WINDOW_MINUTES: int = 60

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        """Prevent running in production with the development fallback secret."""
        if (
            self.APP_ENV.lower() == "production"
            and self.JWT_SECRET_KEY == _DEV_DEFAULT_JWT_SECRET
        ):
            raise ValueError(
                "JWT_SECRET_KEY must be explicitly configured in production."
            )
        return self

    @computed_field
    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [
            origin.strip()
            for origin in self.BACKEND_CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @computed_field
    @property
    def sqlalchemy_database_uri(self) -> str:
        """Return explicit DATABASE_URL or construct a MySQL PyMySQL URI."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        encoded_user = quote_plus(self.DB_USER)
        encoded_password = quote_plus(self.DB_PASSWORD)
        return (
            f"mysql+pymysql://{encoded_user}:{encoded_password}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()
