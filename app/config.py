"""Typed application settings validated by pydantic-settings."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env."""

    database_url: str = Field(..., description="SQLAlchemy database connection URL")
    jwt_secret: str = Field(..., min_length=32, description="HS256 signing secret")
    jwt_algorithm: str = "HS256"
    access_token_ttl_min: int = Field(60, ge=1, le=24 * 60)
    password_pepper: str = Field(..., min_length=32, description="Global password pepper")
    password_min_length: int = Field(12, ge=8, le=128)
    environment: str = "development"
    app_name: str = "Vault"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
