from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    DEBUG: bool = True

    # Server Binding
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    # Security & CORS
    CORS_ORIGINS: List[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    ALLOWED_HOSTS: List[str] = ["127.0.0.1", "localhost"]

    # PostgreSQL Database
    POSTGRES_USER: str = "codesense_admin"
    POSTGRES_PASSWORD: str = "codesense_secure_dev_password_2026"
    POSTGRES_DB: str = "codesense_db"
    POSTGRES_HOST: str = "127.0.0.1"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://codesense_admin:codesense_secure_dev_password_2026@127.0.0.1:5432/codesense_db"
    )

    # Ollama LLM Service
    OLLAMA_HOST: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:3b"
    OLLAMA_CONNECT_TIMEOUT: float = 5.0
    OLLAMA_TIMEOUT_SECONDS: float = 120.0
    OLLAMA_STREAM_INACTIVITY_TIMEOUT: float = 30.0
    OLLAMA_MAX_CONCURRENCY: int = 2
    OLLAMA_DEFAULT_TEMPERATURE: float = 0.2
    OLLAMA_MAX_TOKENS: int = 1024
    AI_CONTEXT_BUDGET_TOKENS: int = 3000

    # Sandboxed Runner
    DOCKER_RUNNER_IMAGE: str = "codesense-runner:latest"
    EXECUTION_TIMEOUT_SOFT_SECONDS: float = 5.0
    EXECUTION_TIMEOUT_HARD_SECONDS: float = 5.5
    EXECUTION_MEMORY_LIMIT: str = "256m"
    EXECUTION_CPU_QUOTA: float = 0.5
    EXECUTION_PIDS_LIMIT: int = 32
    EXECUTION_TMPFS_LIMIT: str = "32m"
    EXECUTION_OUTPUT_LIMIT_BYTES: int = 65536
    MAX_CONCURRENT_CONTAINERS: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
