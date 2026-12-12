from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """All app settings, loaded from backend/.env (works from any working directory)."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_name: str = "NIMESHA API"
    env: str = "dev"
    database_url: str
    redis_url: str
    data_cache_dir: str = "data/cache"
    cors_origins: list[str] = ["http://localhost:5173"]
    llm_enabled: bool = False
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"

    @property
    def cache_dir(self) -> Path:
        path = Path(self.data_cache_dir)
        return path if path.is_absolute() else BACKEND_DIR / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
