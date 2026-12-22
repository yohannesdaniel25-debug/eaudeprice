"""history shipping and parfumo link

Revision ID: 7c1e5a90b2d4
Revises: 2417149fd367
Create Date: 2026-12-22 20:05:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "7c1e5a90b2d4"
down_revision: str | None = "2417149fd367"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("price_history", sa.Column("shipping_cents", sa.Integer(), nullable=True))
    # Old rows never recorded shipping. The listing's current cost is the best guess there is.
    op.execute(
        "UPDATE price_history SET shipping_cents = listings.shipping_cents "
        "FROM listings WHERE listings.id = price_history.listing_id"
    )
    op.create_check_constraint(
        op.f("ck_price_history_shipping_not_negative"), "price_history", "shipping_cents >= 0"
    )
    op.add_column("fragrances", sa.Column("parfumo_url", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("ck_fragrances_parfumo_url_host"),
        "fragrances",
        "parfumo_url LIKE 'https://www.parfumo.com/%'",
    )


def downgrade() -> None:
    op.drop_column("fragrances", "parfumo_url")
    op.drop_column("price_history", "shipping_cents")
