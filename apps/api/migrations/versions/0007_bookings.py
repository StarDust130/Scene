"""Add booking records and preserve existing event availability."""

import sqlalchemy as sa
from alembic import op

revision = "0007_bookings"
down_revision = "0006_events"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column(
            "event_id", sa.Uuid(), sa.ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("tickets", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_price", sa.Numeric(16, 2), nullable=False),
        sa.Column("booked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("tickets BETWEEN 1 AND 1000000", name="ck_bookings_quantity"),
        sa.CheckConstraint("unit_price BETWEEN 0 AND 99999999.99", name="ck_bookings_unit_price"),
        sa.CheckConstraint("total_price = unit_price * tickets", name="ck_bookings_total_price"),
        sa.CheckConstraint(
            "(status = 'confirmed' AND cancelled_at IS NULL) OR "
            "(status = 'cancelled' AND cancelled_at IS NOT NULL AND cancelled_at >= booked_at)",
            name="ck_bookings_status_time",
        ),
    )
    op.create_index("ix_bookings_user_history", "bookings", ["user_id", "booked_at", "id"])
    op.create_index("ix_bookings_event_status", "bookings", ["event_id", "status"])


def downgrade() -> None:
    # Block writers before checking, so a booking cannot slip in before DROP TABLE.
    op.execute("LOCK TABLE bookings IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM bookings) THEN
                RAISE EXCEPTION 'Cannot downgrade while booking history exists';
            END IF;
        END $$;
    """)
    op.drop_table("bookings")
