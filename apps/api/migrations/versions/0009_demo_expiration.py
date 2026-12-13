"""Persist demo expiry and cancellation reasons."""

import sqlalchemy as sa
from alembic import op

revision = "0009_demo_expiration"
down_revision = "0008_booking_keys"


def upgrade() -> None:
    op.add_column("bookings", sa.Column("expires_at", sa.DateTime(timezone=True)))
    op.add_column("bookings", sa.Column("cancellation_reason", sa.String(16)))
    op.execute("UPDATE bookings SET cancellation_reason = 'user' WHERE status = 'cancelled'")
    op.execute("""
        UPDATE bookings SET expires_at = booked_at + interval '30 minutes'
        FROM users WHERE bookings.user_id = users.id AND users.is_demo
    """)
    op.create_index(
        "ix_bookings_demo_expiry",
        "bookings",
        ["expires_at"],
        postgresql_where=sa.text("status = 'confirmed' AND expires_at IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_bookings_cancellation_reason",
        "bookings",
        "(status = 'confirmed' AND cancellation_reason IS NULL) OR "
        "(status = 'cancelled' AND cancellation_reason IS NOT NULL AND "
        "(cancellation_reason = 'user' OR (cancellation_reason = 'demo_expired' "
        "AND expires_at IS NOT NULL)))",
    )


def downgrade() -> None:
    op.drop_constraint("ck_bookings_cancellation_reason", "bookings", type_="check")
    op.drop_index("ix_bookings_demo_expiry", table_name="bookings")
    op.drop_column("bookings", "cancellation_reason")
    op.drop_column("bookings", "expires_at")
