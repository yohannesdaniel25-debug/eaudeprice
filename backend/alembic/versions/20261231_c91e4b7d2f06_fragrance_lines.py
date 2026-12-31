"""fragrance lines

Revision ID: c91e4b7d2f06
Revises: b8f2c61d5e39
Create Date: 2026-12-31 18:33:58.481492
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c91e4b7d2f06"
down_revision: str | None = "b8f2c61d5e39"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lines",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=400), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["brand_id"], ["brands.id"], name=op.f("fk_lines_brand_id_brands"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lines")),
        sa.UniqueConstraint("brand_id", "name", name=op.f("uq_lines_brand_id_name")),
        sa.UniqueConstraint("id", "brand_id", name=op.f("uq_lines_id_brand_id")),
        sa.UniqueConstraint("slug", name=op.f("uq_lines_slug")),
    )
    op.add_column("fragrances", sa.Column("line_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_fragrances_line_id"), "fragrances", ["line_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_fragrances_line_id_lines"),
        "fragrances",
        "lines",
        ["line_id", "brand_id"],
        ["id", "brand_id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_fragrances_line_id_lines"), "fragrances", type_="foreignkey")
    op.drop_index(op.f("ix_fragrances_line_id"), table_name="fragrances")
    op.drop_column("fragrances", "line_id")
    op.drop_table("lines")
