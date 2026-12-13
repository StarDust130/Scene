"""Replace hosted phone attempts with VerifyNow SMS challenges."""

import sqlalchemy as sa
from alembic import op

revision = "0004_verify_now"
down_revision = "0003_phone_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sms_challenges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("phone", sa.String(16), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verification_id", sa.String(64), unique=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("closed", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_sms_challenges_requested_at", "sms_challenges", ["requested_at"])
    op.create_index(
        "ix_sms_challenges_phone_requested", "sms_challenges", ["phone", "requested_at"]
    )
    op.drop_table("phone_redemptions")
    op.drop_table("phone_attempts")


def downgrade() -> None:
    op.create_table(
        "phone_attempts",
        sa.Column("state", sa.String(64), primary_key=True),
        sa.Column("verifier_hash", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_phone_attempts_expires_at", "phone_attempts", ["expires_at"])
    op.create_table("phone_redemptions", sa.Column("token_hash", sa.String(64), primary_key=True))
    op.drop_table("sms_challenges")
