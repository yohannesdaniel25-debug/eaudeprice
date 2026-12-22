"""catalog and pricing tables

Revision ID: 2417149fd367
Revises:
Create Date: 2026-12-22 18:32:03.908068
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "2417149fd367"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Adds the trigram operators that the two fuzzy search indexes need.
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table(
        "brands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=200), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brands")),
        sa.UniqueConstraint("name", name=op.f("uq_brands_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_brands_slug")),
    )
    op.create_index(
        "ix_brands_name_trgm",
        "brands",
        ["name"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notes")),
        sa.UniqueConstraint("name", name=op.f("uq_notes_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_notes_slug")),
    )
    op.create_table(
        "retailers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("domain", sa.String(length=253), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column("affiliate_program", sa.String(length=100), nullable=True),
        sa.Column("trust_score", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "trust_score BETWEEN 0 AND 100", name=op.f("ck_retailers_trust_score_range")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_retailers")),
        sa.UniqueConstraint("domain", name=op.f("uq_retailers_domain")),
        sa.UniqueConstraint("name", name=op.f("uq_retailers_name")),
    )
    op.create_table(
        "fragrances",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("slug", sa.String(length=500), nullable=False),
        sa.Column(
            "concentration",
            sa.Enum(
                "parfum",
                "edp",
                "edt",
                "edc",
                "other",
                name="concentration",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "gender",
            sa.Enum(
                "men",
                "women",
                "unisex",
                name="gender",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=True,
        ),
        sa.Column("release_year", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["brand_id"],
            ["brands.id"],
            name=op.f("fk_fragrances_brand_id_brands"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fragrances")),
        sa.UniqueConstraint(
            "brand_id",
            "name",
            "concentration",
            name=op.f("uq_fragrances_brand_id_name_concentration"),
        ),
        sa.UniqueConstraint("slug", name=op.f("uq_fragrances_slug")),
    )
    op.create_index(
        "ix_fragrances_name_trgm",
        "fragrances",
        ["name"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.create_table(
        "fragrance_notes",
        sa.Column("fragrance_id", sa.Integer(), nullable=False),
        sa.Column("note_id", sa.Integer(), nullable=False),
        sa.Column(
            "position",
            sa.Enum(
                "top",
                "heart",
                "base",
                name="position",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["fragrance_id"],
            ["fragrances.id"],
            name=op.f("fk_fragrance_notes_fragrance_id_fragrances"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["note_id"],
            ["notes.id"],
            name=op.f("fk_fragrance_notes_note_id_notes"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "fragrance_id", "note_id", "position", name=op.f("pk_fragrance_notes")
        ),
    )
    op.create_index(
        op.f("ix_fragrance_notes_note_id"), "fragrance_notes", ["note_id"], unique=False
    )
    op.create_table(
        "variants",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("fragrance_id", sa.Integer(), nullable=False),
        sa.Column("size_ml", sa.Numeric(precision=6, scale=1), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "bottle",
                "tester",
                "decant",
                "gift_set",
                name="kind",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("size_ml > 0", name=op.f("ck_variants_size_positive")),
        sa.ForeignKeyConstraint(
            ["fragrance_id"],
            ["fragrances.id"],
            name=op.f("fk_variants_fragrance_id_fragrances"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_variants")),
        sa.UniqueConstraint(
            "fragrance_id", "size_ml", "kind", name=op.f("uq_variants_fragrance_id_size_ml_kind")
        ),
    )
    op.create_table(
        "listings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("variant_id", sa.Integer(), nullable=False),
        sa.Column("retailer_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("current_price_cents", sa.Integer(), nullable=False),
        sa.Column("shipping_cents", sa.Integer(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("in_stock", sa.Boolean(), nullable=False),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f("ck_listings_currency_iso")),
        sa.CheckConstraint("url ~* '^https?://'", name=op.f("ck_listings_url_http")),
        sa.CheckConstraint("shipping_cents >= 0", name=op.f("ck_listings_shipping_not_negative")),
        sa.CheckConstraint("current_price_cents > 0", name=op.f("ck_listings_price_positive")),
        sa.ForeignKeyConstraint(
            ["retailer_id"],
            ["retailers.id"],
            name=op.f("fk_listings_retailer_id_retailers"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["variants.id"],
            name=op.f("fk_listings_variant_id_variants"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_listings")),
        sa.UniqueConstraint(
            "retailer_id", "external_id", name=op.f("uq_listings_retailer_id_external_id")
        ),
    )
    op.create_index(
        op.f("ix_listings_variant_id_current_price_cents"),
        "listings",
        ["variant_id", "current_price_cents"],
        unique=False,
    )
    op.create_table(
        "source_mappings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("fragrance_id", sa.Integer(), nullable=True),
        sa.Column("variant_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(fragrance_id, variant_id) = 1",
            name=op.f("ck_source_mappings_exactly_one_target"),
        ),
        sa.ForeignKeyConstraint(
            ["fragrance_id"],
            ["fragrances.id"],
            name=op.f("fk_source_mappings_fragrance_id_fragrances"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["variants.id"],
            name=op.f("fk_source_mappings_variant_id_variants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_mappings")),
        sa.UniqueConstraint(
            "source", "external_id", name=op.f("uq_source_mappings_source_external_id")
        ),
    )
    op.create_index(
        op.f("ix_source_mappings_fragrance_id"), "source_mappings", ["fragrance_id"], unique=False
    )
    op.create_index(
        op.f("ix_source_mappings_variant_id"), "source_mappings", ["variant_id"], unique=False
    )
    op.create_table(
        "price_history",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("listing_id", sa.Integer(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("in_stock", sa.Boolean(), nullable=False),
        sa.Column(
            "observed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("price_cents > 0", name=op.f("ck_price_history_price_positive")),
        sa.ForeignKeyConstraint(
            ["listing_id"],
            ["listings.id"],
            name=op.f("fk_price_history_listing_id_listings"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_history")),
    )
    op.create_index(
        op.f("ix_price_history_listing_id_observed_at"),
        "price_history",
        ["listing_id", "observed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_price_history_listing_id_observed_at"), table_name="price_history")
    op.drop_table("price_history")
    op.drop_index(op.f("ix_source_mappings_variant_id"), table_name="source_mappings")
    op.drop_index(op.f("ix_source_mappings_fragrance_id"), table_name="source_mappings")
    op.drop_table("source_mappings")
    op.drop_index(op.f("ix_listings_variant_id_current_price_cents"), table_name="listings")
    op.drop_table("listings")
    op.drop_table("variants")
    op.drop_index(op.f("ix_fragrance_notes_note_id"), table_name="fragrance_notes")
    op.drop_table("fragrance_notes")
    op.drop_index(
        "ix_fragrances_name_trgm",
        table_name="fragrances",
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.drop_table("fragrances")
    op.drop_table("retailers")
    op.drop_table("notes")
    op.drop_index(
        "ix_brands_name_trgm",
        table_name="brands",
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.drop_table("brands")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
