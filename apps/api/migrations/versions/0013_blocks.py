"""Separate demonstration closures from ticket allocations."""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade():
    op.add_column(
        "screening_seats",
        sa.Column("blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT FROM screening_seats WHERE blocked)
    THEN RAISE EXCEPTION 'Cannot discard simulated inventory'; END IF; END $$""")
    op.drop_column("screening_seats", "blocked")
