"""Application configuration.

All settings are read from environment variables (or a local ``.env`` file).
Grouped so it is obvious which knobs belong to Phase 1 vs Phase 2.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App ---
    app_name: str = "AI-Powered Todo"
    environment: str = Field(default="development")
    debug: bool = Field(default=False)
    log_level: str = Field(default="INFO")

    # CORS: comma-separated origins allowed to call the API.
    cors_origins: str = Field(default="http://localhost:5173,http://localhost:3000")

    # --- Database ---
    # Async SQLAlchemy URL. For Postgres use the asyncpg driver.
    database_url: str = Field(
        default="postgresql+asyncpg://todo:todo@localhost:5432/todo",
    )
    db_echo: bool = Field(default=False)

    # --- Generation: Groq / Llama (Phase 2) ---
    groq_api_key: str = Field(default="")
    groq_model: str = Field(default="llama-3.1-8b-instant")
    groq_timeout_seconds: float = Field(default=30.0)
    groq_max_retries: int = Field(default=2)
    llm_temperature: float = Field(default=0.2)

    # --- Embeddings: local sentence-transformers model (no API key needed) ---
    embedding_model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2")
    embedding_dim: int = Field(default=384)

    # --- RAG tuning ---
    rag_top_k: int = Field(default=20)
    rag_relevance_threshold: float = Field(default=0.25)
    # --- Agent guardrails (Phase 3) ---
    agent_max_iterations: int = Field(default=8, ge=1, le=20)
    agent_output_dir: str = Field(default="generated")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def ai_enabled(self) -> bool:
        """Generation features (chat, /ai/generate) need a Groq API key.

        Embeddings run on a local model and do not require any key, so
        retrieval works even when this is False.
        """
        return bool(self.groq_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
