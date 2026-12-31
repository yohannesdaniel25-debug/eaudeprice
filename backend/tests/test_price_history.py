from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import PriceHistory
from app.services.price_history import lowest_over_time
from tests.factories import add_fragrance, add_offer

START = datetime(2026, 1, 10, tzinfo=UTC)


def day(n: int) -> datetime:
    return datetime(2026, 1, n, tzinfo=UTC)


def steps(*changes: tuple[datetime, int, int | None]) -> list[tuple[int, int | None]]:
    return [(p.at.day, p.price_cents) for p in lowest_over_time(changes, START)]


def test_follows_the_cheapest_shop_and_skips_changes_that_do_not_matter() -> None:
    assert steps(
        (day(11), 1, 100),
        (day(12), 2, 120),  # another shop is cheaper, so nothing changes
        (day(13), 1, 130),  # now shop 2 is the cheapest
        (day(14), 2, 90),
    ) == [(11, 100), (13, 120), (14, 90)]


def test_starts_with_the_price_that_was_already_in_place() -> None:
    assert steps((day(1), 1, 100), (day(5), 1, 80), (day(12), 1, 70)) == [(10, 80), (12, 70)]


def test_has_a_gap_while_nobody_has_stock() -> None:
    assert steps((day(11), 1, 100), (day(12), 1, None), (day(13), 1, 95)) == [
        (11, 100),
        (12, None),
        (13, 95),
    ]


def test_api_leaves_out_shipping_and_ends_at_the_price_on_the_page(
    client: TestClient, session: Session
) -> None:
    fragrance = add_fragrance(session, "Dior", "Sauvage")
    now = datetime.now(UTC)
    fresh = add_offer(session, fragrance, price_cents=9000, shipping_cents=500)
    abandoned = add_offer(
        session, fragrance, price_cents=100, last_checked_at=now - timedelta(days=5)
    )
    other_size = add_offer(session, fragrance, price_cents=50, size_ml="60")
    for listing in (fresh, abandoned, other_size):
        session.add(
            PriceHistory(
                listing_id=listing.id,
                price_cents=listing.current_price_cents,
                shipping_cents=listing.shipping_cents,
                in_stock=True,
                observed_at=now - timedelta(days=20),
            )
        )
    session.flush()

    url = f"/api/v1/fragrances/{fragrance.slug}"
    points = client.get(f"{url}/price-history", params={"size_ml": 100}).json()["points"]

    # The abandoned shop counts only until it was last checked.
    assert [p["price_cents"] for p in points] == [100, 9000]
    assert client.get(url).json()["best_price"]["size_ml"] == 60
