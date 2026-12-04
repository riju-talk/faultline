from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings. Replay mode needs no external keys."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./data/faultline.db"

    bifrost_base_url: str = ""
    bifrost_api_key: SecretStr = SecretStr("")
    bifrost_model: str = ""
    tavily_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-20b"

    default_execution_mode: Literal["replay", "live"] = "replay"
    default_random_seed: int = 42

    max_agent_steps: int = 12
    max_agent_tokens: int = 8000
    max_run_timeout_seconds: int = 120

    tasks_dir: str = "benchmarks/tasks"
    corpus_dir: str = "benchmarks/corpus"


@lru_cache
def get_settings() -> Settings:
    return Settings()
