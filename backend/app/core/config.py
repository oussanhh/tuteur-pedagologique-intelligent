"""Configuration centrale de l'application."""
from functools import lru_cache
from pathlib import Path
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Tuteur Pédagogique Intelligent"
    environment: str = "development"
    debug: bool = False
    demo_mode: bool = True

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_mode(cls, value):
        # Some launch environments export DEBUG=release; treat it as disabled.
        if isinstance(value, str) and value.strip().casefold() in {
            "release", "production", "prod", "development", "dev", "false", "0", "off", "no",
        }:
            return False
        if isinstance(value, str) and value.strip().casefold() in {"true", "1", "on", "yes"}:
            return True
        return value

    # Sécurité
    secret_key: str = "changeme_very_long_random_secret_key_at_least_32_chars"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    # Base de données
    database_url: str = "postgresql+asyncpg://tuteur:tuteur_secret@localhost:5432/tuteur_db"
    database_url_sync: str = "postgresql://tuteur:tuteur_secret@localhost:5432/tuteur_db"

    # CORS
    allowed_origins: str = "http://localhost:3000"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    # LLM
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    ollama_base_url: str = "http://localhost:11434"
    ollama_enabled: bool = False
    prompt_guard_enabled: bool = True
    prompt_guard_model: str = "meta-llama/Llama-Prompt-Guard-2-86M"
    prompt_guard_threshold: float = 0.5
    exercise_pool_target: int = 1
    llm_request_timeout_seconds: int = 30
    # Free-first: paid providers are only attempted if the user explicitly adds them.
    llm_provider_order: str = "gemini,openrouter,ollama"

    # Modèles
    llm_main_model: str = "claude-sonnet-4-5"
    llm_fast_model: str = "claude-haiku-4-5"
    openai_main_model: str = "gpt-4o"
    openai_fast_model: str = "gpt-4o-mini"
    gemini_main_model: str = "gemini/gemini-3.5-flash"
    gemini_fast_model: str = "gemini/gemini-3.5-flash-lite"
    openrouter_main_model: str = "openrouter/openrouter/free"
    openrouter_fast_model: str = "openrouter/openrouter/free"
    llm_local_model: str = "ollama/mistral"

    # Suivi
    langfuse_public_key: Optional[str] = None
    langfuse_secret_key: Optional[str] = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Fichiers
    upload_max_size_mb: int = 50
    upload_dir: str = "uploads"

    @property
    def has_llm(self) -> bool:
        """Return whether at least one usable remote or enabled local model exists."""
        return bool(self.llm_candidates("main"))

    def llm_candidates(self, task: str = "main") -> list[tuple[str, str]]:
        """Return configured provider/model pairs in failover order."""
        models = {
            "gemini": self.gemini_main_model if task == "main" else self.gemini_fast_model,
            "openrouter": self.openrouter_main_model if task == "main" else self.openrouter_fast_model,
            "openai": self.openai_main_model if task == "main" else self.openai_fast_model,
            "anthropic": self.llm_main_model if task == "main" else self.llm_fast_model,
            "ollama": self.llm_local_model,
        }
        configured = {
            "gemini": bool(self.gemini_api_key),
            "openrouter": bool(self.openrouter_api_key),
            "openai": bool(self.openai_api_key),
            "anthropic": bool(self.anthropic_api_key),
            "ollama": self.ollama_enabled,
        }
        order = [provider.strip().lower() for provider in self.llm_provider_order.split(",")]
        return [
            (provider, models[provider])
            for provider in order
            if provider in models and configured[provider]
        ]

    @property
    def active_llm_model(self) -> str:
        """Retourne le modèle disponible prioritaire."""
        candidates = self.llm_candidates("main")
        return candidates[0][1] if candidates else self.llm_local_model

    @property
    def active_fast_model(self) -> str:
        candidates = self.llm_candidates("fast")
        return candidates[0][1] if candidates else self.llm_local_model


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
