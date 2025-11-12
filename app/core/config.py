"""
Configuration settings for slow-ledg
"""

import os
from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Application
    app_name: str = "slow-ledg"
    app_version: str = "0.1.0"
    debug: bool = False

    # Ledger configuration
    ledger_file_path: str = os.getenv("LEDGER_FILE_PATH", "./data/ledger.dat")
    ledger_price_db_path: Optional[str] = os.getenv("LEDGER_PRICE_DB_PATH", "./data/prices.db")

    # API configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_prefix: str = "/api/v1"

    # Security
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    access_token_expire_minutes: int = 30

    # Exchange rates
    exchange_rate_api_key: Optional[str] = os.getenv("EXCHANGE_RATE_API_KEY")
    exchange_rate_api_url: str = "https://api.exchangerate-api.com/v4/latest/"

    # GDPR compliance
    data_retention_days: int = int(os.getenv("DATA_RETENTION_DAYS", "2555"))  # 7 years
    anonymization_enabled: bool = os.getenv("ANONYMIZATION_ENABLED", "true").lower() == "true"

    # Logging
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    log_file: Optional[str] = os.getenv("LOG_FILE", "logs/app.log")

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()