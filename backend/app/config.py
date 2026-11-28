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
    # Taste memory (FR-MEM-05): mongo (default) or chroma. CHROMA_PATH is used only when MEMORY_STORE=chroma.
    memory_store: str = "mongo"
    chroma_path: str = ""

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
