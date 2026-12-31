"""The database itself must refuse bad data, whichever program tries to write it."""

from collections.abc import Callable

import pytest
from alembic.config import Config
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.models import Line, Listing, SourceMapping
from tests.factories import add_fragrance, add_offer


def test_models_match_migrations(engine: Engine, alembic_config: Config) -> None:
    """Fails if someone changes a model and forgets to write the migration."""
    command.check(alembic_config)


@pytest.mark.parametrize(
    ("change", "constraint"),
    [
        (lambda x: setattr(x, "current_price_cents", 0), "price_positive"),
        (lambda x: setattr(x, "currency", "usd"), "currency_iso"),
        (lambda x: setattr(x, "url", "javascript:alert(1)"), "url_http"),
    ],
)
def test_bad_listing_is_rejected(
    session: Session, change: Callable[[Listing], None], constraint: str
) -> None:
    listing = add_offer(session, add_fragrance(session, "Dior", "Sauvage"), price_cents=100)
    change(listing)
    with pytest.raises(IntegrityError, match=constraint):
        session.flush()


def test_same_listing_cannot_be_stored_twice(session: Session) -> None:
    fragrance = add_fragrance(session, "Dior", "Sauvage")
    first = add_offer(session, fragrance, price_cents=100)
    second = add_offer(session, fragrance, price_cents=100)
    second.retailer, second.external_id = first.retailer, first.external_id
    with pytest.raises(IntegrityError, match="uq_listings_retailer_id_external_id"):
        session.flush()


def test_source_mapping_needs_exactly_one_target(session: Session) -> None:
    session.add(SourceMapping(source="x", external_id="1"))
    with pytest.raises(IntegrityError, match="exactly_one_target"):
        session.flush()


def test_a_fragrance_cannot_be_in_a_line_of_another_brand(session: Session) -> None:
    sauvage = add_fragrance(session, "Dior", "Sauvage")
    chanel = add_fragrance(session, "Chanel", "Coco")
    line = Line(brand_id=chanel.brand_id, name="Coco", slug="chanel-coco")
    session.add(line)
    session.flush()
    sauvage.line_id = line.id
    with pytest.raises(IntegrityError, match="fk_fragrances_line_id_lines"):
        session.flush()
