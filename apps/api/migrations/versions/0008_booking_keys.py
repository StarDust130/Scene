"""Store optional user-scoped reservation keys."""

import sqlalchemy as sa
from alembic import op

revision = "0008_booking_keys"
down_revision = "0007_bookings"


def upgrade() -> None:
    op.add_column("bookings", sa.Column("idempotency_key", sa.String(128)))
    op.create_unique_constraint("uq_bookings_user_key", "bookings", ["user_id", "idempotency_key"])


def downgrade() -> None:
    op.drop_constraint("uq_bookings_user_key", "bookings", type_="unique")
    op.drop_column("bookings", "idempotency_key")
