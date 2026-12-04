"""
Configuration management using Pydantic Settings
"""
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Application
    APP_NAME: str = "Data Reconciliation Platform"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    
    # CORS
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"]
    )
    
    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://user:password@localhost:5432/reconciliation"
    )
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    
    # MongoDB (for flexible schemas)
    MONGODB_URL: str = Field(
        default="mongodb://localhost:27017"
    )
    MONGODB_DATABASE: str = "reconciliation"
    
    # Redis Cache
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    REDIS_CACHE_TTL: int = 3600
    REDIS_MAX_CONNECTIONS: int = 50
    
    # Celery
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/1")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/2")
    
    # AI/ML Settings
    OPENAI_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    LLM_PROVIDER: str = "openai"  # openai, anthropic, azure_openai
    LLM_MODEL: str = "gpt-4"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 2000
    EMBEDDING_MODEL: str = "text-embedding-ada-002"
    
    # Reconciliation Settings
    DEFAULT_BATCH_SIZE: int = 10000
    MAX_WORKERS: int = 4
    RECONCILIATION_TIMEOUT_MINUTES: int = 120
    SIMILARITY_THRESHOLD: float = 0.85
    
    # Security
    SECRET_KEY: str = Field(default="change-this-secret-key-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # File Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_SIZE_MB: int = 100
    
    # AWS (for S3)
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION: str = "us-east-1"
    
    # Azure
    AZURE_STORAGE_CONNECTION_STRING: Optional[str] = None
    
    # GCP
    GCP_PROJECT_ID: Optional[str] = None
    GCP_CREDENTIALS_PATH: Optional[str] = None
    
    # Monitoring
    SENTRY_DSN: Optional[str] = None
    ENABLE_METRICS: bool = True
    
    # Client Configuration
    CLIENT_CONFIG_PATH: str = "./config/client.yaml"
    
    # Retention Policies (days)
    RECONCILIATION_RESULTS_RETENTION: int = 90
    DISCREPANCY_RECORDS_RETENTION: int = 365
    AUDIT_LOGS_RETENTION: int = 2555  # 7 years


# Create global settings instance
settings = Settings()

# Made with Bob
