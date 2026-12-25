"""add password auth, verification, and user profile columns to users

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-26
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.add_column(
        "users",
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(30), nullable=True))
    op.add_column("users", sa.Column("region", sa.String(100), nullable=True))
    op.add_column("users", sa.Column("township", sa.String(100), nullable=True))
    op.add_column("users", sa.Column("farm_name", sa.String(120), nullable=True))
    op.add_column("users", sa.Column("farm_size_acres", sa.Float(), nullable=True))
    op.add_column("users", sa.Column("primary_crops", sa.String(255), nullable=True))
    op.add_column(
        "users",
        sa.Column("role", sa.String(40), nullable=False, server_default="farmer"),
    )
    op.add_column("users", sa.Column("bio", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "updated_at")
    op.drop_column("users", "bio")
    op.drop_column("users", "role")
    op.drop_column("users", "primary_crops")
    op.drop_column("users", "farm_size_acres")
    op.drop_column("users", "farm_name")
    op.drop_column("users", "township")
    op.drop_column("users", "region")
    op.drop_column("users", "phone")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "email_verified_at")
    op.drop_column("users", "is_verified")
    op.drop_column("users", "password_hash")
