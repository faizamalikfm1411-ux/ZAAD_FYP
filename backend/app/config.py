from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mongodb_uri: str = ""
    mongodb_db: str = "zaad"
    jwt_secret: str = ""
    # LLM layer (decision-log row 8). The provider is one config value. "none" means no LLM: ARIA then
    # uses the rule-based fallback. The key and model name come from .env only, never from the repo.
    llm_provider: str = "none"  # none | gemini
    llm_model: str = ""
    gemini_api_key: str = ""
    # Taste memory (FR-MEM-05): where ChromaDB keeps its files. Empty means ./chroma_data.
    chroma_path: str = ""

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
