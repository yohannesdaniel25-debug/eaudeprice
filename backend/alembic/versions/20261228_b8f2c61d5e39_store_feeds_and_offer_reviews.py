"""store feeds and offer reviews

Revision ID: b8f2c61d5e39
Revises: a3d94f07c618
Create Date: 2026-12-28 17:25:36.752134
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b8f2c61d5e39"
down_revision: str | None = "a3d94f07c618"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "store_feeds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("retailer_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("source_store_id", sa.String(length=100), nullable=False),
        sa.Column("interval_minutes", sa.Integer(), server_default="60", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "next_run_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("feed_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("failures_in_a_row", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "interval_minutes BETWEEN 30 AND 1440", name=op.f("ck_store_feeds_interval_range")
        ),
        sa.ForeignKeyConstraint(
            ["retailer_id"],
            ["retailers.id"],
            name=op.f("fk_store_feeds_retailer_id_retailers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_store_feeds")),
        sa.UniqueConstraint("retailer_id", name=op.f("uq_store_feeds_retailer_id")),
        sa.UniqueConstraint(
            "source", "source_store_id", name=op.f("uq_store_feeds_source_source_store_id")
        ),
    )
    op.create_table(
        "offer_reviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("store_feed_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column(
            "reason",
            sa.Enum(
                "match",
                "price",
                name="reason",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "accepted",
                "rejected",
                name="status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("variant_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("gtin", sa.String(length=14), nullable=True),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["store_feed_id"],
            ["store_feeds.id"],
            name=op.f("fk_offer_reviews_store_feed_id_store_feeds"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["variants.id"],
            name=op.f("fk_offer_reviews_variant_id_variants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offer_reviews")),
        sa.UniqueConstraint(
            "store_feed_id",
            "external_id",
            "reason",
            name=op.f("uq_offer_reviews_store_feed_id_external_id_reason"),
        ),
    )
    op.create_index(
        op.f("ix_offer_reviews_variant_id"), "offer_reviews", ["variant_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_offer_reviews_variant_id"), table_name="offer_reviews")
    op.drop_table("offer_reviews")
    op.drop_table("store_feeds")
