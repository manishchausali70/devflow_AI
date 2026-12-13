"""Add verified email and one-time authentication challenges.

Revision ID: e8f41c7d2a90
Revises: 69cb8f205f05
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8f41c7d2a90"
down_revision: Union[str, Sequence[str], None] = "69cb8f205f05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "email_verified",
            existing_type=sa.Boolean(),
            server_default=sa.false(),
            existing_nullable=False,
        )

    op.create_table(
        "auth_otp_challenges",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_auth_otp_challenges_user_id",
        "auth_otp_challenges",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_auth_otp_user_purpose_created",
        "auth_otp_challenges",
        ["user_id", "purpose", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_auth_otp_source_created",
        "auth_otp_challenges",
        ["source_fingerprint", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_auth_otp_source_created", table_name="auth_otp_challenges")
    op.drop_index("ix_auth_otp_user_purpose_created", table_name="auth_otp_challenges")
    op.drop_index("ix_auth_otp_challenges_user_id", table_name="auth_otp_challenges")
    op.drop_table("auth_otp_challenges")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("email_verified")
