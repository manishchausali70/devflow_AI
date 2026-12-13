"""Track login OTP delivery and failed login attempts.

Revision ID: 4c38b8a19f02
Revises: e8f41c7d2a90
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4c38b8a19f02"
down_revision: Union[str, Sequence[str], None] = "e8f41c7d2a90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("auth_otp_challenges") as batch_op:
        batch_op.add_column(
            sa.Column(
                "delivery_status",
                sa.String(length=16),
                nullable=False,
                server_default="sent",
            )
        )
        batch_op.alter_column(
            "delivery_status",
            existing_type=sa.String(length=16),
            server_default="pending",
            existing_nullable=False,
        )

    op.create_table(
        "auth_login_attempts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_auth_login_attempts_email_created",
        "auth_login_attempts",
        ["email_fingerprint", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_auth_login_attempts_source_created",
        "auth_login_attempts",
        ["source_fingerprint", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_auth_login_attempts_source_created", table_name="auth_login_attempts")
    op.drop_index("ix_auth_login_attempts_email_created", table_name="auth_login_attempts")
    op.drop_table("auth_login_attempts")
    with op.batch_alter_table("auth_otp_challenges") as batch_op:
        batch_op.drop_column("delivery_status")
