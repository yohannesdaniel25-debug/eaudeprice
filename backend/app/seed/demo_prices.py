"""Made-up prices from made-up shops, so the site has something to show before real feeds.

The shop names and .example addresses are fake on purpose. No real store is shown with a
price it never offered.
"""

from datetime import UTC, datetime, timedelta
from random import Random

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Listing, PriceHistory, Retailer, Variant

# name, domain, typical price level compared with the others
DEMO_SHOPS = [
    ("Demo Shop A", "shop-a.example", 1.00),
    ("Demo Shop B", "shop-b.example", 0.85),
    ("Demo Shop C", "shop-c.example", 0.78),
]
HISTORY_DAYS = (90, 60, 30, 10)


def add_demo_prices(session: Session) -> int:
    """Add offers and history for variants that have none, and mark all of them as just checked.

    The site hides prices that were not checked for 48 hours, so without this the demo shops
    would disappear after two days.
    """
    random = Random(42)  # noqa: S311  # a fixed seed gives everyone the same demo data
    now = datetime.now(UTC)
    shops = [(_get_or_add_shop(session, name, domain), level) for name, domain, level in DEMO_SHOPS]
    session.execute(
        update(Listing)
        .where(Listing.retailer_id.in_([shop.id for shop, _ in shops]))
        .values(last_checked_at=now)
    )
    existing = {
        (retailer_id, external_id)
        for retailer_id, external_id in session.execute(
            select(Listing.retailer_id, Listing.external_id)
        )
    }

    added = 0
    for variant in session.scalars(select(Variant).order_by(Variant.id)):
        # Bigger bottles cost less per ml, as they do in real shops.
        size = float(variant.size_ml)
        base_cents = random.uniform(150, 280) * size**0.85
        for shop, level in shops:
            in_stock = random.random() > 0.15
            prices = [round(base_cents * level * random.uniform(0.92, 1.08)) for _ in HISTORY_DAYS]
            shipping = random.choice([0, 0, 495, 695])
            external_id = f"demo-{variant.id}"
            if (shop.id, external_id) in existing:
                continue
            listing = Listing(
                variant_id=variant.id,
                retailer_id=shop.id,
                external_id=external_id,
                url=f"https://{shop.domain}/p/{variant.id}",
                current_price_cents=prices[-1],
                shipping_cents=shipping,
                currency="USD",
                in_stock=in_stock,
                last_checked_at=now,
            )
            session.add(listing)
            session.flush()
            session.add_all(
                PriceHistory(
                    listing_id=listing.id,
                    price_cents=price,
                    shipping_cents=shipping,
                    in_stock=in_stock,
                    observed_at=now - timedelta(days=days),
                )
                for days, price in zip(HISTORY_DAYS, prices, strict=True)
            )
            added += 1
    return added


def _get_or_add_shop(session: Session, name: str, domain: str) -> Retailer:
    shop = session.scalar(select(Retailer).where(Retailer.domain == domain))
    if shop is None:
        shop = Retailer(name=name, domain=domain)
        session.add(shop)
        session.flush()
    return shop
