"""Allow isolated, credential-free demo customers."""

import sqlalchemy as sa
from alembic import op

revision = "0005_demo_accounts"
down_revision = "0004_verify_now"
branch_labels = None
depends_on = None

REAL_CREDENTIALS = (
    "(email IS NOT NULL AND password_hash IS NOT NULL) OR "
    "(email IS NULL AND password_hash IS NULL AND verified_phone IS NOT NULL "
    "AND role = 'customer')"
)
DEMO_CREDENTIALS = (
    "email IS NULL AND password_hash IS NULL AND verified_phone IS NULL AND role = 'customer'"
)


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("is_demo", sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.drop_constraint("ck_users_credentials", "users", type_="check")
    op.create_check_constraint(
        "ck_users_credentials",
        "users",
        f"(NOT is_demo AND ({REAL_CREDENTIALS})) OR (is_demo AND {DEMO_CREDENTIALS})",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_credentials", "users", type_="check")
    op.create_check_constraint("ck_users_credentials", "users", REAL_CREDENTIALS)
    op.drop_column("users", "is_demo")
