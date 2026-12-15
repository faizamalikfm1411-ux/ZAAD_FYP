from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent


class Settings(BaseSettings):
    mongodb_uri: str = ""
    mongodb_db: str = "zaad"
    jwt_secret: str = ""
    # LLM layer (decision-log row 8). The provider is one config value. "none" means no LLM: ARIA then
    # uses the rule-based fallback. The key and model name come from .env only, never from the repo.
    llm_provider: str = "none"  # none | gemini
    llm_model: str = ""
    gemini_api_key: str = ""
    # Taste memory store (S4-KF-21, FR-MEM-05): MongoDB is the Render default for persistence;
    # ChromaDB stays optional via MEMORY_STORE=chroma with CHROMA_PATH.
    memory_store: str = "mongo"  # mongo | chroma | none
    chroma_path: str = ""
    google_client_id: str = ""
    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=(str(_REPO_ROOT / ".env"), str(_BACKEND_DIR / ".env"), ".env"),
        extra="ignore",
    )


settings = Settings()