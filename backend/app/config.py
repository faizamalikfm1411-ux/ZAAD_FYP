from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mongodb_uri: str = ""
    mongodb_db: str = "zaad"
    jwt_secret: str = ""
    # Taste memory store (S4-KF-21, FR-MEM-05): MongoDB is the Render default for persistence;
    # ChromaDB stays optional via MEMORY_STORE=chroma with CHROMA_PATH.
    memory_store: str = "mongo"  # mongo | chroma
    chroma_path: str = ""

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()