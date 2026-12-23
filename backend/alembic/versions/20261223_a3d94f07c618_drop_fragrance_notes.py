"""drop fragrance notes

The site links to Parfumo for notes instead of storing them.

Revision ID: a3d94f07c618
Revises: 7c1e5a90b2d4
Create Date: 2026-12-23 16:25:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a3d94f07c618"
down_revision: str | None = "7c1e5a90b2d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("fragrance_notes")
    op.drop_table("notes")


def downgrade() -> None:
    # This brings back the empty tables, not the notes that were in them.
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
