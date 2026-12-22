from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from app.cache import get_redis
from app.main import app
from app.services import catalog
from app.services.slugs import slugify
from app.worker.heartbeat import HEARTBEAT_KEY
from app.worker.tasks import heartbeat


@pytest.fixture
def clean_heartbeat() -> Iterator[None]:
    get_redis().delete(HEARTBEAT_KEY)
    yield
    get_redis().delete(HEARTBEAT_KEY)


def test_ready_reports_the_worker_heartbeat(client: TestClient, clean_heartbeat: None) -> None:
    before = client.get("/health/ready")
    assert before.status_code == 200
    assert before.json()["worker_last_seen"] is None

    heartbeat()

    assert client.get("/health/ready").json()["worker_last_seen"] is not None


def test_ready_fails_without_leaking_details_when_redis_is_down(client: TestClient) -> None:
    app.dependency_overrides[get_redis] = lambda: Redis(host="127.0.0.1", port=1)

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["database"] == "ok"
    assert response.json()["redis"] == "unavailable"
    assert "127.0.0.1" not in response.text
    assert client.get("/health").status_code == 200


def test_crash_returns_a_generic_message(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(_session: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr(catalog, "list_brands", crash)

    response = client.get("/api/v1/brands")

    assert response.status_code == 500
    assert "secret detail" not in response.text
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


@pytest.mark.parametrize(
    ("text", "slug"),
    [
        ("Terre d'Hermès", "terre-dhermes"),
        ("Terre d’Hermès", "terre-dhermes"),
        ("Viktor&Rolf", "viktor-rolf"),
        ("  N°5 ", "n5"),
    ],
)
def test_slugify(text: str, slug: str) -> None:
    assert slugify(text) == slug
