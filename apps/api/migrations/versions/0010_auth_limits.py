"""Share short-lived authentication counters across processes."""

import sqlalchemy as sa
from alembic import op

revision = "0010_auth_limits"
down_revision = "0009_demo_expiration"


def upgrade() -> None:
    op.create_table(
        "auth_limits",
        sa.Column("window", sa.BigInteger(), primary_key=True),
        sa.Column("bucket", sa.String(64), primary_key=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("auth_limits")
