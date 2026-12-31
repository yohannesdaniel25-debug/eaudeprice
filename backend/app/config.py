"""All settings come from environment variables, so no secret ever lives in the code."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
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

    # CJ is the affiliate network that carries the product feeds of many discounters.
    # SecretStr prints as ****, so the token cannot end up in a log by accident.
    cj_api_token: SecretStr | None = None
    cj_company_id: str | None = None
    cj_website_id: str | None = None  # CJ calls this the PID. It credits sales to our site.
    cj_api_url: str = "https://ads.api.cj.com/query"
    # One request every 2.5 seconds is 24 a minute, shared by every store on CJ.
    cj_seconds_between_requests: float = 2.5

    # Stores on Shopify are asked for prices while somebody looks at a fragrance.
    live_prices: bool = True
    # Shopify wants to know what kind of app is asking. This is its own sample, for development.
    # Once the site is online, publish our own file and put its address here.
    shopify_agent_profile_url: str = (
        "https://shopify.dev/ucp/agent-profiles/2026-08-25/valid-with-capabilities.json"
    )

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
