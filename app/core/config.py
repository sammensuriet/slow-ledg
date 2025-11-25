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

    # Environment
    environment: str = os.getenv("SLOWLEDG_ENVIRONMENT", "development")

    # Ledger configuration
    ledger_file_path: str = os.getenv("LEDGER_FILE_PATH",
        "/opt/slow-ledg/data/production.ledger" if environment == "production"
        else "./data/production.ledger")
    ledger_price_db_path: Optional[str] = os.getenv("LEDGER_PRICE_DB_PATH",
        "/opt/slow-ledg/data/prices.db" if environment == "production"
        else "./data/prices.db")

    # API configuration
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "9501"))
    api_prefix: str = os.getenv("API_PREFIX", "/api/v1")

    # Security
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
    access_token_expire_minutes: int = 30

    # Exchange rates
    exchange_rate_api_key: Optional[str] = os.getenv("EXCHANGE_RATE_API_KEY")
    exchange_rate_api_url: str = "https://api.exchangerate-api.com/v4/latest/"

    # DuckDB configuration
    duckdb_path: str = os.getenv("DUCKDB_PATH",
        "/opt/slow-ledg/data/warehouse.duckdb" if environment == "production"
        else "./tmp/slow-ledg/data/warehouse.duckdb")

    # GDPR compliance
    data_retention_days: int = int(os.getenv("DATA_RETENTION_DAYS", "2555"))  # 7 years
    anonymization_enabled: bool = os.getenv("ANONYMIZATION_ENABLED", "true").lower() == "true"

    # Logging
    log_level: str = os.getenv("LOG_LEVEL", "INFO" if environment == "production" else "DEBUG")
    log_file: Optional[str] = os.getenv("LOG_FILE",
        "/opt/slow-ledg/logs/production.log" if environment == "production"
        else "logs/app.log")

    # Production settings
    enable_cors: bool = os.getenv("ENABLE_CORS", "true").lower() == "true"
    enable_swagger_docs: bool = os.getenv("ENABLE_SWAGGER_DOCS", "false" if environment == "production" else "true")
    validate_responses: bool = os.getenv("SLOWLEDG_VALIDATE_RESPONSES", "true").lower() == "true"
    log_requests: bool = os.getenv("SLOWLEDG_LOG_REQUESTS", "false").lower() == "true"
    log_responses: bool = os.getenv("SLOWLEDG_LOG_RESPONSES", "false").lower() == "true"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Allow extra fields in env file


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()