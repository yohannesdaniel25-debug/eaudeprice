from fastapi import FastAPI

from app.api import catalog, health
from app.api.middleware import add_request_logging
from app.config import get_settings
from app.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="EauDePrice API",
        version="0.1.0",
        # The interactive docs are useful locally, but there is no need to publish them.
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    add_request_logging(app)
    app.include_router(health.router)
    app.include_router(catalog.router)
    return app


app = create_app()
