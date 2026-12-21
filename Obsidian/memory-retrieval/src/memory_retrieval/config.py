from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    corpus_root: Path
    database_url: SecretStr
    api_token: SecretStr = Field(min_length=1)
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    model_cache: Path = Path(".cache/models")
    embedding_threads: int = Field(default=2, ge=1)
    sync_interval: int = Field(default=300, ge=1)
