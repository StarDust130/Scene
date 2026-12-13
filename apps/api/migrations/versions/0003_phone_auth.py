"""Store single-use phone attempts and permit phone-only customers."""

import sqlalchemy as sa
from alembic import op

revision = "0003_phone_auth"
down_revision = "0002_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("users", "email", nullable=True)
    op.alter_column("users", "password_hash", nullable=True)
    op.create_check_constraint(
        "ck_users_credentials",
        "users",
        "(email IS NOT NULL AND password_hash IS NOT NULL) OR "
        "(email IS NULL AND password_hash IS NULL AND verified_phone IS NOT NULL "
        "AND role = 'customer')",
    )
    op.create_table(
        "phone_attempts",
        sa.Column("state", sa.String(64), primary_key=True),
        sa.Column("verifier_hash", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_phone_attempts_expires_at", "phone_attempts", ["expires_at"])
    op.create_table("phone_redemptions", sa.Column("token_hash", sa.String(64), primary_key=True))


def downgrade() -> None:
    op.alter_column("users", "password_hash", nullable=False)
    op.alter_column("users", "email", nullable=False)
    op.drop_constraint("ck_users_credentials", "users", type_="check")
    op.drop_table("phone_redemptions")
    op.drop_table("phone_attempts")
