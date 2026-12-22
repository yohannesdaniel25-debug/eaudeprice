"""All settings come from environment variables, so no secret ever lives in the code."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["local", "test", "staging", "production"] = "local"
    # Required on purpose: the app refuses to start instead of guessing a database.
    database_url: str
    redis_url: str
    log_level: str = "INFO"
    # A listing not checked for this long is hidden until it is checked again.
    stale_after_hours: int = 48

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
