"""Create users for Scene authentication."""

import sqlalchemy as sa
from alembic import op

revision = "0002_users"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("verified_phone", sa.String(16)),
        sa.Column("role", sa.String(8), server_default="customer", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("verified_phone", name="uq_users_verified_phone"),
        sa.CheckConstraint("email = lower(btrim(email))", name="ck_users_normalized_email"),
        sa.CheckConstraint("role IN ('customer', 'admin')", name="ck_users_role"),
    )


def downgrade() -> None:
    op.drop_table("users")
