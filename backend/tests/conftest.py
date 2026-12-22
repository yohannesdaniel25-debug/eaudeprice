"""Tests run against a real Postgres, because the schema relies on Postgres features.

The database named by DATABASE_URL is never touched: tests use a copy with _test added.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from alembic import command

base_url = make_url(
    os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://eaudeprice:eaudeprice@localhost:5432/eaudeprice"
    )
)
test_url = base_url.set(database=f"{base_url.database}_test")
# This must happen before the app is imported, because the app reads settings on import.
os.environ["DATABASE_URL"] = test_url.render_as_string(hide_password=False)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ["ENVIRONMENT"] = "test"

from app.db import get_session  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(str(Path(__file__).parent.parent / "alembic.ini"))


@pytest.fixture(scope="session")
def engine(alembic_config: Config) -> Iterator[Engine]:
    admin = create_engine(base_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{test_url.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()
    command.upgrade(alembic_config, "head")
    engine = create_engine(test_url)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """Undo everything after each test, so tests cannot affect one another."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
